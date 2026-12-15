# Impact of Compatibility Normalization on Text Meaning in Java

## 1. The Problem: Do Visually Similar Forms Always Carry the Same Meaning?

In internationalized applications, the same information can be entered in multiple Unicode forms. Some differences are merely **encoding variations** of the same abstract character; other differences convey **typography, formatting function, mathematics, unit notation, or structure**. Unicode calls these two groups:

- **Canonical equivalence:** two strings considered by Unicode to be equivalent in underlying character content; for instance, `é` can be one code point `U+00E9` or `e` + combining acute accent `U+0065 U+0301`.
- **Compatibility equivalence:** a character or sequence may have a “compatible” form close to another form, yet that difference **can carry meaning**. For example, `①` (circled digit 1) vs. `1` (digit 1), `²` (superscript 2) vs. `2`, and the character `Ⅳ` vs. the two letters `IV`.

**Compatibility normalization** is the process of choosing a shared representative form **by discarding compatibility distinctions**. The Unicode forms that do this are **NFKC** and **NFKD**.

This is a useful tool for **approximate lookup, matching identifiers under explicit rules, and checking certain character groups**. However, it is a **many-to-one, lossy** transformation. Applying NFKC/NFKD indiscriminately to original text can alter formulas, numbering styles, presentation, or symbolic semantics.

In Java 17+, the standard current API is `java.text.Normalizer` with four `Normalizer.Form` values. This lesson clearly shows:

1. When canonical and compatibility normalization yield different results.
2. Which characters get folded and **why those distinctions matter**.
3. How to implement and test in Java, including non-BMP characters.
4. Impacts on search, identifiers, stored data, security, and data migration.
5. How to select a normalization policy without accidentally losing the original.

## 2. Four Unicode Normalization Forms

Unicode Standard Annex #15 (UAX #15) defines four normal forms:

| Form | Principle | Equivalence Folded | Characteristics |
| --- | --- | --- | --- |
| **NFC** | Canonical decomposition, then canonical composition | Canonical | Keeps most characters in composed form when possible; usually suitable for storing general text |
| **NFD** | Canonical decomposition | Canonical | Separates base letters and combining marks where canonical decomposition exists |
| **NFKC** | **Compatibility** decomposition, then canonical composition | Both canonical and compatibility | Can turn distinct symbols into ordinary letters/digits, folding previously distinct strings |
| **NFKD** | **Compatibility** decomposition | Both canonical and compatibility | Decomposes compatibility characters and leaves them decomposed; does not strip accents automatically |

In the Java API:

~~~java
import java.text.Normalizer;

String nfc  = Normalizer.normalize(value, Normalizer.Form.NFC);
String nfd  = Normalizer.normalize(value, Normalizer.Form.NFD);
String nfkc = Normalizer.normalize(value, Normalizer.Form.NFKC);
String nfkd = Normalizer.normalize(value, Normalizer.Form.NFKD);
~~~

This is an **illustrative snippet inside a method** with `value` already declared. If `value == null`, handle it per your application's contract rather than passing null blindly into the API. `Normalizer.normalize` does not mutate the original `String`; it returns a `String` holding the normalized form.

**Meaning of the letter K:** in `NFKC` and `NFKD`, `K` stands for **compatibility**; it does not mean “stronger compression” or “always better than NFC”. Both NFKC/NFKD apply compatibility mappings, whereas NFC/NFD use only canonical mappings. NFC and NFKC are **composed** forms; NFD and NFKD are **decomposed** forms.

For text data needing to preserve meaning and appearance, NFC is a common baseline choice; for **a specific identifier scope and explicit rules**, NFKC can be helpful. No single normalization form is right for every case.

### Canonical Normalization Does Not Mean Accent Stripping

Example:

~~~text
String 1: U+00E9           (é)
String 2: U+0065 U+0301    (e + COMBINING ACUTE ACCENT)

NFC(String 1) = NFC(String 2) = U+00E9
NFD(String 1) = NFD(String 2) = U+0065 U+0301
~~~

This is a **code-point illustration**, not a string literal to compile. In Vietnamese, tone marks and letter diacritics can also be represented via precomposed characters or combining sequences. NFC unifies canonically equivalent strings without **actively turning accented letters into unaccented letters**.

For example, `Normalizer.normalize("ế", Form.NFD)` returns a sequence of base letter and combining marks, **not** plain `e`. NFKD also has **no** general “remove Vietnamese accents” function. Stripping accents by deleting combining marks is **a different transformation that can change word meanings** and requires its own policy.

