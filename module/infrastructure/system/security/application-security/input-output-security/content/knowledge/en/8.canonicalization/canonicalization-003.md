# Case Folding, Whitespace, and Newlines

Two strings can look identical yet be represented by different characters. A username may differ in letter case; a text field may contain ASCII spaces or Unicode whitespace; a line may end with `LF`, `CRLF`, or `CR`. If system components compare, validate, store, and render these representations under different rules, the application may create duplicate accounts, bypass checks, mishandle content, or be exploited through logs and HTTP headers.

**Canonicalization** is the process of converting data into a canonical representation according to a chosen policy before comparison, validation, or use. Case folding, whitespace handling, and newline normalization are three common categories of operations. They are not universal sanitization rules for all data: each field requires its own policy tailored to protocol and business semantics.

In application security, you must ensure all relevant components share the same interpretation of data. At the same time, maintain clear boundaries between canonicalization, validation, sanitization, and output encoding. Canonicalizing a string does not by itself prove that the string is valid or safe to place into HTML, JavaScript, URLs, JSON, SQL, shells, or logs.

## 1. Why Inconsistent Representations Create Vulnerabilities

Suppose a system validates a username by stripping leading/trailing whitespace, yet uses the original string when looking up the account. Or suppose an inspection layer blocks the keyword `admin`, while the storage layer changes letter case under a different rule. As a result, two layers can make conflicting decisions on the same input.

Common scenarios include:

- `Admin`, `ADMIN`, and `admin` are treated as the same identifier by the login system but as distinct strings by the registration system.
- `alice`, `alice `, and `alice` followed by a non-breaking space are compared differently by libraries or databases.
- A string containing `CRLF` is written to logs or headers, injecting forged log lines or unintended headers.
- Text files use `CRLF` on Windows and `LF` on Linux, causing mismatches in checksums, signatures, content checks, or record comparisons.
- Two JSON keys differing only in case are merged by an application layer after parsing, causing key collisions or field overwrites.

The principle is to define the canonical representation at the proper boundary, apply it once according to deterministic rules, and then use that exact canonicalized value for validation, comparison, and storage. Never let downstream layers decode, trim, or fold differently on their own.

## 2. Case Folding: Case-Insensitive Comparison

Case folding converts uppercase and lowercase character variants into a form used for case-insensitive comparison. It is commonly used for identifiers or lookup keys specified as case-insensitive. Case folding is distinct from formatting a string for display: you should not overwrite the user's chosen original spelling if the application needs to preserve the display name.

### 2.1. Lowercase Is Not Always Case Folding

For a strictly bounded ASCII character set, mapping `A-Z` to `a-z` can satisfy the contract. For Unicode, simple lowercasing does not necessarily perform full Unicode case folding. Certain characters have special rules or map to multiple characters.

Illustrative examples:

- German `ß` can be case-folded to `ss`.
- Greek sigma has a final form and a regular form; Unicode case folding maps corresponding forms to a single comparison form.
- `İ` (Latin capital letter I with dot above) can map to a sequence of `i` and a combining dot above, not just a single `i`.
- Rules for `I`/`i` differ in certain languages, notably Turkish. Converting case using the server's machine locale can cause the same identifier to be interpreted differently across environments.

For machine identifiers that require stable comparison, select locale-independent Unicode case folding rules and use the same library/runtime version across components. For display text, sorting, or user-language search, locale-aware rules may be more appropriate, though that is a different goal from generating a unique identifier key.

### 2.2. Choosing a Unicode Standard Deliberately

Case folding can be combined with Unicode normalization. NFC merges canonically equivalent sequences into composed form where possible. NFKC additionally applies compatibility equivalence, which can collapse different characters or presentation forms into the same representation. `NFKC_Casefold` is a defined procedure specifically designed for case-insensitive and compatibility-insensitive identifier comparison.

Do not automatically apply NFKC to all text. It can strip meaningful distinctions from user content. Choose NFC or `NFKC_Casefold` depending on identifier policy, protocol standards, and system compatibility. When applying it, use a Unicode library that supports the exact procedure; do not assume an arbitrary lowercase call plus an arbitrary normalization step equals `NFKC_Casefold`.

