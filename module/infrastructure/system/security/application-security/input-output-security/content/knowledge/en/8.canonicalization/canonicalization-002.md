# Unicode Normalization and Equivalent Characters

A string that looks identical on screen can be represented by multiple different Unicode code point sequences. For example, the letter “é” can be a single code point `U+00E9` or the letter “e” `U+0065` followed by a combining acute accent `U+0301`. Users typically regard these two spellings as the same character, but byte-wise or code-point string comparisons may treat them as different.

That difference affects duplicate checks, login, authorization, filenames, URLs, search, and data reconciliation across systems. If one layer inspects one form while a downstream layer interprets another form, data can bypass validation or point to an unintended resource.

Unicode normalization brings equivalent strings into a canonical representation according to a deterministic rule. However, normalization does not solve every case of visually similar characters. A Latin letter and a Cyrillic letter can look nearly identical yet remain two distinct characters. Therefore, applications must choose the right policy for each data type, maintain consistency across layers, and not confuse normalization with output encoding or authorization checks.

## Learning Outcomes

After this lesson, developers can:

- Explain why the same displayed character can have multiple Unicode representations.
- Distinguish canonical equivalence, compatibility equivalence, and visually confusable characters.
- Choose NFC, NFD, NFKC, or NFKD based on purpose and impact on data meaning.
- Design normalization for usernames, display names, identifiers, paths, filenames, and search data.
- Identify risks from confusable characters, invisible characters, combining marks, and bidirectional text controls.
- Apply consistent normalization before comparison or uniqueness checks while preserving original data when needed.
- Test Unicode across API, database, filesystem, and integration boundaries.

## 1. Why Unicode Has Multiple Representations

Unicode assigns a code point to each character or text component. What a user perceives as a single character may consist of one code point or multiple combined code points.

Three concepts should be distinguished:

- **Byte:** storage unit of an encoding such as UTF-8.
- **Code point:** Unicode code value, such as `U+00E9`.
- **Grapheme cluster:** the unit a reader normally perceives as a single displayed character. A grapheme cluster can contain multiple code points.

An accented character can be pre-encoded as a single code point or formed by a base letter plus combining marks. Emoji can also consist of multiple code points, such as skin-tone emoji, flags, or profession sequences joined by zero-width joiners. Consequently, lengths measured in bytes, code points, and displayed characters are not the same.

### 1.1 Two Representations of the Letter é

Example illustrating two strings that can render identically:

| Form | Code Points | Meaning |
|---|---|---|
| Precomposed form | U+00E9 | LATIN SMALL LETTER E WITH ACUTE |
| Decomposed form | U+0065 U+0301 | LATIN SMALL LETTER E + COMBINING ACUTE ACCENT |

These two strings are *canonically equivalent*. They have different representations, but Unicode defines them as canonically equivalent.

If a system compares raw bytes directly, they may differ. If the system normalizes both to the same form, comparisons can be consistent.

### 1.2 Not All Visually Similar Characters Are Equivalent

The following examples can look identical or nearly identical, yet Unicode normalization does not necessarily convert them to the same string:

- Latin letter **a** `U+0061` and Cyrillic letter **а** `U+0430`.
- Latin letter **o** and Greek letter omicron.
- ASCII digit **0** and capital letter **O**.
- Characters with different hyphen marks, curly quotes, and straight quotes.
- Characters from different writing scripts with similar shapes.

This is the group of *confusable characters* (homoglyphs). Normalization handles equivalent forms according to Unicode mapping tables; it does not collapse every visually similar character into a single character.

Visual comparison or normalization alone should not be used to decide whether two accounts belong to the same person.

## 2. Unicode Normalization Forms

Unicode defines four common normalization forms:

| Form | Name | Goal |
|---|---|---|
| NFC | Canonical Composition | Canonically decompose and then recompose into precomposed form where possible |
| NFD | Canonical Decomposition | Decompose characters according to canonical equivalence |
| NFKC | Compatibility Composition | Decompose both canonical and compatibility equivalents, then recompose |
| NFKD | Compatibility Decomposition | Decompose both canonical and compatibility equivalents without recomposing |

### 2.1 NFC and NFD: Canonical Equivalence

NFC and NFD preserve meaningful distinctions under the definition of canonical equivalence, but represent them differently.