## 3. How Does Compatibility Normalization Change Data?

The table below uses standard Unicode mappings; results can be verified with `Normalizer.normalize(s, Normalizer.Form.NFKC)`:

| Before Normalization | NFKC | What Can Be Lost |
| --- | --- | --- |
| `①` (U+2460) | `1` (U+0031) | Circled marker indicating numbered items, labels, or specialized symbols |
| `²` (U+00B2) | `2` (U+0032) | **Exponent** meaning in mathematical expressions or units |
| `ﬁ` (U+FB01) | `fi` (U+0066 U+0069) | Ligature/typographic distinction |
| `Ａ` (U+FF21) | `A` (U+0041) | Fullwidth/halfwidth distinction in East Asian layout |
| `Ⅳ` (U+2163) | `IV` (U+0049 U+0056) | Distinction between a **Roman numeral character** and two Latin letters |
| `½` (U+00BD) | `1⁄2` (U+0031 U+2044 U+0032) | **Vulgar fraction** form; output contains fraction slash, not ASCII `/` |
| ` ` (U+00A0, NO-BREAK SPACE) | ` ` (U+0020) | **Non-breaking** line-wrap property |
| `µ` (U+00B5, MICRO SIGN) | `μ` (U+03BC, GREEK SMALL LETTER MU) | Distinction between unit symbol and Greek letter |
| `𝑥` (U+1D465, MATHEMATICAL ITALIC SMALL X) | `x` (U+0078) | Mathematical typography meaning tied to the symbol |

*The NO-BREAK SPACE row is hard to distinguish visually because both characters are spaces. Comparing by code point reveals the difference: `U+00A0` is not `U+0020`.*

**Warning about `½`:** NFKC does not turn `½` into `"1/2"` with ASCII slash `U+002F`; it uses `FRACTION SLASH U+2044`. If data contains fractions, do not substitute post-normalization string comparison for a numeric parser.

### Same NFKC Result, Different Prior Meaning

Example of two strings:

~~~text
"room①"  = r o o m + U+2460 (CIRCLED DIGIT ONE)
"room1"  = r o o m + U+0031 (DIGIT ONE)
~~~

After NFKC, **both become `"room1"`**. That is a **normalization collision**: two distinct source values now share the same key.

In a table of contents using ordered symbols, `①` may be data that must be preserved. In a product-code system where users may type fullwidth digits, folding certain variants can be helpful. Do not decide based on “looking alike”; decide based on **the domain's data contract**.

### Losing Formatting Distinctions Can Alter Meaning

- `x²` in mathematics represents the square of `x`; NFKC lowers the superscript to an ordinary digit, so a naive text analyzer could mistake `x²` for `x2`. For mathematical documents, keep original symbols or use structured math models.
- `Ⅳ` can represent the Roman numeral four; `IV` can be a two-letter abbreviation. Both strings become identical after NFKC.
- `①` can mark list item number one; `1` lacks the circled-marker information.
- `U+00A0` prevents line breaks at that position; converting it to an ordinary space can alter layout.
- Mathematical bold/italic letters (`𝑥`, `𝐴`, ...) sometimes serve merely as typography, yet can also represent distinct variables in a formula. Compatibility normalization cannot infer the author's intent.
- For measurement units, symbols can be part of standard notation; do not collapse every Unicode character into “similar-looking ASCII” before validating units and quantities.

Crucially, **NFKC/NFKD are not context-aware semantic transformations**. They follow standardized Unicode mapping tables with no knowledge of whether a string sits in an equation, address, image caption, or login handle.

## 4. Why Is This Lossy and Irreversible?

An NFKC mapping can send **multiple distinct sources to a single output**:

~~~text
NFKC("①")  → "1"
NFKC("1")  → "1"

NFKC("ﬁ")  → "fi"
NFKC("fi") → "fi"

NFKC("²")  → "2"
NFKC("2")  → "2"
~~~

There is no general `inverseNFKC("1")` function that knows whether the user originally entered `①` or `1`. Because information is lost during folding, storing **only the NFKC value** prevents the application from recovering the original from the normalized value.

This is why a safe architecture typically separates:

- **`originalText`**: original text stored for display, citation, digital signatures, or audit as required.
- **`displayText`**: may use NFC or a policy-defined UI representation, though do not assume it equals original.
- **`matchKey`**: transformed form (e.g., NFKC) **used strictly for search/matching in a specific domain**.
- **`normalizationPolicyVersion`**: metadata defining the key generation rule when the system must maintain consistency across Unicode/runtime updates.

