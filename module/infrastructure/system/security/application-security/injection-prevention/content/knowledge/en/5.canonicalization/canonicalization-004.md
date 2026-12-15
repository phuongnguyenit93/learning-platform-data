# Unicode Normalization: Normalizing Strings Before Validating and Processing Data

## 1. The Problem to Solve

In applications, two strings that **look identical** do not necessarily contain the same sequence of Unicode code points. For example, the character `é` can be represented by a single code point `U+00E9` or by the letter `e` (`U+0065`) followed by a combining acute accent (`U+0301`). If the registration layer, login layer, database, cache, and input validator compare those representations differently, the application may suffer from account-recognition failures, duplicate identifiers, inconsistent policy enforcement, or missed dangerous data.

**Unicode normalization** is the process of converting a Unicode string into one of the defined standard forms to produce a stable representation for strings equivalent under the chosen normalization type. It belongs to the family of **canonicalization** techniques: unifying data representation before comparing, validating, or using it under the application's contract.

In the **Injection Prevention** module, Unicode normalization is especially important when untrusted data is used in SQL/NoSQL, OS commands, LDAP, XPath, templates, HTML/JavaScript, or prompts for language models. **Normalization does not eliminate injection by itself.** It clarifies the value to inspect; true anti-injection defenses must still be applied at the sink—such as prepared statements, structural allowlists, output encoding, and tool permission controls.

After this lesson, learners can distinguish NFC/NFD/NFKC/NFKD, design a sound decode–normalize–validate order, recognize risks of post-validation string transformations, choose policies for identifiers and display text, and test equivalent or visually confusable Unicode cases.

## 2. The Four Unicode Normalization Forms

Unicode defines two key equivalence concepts:

- **Canonical equivalence:** two code point sequences are considered to represent the same text content under Unicode rules—for example, `é` and `e` plus a combining acute accent.
- **Compatibility equivalence:** additionally groups characters that differ in appearance or formatting role while sharing an underlying representation under compatibility rules—for example, fullwidth Latin letters and standard Latin letters. This is a broader relation and can erase meaningful distinctions in some domains.

| Form | Full Name | Primary Effect | Security Considerations |
| --- | --- | --- | --- |
| **NFC** | Normalization Form C | Canonical decomposition followed by canonical composition; combines many accented characters into composed form where possible. | Often suitable for user text when unifying canonical equivalence, but does not remove all confusable characters. |
| **NFD** | Normalization Form D | Canonical decomposition; splits characters into canonically equivalent components. | Useful when workflows need decomposed components; code point length may increase. |
| **NFKC** | Normalization Form KC | Compatibility decomposition followed by canonical composition; can fold stylistic variants into ordinary characters. | Can cause collisions between originally distinct values; must be an explicit data-contract decision. |
| **NFKD** | Normalization Form KD | Compatibility decomposition; keeps components in decomposed form. | Can alter representations even more than NFC/NFD; use caution with names, identifiers, search, and content requiring preservation. |

JavaScript/TypeScript example (Unicode strings are text data, not arbitrary bytes):

```ts
const composed = "\u00E9";           // é: U+00E9
const decomposed = "e\u0301";         // e + combining acute accent

console.log(composed === decomposed);               // false
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC"));            // true
console.log(composed.normalize("NFD") ===
            decomposed.normalize("NFD"));            // true

const fullwidthA = "\uFF21";           // Ａ: FULLWIDTH LATIN CAPITAL LETTER A
console.log(fullwidthA.normalize("NFC") === "A");     // false
console.log(fullwidthA.normalize("NFKC") === "A");    // true

console.log("\u2460".normalize("NFKC"));             // "1": ① -> 1
```

A normalization form is generally **idempotent**: normalizing a string already in that form causes no further changes when using the same form and implementation. For example, `x.normalize("NFC").normalize("NFC")` produces the same result as `x.normalize("NFC")`. However, that does not justify arbitrarily running **different** transformations across multiple layers.

### Do Not Confuse “Looks Similar” with “Unicode Equivalent”

Two visually nearly identical characters from different scripts may **not** be collapsed to one value by NFC or NFKC. For example, Latin `a` and Cyrillic `а` look virtually identical, yet have distinct code points and remain distinct after standard Unicode normalization.