- NFC is generally useful for text stored or compared in applications because it combines equivalent sequences into a precomposed form when possible.
- NFD decomposes characters into canonical components. It is useful in certain text processing, search, or diacritic-analysis tasks, but should not be applied indiscriminately to every field.

Example with the letter é:

- NFC typically converts `U+0065 U+0301` into `U+00E9`.
- NFD converts `U+00E9` into `U+0065 U+0301`.

Both forms still represent the same canonical content.

### 2.2 NFKC and NFKD: Compatibility Equivalence

NFKC and NFKD additionally apply compatibility decompositions. They can collapse characters with special presentation forms into more common forms.

Examples:

- Fullwidth character **Ａ** can be normalized to ASCII letter **A**.
- A ligature such as **ﬁ** can be decomposed into **f** and **i**.
- Certain circled digits or superscript characters can be converted to their corresponding base characters.

This is useful in some types of identifiers or search, but it can discard presentation differences or meanings that business logic wants to preserve. NFKC is not the default choice for all text content.

### 2.3 Which Form to Choose

- Use NFC when you need to unify canonically equivalent representations while preserving compatibility distinctions.
- Use NFD when a specific workflow requires a canonically decomposed representation.
- Use NFKC when a field's contract allows collapsing compatibility forms as well, such as certain identifiers with a strict normalization policy.
- Use NFKD for analysis or processing tasks requiring compatibility decomposition; it is rarely needed as a general storage format.

The policy must be defined per data field and applied uniformly across registration, login, search, uniqueness checks, and resource access.

## 3. Normalization in Code

Many languages provide Unicode normalization libraries. Use standard maintained libraries instead of writing custom character replacement algorithms.

JavaScript example:

~~~ts
const composed = "\u00E9";
const decomposed = "\u0065\u0301";

console.log(composed === decomposed); // false

console.log(composed.normalize("NFC") === decomposed.normalize("NFC"));
// true

console.log(composed.normalize("NFD") === decomposed.normalize("NFD"));
// true
~~~

**String.prototype.normalize** supports NFC, NFD, NFKC, and NFKD. Do not pass arbitrary forms or manually strip accents with regexes.

### 3.1 Normalize at a Defined Boundary

A sensible flow for an identifier might be:

1. Decode the request according to the published encoding, such as strict UTF-8.
2. Reject strings with invalid encoding or invalid Unicode data per parser rules.
3. Normalize according to the field's policy, such as NFC.
4. Check length, character set, allowed scripts, and business rules on the normalized form.
5. Generate a comparison or lookup key from the canonical form.
6. Store the canonical form and, if verbatim display is required, also store a controlled original form.
7. Use the same canonical key in uniqueness checks and queries.

The critical point is that all decision steps must use the same representation. If a validator checks string A while the database looks up string B after a different normalization step, the two layers may disagree.

Do not repeatedly normalize at every layer with different policies. Define the normalization boundary, the normalized data type, and the cross-layer contract.

### 3.2 Normalization Does Not Replace Validation

NFC can make two canonically equivalent strings become the same representation, but it does not verify:

- Whether the string belongs to the allowed character set.
- Whether the string contains prohibited control characters or invisible characters.
- Whether the length is within limits.
- Whether the user is authorized to use that name.
- Whether the value collides with an already registered identifier.
- Whether the content is safe to place into HTML, URLs, or a shell.

Normalization and validation are two separate steps. After normalization, you still need to check schema, value domains, character policies, and permissions.

## 4. Designing Policies per Data Type

No single Unicode policy fits every field. Display names, usernames, passwords, filenames, and free-form content serve different purposes.

| Data Type | Typically Suitable Policy | Notes |
|---|---|---|
| Display name | Keep original content; NFC may be used for rule-based comparison or search | Do not strip diacritics or language characters |
| Username | Choose NFC or an explicit identifier profile; define case handling and scripts | Check uniqueness on the canonical key |
| Email/domain | Handle local-part per service policy; domain per IDNA | Do not blindly lowercase the entire address by guesswork |
| Password | Do not normalize arbitrarily; if a policy exists, apply consistently before hashing | Changing representation changes the secret |
| Identifier | Keep original form or published canonical form | Do not collapse compatibility equivalents if meaning would be lost |
| Filename | Generate internal storage names; normalize display names per filesystem rules | Prevent collisions and path traversal after canonicalization |
| Free-form text | Usually preserve text; normalize only when use case requires | Output-encode at rendering time |
| Search key | A separate canonical form may be generated for search | Do not use a search key in place of an identifier or proof of authorization |