NFKC is **idempotent** for a fixed algorithm/data-table version: normalizing an already NFKC string again produces no further change. That **does not** mean it is reversible, nor does it mean you should stack other transformations arbitrarily.

## 5. Java 17+: Current API and Key Limitations

`java.text.Normalizer` has existed since Java 6, remains supported in Java SE 25, and works on Java 17+. Two common methods:

~~~java
String normalized = Normalizer.normalize(input, Normalizer.Form.NFKC);
boolean already = Normalizer.isNormalized(input, Normalizer.Form.NFKC);
~~~

This is a **snippet inside a method**, requiring `import java.text.Normalizer` and ensuring `input` is non-null. `isNormalized` checks whether the string is already in the specified form; it does not “fix” data. Use `isNormalized` when you only need to verify input is already in the right form before accepting it, and `normalize` when policy allows transformation.

### What NFKC Does NOT Do

1. **Does not lowercase or case-fold.** `"A"` and `"a"` remain two different strings after NFKC.
2. **Does not strip Vietnamese accents.** Do not treat NFKC as “accent removal”.
3. **Does not unify all visually similar characters.** Latin `a` (`U+0061`) and Cyrillic `а` (`U+0430`) look nearly identical in many fonts, yet NFKC **does not fold them**.
4. **Does not validate usernames, emails, domains, or passwords.** Those domains have their own grammars, normalization profiles, validation, and security policies.
5. **Does not make text safe for HTML/SQL/shell.** Escaping, parameterized queries, and input sanitization remain mandatory.
6. **Does not understand math operations.** `½` normalizes to three code points, which is still not the numeric value `0.5`.
7. **Does not translate languages.** Letters and symbols from different scripts are not “translated” into one another.

If **case-insensitive matching** is needed, apply an additional case-mapping/case-folding rule suited to the protocol, language, and data. `String.toLowerCase(Locale.ROOT)` is helpful in some apps, yet **is not strictly equivalent to full Unicode case folding**. Likewise, `NFKC_Casefold` mentioned in some identifier standards is not a fifth enum constant of `java.text.Normalizer.Form`; the four standard constants remain `NFC`, `NFD`, `NFKC`, `NFKD`. Do not approximate a complex security profile with `normalize(..., NFKC).toLowerCase(...)` and claim full compliance with that profile.

### Java `String.length()` Differs from Code Point Count

NFKC can change both the code point count and UTF-16 code unit count in a string. For instance, `ﬁ` is **one code point** before normalization yet turns into **two code points** `f` + `i`; a non-BMP math character like `𝑥` needs **two UTF-16 code units** in a Java `String`, whereas NFKC turns it into `x` (one code unit).

- `String.length()` counts **UTF-16 code units**, not Unicode code points or grapheme clusters.
- `String.codePointCount(...)` / `String.codePoints()` are useful when working with code points.
- User-perceived grapheme count is a different concept; one grapheme can contain multiple code points.
- When enforcing length limits on inputs or usernames, clearly decide whether the limit measures **raw data, post-normalization data, UTF-8 bytes, code points**, or grapheme clusters; many systems enforce limits **both before and after transformation** to guard against size expansion.

## 6. Runnable Java 17+ Example and Verified Stdout

The following program uses `Normalizer.Form.NFC` and `NFKC` to print **code points** rather than relying on fonts to display characters. This makes differences clear, testing easier, and avoids confusion when terminals lack glyph support.

Create a file named **`CompatibilityNormalizationDemo.java`** with the full content:

~~~java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;
import java.util.stream.Collectors;