This falls under **visual confusables/homoglyphs**, which `normalize()` alone cannot solve. For internationalized domain names, identifiers, or display labels exposed to spoofing risks, apply character-set policies, confusable detection, and domain-specific standards. Never rely on NFKC as an all-purpose anti-spoofing filter.

## 3. How Normalization Differs from Decoding, Encoding, and Case Folding

The following transformations solve distinct problems:

| Operation | Example | Purpose |
| --- | --- | --- |
| **Character decoding** | Reading UTF-8 bytes into a Unicode string | Decodes bytes per character encoding; requires specifying encoding and handling malformed input. |
| **Percent-decoding** | `%C3%A9` to `é` as UTF-8 in the right URL component | Decodes transport syntax; not Unicode normalization. |
| **Unicode normalization** | `e\u0301` to `é` under NFC | Unifies Unicode representation per chosen form. |
| **Case mapping / case folding** | `A` to `a` under matching policy | Handles casing differences; not NFC/NFKC. |
| **Output encoding** | `<` to `&lt;` in HTML text context | Prevents browsers from interpreting data as HTML syntax. |
| **Sink-specific escaping/parameterization** | SQL placeholder `$1` with separately bound value | Prevents data from becoming query/command syntax in the target system. |

When `%65%CC%81` arrives from a UTF-8 URL component, the decoder produces `e` + combining acute accent; subsequent NFC converts it to `é`. If the gateway and backend percent-decode differently, or one layer re-decodes an already-decoded value, the validated and consumed values can diverge.

**Processing order must have an explicit owner.** Normally, parse and decode once per protocol rules, then normalize according to field policy, validate on the final canonical value, and finally handle safely at the sink. Some protocols or data types have specialized rules, so a single transformation pipeline cannot be applied blindly to every request.

Case conversion also has language-specific rules (such as `I`/`i` in Turkish). If an application needs full **Unicode case-insensitive matching**, use case-folding/collation mechanisms aligned with a chosen Unicode version and locale. JavaScript's `toLowerCase()` is not equivalent to all Unicode case-folding algorithms; do not assume it serves as a complete international matching key.

## 4. Trust Boundaries and Safe Validation Ordering

```mermaid
flowchart LR
    A["Untrusted input<br/>URL / JSON / cookie / file"] --> B["Limit raw size"]
    B --> C["Parse and decode per protocol"]
    C --> D["Canonicalize per field policy"]
    D --> E["Validate type / length / allowlist / permissions"]
    E --> F["Use data at safe sink<br/>SQL bind, HTML encode, OS API, LLM policy"]
```

A defensive pipeline typically includes:

1. **Bound raw input.** Limit byte size of requests, headers, files, and structural depth before running costly transformations.
2. **Decode per protocol.** Use maintained parsers for HTTP/JSON/multipart/URL. Designate one layer responsible for percent-decoding, JSON decoding, and byte-to-Unicode conversion. Never decode repeatedly by guesswork.
3. **Select normalization policy per field.** For example, display names use NFC; account names might use NFC plus specific character rules; specialized search keys might use NFKC by contract.
4. **Validate on the value actually used.** Validate types, allowed characters, min/max bytes/code points, structure, enums, and business rules **after** permitted transformations. Size limits may also need re-checking post-normalization.
5. **Maintain consistency across storage and retrieval.** If using a normalized lookup key, compute, compare, and store the key using the same rules; database and cache must match the application layer.
6. **Protect at the sink.** Use prepared statements for SQL, avoid arbitrary NoSQL filters, avoid concatenating shell commands, keep user input out of template source, context-encode HTML output, and restrict LLM action permissions.

This workflow does not mean normalizing every string. **Tokens, passwords, digital signatures, binary keys, MACed data, protocol identifiers, and payloads needing exact byte verification** may need to keep their original representation verbatim. If an authentication standard specifies its own canonicalization, apply only that rule at the exact specified stage. Altering bytes before signature verification or password verification can break the security contract; password systems that use Unicode normalization must publish the policy and apply it identically at both registration and login.

## 5. What Vulnerabilities Can Normalization Mismatches Create?

### 5.1. Validate First, Transform Later