### 2.3. Username Key Generation Example

If the product only allows ASCII usernames, a character allowlist keeps the policy simple and easy to synchronize:

```ts
function canonicalizeUsername(raw: string): string {
  // Contract: only ASCII letters, digits, dots, underscores, and hyphens are allowed.
  if (!/^[A-Za-z0-9._-]{3,32}$/.test(raw)) {
    throw new Error('username has an invalid format');
  }

  return raw.toLowerCase();
}
```

Here `toLowerCase()` is called after restricting the input to ASCII, so it does not depend on special Unicode cases. If the system allows Unicode usernames, an explicitly defined Unicode policy and an appropriate case folding implementation are required:

```python
import unicodedata

def canonicalize_unicode_identifier(value: str) -> str:
    # Example using NFC and Unicode case folding; a real policy
    # must also specify allowed alphabets, prohibited characters, and collision rules.
    normalized = unicodedata.normalize("NFC", value)
    folded = normalized.casefold()
    return unicodedata.normalize("NFC", folded)
```

This Python example demonstrates Unicode case folding with NFC; it does not replace character allowlist policies, confusable detection, or `NFKC_Casefold` if the product requires that standard. Verify Unicode and library versions across services.

### 2.4. Preventing Collisions and Identifier Spoofing

When multiple strings map to the same canonical key, the system must handle collisions explicitly. For example, if `Straße` and `STRASSE` canonicalize to the same key, you cannot silently create two separate accounts and then have the authentication layer select a different account than the authorization layer.

Required measures:

- Store the original display value separately from the canonical key used for lookup, and enforce a unique constraint on the canonical key.
- Check for collisions before enabling a new policy or migrating legacy data; never merge accounts automatically.
- Use the same canonicalization function during registration, login, username changes, lookups, and account recovery flows.
- Version the Unicode policy if library upgrades could alter folding results; plan collision detection and resolution.
- Do not treat case folding as protection against all spoofed characters. Visually similar letters from different scripts (confusables) can remain distinct code points; restrict alphabets, detect risks, or display identifiers safely per product policy.

Never arbitrarily case-fold passwords, API keys, tokens, cryptographic signatures, or binary data. These values typically must be processed byte-for-byte or according to an explicit authentication contract. Email also needs its own policy: the domain is case-insensitive per DNS rules, whereas the entire local-part should not be lowercased by default if the system must respect provider or address-standard semantics.

## 3. Whitespace: Space Is Not Only ASCII Space

Whitespace can include spaces, tabs, line feeds, and numerous Unicode characters with the `White_Space` property. Some characters look like whitespace yet belong to formatting or zero-width categories and are not handled identically by every `trim` function or regular expression. For example, a zero-width space is not necessarily stripped by `trim()`; a non-breaking space may look like a regular space yet have a different code point.

Do not assume `\s` represents the same character set across all languages or libraries. Behavior depends on the engine, Unicode version, and regex mode. If a policy requires handling Unicode whitespace, use a well-defined Unicode library or property and test against the target character set.

### 3.1. Three Distinct Whitespace Policies

Common operations have different semantics:

1. **Trim:** remove whitespace at the beginning and end of a string. Appropriate for input fields where leading/trailing whitespace carries no meaning.
2. **Collapse:** replace consecutive whitespace sequences with a single space. Can be suitable for labels or search phrases, but alters internal content.
3. **Preserve:** retain whitespace as-is, including leading/trailing spaces, tabs, and line breaks. Appropriate for passwords, verbatim text content, source code, signed data, or format-sensitive fields.

Do not apply collapse or trim uniformly to every field. For example, trimming a display name may be a reasonable product choice; collapsing whitespace in legal names, addresses, or multilingual text can corrupt data. Trimming passwords can cause two distinct passwords to become identical, breaking authentication or altering user secrets.

### 3.2. Whitespace and Validation Bypass