public final class CompatibilityNormalizationDemo {
    private static String codePoints(String value) {
        return value.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    private static void show(String label, String original) {
        String nfc = Normalizer.normalize(original, Form.NFC);
        String nfkc = Normalizer.normalize(original, Form.NFKC);
        System.out.printf("%s | raw=%s | NFC=%s | NFKC=%s%n",
                label, codePoints(original), codePoints(nfc), codePoints(nfkc));
    }

    public static void main(String[] args) {
        show("combining-e", "e\u0301");
        show("circled-one", "\u2460");
        show("superscript-two", "\u00B2");
        show("ligature-fi", "\uFB01");
        show("fullwidth-A", "\uFF21");
        show("roman-IV", "\u2163");
        show("one-half", "\u00BD");
        show("nonbreaking-space", "\u00A0");
        show("micro-sign", "\u00B5");
        show("math-italic-x", new String(Character.toChars(0x1D465)));

        String composed = "\u00E9";
        String decomposed = "e\u0301";
        System.out.println("NFC unifies accent forms: "
                + Normalizer.normalize(composed, Form.NFC)
                        .equals(Normalizer.normalize(decomposed, Form.NFC)));
        System.out.println("NFC keeps circled/ASCII distinct: "
                + !Normalizer.normalize("\u2460", Form.NFC)
                        .equals(Normalizer.normalize("1", Form.NFC)));
        System.out.println("NFKC collides circled/ASCII: "
                + Normalizer.normalize("\u2460", Form.NFKC)
                        .equals(Normalizer.normalize("1", Form.NFKC)));
        System.out.println("NFKC keeps case distinct: "
                + !Normalizer.normalize("A", Form.NFKC)
                        .equals(Normalizer.normalize("a", Form.NFKC)));
        System.out.println("NFKC keeps Latin/Cyrillic a distinct: "
                + !Normalizer.normalize("a", Form.NFKC)
                        .equals(Normalizer.normalize("\u0430", Form.NFKC)));
        System.out.println("Circled-one already NFKC: "
                + Normalizer.isNormalized("\u2460", Form.NFKC));

        String normalized = Normalizer.normalize("\u2460\uFF21", Form.NFKC);
        System.out.println("NFKC idempotent: "
                + normalized.equals(Normalizer.normalize(normalized, Form.NFKC)));
    }
}
~~~

Compile and run commands with **JDK 17 or later** in the file's directory:

~~~bash
javac --release 17 CompatibilityNormalizationDemo.java
java CompatibilityNormalizationDemo
~~~

**Exact stdout** of the program (compiled and run on JDK 24 with `--release 17`):

~~~text
combining-e | raw=U+0065 U+0301 | NFC=U+00E9 | NFKC=U+00E9
circled-one | raw=U+2460 | NFC=U+2460 | NFKC=U+0031
superscript-two | raw=U+00B2 | NFC=U+00B2 | NFKC=U+0032
ligature-fi | raw=U+FB01 | NFC=U+FB01 | NFKC=U+0066 U+0069
fullwidth-A | raw=U+FF21 | NFC=U+FF21 | NFKC=U+0041
roman-IV | raw=U+2163 | NFC=U+2163 | NFKC=U+0049 U+0056
one-half | raw=U+00BD | NFC=U+00BD | NFKC=U+0031 U+2044 U+0032
nonbreaking-space | raw=U+00A0 | NFC=U+00A0 | NFKC=U+0020
micro-sign | raw=U+00B5 | NFC=U+00B5 | NFKC=U+03BC
math-italic-x | raw=U+1D465 | NFC=U+1D465 | NFKC=U+0078
NFC unifies accent forms: true
NFC keeps circled/ASCII distinct: true
NFKC collides circled/ASCII: true
NFKC keeps case distinct: true
NFKC keeps Latin/Cyrillic a distinct: true
Circled-one already NFKC: false
NFKC idempotent: true
~~~

### Explaining the Output

- `combining-e`: NFC handles two canonically equivalent representations of `é`; both NFC and NFKC produce composed `U+00E9`.
- `circled-one` and `superscript-two`: NFC keeps these compatibility distinctions intact, while NFKC converts them to ASCII digits. This **can destroy meaning** when circled numbers or superscripts are not merely decorative.
- `ligature-fi` and `fullwidth-A`: NFKC folds typographic/width choices into ordinary characters; useful in search keys, but should not erase originals of documents where presentation carries meaning.
- `roman-IV`: NFKC converts **one** Roman numeral character into **two** Latin letters, so it is unsuitable if the system must distinguish numeral symbols from abbreviations.
- `one-half`: fraction slash is `U+2044`, not ASCII slash `U+002F`. Testing by code points prevents visual confusion.
- `nonbreaking-space`: losing the non-breaking property alters line-wrapping behavior.
- `micro-sign`: micro sign folds into Greek mu; occasionally helpful for unit search, though parsers must handle units per explicit policy.
- `math-italic-x`: U+1D465 lies outside the BMP; `Character.toChars` produces the proper surrogate pair. NFKC gives ordinary `x`.
- `NFC unifies accent forms: true`: canonical equivalence collapses to a shared string; `NFC keeps circled/ASCII distinct: true` shows canonical normalization does not erase compatibility distinctions.
- `NFKC keeps case distinct: true`: NFKC does not turn `A` into `a`. `Latin/Cyrillic a distinct: true`: NFKC does not solve confusable/homoglyph issues.
- `Normalizer.isNormalized("①", NFKC) == false`: original is not yet in NFKC. `NFKC idempotent: true`: applying it a second time to already-normalized output does not change the result in the same runtime.

**Why print code points?** A terminal might display `①` and `1` or `Ａ` and `A` very similarly; fonts do not reveal code points. `String.codePoints()` and `String.format("U+%04X", ...)` allow exact inspection of the data. For non-BMP Unicode, `String.charAt(...)` returns individual UTF-16 code units, easily misleading you into seeing one character as two “characters”; hence the code uses `codePoints()`.

## 7. Separating Normalization for Storage, Display, and Search

### 7.1. Meaning-Rich Text (Original Content, Formulas, Documents)

For documents, study notes, math notation, units, and text transcripts, prioritize **preserving the source** when exact reproduction is needed. NFC can be an appropriate storage normalization if the contract requires canonical text, though note that raw code point sequences can still change. NFKC/NFKD will discard compatibility distinctions.

For instance, storing a math problem containing `x²`: replacing it with `x2` and saving only the output loses the original notation. To allow searching `x²` with the query `x2`, build a **secondary search key** and continue displaying the original symbol.

### 7.2. Broad Search, Lookup, or Autocomplete

In a deliberate domain, you can compute:

~~~java
String displayName = original;  // Keep per display policy.
String searchKey = Normalizer.normalize(original, Normalizer.Form.NFKC);
// Store searchKey separately; search queries also go through the same policy.
~~~

This is **illustrative code inside a method**. Searchers can type `Ａ` or `A`, `①` or `1` and retrieve the same set of results. This is a valid goal for **loose matching** when the domain accepts folding distinctions.

However:
- Do not treat a search match as proof that two records **truly share the same meaning**.
- When multiple sources yield the same key, search should return multiple results or rank clearly rather than silently picking one record.
- Tokenization, locale/case handling, accent handling, punctuation removal, and linguistic metadata **are not automatically included in NFKC**.
- For case-insensitive rules, define a separate pipeline and test per language; do not assume NFKC suffices.
- Original text and key can differ in length; enforce limits and validation on each field independently.

### 7.3. Usernames, Slugs, Product Codes, and Unique Identifiers

A system might choose NFKC for an **identifier key** to prevent registering two names differing only by fullwidth/circled characters. Yet that is an **identification rule**, not a universal definition of text meaning. Decide upfront:

- Which code points/scripts are permitted?
- After NFKC, which characters can appear and are they valid in that identifier?
- Are case, accents, spaces, separators, or punctuation processed? Under which standard/profile?
- When two distinct originals yield the same normalized key, are they **rejected, merged, or treated as aliases**?
- Is uniqueness enforced **atomically in the database** or only checked in the UI?
- Must the original be kept for display, audit, undo, and migration?

For example, inputs `"user①"` and `"user1"` yield the same NFKC key. If policy states **unique by NFKC**, the second registration must be rejected as a conflict; never overwrite the existing account. If policy allows differing display names, use a **stable internal ID** and separate display name from login handle.

Security identifiers often require specialized normalization/grammar profiles. `NFKC_Casefold` or Unicode/PRECIS profiles may involve additional steps; do not simply apply `Normalizer.Form.NFKC` and claim compliance with all of those profiles.

## 8. Security: NFKC Is Not an Anti-Spoofing Filter

Do not confuse **normalization equivalence** with **visual confusability**.

~~~text
LATIN SMALL LETTER A       "a" = U+0061
CYRILLIC SMALL LETTER A    "а" = U+0430

NFKC("a")  = "a"
NFKC("а")  = "а"

The two strings remain different, even though some fonts render them very similarly.
~~~

Unicode Technical Standard #39 (UTS #39) describes **confusable detection** and mixed-script analysis mechanisms. It is a separate validation layer from UAX #15 normalization. Do not use `String.equals` on NFKC strings to conclude that all lookalike spoofing attacks are blocked.

To protect login handles, organization names, domains, or URLs, use the proper standard/profile for that domain and establish rules for allowed scripts, confusables, length, and uniqueness. For domain names, IDNA/UTS #46 rules are a separate concern; do not run NFKC over an entire URL or email address thinking standard rules are satisfied. A URL has path, query, and fragment components where byte encoding, percent-encoding, and application semantics may require verbatim preservation.

**Never equate “normalized” with “safe”:**

- NFKC does not escape HTML and does not replace SQL prepared statements.
- NFKC does not prevent injection via Unicode characters or control characters.
- NFKC does not allow timing-unsafe string comparison on secrets where protocols require constant-time comparison.
- NFKC is not a structured data parser (numbers, math, units, markup languages).
- NFKC does not replace allowed-character checks, mixed-script policies, or confusable detection.

### Passwords and Digital Signatures

Do not **silently** run NFKC on user-chosen passwords, because `"①"` and `"1"` would become the same secret after transformation. If a specific authentication protocol **requires** a normalization profile, follow that exact profile **at both creation and verification**, and plan for legacy accounts; do not invent arbitrary “password normalization”.

Similarly, a signature/hash computed over **raw bytes** will no longer match if you normalize strings before or after signing inconsistently. Signing systems require an explicit canonicalization protocol at the data/byte level applied identically by sender and receiver. Do not use NFKC as a “generic step” before every signature operation.

## 9. Designing a Lossless Pipeline

A commonly useful model for searchable user-generated text:

~~~text
Input UTF-8 bytes
    │ decode per explicit encoding, reject malformed input per policy
    ▼
originalText (original, preserved if contract requires)
    │ check size/character limits and domain validity
    ├────────────────────────────────────────────────────┐
    │                                                    │
    ▼                                                    ▼
displayText (verbatim or NFC per policy)           matchKey (NFKC only if policy permits)
    │                                                    │
    │                                                    ├─ post-transform validation
    │                                                    ├─ collision detection
    │                                                    └─ index/unique constraint
    ▼                                                    ▼
Displays exact meaning / typography                Lookups per same policy version
~~~

In the database, fields **with different purposes** should have different names. `originalText` does not have to exist in every project, but if exact verbatim reconstruction is required, you **must** preserve it before lossy normalization.

### Illustrative Code Generating a Search Key Without Mutating the Original

~~~java
import java.text.Normalizer;

record StoredText(String original, String lookupKey) {}

static StoredText prepare(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Missing input");
    }
    if (input.length() > 10_000) {
        throw new IllegalArgumentException("Input too large");
    }