Suppose a `sort` field allows only `name` and `date`. If the validation layer inspects input in one form, while the query layer uses a form altered by NFKC or case conversion, the application may consume a value never validated in its final state.

A small example showing value transformation:

```ts
const raw = "\uFF21dmin"; // Ａdmin: first character is fullwidth
console.log(raw === "Admin");                // false
console.log(raw.normalize("NFKC") === "Admin"); // true
```

If authorization logic, keyword filters, or command mapping interpret `Admin` specially after NFKC, data must be validated **after normalization**; more importantly, never derive access privileges from client-supplied strings.

For fields restricting syntax, prefer an **allowlist on the final form**. Blocking keywords before NFKC or scanning for individual quote characters is a weak anti-injection measure.

### 5.2. Escaping or Output Encoding Before Further Transformations

Output encoding must run after relevant content transformations and **immediately before the output context**. For instance, NFKC can turn fullwidth characters into ASCII syntax characters; if a string undergoes further transformation after validation or HTML escaping, the final output may lose its intended protection.

Do not treat `normalize()`, `escapeHtml()`, or `encodeURIComponent()` as a universal “sanitize” method. Data entering HTML text, HTML attributes, URLs, JavaScript, SQL, LDAP, XPath, and shells requires context-specific handling. When simply displaying text in the DOM, use `textContent`; avoid constructing HTML by string concatenation.

### 5.3. Mismatches Between Registration, Login, and Database

If registration stores `e\u0301` while login compares raw bytes against `é`, a user may fail to log in despite seeing the same name. Conversely, if the application builds an NFKC key while the database enforces a unique index on the raw string, two distinct names may normalize to the same key, causing identity collisions and cache bugs.

Define an explicit **canonical key** for identifiers: the same algorithm across registration, login, password reset, search, and authorization; enforce uniqueness **on the exact key used for matching**, preferably via a database unique constraint to prevent race conditions.

### 5.4. Unicode Confusables, Invisible Characters, and Paths

NFC/NFKC do not strip all control characters, zero-width characters, bidirectional formatting marks, or confusables. Strings can look alike on screen yet differ in comparisons, searches, logs, and notifications. For handles, emails, filenames, or identifiers, validate **allowed character sets**, lengths, and explicit rules. For internationalized domain names, use standard IDNA processing rather than ad-hoc `normalize("NFKC")` or casing conversions.

Pathnames and filenames depend on OS and filesystem normalization/case-sensitivity rules; path controls also require allowed root confinement, `.`/`..` resolution, symlink handling, and filesystem permissions. Unicode normalization alone does not prevent path traversal.

### 5.5. Stored Data Reused at Another Sink

A string validly received and normalized for displaying a username may later flow into an email template, an SQL statement, a report file, or a prompt. **Trust does not automatically increase once data is stored.** Every new sink must apply its corresponding protection; input normalization never replaces output encoding, parameterization, or LLM instruction boundaries.

## 6. Choosing Policies per Data Type

| Data Type | Illustrative Policy | Rationale and Limitations |
| --- | --- | --- |
| Display names, notes | May apply NFC, keep valid Unicode, and enforce length | Eliminates canonical differences while still requiring HTML encoding on output. |
| Public username/handle | May apply NFC and character allowlist; if ASCII-only is required, reject others | Prevents indistinguishable variants and aids identification; clearly specify case sensitivity. |
| Unicode search keys | Choose NFC or NFKC/case-folding per search contract | Can map distinct strings to the same key; test collisions and locale handling. |
| Email | Use parser and component-specific rules; IDN via proper IDNA | Do not blindly lowercase/normalize the entire local-part, as semantics and sensitivity depend on the receiving mail system. |
| Password | Follow published authentication policy; usually handled as an exact secret | Do not silently vary rules between registration and login; do not normalize tokens or hashes. |
| Session IDs, API keys, signatures, MACs | Preserve exact protocol bytes or strings | Transformations can break authentication and secret matching. |
| Filenames, paths | Follow application/filesystem rules; enforce allowed path confinement | Do not assume NFC stops traversal, symlinks, or platform differences. |
| SQL/NoSQL filters, OS commands, LDAP, XPath | Parse/validate by data type; constrain syntax via safe APIs | Never substitute Unicode normalization for binding/allowlists/escaping. |
| Text passed to LLMs | May normalize per search/preprocessing policy | Preserve low-trust provenance and enforce tool, permission, and action controls. |

