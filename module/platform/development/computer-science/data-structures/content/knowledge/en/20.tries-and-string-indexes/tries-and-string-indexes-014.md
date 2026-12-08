# Unicode Normalization and String Key Comparison Conventions for Indexing

When using strings as keys in tries, hash maps, index tables, or databases, we must clearly define when two strings are considered **equal** and which string comes before another. Two strings can look identical yet contain different code point sequences; conversely, two strings can be written differently yet the application wants to treat them as equivalent during search.

**Unicode normalization** standardizes equivalent Unicode representations according to deterministic rules. However, normalization alone does not decide every comparison policy: case sensitivity, diacritic sensitivity, language-specific dictionary order, whitespace, and visually similar characters are separate application decisions.

A reliable string index must apply the exact same convention at write time and at query time. If keys are NFC-normalized on insertion while queries use raw input strings, two equivalent Unicode forms may fail to match. In a hash map, equality rules must also agree with hashing; in an ordered index, sorting rules must likewise be defined and kept stable.

After this lesson, you can:

1. Distinguish bytes, code points, and grapheme clusters.
2. Explain NFC, NFD, NFKC, and NFKD.
3. Distinguish normalization, case folding, accent folding, and collation.
4. Choose appropriate equality and ordering rules for string keys.
5. Maintain consistency among normalization, comparison, and hashing in an index.
6. Handle prefix search, display offsets, and Unicode in tries.
7. Recognize risks when normalizing identifiers and sensitive data.

## 1. A Unicode String Can Have Multiple Representations

Computers do not store character glyphs directly; they store code units. In Unicode, a character a reader sees can be represented by a single code point or a sequence of multiple code points.

For example, the letter `é` can have two representations:

- Precomposed form: U+00E9, LATIN SMALL LETTER E WITH ACUTE.
- Decomposed form: U+0065 (e) followed by U+0301 (COMBINING ACUTE ACCENT).

Two strings can look identical yet have different code point sequences:

~~~text
Form A: U+00E9
        é

Form B: U+0065 U+0301
        e + ◌́
~~~

Comparing strings by code point will treat these two sequences as different if unnormalized. This can cause surprises when using strings as keys:

- Insert Form A into a hash map.
- Query using Form B.
- If equality is exact code point comparison, the query fails to find the inserted key.

Normalization brings equivalent forms into a single canonical form per Unicode rules.

### Example in Python

~~~python
composed = "\u00e9"
decomposed = "e\u0301"

print(composed == decomposed)
# False

print(len(composed), len(decomposed))
# 1 2
~~~

The output illustrates code-point equality and string length in Python. The two strings display nearly identically yet differ in code point count.

## 2. Bytes, Code Points, and Grapheme Clusters

Before normalizing, determine which unit the application operates on.

| Unit | Meaning | Example |
| --- | --- | --- |
| Byte | Storage unit in an encoding such as UTF-8 | One code point can occupy 1–4 bytes |
| Code point | A Unicode scalar value | U+00E9 or U+0065 |
| Grapheme cluster | A text unit a user typically perceives as one character | `e` + acute accent can be one grapheme of two code points |

In Python 3, iterating over a string and `len()` operate on code points, not UTF-8 bytes and not necessarily grapheme clusters.

~~~python
text = "e\u0301"
print(len(text))
# 2 code points
print(len(text.encode("utf-8")))
# 3 bytes
~~~

An emoji can consist of multiple code points joined via variation selectors, skin-tone modifiers, or zero-width joiners. Hence code point length does not necessarily equal visible character count.

### Why Does This Matter for Indexes?

- A code-point trie creates one edge per code point.
- A byte trie creates an edge per encoding byte; prefixes must be handled consistently by byte.
- If the UI needs cursor movement or highlighting by user-perceived character, map code points to grapheme clusters.

Unicode normalization does not turn every grapheme cluster into a single code point. It only applies decomposition, canonical ordering, and composition rules defined by Unicode.