### 4.1 Usernames and Login Keys

If usernames allow Unicode, you must specify:

- Is it case-sensitive?
- Are multiple scripts allowed in the same username?
- In what positions are combining marks accepted?
- Are zero-width characters or default-ignorable characters allowed?
- Is NFC, NFKC, or a specific standardized identifier profile used?
- Is length measured in bytes, code points, or grapheme clusters?
- Does the policy remain stable across Unicode versions and application nodes?

For case-insensitive usernames, normalization does not replace Unicode case folding. Locale-based lowercasing may not equal full case folding. Use a library or profile with well-defined rules, and test cases such as letters with multiple uppercase/lowercase mappings.

Do not build a username key by simply calling **toLowerCase()** and assuming all Unicode cases are handled. If the product requires internationalized usernames, consider profiles for internationalized identifiers and confusable-detection rules.

### 4.2 Display Names and Free-Form Text

Personal names, addresses, and multilingual content need to preserve writing scripts. Do not use NFKC or ASCII filters to sanitize entire display names. Doing so can discard valid characters in many languages.

You can store the original text for display and create an auxiliary normalized column for search or comparison. Clearly document the purpose of each form and never use the search form to replace original data in documents, invoices, or user-generated content.

## 5. Confusable Characters and Identifier Spoofing

Attackers can use characters from another script to craft usernames, domain names, or display names that look like a legitimate account or brand.

For example, Latin **a** and Cyrillic **а** look nearly identical but have different code points. NFC, NFD, NFKC, or NFKD do not automatically turn them into the same character.

### 5.1 Detecting Confusables

Unicode Technical Standard #39 describes how to detect confusable characters and certain mixed-script risks. Mechanisms based on confusable skeletons can help flag suspicious identifiers or names closely resembling existing ones.

Understand the limitations:

- A skeleton is used for detection and risk comparison, not as a replacement string for display or as a primary identifier.
- Do not write your own confusable mapping table because custom tables are incomplete and become outdated.
- Some valid names in natural languages require multiple scripts; banning every mixed-script case can negatively impact users.
- Policies should account for allowed scripts, product context, user base, and spoofing potential.

You can warn when registering a name similar to a verified account, require additional verification, or restrict confusing names in certain contexts. Do not automatically merge two accounts simply because their skeletons match.

### 5.2 Invisible Characters and Directional Controls

Some code points do not render as ordinary visible characters but can alter how text is displayed or compared:

- Zero-width space and other zero-width characters.
- Zero-width joiner and non-joiner, required in some scripts or emoji.
- Bi-directional controls that change text rendering order.
- Combining marks that can stack diacritics or alter visual appearance.
- Default-ignorable characters per Unicode properties.

Do not mechanically strip all invisible characters. Some characters are necessary for languages or emoji construction. Instead, define a profile per field:

- Usernames or identifiers may prohibit certain control characters and invisible characters.
- Free-form text may need to retain valid characters while rendering safely.
- Filenames may prohibit control characters and platform-specific special separators.
- Sensitive displayed content may need to represent or flag bidi characters so moderators notice them.

If strings need to be inspected during investigations, provide a code-point or escaped view so operators can spot invisible characters. Do not overwrite original content without an audit trail.

## 6. Length and Positioning of Combining Marks

Do not use a single length metric for all purposes.

- UTF-8 byte count reflects transmission or storage size.
- Code point count reflects the number of Unicode scalar values in the string.
- Grapheme cluster count approximates the number of characters a user perceives.
- Code unit count in some runtimes can differ from code point count.

For example, the letter `e` plus a combining acute accent has two code points but usually renders as one grapheme cluster. An emoji may consist of many code points yet display as a single icon.

When setting limits:

- Limit bytes at the HTTP or storage layer to protect resources.
- Limit grapheme clusters if the product communicates visible character counts to users.
- Limit code points or script rules if identifier structure needs control.
- Limit the number of combining marks and structural depth if parsers or renderers could suffer resource exhaustion.
- Never truncate strings arbitrarily in the middle of a grapheme cluster or a surrogate pair.

Use an appropriate Unicode library if the UI enforces grapheme limits. Simple counts like **string.length** in JavaScript count UTF-16 code units, not user-perceived characters.