If an allowlist runs before canonicalization while the storage or comparison layer trims afterward, the two layers can interpret values differently. Conversely, trimming too early can turn an invalid input into a valid value that the user did not intend to send.

For example, suppose a username policy bans spaces, but the code only validates after calling `trim()`. Then `admin ` turns into `admin` and can collide with an existing identifier. This is not necessarily a vulnerability if the policy explicitly specifies trimming and checks duplicates on the canonical key, but it becomes dangerous if layers disagree or collisions go undetected.

For identifier fields, decide explicitly: are spaces completely banned, allowed only internally, or trimmed at the boundaries? After applying the policy, validate on the canonical value and store/query using that same value. If users need their original formatting preserved, also store a controlled display value.

### 3.3. Intentional Trim and Collapse Examples

```ts
function normalizeDisplayLabel(raw: string): string {
  // Policy for this field: NFC, trim edges, preserve internal whitespace.
  const value = raw.normalize('NFC').trim();
  // This label is single-line: reject control characters and line separators.
  if (/[\u0000-\u001F\u007F-\u009F\u2028\u2029]/u.test(value)) {
    throw new Error('display label contains a control character');
  }
  if (value.length === 0 || value.length > 80) {
    throw new Error('display label is invalid');
  }
  return value;
}

function normalizeSearchPhrase(raw: string): string {
  // Use only for search phrases, not for content that must be preserved verbatim.
  return raw.normalize('NFC').trim().replace(/\s+/gu, ' ');
}
```

This example uses `trim()` and `\s` under JavaScript semantics. If exact coverage of the Unicode `White_Space` set is required, choose the `\p{White_Space}` property escape or an appropriate Unicode library, pin the runtime version, and test thoroughly. `\s` is not a universal guarantee across platforms.

Do not use a search normalization function to compute password hashes, signatures, sensitive identifiers, or original audit records. A canonical search value serves only its intended search purpose.

## 4. Newlines: Line Normalization and Forged Line Injection

Systems and protocols use multiple line-ending representations:

| Representation | Code Points | Common Locations |
|---|---|---|
| LF | `U+000A` (`\n`) | Unix/Linux and many modern text protocols |
| CRLF | `U+000D U+000A` (`\r\n`) | Windows and protocols requiring CRLF pairs |
| CR | `U+000D` (`\r`) | Some legacy formats or inputs from legacy systems |
| NEL | `U+0085` | Some Unicode text and converted data |
| Line Separator | `U+2028` | Unicode text |
| Paragraph Separator | `U+2029` | Unicode text |

One file may use CRLF and another LF while representing the same text content. For plain text, an application can adopt an internal standard, usually LF, if the contract allows it. When comparing hashes, verifying signatures, or processing formats requiring exact bytes, altering newlines modifies the data and can invalidate signatures.

### 4.1. Newline Normalization for Plain Text

If a field holds multi-line text content and the product treats line-ending variants as equivalent, CRLF and CR can be converted to LF. If the system must also handle NEL, LS, and PS, explicitly include them in the policy:

```ts
function normalizePlainTextNewlines(raw: string): string {
  return raw
    .replace(/\r\n?/g, '\n')
    .replace(/[\u0085\u2028\u2029]/g, '\n');
}
```

Replacing CRLF before CR turns the `\r\n` pair into a single LF rather than two LFs. Use this rule only for text fields where unifying line endings matches semantics. Do not automatically apply it to passwords, tokens, binary files, byte-exact source code, or signed content.

### 4.2. CRLF Injection and Log Forging

CR and LF can alter the structure of several protocols. If an application concatenates untrusted input into HTTP headers, line-oriented logs, or newline-delimited text formats, an attacker can inject unintended lines or fields.

For example, if an `X-User` value contains CRLF and the application concatenates it directly into a header, the payload can inject extra headers or corrupt the header-body boundary. For HTTP headers, do not "sanitize" by silently stripping CR/LF and continuing. Reject values containing disallowed control characters and use framework header APIs; the framework itself must also be kept updated to enforce protocol rules.