## 3. Four Unicode Normalization Forms

Unicode defines four primary normalization forms:

| Form | Decomposition | Recomposition | Purpose |
| --- | --- | --- | --- |
| NFD | Canonical decomposition | No | Canonical decomposed form |
| NFC | Canonical decomposition | Yes | Canonical composed form |
| NFKD | Compatibility decomposition | No | Compatibility decomposed form |
| NFKC | Compatibility decomposition | Yes | Compatibility composed form |

### Canonical Decomposition

Canonical decomposition decomposes a character into a canonically equivalent code point sequence. For example, precomposed `é` decomposes into `e` and a combining acute accent.

NFD keeps the decomposed form. NFC decomposes first, orders combining marks per Unicode rules, and then recomposes sequences that can be composed.

### Compatibility Decomposition

Compatibility decomposition also handles characters with compatibility relationships in appearance or usage, even when they are not canonically equivalent. For example:

- Fullwidth digits can map to their corresponding ASCII digits.
- Certain ligatures can decompose into multiple letters.
- Certain superscript characters can map to ordinary digit forms.

NFKD keeps the compatibility-decomposed form; NFKC recomposes where possible.

### Which Form Should Be Used?

- **NFC:** popular choice for stored text and canonically equivalent comparison.
- **NFD:** useful when working with decomposed forms, such as processing combining diacritics in a defined pipeline.
- **NFKC/NFKD:** fits certain identifiers or searches needing to fold compatibility differences, though it can erase meaningful distinctions.

Do not default to NFKC for all content. For example, in academic text, superscript symbols can carry distinct meaning; automatically turning them into ordinary digits can alter content.

## 4. What Properties Does Normalization Have?

Several useful properties:

1. **Idempotent:** normalizing an already normalized string with the same form leaves the result unchanged.
2. **Canonical equivalence:** canonically equivalent strings have identical NFC forms and identical NFD forms.
3. **Compatibility equivalence:** NFKC/NFKD can collapse additional compatibility forms.
4. **Not transliteration:** normalization does not turn Vietnamese into accent-free text, does not convert Cyrillic to Latin, and does not translate scripts.
5. **Not collation:** normalization does not determine language-specific dictionary order.

Example checking idempotence:

~~~python
import unicodedata

value = "e\u0301"
once = unicodedata.normalize("NFC", value)
twice = unicodedata.normalize("NFC", once)

assert once == twice
~~~

A normalization pipeline must be applied consistently. Do not normalize keys on write while skipping it on search, or use NFC in one service and NFKC in another unintentionally.

## 5. NFC and NFD: Canonical Equivalence

NFC and NFD bring canonically equivalent strings to their respective canonical forms without merging purely compatibility differences:

~~~python
import unicodedata

precomposed = "\u00e9"
decomposed = "e\u0301"

assert unicodedata.normalize("NFC", precomposed) == \
       unicodedata.normalize("NFC", decomposed)

assert unicodedata.normalize("NFD", precomposed) == \
       unicodedata.normalize("NFD", decomposed)
~~~

If an index needs to treat both forms as the same key, pick either NFC or NFD as the canonical storage form. NFC is usually convenient for display text and storage; NFD is useful in certain accent-analysis workflows.

### NFC Does Not Mean Every Accented Letter Becomes One Code Point

Not every character combination has a precomposed form. Some sequences still consist of a base character plus combining marks after NFC normalization. Never assume every visible character corresponds to exactly one code point after NFC.

### Normalization Does Not Automatically Strip Accents

NFD decomposes combining diacritics into separate code points, yet **does not delete diacritics**. If an application wants accent-insensitive search, a separate accent-folding step is required and its linguistic impact must be evaluated.

## 6. NFKC and NFKD: Compatibility Equivalence

NFKC/NFKD can collapse characters that NFC/NFD keep separate:

~~~python
import unicodedata