    String key = Normalizer.normalize(input, Normalizer.Form.NFKC);
    if (key.length() > 10_000) {
        throw new IllegalArgumentException("Output after normalization too large");
    }
    return new StoredText(input, key);
}
~~~

This is a **snippet inside an appropriate class/file** using a Java 17 record, not a standalone program. The number `10_000` only illustrates size checking; real applications need limits based on UTF-8 bytes, code points, and field semantics. Apply **the same normalization policy** to both registered values and search queries; comparing a normalized key against a raw query produces inconsistent results.

For unique fields like account handles, enforce uniqueness with a **database constraint/transaction**, not just a `SELECT` check followed by `INSERT`; two concurrent requests can slip past application-level checks. When two originals share a key, ask the user to choose another or apply a documented alias policy — **never overwrite** the prior record.

## 10. Policy Changes and Legacy Data Migration

When a system previously stored or compared Unicode differently, adding NFKC is not a one-line code change:

1. **Identify which data carries semantics:** academic content, math problems, device codes, usernames, signed documents, passwords, display names, query strings.
2. **Document and version the policy:** NFC or NFKC? Additional case folding, whitespace mapping, script checks, or length checks? Do not let microservices pick different forms independently.
3. **Dry-run new keys on a read-only copy:** measure **collisions** among existing records, such as `①` and `1`. Never auto-merge accounts or overwrite profiles.
4. **Assess information loss:** check whether superscripts, circled digits, non-breaking spaces, or typographic variants are still needed for display or recovery.
5. **Finalize collision resolution rules:** retain original IDs, notify users, create controlled aliases, or reject ambiguous changes if records cannot be fairly disambiguated.
6. **Roll out consistent read/write paths:** backfill match keys, build new indexes, switch query paths/unique constraints gradually, and prepare rollback. Avoid mixed states where part of the system compares originals and part compares NFKC.
7. **Test across platforms and JDK/Unicode upgrades:** runtime/library Unicode data and long-term profile updates can affect edge cases. Establish test vectors and compatibility policies when upgrading; do not assume every JDK uses the exact latest Unicode release.
8. **Preserve signed and audit data:** if byte representation must change, update protocol/canonicalization and notify consumers; never silently alter signed data.