Choose **NFKC/NFKD deliberately**, especially for data that must preserve visual form, mathematical symbols, or product codes. For example, `①` and `1` both become `1` under NFKC; that may help search, yet loses information if the system must distinguish the two labels. Treat policy changes as a **migration** with collision checks on existing stored data.

## 7. TypeScript Example: Normalize Once, Validate, Then Use Safe SQL

An account management application specifies:

- `username` is a handle of 3–32 ASCII characters `A-Z`, `a-z`, digits, or `_`, case-insensitive; fullwidth characters must not be silently folded to ASCII.
- `displayName` is Unicode text; normalized to NFC, trimmed at both ends; allows 1–80 code points and at most 256 UTF-8 bytes after normalization.
- Body size has separate raw limits at the gateway/parser; the snippet also checks raw byte limits per field.
- `username_key` is the unique normalized lookup key backed by a database unique constraint; data is bound as SQL parameters.

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();
const registerSchema = z.object({
  username: z.string(),
  displayName: z.string(),
}).strict();

type NewProfile = {
  usernameKey: string;
  displayName: string;
};

function parseRegistration(rawBody: unknown): NewProfile {
  const input = registerSchema.parse(rawBody);

  // Limit raw bytes before subsequent transformations.
  if (Buffer.byteLength(input.username, "utf8") > 128 ||
      Buffer.byteLength(input.displayName, "utf8") > 512) {
    throw new Error("INPUT_TOO_LARGE");
  }

  const username = input.username.normalize("NFC").trim();
  const displayName = input.displayName.normalize("NFC").trim();

  // Allowlist after canonicalization. Fullwidth and confusables are rejected.
  if (!/^[A-Za-z0-9_]{3,32}$/.test(username)) {
    throw new Error("INVALID_USERNAME");
  }
  const displayCodePoints = Array.from(displayName).length;
  if (displayCodePoints < 1 ||
      displayCodePoints > 80 ||
      Buffer.byteLength(displayName, "utf8") > 256) {
    throw new Error("INVALID_DISPLAY_NAME");
  }

  return {
    usernameKey: username.toLowerCase(), // safe for ASCII-only verified above
    displayName,
  };
}