For logs, input containing newlines can forge a new log event if the logger writes unstructured strings. Prefer structured logging so each value is a separate field handled by a serializer. If text-format logging is unavoidable, escape or encode control characters per log format, bound lengths, and never concatenate input into raw log lines.

### 4.3. Newlines in Other Destinations

- **HTTP headers:** reject CR, LF, and disallowed control characters; do not accept arbitrary user-supplied header values.
- **Logs:** use structured logging; escape newlines when forced to output single-line formats.
- **CSV:** newlines inside a field must be properly quoted and serialized per CSV standards; avoid manual string concatenation. If data may be opened in spreadsheets, separately mitigate formula injection risks.
- **JSON:** use a standard serializer to escape characters per JSON syntax; do not assemble JSON strings manually.
- **HTML/JavaScript:** use proper templates/serializers and context-aware output encoding. Newline handling is not an XSS defense.
- **Shell:** pass data as separate arguments and do not construct command strings; stripping newlines is no substitute for parameterization.

## 5. Normalization Policies by Field Type

A practical policy must document which data is normalized, the order of operations, what is rejected, and which form is stored. The table below offers directional guidance; actual contracts must follow product and protocol requirements.

| Field Type | Case Folding | Whitespace | Newlines |
|---|---|---|---|
| ASCII username | Fold ASCII to lowercase if identifier is case-insensitive | Ban or trim edges per contract; validate and store canonical key | Reject |
| Unicode username | Chosen Unicode case folding; control alphabets and collisions | Explicit Unicode policy; do not collapse blindly | Reject control characters and line separators |
| Display name | Preserve original casing | May trim edges; keep internal content if meaningful | Allow within limits if field supports multi-line |
| Search phrase | May fold per search rules | May trim/collapse per search policy | May convert to space if business logic permits |
| Password / token / API key | Do not fold | Do not trim/collapse; preserve exact protocol value | Reject if secret format forbids; never alter secret silently |
| Domain hostname | Follow DNS/IDNA rules and domain standards | Disallow whitespace in hostnames | Reject |
| File path | Do not lowercase globally; follow filesystem semantics | Do not trim arbitrarily; verify canonical path | Reject control characters and newlines |
| HTTP header value | Follow header-specific rules | Follow header grammar | Reject invalid CR/LF |
| Log field | Do not alter identifiers unnecessarily | Bound and represent clearly | Structured logging or escaping |

Never apply a single canonicalization function to every column or every request. The exact same string may require different rules depending on whether it serves as a username, display content, password, path, or header value.

## 6. Consistent Implementation Workflow

A workflow can be applied at the data ingestion boundary:

```mermaid
flowchart TD
    A[Untrusted input] --> B[Parse per protocol and enforce size limits]
    B --> C[Select policy by field type]
    C --> D[Canonicalize case, whitespace, newlines if allowed]
    D --> E[Validate on canonical representation]
    E --> F[Check collisions and authorization]
    F --> G[Store canonical value and display data if needed]
    G --> H[Context-encode at output sink]
```

Follow these steps:

1. **Define field semantics:** Is the identifier case-sensitive? Are leading, trailing, or internal whitespaces meaningful? Are newlines allowed? Are exact bytes required?
2. **Parse exactly once:** Decode transport layers per protocol before applying policies. Never decode URLs, HTML entities, or escape sequences multiple times.
3. **Canonicalize in a fixed order:** e.g., Unicode normalization, case folding, and whitespace policy. The order must be pinned and identical across all services.
4. **Validate:** Check length, alphabet, control characters, value range, and business rules on the canonical value. Do not use canonicalization to coerce arbitrary input into validity.
5. **Check collisions and authorization:** Enforce unique constraints on the canonical key; verify permissions and identity from authoritative sources.
6. **Store deliberately:** Store the canonical key for comparison and original/display values when needed. Record the policy version if results could shift across Unicode library versions.
7. **Protect outputs:** Encode or serialize for HTML, JavaScript, URLs, JSON, SQL, shells, or logs. Canonicalization does not replace output encoding.