For new data, avoid using NFKC to **rewrite all original text upon entry**. Instead, define **derived fields** that can be recomputed when policies or search engines evolve.

### Identical Normalized Keys Do Not Imply Identical Records

An application can use `normalizedKey` for matching while still identifying entities by `UUID` or a stable primary key. When two raw values fold to the same search key, the application still has two records. Search should **handle multiple results**; uniqueness should only be enforced when the domain explicitly declares they belong to the same unique identifier space.

## 11. Transformations Commonly Confused with Compatibility Normalization

| Transformation | Automatically Performed by NFKC? | Notes |
| --- | --- | --- |
| Fold canonical `é` and `e + ◌́` | Yes | NFC does this too |
| Fold ligature `ﬁ` with `fi` | Yes | Compatibility forms only; NFC does not |
| Fold fullwidth `Ａ` with `A` | Yes | Can be useful for certain search keys |
| Fold circled digit `①` with `1` | Yes | Can cause meaningful collisions |
| Turn `²` into `2` | Yes | Loses exponent meaning |
| Turn `½` into `1/2` with ASCII slash | **Not exactly** | NFKC uses `U+2044 FRACTION SLASH` |
| Convert all uppercase to lowercase | No | Requires separate case mapping/folding |
| Strip all Vietnamese accents | No | Not a function of NFKC/NFKD |
| Unify Latin `a` and Cyrillic `а` | No | That is a separate confusable detection problem |
| Validate URLs, emails, or IDNA | No | Requires protocol/domain-specific logic |
| Escape HTML/SQL/shell or check injection | No | Separate data safety layer |
| Exactly recover input from NFKC output | No | NFKC is many-to-one and lossy |