## 7. Unicode in URLs and Domain Names

Internationalized domain names can be displayed in Unicode or represented in ASCII as Punycode. Processing must follow IDNA and the policies of the network library/stack.

- Use a maintained IDNA library; do not write custom Punycode conversions.
- Identify the IDNA standard and processing mode used by clients, servers, DNS, and TLS libraries.
- Check the converted hostname against policy; verify the exact hostname during TLS connections.
- Display Unicode domains in ways that minimize confusion, potentially using ASCII form in sensitive interfaces.
- Do not rely on visual appearance alone to determine whether domains share the same origin.
- For URLs, parse with a standard library, handle percent-encoding per specification, and do not decode multiple times.

Unicode normalization does not replace checks on scheme, hostname, destination address, or access control. A normalized URL can still point to a malicious host or an internal address. If a URL is used to fetch resources, SSRF controls must still be enforced.

## 8. Unicode in File Paths and Filenames

Filesystems may have their own rules for normalization, case sensitivity, and allowed characters. Some systems store filenames in different canonical forms or compare case-insensitively; others do not.

Risks include:

- Two visually identical filenames stored as two different paths.
- Two distinct strings in the application treated by the filesystem as the same name.
- Filenames containing bidi or invisible characters that mislead operators.
- Incorrect normalization interacting with dots, separators, or symbolic links to cause path traversal.
- Uploading a filename different from the one displayed to users or systems.

Safe practices:

1. Limit byte lengths and character types per product requirements.
2. Normalize display names under a published policy if needed.
3. Never use a sender-supplied name directly as a storage path.
4. Generate a random storage name or internal identifier.
5. Store the original name as bounded metadata and encode it upon display.
6. When checking duplicates, use the same comparison rules as the filesystem or storage backend.
7. Resolve the final path and confirm it resides within the permitted root directory; handle symbolic links and race conditions.
8. Do not let file content determine access permissions or executable type.

Normalization does not replace path traversal checks. A canonically normalized Unicode path can still contain separators or dangerous path components.

## 9. Databases and Uniqueness

If a username or identifier must be unique, checking in application code before inserting is insufficient. Two concurrent requests can both pass the check and then write the same value.

A common design includes:

- A column storing the original value for display or audit when needed.
- A column storing the canonical form under a specific policy.
- A unique constraint/index on the canonical key.
- A transaction handling registration or updates.
- Managed normalization policy versioning for controlled upgrades.

Conceptual example:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    username_display TEXT NOT NULL,
    username_key TEXT NOT NULL,
    CONSTRAINT uq_accounts_username_key UNIQUE (username_key)
);
~~~

**username_key** must be generated by the exact same policy at the application layer or a controlled normalization component. Do not let database collations silently apply a different rule from the validator.

Before changing a normalization policy, check whether existing data could collide after normalization. A Unicode upgrade or case folding change can cause two previously distinct keys to become duplicates. Plan collision detection, conflict resolution, and data migration before enabling a new unique constraint.

## 10. Signatures, Hashes, and Raw Data

A payload may be signed over its raw bytes. If the application normalizes or re-serializes before verifying the signature, the bytes will change and the signature may become invalid. Conversely, if a system signs data after canonicalization, all participants must use the exact same canonicalization algorithm, version, and serialization method.

- For webhooks or messages signed over raw bodies, verify the signature on the exact received bytes before parsing or normalizing.
- Do not arbitrarily normalize JSON, Unicode, newlines, or encoding prior to verification.
- After verification, parse and apply field-specific Unicode policies.
- If the signature is designed over a canonical representation, follow the exact protocol specification; do not substitute a self-chosen normalization form.
- Store raw payloads only when needed for auditing or investigation, with appropriate access control, encryption, and retention.
- Never use unverified raw payloads as business data.

Hashes of two canonically equivalent Unicode strings with different byte sequences will also differ if computed directly over bytes. If business logic requires the same identifier to share the same key, hash a clearly defined canonical representation. Separate password hashing from identifier key generation; do not alter password handling with arbitrary normalization steps.

## 11. Passwords and User Secrets

Do not automatically apply NFC or NFKC to passwords unless explicitly specified by the authentication policy. Users may create passwords through different input methods; altering the string before hashing changes the secret they chose.

If a system decides to support password normalization:

- Explicitly specify the normalization form, library version, and point of application.
- Apply the same policy during registration, login, password change, and recovery.
- Evaluate the impact on existing passwords before making changes.
- Do not silently truncate or trim passwords.
- Limit input size to prevent resource exhaustion attacks, without introducing surprising character restrictions.
- Never log passwords or normalized strings.

Normalization does not replace slow password hashing, unique salts, MFA, or brute-force protections.

## 12. Processing Order in the Pipeline

A pipeline for an identifier may consist of:

~~~mermaid
flowchart TD
    A["Raw bytes"] --> B["Strict decoding"]
    B --> C["Reject invalid encoding"]
    C --> D["Unicode normalization per profile"]
    D --> E["Validate characters, scripts, and length"]
    E --> F["Generate canonical key"]
    F --> G["Check uniqueness and authorization"]
    G --> H["Store or query"]
    H --> I["Sink-appropriate output encoding"]
~~~

This order is a reference framework. For webhooks signed over the raw body, signature verification must happen on raw bytes before parsing and normalization. For other flows, transport or authentication verification may be needed before processing data. Determine the order per protocol, but always use the same canonical representation for decisions related to identifiers.

### 12.1 Normalize Before Duplicate and Authorization Checks

If a username is normalized to NFC before comparison, use that same form when:

- Checking if the name already exists.
- Looking up the account during login.
- Applying identifier-based rate limits.
- Checking denylists or allowlists.
- Recording account-related audit events.
- Generating cache keys or distributed lock keys associated with the identifier.

If one step uses the original string while another uses the canonical key, the system can form two conflicting views of the same account.

However, never use a canonical key as a substitute for an authenticated identity. After locating the account, credentials and per-resource authorization must still be verified.

### 12.2 Output Encoding Remains Necessary

Normalization does not make a string safe to display or embed into commands. An NFC string can still contain HTML, JavaScript, dangerous URLs, control characters, or malicious content.

When outputting data:

- HTML text and attributes require context-appropriate output encoding.
- JavaScript requires safe data binding or serialization.
- URLs require parsing, scheme/host checks, and component encoding.
- JSON requires a standard serializer.
- SQL requires parameterized queries.
- Shells require a fixed executable and separated arguments, without command string concatenation.
- Logs require structured logging, length limits, control character handling, and redaction of sensitive data.

Canonicalization makes comparisons consistent; output encoding prevents data from being interpreted as syntax at a sink. The two steps solve different problems.

## 13. Unicode Username Design Example

The example below illustrates NFC and a simple character allowlist for usernames. This is not a complete profile for internationalized identifiers. If a product supports multiple scripts, use an appropriate library and profile rather than expanding regexes manually.

~~~ts
type Username = {
  display: string;
  key: string;
};

function parseUsername(raw: unknown): Username {
  if (typeof raw !== "string") {
    throw new Error("Username must be text");
  }

  // Bound input before normalization to control resource usage.
  if (new TextEncoder().encode(raw).length > 256) {
    throw new Error("Username is too large");
  }

  const normalized = raw.normalize("NFC");

  // Simple policy example: letters, numbers, and underscores.
  // Unicode property escapes allow multiple scripts.
  if (!/^[\p{L}\p{M}\p{N}_]{3,32}$/u.test(normalized)) {
    throw new Error("Username contains unsupported characters");
  }

  return {
    display: normalized,
    key: normalized
  };
}
~~~

In this example:

- **display** is the NFC form used for rendering.
- **key** is the comparison key under a case-sensitive policy.
- The regex only demonstrates checking letters, combining marks, digits, and underscores; it does not detect all confusables, bidi controls, or mixed-script policies.
- If usernames are case-insensitive, add full Unicode case folding under a defined profile rather than arbitrarily substituting **toLowerCase()**.
- A unique constraint on **key** is required to prevent concurrent duplicate registrations.

For production systems, you must also check script policies, invisible characters, grapheme or code point lengths, Unicode versions, and legacy data before deployment.

## 14. Testing Unicode Normalization

Test suites should cover multiple categories of data:

| Group | Example | What to Verify |
|---|---|---|
| Canonical equivalent | `U+00E9` and `U+0065 U+0301` | Same canonical key after NFC |
| Compatibility equivalent | Fullwidth A and ASCII A | Collapsed only if profile permits NFKC |
| Confusable | Latin a and Cyrillic а | Do not assume normalization merges them |
| Combining marks | Multiple combining marks and mark ordering | Parsers and validators handle consistently |
| Zero-width | ZWSP, ZWJ, ZWNJ | Allowed or rejected per field type |
| Bidi control | RLO, LRI, RLI, and isolate controls | Do not cause spoofing in identifiers or logs |
| Emoji sequence | Emoji with skin tone or ZWJ | Correct length counting and rendering |
| Invalid encoding | Invalid UTF-8 byte sequence | Rejected at decoding step |
| Filesystem | Two equivalent names on target filesystem | Does not overwrite or create unintended paths |
| Database | Two usernames normalizing to the same key | Unique constraint blocks concurrent duplicates |

Test across multiple layers:

- Unit tests for normalization and validators.
- Integration tests for registration, login, search, and identifier updates.
- Database uniqueness tests under concurrent requests.
- Tests on supported filesystems and operating systems.
- Round-trip tests across APIs, JSON, message queues, and databases.
- Tests after upgrading Unicode versions or normalization libraries.

Official Unicode test corpora and appropriate test libraries can be used to verify implementation correctness. Do not invent a normalization algorithm by replacing a handful of characters in tests.

## 15. Common Implementation Mistakes

- **Byte-wise comparison of raw strings:** canonically equivalent representations are treated as different.
- **Using NFKC for all content:** can lose compatibility distinctions the product needs to preserve.
- **Assuming normalization handles all lookalike characters:** Latin and Cyrillic confusables can still remain distinct.
- **Using only `toLowerCase()` for usernames:** does not replace full Unicode case folding or identifier profiles.
- **Stripping all invisible characters:** can break valid languages or emoji.
- **Counting `string.length` as character count:** inaccurate for surrogate pairs and grapheme clusters.
- **Different normalization between API and database:** leads to identifier collisions or uniqueness bypasses.
- **Using original filenames as paths:** exposes filesystem normalization differences and path traversal.
- **Normalizing before verifying raw-body signatures:** alters the signed bytes.
- **Using a canonical key as proof of authorization:** a canonical identifier does not prove the caller has permissions.
- **Treating normalized strings as safe to render:** sink-specific output encoding is still required.
- **Changing Unicode versions without checking legacy data:** can introduce new collisions or alter lookup results.

## 16. Pre-Release Checklist

- [ ] Every field type has an explicit Unicode policy.
- [ ] Canonical equivalence, compatibility equivalence, and confusable characters are distinguished.
- [ ] NFC/NFD/NFKC/NFKD is chosen by purpose, not applied indiscriminately.
- [ ] Standard normalization libraries and managed Unicode versions are used.
- [ ] Encoding is strictly decoded before normalization.
- [ ] Validation runs on the canonical form used for lookup and uniqueness.
- [ ] Original forms are preserved when needed for display, auditing, or content integrity.
- [ ] Usernames have policies for case folding, scripts, mixed-script usage, and invisible characters.
- [ ] Normalization is not confused with confusable detection or authorization checks.
- [ ] Lengths are bounded by bytes, code points, or grapheme clusters as appropriate.
- [ ] URLs/domains use IDNA and standard parsers; scheme, host, and SSRF checks remain enforced.
- [ ] Filenames use internal storage identifiers and path verification after resolution.
- [ ] Databases enforce unique constraints on canonical keys.
- [ ] Signatures are verified on raw bytes per protocol before normalization.
- [ ] Passwords are not trimmed or normalized outside published authentication policies.
- [ ] Output encoding is still applied for HTML, JavaScript, URLs, JSON, SQL, shells, and logs.
- [ ] Tests cover canonical equivalents, compatibility characters, confusables, bidi, zero-width, invalid encodings, and Unicode upgrades.

## Conclusion

Unicode normalization enables applications to unify equivalent representations under deterministic rules, but it does not collapse all lookalike characters into one nor guarantee data safety on its own. Choose a normalization form per field, normalize at a clear boundary, use the same canonical key for comparison and uniqueness, and preserve original data when required. For usernames, domain names, and filenames, add policies for confusables, scripts, filesystems, and access control. Verify signatures over exact protocol bytes and continue to output-encode at every sink. Cross-layer consistency is what prevents identifier mismatches, validation bypasses, and display spoofing.