export async function registerProfile(rawBody: unknown) {
  const data = parseRegistration(rawBody);

  await pool.query(
    "INSERT INTO profiles (username_key, display_name) VALUES ($1, $2)",
    [data.usernameKey, data.displayName],
  );
}
```

This illustrative code assumes the `profiles` table has a unique constraint on `username_key` and duplicate-key errors map to an API contract response such as `409 Conflict`. A real API also requires parser body limits, authentication/authorization, validation error handling, proper transactions, and additional display-name rules such as blocking control/bidirectional characters if required by the product.

Design rationale:

1. Both `username` and `displayName` are validated **after** normalization. Because the handle contract is ASCII-only, `"Ａlice"` is not mistakenly folded into `"Alice"` via NFKC.
2. `usernameKey` is a canonical form used consistently for registration and login; lowercasing is applied after verifying the string is strictly ASCII. A system allowing Unicode usernames must design a different matching policy.
3. `displayName` preserves differences beyond canonical equivalence at NFC level. When rendered in HTML, it must still be escaped or passed to a safe text-rendering component.
4. PostgreSQL receives both values via `$1` and `$2`. If `displayName` contains quotes, SQL keywords, or HTML-like strings, it is still stored strictly as **data**. Unicode normalization does not replace prepared statements.
5. Raw byte limits and post-normalization length limits serve two goals: bounding resource usage and enforcing the post-transform data contract.

If you want NFKC for search functionality, build a **separate search key** rather than altering display content; document the key-generation rules, collision implications, and normalization version for future reindexing.

## 8. Unicode Normalization Test Matrix

| Case | Input Data | Expected Outcome |
| --- | --- | --- |
| Canonical equivalents | `"\u00E9"` and `"e\u0301"` | Compare equal after NFC/NFD per policy. |
| Fullwidth form | `"Ａ"` | NFC keeps it distinct from `"A"`; NFKC converts it to `"A"`. |
| Compatibility character | `"①"` | NFKC converts it to `"1"`; verify whether policy permits folding. |
| Valid ASCII string | `username="Alice_01"` | Canonical key becomes `"alice_01"`; unique constraint enforced on key. |
| Fullwidth username | `username="Ａlice"` | Rejected by ASCII allowlist after NFC. |
| Cross-script confusable | Latin `a` and Cyrillic `а` | Not equal by default under NFC/NFKC; identifier policy decides rejection or handling. |
| Combining marks | `displayName="e\u0301"` | Stored in NFC; length and byte count measured post-normalization. |
| Length changes | Input with many combining marks | Stays within raw byte cap; post-normalization code point/byte limits still enforced. |
| HTML-like data | `displayName="<b>Hi</b>"` | Can be stored as text if contract permits; rendered with escaping/text rendering. |
| Short SQL injection string | `displayName="' OR 1=1 --"` | Does not alter query structure because parameter binding is used. |
| Records sharing canonical key | `"Alice"` and `"alice"` | Cannot create two distinct accounts if handle policy is case-insensitive. |
| Invisible/bidi values | Strings with zero-width or bidi controls | Checked against field policy; do not assume NFC removes them. |
| Signed/token data | Strings requiring exact byte matching | Not normalized outside protocol; verified per signature/token rules. |
| Multi-layer encoded string | URL value containing percent-encoding | Decoded at the right layer, avoiding repeated decoding; validated on the used form. |

Automate tests at **creation, storage, retrieval, and display**. For HTTP endpoints, confirm the server does not bypass validation when clients craft JSON or query strings directly. When updating normalization policies or upgrading libraries/runtimes, run regression tests and check collisions on real data prior to migration.

## 9. Common Design Mistakes

- **“NFC removes all suspicious characters.”** NFC handles canonical equivalence; it is neither an anti-XSS/anti-SQLi filter nor a confusable detector.
- **“NFKC is always better than NFC.”** NFKC can collapse strings that need business-level distinction and create identifier collisions.
- **“URL encoding is Unicode normalization.”** Percent-decoding, character decoding, and normalization are distinct transformations requiring explicit ordering and ownership.
- **“Validate input only before normalizing.”** A transformation after validation can yield an unverified final value.
- **“Normalize before verifying every signature/password.”** Data with byte-level or specific verification rules must follow its exact contract, without arbitrary modifications.
- **“Strings that look identical on screen will match in the database.”** You must account for Unicode equivalence, collation, library versions, and key structure used for comparison.
- **“Once stored in the database, data is safe.”** Stored data can still trigger stored XSS, template injection, SQLi, or prompt injection upon later reuse.
- **“A regex blocklist for dangerous characters is enough.”** Defense must rely on proper schemas/allowlists and sink-safe APIs; Unicode normalization does not turn a blocklist into comprehensive injection prevention.

## 10. System-Building Checklist

1. Does each field actually require Unicode normalization? If so, select NFC/NFD/NFKC/NFKD based on purpose and collision consequences.
2. Which layer performs byte/URL/JSON decoding and normalization, and in what order? Is there any risk of double decoding or post-validation mutation?
3. Are raw byte limits, code point counts, display lengths, and allowed character sets checked at the right points?
4. Do registration, login, cache, database, search, and authorization share the same canonical key rules and unique constraints?
5. Are collisions, confusables, and invisible characters checked for sensitive identifiers?
6. Are tokens, signatures, passwords, protocol identifiers, and binary data kept under their exact verification contracts?
7. Is all normalized data still **parameterized** in SQL/NoSQL, context-encoded in HTML, and safely handled at shell/template/LDAP/XPath/LLM sinks?
8. Does the test suite cover NFC/NFD, NFKC, multi-byte UTF-8, post-canonicalization key collisions, and stored data reused at a new sink?

**Core principle:** Unicode normalization produces a consistent representation **according to each field's policy**, making validation and comparison predictable. In injection prevention, always validate **the value that will actually be used**, then keep data separated from execution syntax using the right defenses at every sink.