**Additional note:** Although both are Unicode normalizations, `NFD` and `NFKD` output decomposed forms. If you see combining marks after `NFKD` and strip them, that removal is **additional application logic**, not a property of NFKD. It can collapse distinct Vietnamese words into the same text. Do not label that whole pipeline “NFKD” and evaluate it as if it were the standard API alone.

## 12. Required Testing When Deploying NFKC/NFKD

Good tests must evaluate **both intended matching and risk of information loss**.

### Core Test Suite

- Canonical equivalence: `"\u00E9"` and `"e\u0301"` yield the same NFC; NFD also yields the same decomposed sequence.
- Compatibility collision: `"①"` and `"1"` yield the same NFKC, yet **differ under NFC**.
- Superscript: `"²"` → `"2"` (if NFKC is chosen); verify original display is not overwritten.
- Fraction: `"½"` → code points `U+0031 U+2044 U+0032`; does not turn into ASCII `1/2`.
- Fullwidth and ligature: `"Ａ"` → `"A"`; `"ﬁ"` → `"fi"`.
- Non-breaking space: `U+00A0` → `U+0020`; test layout/word boundaries if app must prevent line breaks.
- Confusable: Latin `a` and Cyrillic `а` remain distinct after NFKC.
- Case: `"A"` and `"a"` remain distinct after NFKC.
- Outside BMP: `U+1D465` → `U+0078`; use `codePoints()` instead of assuming one Java char = one code point.
- Idempotence: `normalize(normalize(s, NFKC), NFKC)` equals `normalize(s, NFKC)` under the same runtime/version.
- Invalid/unusual input: null, very long strings, combining marks, multi-script text, and control characters — per application policy; do not assume normalize replaces validation.
- Database uniqueness: concurrent requests producing the same normalized key must be caught atomically; never overwrite a record.
- Upgrade regression: run policy test vectors before and after JDK/Unicode data upgrades to catch unexpected shifts.

### Illustrative Test Assertions

~~~java
import java.text.Normalizer;

String circled = Normalizer.normalize("\u2460", Normalizer.Form.NFKC);
String plain = Normalizer.normalize("1", Normalizer.Form.NFKC);

if (!circled.equals(plain)) {
    throw new AssertionError("NFKC must fold ① and 1");
}

String latinA = Normalizer.normalize("a", Normalizer.Form.NFKC);
String cyrillicA = Normalizer.normalize("\u0430", Normalizer.Form.NFKC);

if (latinA.equals(cyrillicA)) {
    throw new AssertionError("NFKC must not act as confusable folding");
}
~~~

This is **illustrative code inside a method**, not a standalone runnable file. The complete program in section 6 prints the corresponding results, though real unit tests should use assertions to fail immediately if behavior shifts.

## 13. Common Design Mistakes