fullwidth = "\uff21"   # FULLWIDTH LATIN CAPITAL LETTER A
ascii_a = "A"

assert fullwidth != ascii_a
assert unicodedata.normalize("NFC", fullwidth) != \
       unicodedata.normalize("NFC", ascii_a)
assert unicodedata.normalize("NFKC", fullwidth) == \
       unicodedata.normalize("NFKC", ascii_a)
~~~

Certain ligatures, superscripts, or presentation forms can also map to compatible sequences.

### When Is NFKC Useful?

- Normalizing certain identifiers where the system wants to fold fullwidth and ASCII forms.
- Text search where compatibility variants are treated as equivalent per product requirements.
- Cleaning an input dataset with explicit conventions for compatibility characters.

### When Should It Be Avoided?

- Legal, academic, or technical content where typography/symbols carry meaning.
- Passwords or authentication credentials unless the protocol specifies normalization.
- Identifiers where compatibility characters must stay distinct.

NFKC is a policy choice, not a universal "correct cleanup" for every string.

## 7. Case Folding: Case-Insensitive Comparison

Normalization does not automatically convert uppercase to lowercase. If an index requires case-insensitive comparison, choose a dedicated case mapping rule.

In Python:

- `lower()` converts to lowercase according to lowercase mapping.
- `casefold()` is designed for case-insensitive comparison and can expand one character into multiple characters.

Example:

~~~python
print("Straße".lower())
# straße

print("Straße".casefold())
# strasse
~~~

Thus `casefold` can fold strings that `lower()` leaves distinct.

### Canonical Caseless Matching

To compare case-insensitively while respecting canonical equivalence, use a canonical caseless matching pipeline of NFD + casefold + NFD:

~~~python
import unicodedata

def canonical_caseless_key(text):
    decomposed = unicodedata.normalize("NFD", text)
    folded = decomposed.casefold()
    return unicodedata.normalize("NFD", folded)
~~~

This is a comparison key, not necessarily the string to display to users. Keep the original or display string separate.

### Default Rules vs. Language-Specific Rules

Default `casefold` is not a locale-specific lowercase rule for every language. For example, the letter `I` in Turkish has dedicated casing conventions. If a product requires language-specific behavior, select the appropriate locale and processing library rather than assuming default `casefold` satisfies all requirements.

### NFKC_Casefold for Identifiers

Unicode also defines the `NFKC_Casefold` transformation for certain case-insensitive identifier matching scenarios. It combines compatibility processing, case folding, and rules for default-ignorable code points. Do not assume calling NFKC followed by `casefold` in every library reproduces this full standard transformation exactly. If standard-compliant `NFKC_Casefold` is required, use a proper Unicode identifier-processing library and pin its data version.

## 8. Accent Folding, Whitespace, and Punctuation Are Separate Policies

Some search features strip diacritics so users typing without accents still find accented text. A secondary key can be built by:

1. Normalizing to NFD.
2. Stripping code points in combining-mark categories per chosen policy.
3. Re-normalizing if needed.

Simple illustrative Python example:

~~~python
import unicodedata

def remove_combining_marks(text):
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(
        char for char in decomposed
        if not unicodedata.category(char).startswith("M")
    )
    return unicodedata.normalize("NFC", without_marks)
~~~

This is only a generic accent-folding example, not a complete Vietnamese accent-stripping rule for every language. Some diacritics distinguish words or meanings; stripping them can introduce key collisions.

Specifically, the Vietnamese letter `đ` is not formed from `d` plus a combining mark as handled by the function above, so it remains distinct from `d` after this step. If the product wants `đ` mapped to `d`, that is an extra transliteration rule that must be defined explicitly.

The following policies must also be defined separately:

- Whether to trim leading/trailing whitespace?
- Whether to collapse consecutive whitespace?
- Whether to strip punctuation?
- Whether hyphens and underscores are considered equivalent?
- Whether to convert fullwidth digits to ASCII?

