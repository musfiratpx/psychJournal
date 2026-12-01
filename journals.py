"""Journals to search. Keyed by display name -> ISSN (PubMed matches print or electronic ISSN)."""

JOURNALS = {
    "Autism": "1362-3613",
    "Journal of Autism and Developmental Disorders": "0162-3257",
    "Autism Research": "1939-3792",
    "Molecular Autism": "2040-2392",
    "Developmental Science": "1363-755X",
    "Developmental Cognitive Neuroscience": "1878-9293",
    "Biological Psychiatry": "0006-3223",
    "Journal of Child Psychology and Psychiatry": "0021-9630",
    "Journal of the American Academy of Child and Adolescent Psychiatry": "0890-8567",
    "JAMA Psychiatry": "2168-622X",
    "Molecular Psychiatry": "1359-4184", 
    "PNAS": "0027-8424", 
}

# must match to count as autism-related.
AUTISM_QUERY = (
    '(autism[tiab] OR autistic[tiab] OR "autism spectrum"[tiab] OR ASD[tiab] '
    'OR asperger*[tiab] OR "Autism Spectrum Disorder"[mh])'
)

# extra filter for broad journals
PSYCH_QUERY = (
    '(psycholog*[tiab] OR behavio*[tiab] OR cogniti*[tiab] OR social[tiab] '
    'OR emotion*[tiab] OR language[tiab] OR development*[tiab] OR "Psychology"[mh] '
    'OR "Behavior"[mh])'
)
PSYCH_FILTER_JOURNALS = {"PNAS", "Molecular Psychiatry", "Biological Psychiatry"}