| Mistake | Why Does It Cause Problems? | Right Direction |
| --- | --- | --- |
| Applying NFKC to all text before saving | Loses superscripts, circled digits, styling, non-breaking spaces | Keep original and create match key only in permitted domains |
| Thinking NFKC only fixes “decorative characters” | Some compatibility characters carry math, technical, or linguistic meaning | Evaluate data semantics before normalizing |
| Thinking NFKC is reversible | Multiple sources map to the same output | Save original if recovery is needed |
| Using normalized key as unique ID without handling collisions | Two people or documents can be wrongly merged | Stable IDs, unique constraints, and collision policy |
| Treating `Normalizer.normalize` as a complete security filter | Does not handle homoglyphs, injection, URL/IDNA, or grammar | Use validation and domain-standard profiles |
| Using NFKC instead of case folding | `A` and `a` remain distinct | Explicit case-folding policy and dedicated tests |
| Stripping all combining marks after NFKD to “normalize” | Can erase meaning-bearing Vietnamese accents | Only strip accents for opt-in search; preserve original text |
| Assuming `String.length()` is visible character count | UTF-16, code points, and grapheme clusters differ | Use proper metrics and limits before/after normalization |
| Comparing raw input against normalized key | Inconsistent queries | Apply the same policy version to both record and query |
| Not controlling JDK/Unicode upgrades | Edge cases can vary across Unicode data versions | Regression tests and policy/versioning |
| Normalizing passwords after legacy accounts exist | Can change verification conditions and cause secret collisions | Follow explicit protocol with a migration plan |
| Treating `½` as if normalization produces ASCII `1/2` | U+2044 FRACTION SLASH is not U+002F | Use a dedicated parser or compare code points |

## 14. Self-Check Questions

1. **How do NFC and NFKC differ on `①`?** NFC keeps `①`; NFKC turns it into `1` because of a compatibility mapping.
2. **Why can folding `²` into `2` be wrong?** Superscript notation can be part of mathematical meaning, not just decoration.
3. **Does NFKC strip Vietnamese accents or lowercase text?** No; those are separate transformations requiring separate policies.
4. **Does NFKC turn `½` into ASCII `1/2`?** No. The NFKC string uses FRACTION SLASH `U+2044`.
5. **Why can `"room①"` and `"room1"` cause unique key errors?** Both yield the same NFKC key; a collision policy is required instead of overwriting.
6. **If exact original documents must be displayed, should only NFKC be stored?** No; store the original or a source capable of verbatim reconstruction.
7. **Does NFKC detect all lookalike characters across scripts?** No; UTS #39 confusables are a separate mechanism.
8. **Does `Normalizer.isNormalized(s, NFKC)` returning `false` mean the input is dangerous?** No. It only means `s` is not in NFKC form; danger/validity depends on the domain.
9. **Why check length after normalizing?** Mappings can expand code points/code units; enforce bounds on both sides when appropriate.
10. **Should a digital signature computed over raw bytes be normalized?** No, unless the protocol defines exact canonicalization and both parties follow it.
11. **Does an identical search key mean two records have the same meaning?** No. Matching is a lookup rule, not a semantic judgment.
12. **Does NFKD automatically turn `ế` into plain `e`?** No; the decomposed form still retains combining marks.

## 15. Current Official Documentation

- [Unicode Standard Annex #15 — Unicode Normalization Forms (current edition)](https://www.unicode.org/reports/tr15/): canonical vs. compatibility equivalence, mapping tables, NFC/NFD/NFKC/NFKD, lossiness.
- [Unicode — FAQ: Normalization](https://www.unicode.org/faq/normalization.html): when NFC fits general text, when NFKC is used for identifier/restricted matching.
- [Java SE 25 — java.text.Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, and API limits.
- [Java SE 25 — Normalizer.Form](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.Form.html): four Unicode normalization forms.
- [Unicode Technical Standard #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): confusables, mixed-script risks, and security checks distinct from normalization.
- [Unicode Standard Annex #31 — Unicode Identifiers and Syntax](https://www.unicode.org/reports/tr31/): policies/restrictions related to Unicode identifiers.
- [Java SE 25 — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `length`, `codePoints`, `codePointCount`, case mapping, and text operations.

**Conclusion:** Compatibility normalization **is very useful when defined as an explicit matching policy**, but **it does not preserve all text meaning**. `NFKC/NFKD` can fold characters authors used to express ordering, exponents, units, layout, or mathematical typography. Choose normalization per domain, preserve originals when needed, handle collisions, and verify results by code points — rather than applying NFKC broadly and assuming text has been “cleaned” losslessly.