Unicode normalization does not automatically trim, collapse whitespace, strip punctuation, or transliterate. Never silently embed these steps into a generic normalization function.

## 9. Equality, Ordering, and Hashing Are Three Separate Decisions

When indexing, distinguish:

### Equality — Are Two Keys Equal?

Policy examples:

- Exact code point equality: compare exact code point sequences.
- Canonical equality: normalize to NFC or NFD then compare.
- Canonical caseless equality: canonical normalization combined with case folding.
- Compatibility equality: use NFKC/NFKD if folding compatibility forms.

### Ordering — Which Key Comes First?

Common options:

- Unicode code point order.
- Byte order under a specific encoding.
- Locale-aware collation per linguistic rules.
- Application-custom order, e.g., digits before letters.

### Hashing — How Are Keys Distributed into Buckets?

A hash map requires the invariant:

\[
a = b \implies hash(a)=hash(b).
\]

If equality uses NFC while hashing runs on the raw string, two keys deemed equal may land in different buckets. The safe approach is to compute the canonical key first and use that exact key for both equality and hashing.

### A Consistent Indexing Pipeline

~~~text
Input text
    |
    v
Normalization / case policy
    |
    v
Canonical key
    |                 \
    v                  v
Hash + equality     Sort/collation key
    |                  |
    v                  v
Hash index          Ordered index
~~~

Do not reuse an equality key for sorting if ordering needs to be locale-dependent. Two separate keys may be needed: a canonical equality key and a collation sort key.

## 10. Code Point Order vs. Locale-Aware Collation

Lexicographical comparison by code point compares from left to right by the Unicode scalar value of the first differing code point. This rule is deterministic and reproducible, yet not necessarily the order users expect in a given language.

For example, Vietnamese ordering has specific rules for letters, diacritics, and tones; direct code point comparison does not automatically apply Vietnamese dictionary rules.

### Locale-Aware Collation

Collation is the rule set for sorting strings according to a language or product requirement. A collation can consider:

- Base letters.
- Diacritics.
- Case.
- Punctuation and whitespace.
- Priority levels when two strings are near-equivalent.

The ICU library and CLDR data are commonly used to provide locale-based collation. When storing or generating collation keys, bind them to the specific locale configuration and chosen data version.

### Python and Sorting

~~~python
words = ["đào", "an", "áo", "bao"]

# Sorted by Python str code point order.
print(sorted(words))
~~~

The output above is code point order, not a Vietnamese dictionary order guarantee. If an application requires locale collation, use an appropriate collation library, such as ICU via runtime bindings.

Do not treat `dict` insertion-order preservation as an alphabetical ordered index. Insertion order and collation order are two distinct concepts.

## 11. Prefix Search After Normalization

In a trie, prefix search walks unit by unit along the query string. If keys are normalized on insert, queries must go through the exact same pipeline before searching.

Example:

~~~python
import unicodedata

def index_key(text):
    return unicodedata.normalize("NFC", text)

stored = index_key("e\u0301clair")
query = index_key("\u00e9")

assert stored.startswith(query)
~~~

Here both the word and the prefix are NFC-normalized before checking.

### Prefixes Can Depend on Normalization Form

A code-point prefix can differ between NFC and NFD. For example:

- NFC of `é` is a single precomposed code point.
- NFD of `é` starts with `e` followed by a combining acute accent.

Thus prefix `e` can be a code-point prefix of the NFD form yet not a code-point prefix of the NFC form. Applications must decide whether prefixes operate on:

- Code points after normalization.
- Grapheme clusters.
- Accent-stripped or accent-insensitive search rules.
- Word/linguistic boundaries.

No single prefix rule fits every product.

### Is Normalizing Queries Alone Enough?

Normalize both all stored strings and all queries using the same pipeline. For string concatenation or slicing at boundaries, normalizing two pieces separately does not necessarily concatenate into the normalized form of the combined string. If constructing a new string via concatenation, re-normalize the result per the index's policy.