Canonicalization should be deterministic and stable. Test idempotence where applicable: applying the same normalization a second time does not change the result. If results keep changing across processing stages, layers may be using conflicting rules or performing repeated decoding.

## 7. Signatures, Hashes, and Byte-Exact Data

Not all data should be canonicalized prior to verification. For digital signatures, MACs, checksums, tokens, or signed formats, the raw input bytes can be part of the integrity proof. Altering letter case, whitespace, or newlines before verification changes the message and can break verification.

Follow the order and rules specified by the protocol:

- If a signature is computed over raw bytes, preserve exact bytes and verify against them.
- If a protocol defines canonical serialization prior to signing, implement the exact same canonicalization algorithm on both signing and verifying sides.
- Never arbitrarily trim, alter newlines, or case-fold a signed token or string merely because representations "look equivalent."
- When storing content for audit, keep an immutable original copy if forensic investigation or integrity verification requires it; an additional normalized copy may be stored for search.

For example, two files with identical visible text where one uses CRLF and the other uses LF will have different byte sequences and hashes. If you want to compare normalized text content, clearly define that as a separate semantic comparison—never as a substitute for signature verification over the original data.

## 8. Testing and Operations

Test canonicalization with pairs of equivalent inputs as well as near-matches that must not be collapsed:

1. ASCII uppercase/lowercase; special Unicode case mappings such as `ß`, Greek sigma, and `İ`.
2. Precomposed Unicode characters and combining mark forms; NFC/NFKC cases per policy.
3. ASCII spaces, tabs, NBSP, Unicode `White_Space` characters, and zero-width characters.
4. Leading/trailing spaces, multiple internal spaces, tabs, and whitespace-only strings.
5. LF, CRLF, CR, NEL, LS, and PS; verify CRLF converts into a single newline when permitted by policy.
6. CR/LF in HTTP headers, log fields, CSVs, and filenames; verify rejection or context-safe serialization.
7. Username collisions before/after case folding or whitespace normalization; test unique constraints and login flows.
8. Passwords, tokens, signatures, and binary payloads preserved verbatim per contract.
9. Identical data passing through APIs, workers, databases, caches, and external services yields the exact same canonical key.
10. Unicode library upgrades or policy changes include migration tests and collision reports prior to rollout.

Do not log full sensitive data to debug normalization failures. You may log error codes, field names, policy versions, and correlation IDs. If code-point inspection is required for investigation, restrict access, strip secrets, and comply with data retention policies.

## 9. Adoption Checklist

- [ ] Every field has its own case folding, whitespace, and newline policy.
- [ ] Simple lowercasing is not used instead of Unicode case folding when identifiers allow Unicode.
- [ ] NFC, `NFKC_Casefold`, or another standard policy is chosen per semantics; text is not normalized uniformly.
- [ ] Separate canonical keys are stored if original spelling must be preserved; collisions are checked prior to unique constraints or migrations.
- [ ] Trim, collapse, and preserve are distinguished; passwords, tokens, signatures, or byte-exact data are never modified silently.
- [ ] Allowed whitespace and newline sets are explicitly defined; regex `\s` is not assumed identical across runtimes.
- [ ] Invalid CR/LF in HTTP headers is rejected, and logs are protected via structured logging or escaping.
- [ ] Protocol parsing/decoding occurs once; no discrepancies exist between validation and consumption layers.
- [ ] The same canonicalization policy is used in registration, authentication, lookup, storage, and integration.
- [ ] Output encoding is still performed per HTML, JavaScript, URL, JSON, SQL, shell, or log context.
- [ ] Tests cover Unicode, whitespace, newlines, collisions, signatures, and cross-service consistency.

Case folding, whitespace, and newlines must be handled according to the semantics of each field and protocol. By defining a clear canonical representation, validating against that exact representation, and preserving byte-exact data where required, applications eliminate cross-layer discrepancies, prevent identifier collisions, and avoid injection bugs caused by control characters or inconsistent line representations.