## 12. Indexes Should Keep Canonical Keys and Original Text Separate

A useful design separates:

- **Canonical key:** used for equality, hashing, and lookup.
- **Original/display text:** string displayed back exactly as entered or in a chosen display form.
- **Sort key:** collation key if locale-based sorting is needed.
- **Metadata:** locale, normalization form, case policy, and Unicode/collation data version.

For example, a hash index can map a canonical key to multiple records:

~~~python
import unicodedata

def canonical_key(text):
    return unicodedata.normalize("NFC", text)


class StringIndex:
    def __init__(self):
        self.records = {}

    def add(self, display_text, value):
        key = canonical_key(display_text)
        self.records.setdefault(key, []).append(
            (display_text, value)
        )

    def find(self, query):
        return self.records.get(canonical_key(query), [])


index = StringIndex()
index.add("Caf\u00e9", 101)
index.add("Cafe\u0301", 102)

assert len(index.find("Caf\u00e9")) == 2
~~~

In the example, two canonically equivalent spellings land under the same canonical key; the index still retains both display texts and their respective values.

If the product requires unique keys instead of storing a list, decide what happens when two strings normalize to the same key: reject the later record, update the existing record, or apply a merge rule.

### Changing Normalization Policy

When upgrading Unicode versions, changing normalization forms, changing case policies, or changing collation locales, stored keys may change. For long-lived indexes:

1. Record the pipeline version and configuration explicitly.
2. Retain original data so keys can be regenerated.
3. Rebuild or migrate the index when changing policies; Unicode normalization carries stability guarantees for assigned characters, yet collation version updates or newly assigned characters can still alter sort keys and sorting output.
4. Never mix keys produced by two different pipelines in the same namespace without versioning.

Python exposes the Unicode database version used by `unicodedata`:

~~~python
import unicodedata

print(unicodedata.unidata_version)
~~~

If multiple services generate canonical keys, ensure they use compatible versions and rules, or store the pipeline version alongside data for controlled migrations.

## 13. Unicode and Identifier Safety

Two visually similar characters are not necessarily canonically equivalent or compatibility-equivalent. For example, Latin `a` and Cyrillic `а` look nearly identical yet have different code points. NFC/NFD/NFKC do not automatically collapse homoglyphs into one shared character.

For usernames, hostnames, account names, or security-sensitive keys, consider:

- Restricting or controlling allowed scripts in an identifier.
- Detecting suspicious mixed-script strings where appropriate.
- Handling bidirectional control characters.
- Accounting for invisible characters, zero-width characters, and variation selectors per product policy.
- Using proper IDNA rules for domain names rather than writing custom Unicode-to-ASCII conversions.

NFKC can reduce some compatibility differences, yet it is not a spoofing detector. Do not strip or replace characters merely because they look unusual without an explicit policy.

### Passwords and Authentication Data

Do not arbitrarily normalize, casefold, or trim passwords unless specified by the authentication protocol. Any transformation must agree across registration, storage, and verification; changing it later can lock users out. This is an authentication-system policy, not a blanket rule for all string keys.

## 14. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Comparing raw strings and assuming visual similarity means identical keys | Fails to match composed/decomposed forms | Normalize consistently before equality |
| Normalizing only on insert | Queries in another form miss stored keys | Use the exact same pipeline for writes and reads |
| Applying NFKC to all text | Folds meaningful compatibility distinctions | Choose normalization based on data semantics |
| Confusing NFD with stripping accents | Wrong search matches or lost distinctions | NFD only decomposes; accent folding is a separate step |
| Using `lower()` instead of `casefold()` without checking | Some pairs fail to fold as expected | Define caseless matching requirements and test |
| Using default `casefold` for every locale | Mishandles language-specific casing rules | Pick locale-aware case mapping when needed |
| Hashing raw string while equality uses canonical key | Violates equality/hash invariant | Hash on the exact same canonical key |
| Treating code point order as natural-language dictionary order | Sort results do not match user expectations | Use proper locale collation |
| Using code point length as visible character count | Splits or mis-highlights graphemes | Use grapheme segmentation and offset mapping |
| Normalizing pieces then concatenating without re-normalizing | Combined string may no longer be normalized | Normalize the resulting string after concatenation |
| Relying on NFKC to block all homoglyphs | Visually identical spoof characters remain | Apply dedicated identifier/security policies |
| Changing Unicode versions without rebuilding index | Old and new keys become inconsistent | Version the pipeline and migrate indexes |

## 15. Self-Check Exercises

### Exercise 1 — Canonical Equivalence

Are precomposed `é` and `e` plus combining acute equal under raw code point comparison?

**Answer:** No. Their code point sequences differ. After normalizing both to NFC or NFD, they compare equal.

### Exercise 2 — Distinguishing NFC and NFD

At which step do NFC and NFD differ?

**Answer:** Both perform canonical decomposition and canonical mark ordering; NFD keeps the decomposed form, while NFC recomposes sequences that can be composed.

### Exercise 3 — Compatibility Normalization

Why can NFKC turn fullwidth `A` into ASCII `A` while NFC does not?

**Answer:** Fullwidth `A` has a compatibility relationship with ASCII `A`, not canonical equivalence. NFKC performs compatibility decomposition; NFC performs only canonical equivalence.

### Exercise 4 — Does NFD Remove Accents?

After NFD normalization, does the acute accent on `é` disappear?

**Answer:** No. It becomes a separate combining acute accent code point. Stripping accents requires a separate accent-folding step.

### Exercise 5 — Case Folding

Why can `casefold` be more suitable than `lower` for caseless matching?

**Answer:** `casefold` is designed for case-insensitive comparison and can expand one character into multiple characters, such as `ß` into `ss`.

### Exercise 6 — Hash Invariant

If equality treats two NFC-equivalent strings as equal, what condition must the hash function satisfy?

**Answer:** Two strings treated as equal must have the same hash. Normalize first and use the canonical key for both equality and hashing.

### Exercise 7 — Prefix

A trie stores words normalized to NFC. Should prefix queries be normalized to NFD before searching?

**Answer:** No if the index uses NFC. Queries must go through the same NFC pipeline to compare over the same representation.

### Exercise 8 — Code Points and Graphemes

Why can `len()` in Python return 2 for a single visible character consisting of `e` and an acute accent?

**Answer:** Python counts code points; that string has one `e` code point and one combining mark. Users normally perceive them as one grapheme cluster.

### Exercise 9 — Ordering

Does Python's `sorted()` on strings automatically apply Vietnamese dictionary order?

**Answer:** No. It compares strings by code point order. Locale-aware collation requires an appropriate library and locale rules.

### Exercise 10 — Accent Folding

Should all combining marks be stripped in every search system?

**Answer:** No. Stripping accents can collapse words with different meanings or spellings. Do so only when product requirements allow it and test per language.

### Exercise 11 — Storing Keys and Display Text

Why should an index retain both canonical keys and display text?

**Answer:** Canonical keys keep equality/hashing consistent; display text preserves the intended spelling. Normalization can change code point counts or order, so it is not always usable as the original display text.

### Exercise 12 — Version Changes

When changing normalization/collation policies, why might an index need rebuilding?

**Answer:** Canonical keys or sort keys can change across policies/versions. Keys must be regenerated from original data to avoid mixing old and new rules.

---

**Key Takeaways:** Before indexing strings, define equality, ordering, and hashing separately. NFC/NFD handle canonical equivalence; NFKC/NFKD also fold compatibility distinctions; casefold, accent folding, and locale collation are additional policies. Apply the same pipeline at write and query time, hash on the canonical key itself, keep display text separate, and version your rules. For tries, prefixes must be normalized under the same convention; for Unicode UIs, distinguish code points from grapheme clusters and maintain position mappings when highlighting original text.
