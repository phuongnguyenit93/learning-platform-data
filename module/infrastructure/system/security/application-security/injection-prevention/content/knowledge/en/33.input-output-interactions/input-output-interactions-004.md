# Canonicalize Before Validate: Context-Appropriate Normalization So You Do Not Check One Value and Use Another

> **Chapter:** Input and output relationship  
> **Lesson:** Canonicalize before validate  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — explores injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax. This lesson connects SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; defending through grammar-based validation, parameterization, output encoding, testing, and privilege separation.

## Learning Objectives

After this lesson, readers can:

1. Distinguish **encoding**, **decoding**, **canonicalization**, **normalization**, **validation**, **authorization**, and **output encoding** by parser/interpreter.
2. Explain the principle of **normalizing to the representation the sink will actually understand, then validating and using that exact representation**.
3. Avoid misinterpreting "canonicalize before validate" as "decode indefinitely," "NFKC every string," or "all input must be HTML-entity decoded."
4. Identify **parser differential** points across CDN/WAF/proxy/router/framework/service/DB/browser that lead to validating one value while executing another.
5. Design handling for URL percent encoding, Unicode NFC/NFKC, case folding, IDNA, filesystem paths, symlinks, JSON escape sequences, and content encoding.
6. Distinguish **raw-byte/format/resource validation before decoding** from **semantic validation after canonicalization**.
7. Know when to **reject** ambiguous input rather than attempting to normalize: encoded separators, invalid percent triplets, invalid UTF-8, multiple encodings, dot segments, NUL/control characters.
8. Understand why canonicalization does not replace **SQL parameterization**, URL allowlists, path confinement, context-specific output encoding, or authentication/authorization.
9. Write Python, JavaScript/Node.js, and Java examples and regression tests for double decoding, Unicode, proxy mismatches, file paths, and validation/use consistency.
10. Design logging, metrics, review checklists, and error-handling policies without introducing additional injection paths.

## 1. What Is Canonicalization?

**Canonicalization** is the process of choosing a standard, consistent representation for values that are **equivalent under a defined set of rules**. For example, a system might choose Unicode NFC for usernames or convert a URL host to IDNA ASCII to compare against an allowlist.

The crucial phrase is **"equivalent under which rule set."** Two strings are equivalent only if the **domain/protocol/consumer** defines them as such.

Examples:

- `é` can be represented as a precomposed code point or as `e` plus a combining mark; Unicode NFC can map both forms to the same representation.
- A URL path can contain percent-encoded octets, but the meaning of `%2F` depends on path segment rules, reverse proxies, and routers.
- Case-insensitive and case-sensitive filesystems may treat `Report.txt` and `report.txt` differently.
- DNS hostnames are not HTTP paths, and Unicode domain names require an IDNA policy.
- A database identifier may be case-folded by the SQL dialect, whereas **data values** do not share the same semantics as SQL identifiers.

**Canonicalization is not generic "cleaning."** It is a **scoped transformation** so that the same meaning has a single representation usable for validation, comparison, or caching.

## 2. The Core Security Question

Suppose an application checks a string before performing an operation:

```text
Input ---------------> Validator
   \                       |
    \                      v
     \---------------> Consumer/Sink
```

If the validator sees **representation A**, while the consumer later **decodes/normalizes it into B**, the validation decision may no longer hold for the content actually used.

Conceptual example:

```text
Request path representation:  reports%2Fprivate
Validator sees:               one path segment
Router/consumer decodes:      reports/private
Consumer interprets:          two path segments
```

This is a **validation/use mismatch**. The system may authorize under one namespace while using another.

Right strategy:

```text
Raw bytes/transport
        |
        v
Bounded, strict protocol parsing
        |
        v
Canonical representation per consumer's contract
        |
        v
Validation of that representation
        |
        v
Authorization on resolved resource
        |
        v
Use the same approved representation/object
        |
        v
Context-specific output encoding at any next sink
```

**Never replace A with B after an allow decision based on A** if the transformation can change security-relevant structure or meaning.

## 3. What "Before Validate" Must Mean Precisely

The maxim **"canonicalize before validate"** refers to **semantic validation of the interpreted value**. It **does not mean** every check must wait until after decoding.

A useful ordering is:

1. **Raw/transport checks:** byte limits, headers/Content-Type, rate/concurrency, framing, compressed size, and malformed wire encoding.
2. **Protocol parsing under one contract:** verify UTF-8, percent decoding, JSON/XML/form parsing at the designated layer; reject errors.
3. **Intentional canonicalization:** e.g., Unicode NFC for an identifier, IDNA for a hostname, filesystem resolution for a permitted path.
4. **Semantic validation:** type, schema, allowlist, segment rules, length/range on the chosen representation.
5. **Authorization:** is the principal permitted to act on the resolved resource?
6. **Use:** pass **that exact approved value or handle** to the sink, without re-parsing via another grammar.
7. **Output encoding:** when placing data into HTML/JS/URL/CSV/headers or another parser, apply protections for the new context.

A payload may require both a **byte cap before decoding** and a **character count after Unicode normalization**. Those limits protect two different resources.

**Validation after canonicalization is necessary for semantic equality; early validation is necessary for resource safety and parser reliability.**

## 4. Comparing Frequently Confused Terms

| Concept | Input → output | Primary goal |
|---|---|---|
| **Encode** | String/data → representation in grammar | Transmit/store syntactically |
| **Decode** | Representation → value | Recover meaning per protocol |
| **Normalize** | Representation → canonical variant per rule | Consistent comparison |
| **Canonicalize** | Multiple representations → chosen representation | Validation/identity/key semantics |
| **Validate** | Value → allow/reject | Confirm type, format, policy |
| **Authorize** | Principal + resource/action → permit/deny | Access control |
| **Sanitize** | Input → stripped/modified representation per policy | Sink-dependent; may lose data |
| **Output encode** | Data → safe syntax in output context | Keep data from becoming syntax |
| **Parameterize** | Query syntax separated from values | Prevent values from altering query structure |

`URL-decode` does not mean `HTML-escape`. Unicode `NFC` does not mean `SQL-quote`. Path `resolve` does not replace object access permissions.

**Name functions by grammar and goal** such as `decodeRouteSegmentOnce`, `normalizeUsernameNfc`, or `encodeHtmlAttribute` instead of an overly generic `sanitizeInput`.

## 5. Threat Model of This Lesson

Low-trust sources:

- HTTP request target/path/query/headers/body.
- Form-urlencoded or multipart fields.
- JSON/XML/YAML and file imports.
- URLs/paths/filenames stored in databases or message queues.
- Browser DOM, external APIs, partner webhooks.
- Unicode text such as usernames, display names, email domains.
- Metadata used in signed requests, caches, routing, or authz.
- Content generated by AI tools/models or users.

Sensitive consumers:

- Router/gateway/path matcher.
- Filesystem and object storage.
- SQL/NoSQL query builders.
- LDAP/XPath/template engines.
- URL fetcher/redirect handler.
- HTML parser/browser DOM.
- Cookie/HTTP header parsers.
- Authorization/resource lookup.
- Cache key/signature verifier.

Discrepancies to look for:

1. A parser **decodes one more time** after validation.
2. One layer **keeps a literal slash** while another treats it as a separator.
3. Unicode/case/normalization differs between validator and datastore.
4. Proxy and application handle dot segments differently.
5. WAF inspects raw bytes while the app has already decoded.
6. Cache key uses raw URL while backend uses canonical URL.
7. Authorization checks raw ID while lookup uses normalized ID.
8. Path is checked and then a symlink is swapped before open (TOCTOU).

## 6. Dataflow with Explicit Canonicalization Boundaries

```mermaid
flowchart TD
  A[Request bytes] --> B{Valid limits and wire syntax?}
  B -- No --> R[Reject early]
  B -- Yes --> C[Protocol parser at proper layer]
  C --> D[Canonicalize per data type]
  D --> E{Valid semantic allowlist/schema?}
  E -- No --> R
  E -- Yes --> F[Authorize resolved resource]
  F --> G{Authorized?}
  G -- No --> R
  G -- Yes --> H[Consumer uses exact approved value or handle]
  H --> I[Output encode for next sink]
```

This is a **conceptual diagram**, not requiring every application to have identical standalone functions. For example, a framework router may already decode paths before the handler runs; in that case, do not call `decodeURIComponent` again inside the handler.

The goal is to establish **who owns each transformation**, have tests, and eliminate "secret" decoding/normalization behind authorization decisions.

## 7. Raw Bytes and Unicode Code Points Are Not the Same Size

Wire strings can use:

- UTF-8 bytes.
- Percent-encoded octets in URLs.
- JSON escape sequences `\uXXXX`.
- Form-urlencoded `+` for spaces under corresponding rules.
- Multipart headers/filename parameters with charset-specific rules.
- Compression before or after transport framing.

Therefore you must track:

```text
Bytes on wire
   -> decoded UTF-8 text
   -> parsed JSON string
   -> canonical Unicode identifier
   -> business resource ID
```

A max length of 64 **bytes** differs from 64 **Unicode scalar values** and 64 **grapheme clusters**. A user display name may use combining characters; an internal document ID should have a clearer, tighter grammar.

Do not use a generic `len`/`length` function and assume it means the same thing across Go/Python/JavaScript/SQL. **Enforce limits at the right stage and in the right unit**.

## 8. Do Not Automatically Decode Data Twice

A percent-encoded string:

```text
%252F
```

Decoded under URL percent rules once becomes:

```text
%2F
```

A second pass can turn it into `/`. This **changes delimiter meaning** if the program assumed it received only one segment.

Risk:

```text
Gateway checks raw /files/%252Fsecret
       |
       v
Router decodes -> /files/%2Fsecret
       |
       v
Handler decodes again -> /files//secret
       |
       v
Filesystem / router interprets under different path segments
```

Actual behavior depends on the framework and server; the example simply illustrates the **double-decoding trap**.

**Do not try to "decode until unchanged."** For inputs with multiple valid encoding layers per a business protocol, explicitly define each layer; for sensitive identifiers/paths, usually **reject encoded delimiters/percent ambiguity** rather than expanding them into syntax.

## 9. Percent-Encoding Is Byte Encoding of URLs

Form:

```text
%2F -> byte 0x2F -> slash '/'
%25 -> byte 0x25 -> percent '%'
%20 -> byte 0x20 -> space
```

This differs from Unicode normalization or HTML entities. `%C3%A9` represents the two UTF-8 bytes of `é` when decoded as UTF-8.

Points to determine:

- Is the input a **raw request target** or a **path parameter already decoded by the framework**?
- Are percent escapes valid two-hex-digit sequences?
- What charset interprets decoded bytes?
- Are slashes/backslashes allowed inside a single parameter?
- Which data is split into segments before vs. after decoding?
- Does the proxy normalize dot segments or rewrite URLs?
- Is there double-encoding/double-decoding across layers?
- Does query form encoding convert `+` to space?

**Do not arbitrarily percent-decode every string**, such as a JSON field `discountCode`, just because it contains `%`.

## 10. Decoding Once Is Insufficient If Parser Grammar Changes

A developer might think:

```text
validate: /files/<single-segment>
decode_once: %2F becomes /
use: /files/<two-segments>
```

The issue is not only "how many times to decode" but also **whether a decoded delimiter is allowed to alter structure**.

For path segments identifying resources, a safe policy is typically:

1. Specify a grammar disallowing `/`, `\`, NUL, and control characters.
2. Let the framework decode under a known contract.
3. Validate the **decoded segment** with a narrow allowlist, forbidding slashes.
4. If the router/gateway already collapsed segments or misparsed, reject before resource lookup.
5. Never decode or split the segment again after validation.
6. Select resources by ID, not arbitrary paths.

Some systems have legitimate IDs containing percent/slash; if supported, design an **opaque ID encoding** with a clear prefix/format and routing contract rather than relying on default path resolution.

## 11. A Practical URL Path Example

API:

```text
GET /api/documents/{document_id}
```

Business contract:

```text
document_id: "DOC-" + 1..32 digits/ASCII letters/hyphens
No slash, backslash, percent, NUL, dot-segments
```

If receiving:

```text
DOC-42          -> valid
DOC-0042        -> valid if grammar allows
DOC-42/extra    -> invalid: no longer one segment
DOC-%2Fsecret   -> invalid after decode due to slash
DOC-%252Fsecret -> reject ambiguity, do not decode twice
../DOC-42       -> invalid grammar, not a document ID
```

Do not use `path.join(uploadRoot, document_id)` to resolve the document; database lookup requires **authenticated principal + ID + tenant scope**, and then a server-managed storage key.

**A narrow ID reduces the need for complex "canonicalization."** When data is only an ASCII identifier, accepting Unicode escapes/path syntax rarely provides business value.

## 12. Python: Handling a Raw URL Component with Strict Percent Decoding

This example applies only when the application **truly receives a raw percent-encoded component** — do not run it on already-decoded Flask/FastAPI path params:

```python
import re
from urllib.parse import unquote_to_bytes

RAW_COMPONENT = re.compile(r"^(?:[A-Za-z0-9._~-]|%[0-9A-Fa-f]{2})+$")
DOC_ID = re.compile(r"^DOC-[A-Za-z0-9-]{1,32}$")

class InvalidDocumentId(ValueError):
    pass

def decode_raw_doc_id_component(raw: str) -> str:
    if len(raw) > 192 or not RAW_COMPONENT.fullmatch(raw):
        raise InvalidDocumentId("Invalid raw URL component")

    decoded_bytes = unquote_to_bytes(raw)

    try:
        value = decoded_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InvalidDocumentId("Invalid UTF-8") from exc

    # Validate the representation that lookup will use.
    if not DOC_ID.fullmatch(value):
        raise InvalidDocumentId("Invalid document ID")

    # No second URL decode after this boundary.
    return value
```

Significance:

- `RAW_COMPONENT` rejects stray `%`/malformed percent escapes.
- `unquote_to_bytes` returns **bytes**, followed by strict UTF-8 decoding to avoid replacement ambiguities.
- `DOC_ID` confirms the decoded value matches the grammar.
- Encoded slash/backslash/percent are rejected as IDs because they do not match `DOC_ID`.
- Callers must use the **returned value** for lookup, never reverting to the raw string.
- If a proxy/router already decoded the component, this function no longer fits; place logic at a different boundary.

**Checking a string is not authorization.** Follow by querying the document under the authenticated user/tenant.

## 13. Do Not Use Default Unquote at the Wrong Layer

In Python, some percent-decoding utilities may replace malformed UTF-8 with replacement characters under default error policies. For example:

```python
from urllib.parse import unquote

# Illustrative API whose error behavior must be understood:
value = unquote(raw_component)
```

When a consumer determines identity/paths from output, **replacing invalid data with U+FFFD** can create collisions or mismatches with another party that rejects invalid bytes.

Recommendations:

- For identifiers, use strict decoding or a router library with a strict contract.
- Reject malformed percent escapes before decoding if the framework does not.
- Do not apply `unquote` to values that are already decoded paths/queries.
- Do not call `unquote` in a loop until no `%` remains.
- Note that query parameters under `application/x-www-form-urlencoded` have different `+` semantics from raw path segments.
- Do not mix raw request targets, normalized paths, and framework route parameters without knowing each representation.

For safety, **rejecting ambiguous input** is usually easier to prove sound than trying to guess the sender's intent.

## 14. Query Strings and Form-Urlencoded: `+` Is Not Always the Same

In `application/x-www-form-urlencoded`, `+` often represents a space. In URL paths or other URI components, `+` can be a literal character.

Example:

```text
?search=C%2B%2B  -> "C++" under form/query decoding
?search=C++      -> may become "C  " under form decoding
```

Flawed code:

```javascript
// Do not use decodeURIComponent to replace a full
// form-urlencoded parser in all cases.
const value = decodeURIComponent(rawQueryValue);
```

For queries already parsed by the framework, **do not decode further**. If distinguishing literal `+` from space per protocol is needed, use the appropriate standard parser (`URLSearchParams` for URL query semantics in JS).

The defense is not "banning plus signs" in every search box; it is **encoder/decoder consistency at source and destination**.

## 15. JavaScript/Node: URLSearchParams and Path Segments

For text input needing to **build a URL**:

```javascript
const query = new URLSearchParams({
  search: "C++",
  locale: "vi"
});

const url = "/api/search?" + query.toString();
```

This is **output encoding for a URL query**, not URL destination validation.

For a path segment with an already-valid document ID:

```javascript
const documentId = "DOC-42";
const path = "/api/documents/" + encodeURIComponent(documentId);
```

However, if `documentId` contains `/` and the application **disallows slashes in the ID grammar**, encoding `/` to `%2F` **does not make the ID valid**. Validate the business ID first.

In an Express handler, `req.params.documentId` has typically already been processed by the router per version/framework; do not call `decodeURIComponent(req.params.documentId)` by default. Some query APIs decode `%` and `+` according to their own rules. Test the actual framework/gateway rather than guessing.

## 16. Proxy/Router/Application: Each May See a Different URL

A request path traverses:

```text
Browser -> CDN/WAF -> Reverse proxy -> Router -> Controller
```

Layers may:

- Decode or preserve encoded slashes.
- Normalize dot segments.
- Collapse repeated slashes.
- Rewrite path prefixes.
- Treat backslashes as slashes or keep them literal.
- Accept/reject invalid percent encodings differently.
- Case-fold URL hosts but not paths.
- Apply routing/authorization on paths at different stages.

Possible scenario:

```text
WAF inspects raw path = /public/%252e%252e/admin
Proxy decodes once
Framework decodes another time
Router or app converts to dot-segments
```

You do not need an actual exploit payload to see the risk: **if two layers have grammar differences, validation at one layer may fail to protect a sink at another**.

Defenses:

1. Define a **canonical routing contract** at the edge.
2. Reject ambiguous encodings/separators.
3. Use identical semantics for cache/auth/router.
4. Do not let the application decode route parameters a second time.
5. Test end-to-end with the specific CDN/proxy/router versions.
6. Correlate raw-target and canonical-target safely in logs, avoiding log injection.
7. Apply authorization after the resource is resolved, not solely based on raw path prefixes.

## 17. Canonicalization Is Not "Decode as Much as Possible"

Old advice is sometimes misunderstood:

> "Decode all encodings before checking."

Problem: **"all" has no universal definition**. A string might contain `%25`, `&amp;`, `\u003c`, Base64 text, or words that look like escapes in another context. Decoding sequentially can turn valid data into syntax at an unrelated sink.

Method:

- Choose the **input field's grammar** first.
- Identify **which layer is permitted to decode**.
- Reject invalid/ambiguous representations at that layer.
- Canonicalize according to defined domain equivalence.
- Validate the canonical value.
- Do not pass the value through another decoder after the authz decision; if a new sink uses a different parser, apply a **context-appropriate output encoder**.
- If a multi-layer format is legitimately required by business rules, document each step in the protocol and bound depth/bytes at each step.

**More decoding ≠ more security.** Safety comes from **consistency between validator and consumer**.

## 18. Unicode: Same Appearance, Different Code Points

For example, the letter `é` can be:

```text
U+00E9                LATIN SMALL LETTER E WITH ACUTE
U+0065 + U+0301       e + COMBINING ACUTE ACCENT
```

Two strings can look alike yet have different byte representations. If signup creates an account under one form while login/uniqueness lookup uses another, duplicate usernames, policy confusion, or account collisions can arise.

However, not every pair of visually similar characters is **Unicode equivalent**. For instance, letters across different alphabets with similar shapes can be distinct valid characters.

**Unicode normalization is not a detector for all homoglyphs/confusables.** For security identifiers, combine naming policies, confusable handling, risk review, and business identity rules where needed.

## 19. NFC, NFD, NFKC, NFKD: Different Purposes

Unicode provides normalization forms:

| Form | General meaning | Notes |
|---|---|---|
| **NFC** | Canonical composition | Suitable for many texts/identifiers needing canonical representation |
| **NFD** | Canonical decomposition | Used when systems intentionally need decomposed form |
| **NFKC** | Compatibility decomposition then composition | Can **merge characters with distinct meanings** |
| **NFKD** | Compatibility decomposition | Can significantly alter glyph/representation characters |

NFKC can turn certain compatibility characters into ASCII-like forms. This is useful for **some domain-specific identifiers** yet can cause **collisions** or information loss when applied to display names, documents, passwords, or multilingual content.

**Do not use `NFKC` as a default sanitizer for all inputs.** Choose the form based on business needs, allowed characters, and how storage/auth systems compare values.

## 20. Python: Unicode NFC Before Identifier Validation

Example of an internal username allowing letters, digits, and underscores and stored/collated consistently; **this is illustrative**, not a universal username policy for every country:

```python
import unicodedata

MAX_RAW_CHARS = 128
MAX_CANON_CHARS = 40

def canonical_username(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("Username must be text")
    if not (1 <= len(raw) <= MAX_RAW_CHARS):
        raise ValueError("Raw length invalid")

    canonical = unicodedata.normalize("NFC", raw)

    if not (1 <= len(canonical) <= MAX_CANON_CHARS):
        raise ValueError("Length invalid")
    if any(ord(ch) < 0x20 for ch in canonical):
        raise ValueError("Control characters not allowed")
    if not all(ch.isalnum() or ch == "_" for ch in canonical):
        raise ValueError("Characters not allowed")

    return canonical
```

Notes:

- `str.isalnum()` includes many Unicode letters/numbers, not an ASCII-only allowlist.
- It may permit characters requiring confusable analysis under the identity threat model; this code merely illustrates **NFC + validation + using the same output**.
- Use `canonical` from this function for **uniqueness lookup and storage**, not the raw input later.
- Ensure DB collation and uniqueness constraints share the same identity semantics; a separate canonical identity key may be needed.
- Do not automatically `casefold()` if usernames have a case-sensitive policy.
- Passwords, signed bytes, and display text follow different rules; do not reuse this function arbitrarily.

## 21. JavaScript: String.normalize and Validation

```javascript
function normalizeLabelNfc(input) {
  if (typeof input !== "string") {
    throw new TypeError("Expected string");
  }

  const normalized = input.normalize("NFC");

  if ([...normalized].length > 100) {
    throw new RangeError("Label too long");
  }

  if (/[\u0000-\u001F\u007F]/u.test(normalized)) {
    throw new Error("Control characters not allowed");
  }

  return normalized;
}
```

The regex uses direct Unicode escapes in a JavaScript regex literal to block U+0000–U+001F and U+007F. This is a policy for **display labels**; security identifiers may require a narrower grammar and must be tested separately on the deployed runtime.

Additionally:

- JavaScript `string.length` counts UTF-16 code units.
- `[...string].length` is closer to code point count, not grapheme clusters.
- Do not rely on `normalize("NFKC")` to "prevent XSS"; DOM output encoding remains mandatory.
- If using the label as a path/URL/SQL identifier, apply the **sink's dedicated policy**.

## 22. Java: Normalizer and Pattern for Identifiers

In Java:

```java
import java.text.Normalizer;
import java.util.regex.Pattern;

public final class UserKey {
    private static final Pattern ASCII_ID =
        Pattern.compile("[A-Za-z0-9_]{1,40}");

    public static String canonicalize(String input) {
        if (input == null || input.length() > 128) {
            throw new IllegalArgumentException(
                "Invalid raw ID"
            );
        }

        String normalized = Normalizer.normalize(
            input, Normalizer.Form.NFC
        );

        if (!ASCII_ID.matcher(normalized).matches()) {
            throw new IllegalArgumentException(
                "Invalid canonical ID"
            );
        }

        return normalized;
    }
}
```

This example **intentionally accepts only ASCII IDs**, so NFC has no effect on valid final IDs. That is completely reasonable: canonicalization must obey business grammar, not be added to permit arbitrary Unicode input.

If the product uses Unicode usernames, design an appropriate policy rather than simply changing the regex to `.*`. If applying `toLowerCase()`/`casefold`, define the locale and DB key uniqueness mechanism explicitly.

## 23. Case Folding and Uniqueness: Avoiding Collisions

Lowercasing operations are not uniform:

- Simple ASCII lowercasing.
- Unicode lowercasing.
- Unicode casefolding for caseless matching.
- Locale-sensitive rules (e.g., certain cases of the letter I).
- Database collation/unique index behavior.

An inconsistent flow:

```text
Signup uses raw username
    |
    v
DB allows "User" and "user" as separate accounts
    |
    v
Login lowercases input
    |
    v
Collision or wrong account
```

If an identifier is designed to be case-insensitive:

1. Choose one **canonical identity key algorithm** and version explicitly.
2. Apply it before uniqueness lookup/create.
3. Use the same key for login/authz/caching.
4. Place a unique constraint/index on that key.
5. Preserve the original display form separately if needed by business rules.
6. Have a migration strategy for legacy records with collisions.
7. Do not apply that rule to passwords or cryptographic tokens.

**Canonicalization can create collisions, so uniqueness controls and conflict-resolution policies are needed**, not just calling `lower()`.

## 24. Do Not Arbitrarily Normalize Passwords

Passwords are a sensitive case. If signup hashes raw UTF-8 bytes, while login applies NFC/NFKC before hashing, users may fail to log in or security differences may emerge.

Authentication systems may choose an explicit normalization policy per the protocol/standard they support, yet must not:

- Automatically add `trim()` to passwords.
- Automatically lowercase passwords.
- Automatically NFKC-normalize passwords to "prevent injection."
- Normalize after hashing and expect both sides to match.
- Apply inconsistent rules across mobile/web/backend.
- Log raw passwords to debug mismatches.

**Password processing needs an exact, consistent contract**; SQL injection is prevented via binding when querying accounts, not by altering the password string.

## 25. Email Addresses: Domain and Local Part Follow Different Rules

An email address looks like:

```text
User.Name@ExAmPlE.COM
```

The domain part generally has case-insensitive semantics under DNS, whereas the **local part** has different rules and provider-specific behavior. Do not arbitrarily lowercase the entire address and treat it as a global canonical identity.

Defenses:

- Parse emails using an appropriate library/contract.
- Handle the domain using a defined IDNA/case policy.
- Preserve local part semantics according to the product's email verification workflow.
- Implement a verified ownership flow; valid format does not prove the user owns the inbox.
- Apply length/Unicode/control-character checks to the respective parts.
- If the system uses email as a login identifier, define specific normalization/uniqueness and migration rules.
- Do not use normalized emails as SQL query syntax; parameter binding is still required.

**Canonicalize before validate** does not mean "lowercase every email, trim, and strip dots" — provider-specific shortcuts can cause account collisions.

## 26. IDNA: Unicode Hostnames and DNS Comparison

Hostnames can use Unicode labels in some URL/domain contexts. Comparing against a hostname allowlist requires normalizing under **appropriate DNS/IDNA rules**.

Conceptual example:

```text
Unicode host label
       |
       v
IDNA processing (specified profile)
       |
       v
ASCII/punycode hostname
       |
       v
Lowercase/canonical hostname comparison
       |
       v
Allowed host policy
```

Pitfalls:

- IDNA2008 and UTS #46 mapping profiles differ on some characters.
- Trailing dots can carry FQDN significance; an explicit policy is needed.
- Unicode dot-like separators may be processed per IDNA mapping profiles.
- Homograph/confusable hosts do not disappear simply through punycode.
- Port, scheme, credentials, IPv6 literals, non-standard IPv4 forms, and redirect targets are policies **beyond hostname**.
- A string visually resembling an allowed domain does not prove the same origin.

**Do not compare a raw Unicode host against an ASCII allowlist via substring**, especially never plain `host.endsWith("trusted.com")` (which can match `eviltrusted.com`). Use exact hostname or subdomain-boundary checks if the policy allows subdomains.

## 27. URL Parsing: An Origin Is Not an Arbitrary String

An application performing redirects or remote fetches may receive:

```text
https://service.example.test/path
```

Parse with a standard URL parser, then feed canonicalized/typed components into policy:

- Scheme.
- Hostname (IDNA/ASCII, case).
- Effective port.
- Path, query, fragment.
- Credentials/userinfo.
- Trailing dots.
- Percent escapes.
- IPv4/IPv6 literal forms.
- Redirect targets and DNS resolution during actual fetches.

A mistake:

```javascript
// Unsafe if the host merely needs to contain the substring:
if (urlText.includes("example.test")) {
  fetch(urlText);
}
```

This does not establish whether the URL actually points to an allowed origin.

Use a **URL object + exact origin/host/port policy**, and for SSRF also check DNS/IP and redirects before connecting.

## 28. JavaScript URL Object: Parse Before Comparing Origins

A policy allowing only URLs belonging to an exact HTTPS origin:

```javascript
const ALLOWED_ORIGIN = "https://media.example.test";

function parseAllowedUrl(candidate) {
  if (typeof candidate !== "string" ||
      candidate.length > 2048) {
    throw new Error("Invalid URL");
  }

  const url = new URL(candidate);

  if (url.protocol !== "https:" ||
      url.origin !== ALLOWED_ORIGIN ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("Unapproved URL");
  }

  return url;
}
```

Strengths:

- Comparing `url.origin` compares **scheme + host + effective port** per parser semantics.
- Avoids substring or raw string prefix checks.
- Blocks embedded userinfo.
- The returned URL is a **verified object**, used where a URL is needed instead of raw input.

Limitations:

- `URL` uses the WHATWG URL parser; request routing/reverse proxies may have different semantics.
- For network fetches, **an origin allowlist does not prevent DNS rebinding, IP/private network access, or redirect chains**.
- If policy allows only a path prefix, inspect **canonical path segments** and encoded separators/dot segments; not merely `pathname.startsWith`.
- Avoid turning `url.toString()` into a trusted source for every context; inside HTML attributes, still use an attribute serializer.
- If a domain allows subdomains, use a dot-boundary check or exact match, not arbitrary suffixes.

## 29. Python `urlsplit`/`urlparse`: What Must Still Be Checked?

An example checking a **URL redirect to a host with a fixed policy** (not a general SSRF-preventing fetcher):

```python
from urllib.parse import urlsplit

ALLOWED_HOST = "media.example.test"

def parse_redirect_url(candidate: str):
    if not isinstance(candidate, str) or len(candidate) > 2048:
        raise ValueError("Invalid URL")

    parts = urlsplit(candidate)

    if parts.scheme != "https":
        raise ValueError("Only HTTPS allowed")
    if parts.username is not None or parts.password is not None:
        raise ValueError("Credentials not allowed")
    if parts.hostname != ALLOWED_HOST:
        raise ValueError("Host not allowed")
    if parts.port not in (None, 443):
        raise ValueError("Port not allowed")

    return parts
```

**This is a minimal example**, and needs additions:

- Strict raw-input/control-character rejection; `urlsplit` in some Python versions normalizes/strips certain controls.
- URL must be absolute with a complete host/authority.
- Appropriate hostname IDNA profile/canonicalization if supporting Unicode domains.
- Special IPv4/IPv6 forms if scope permits IP literals.
- Path/redirect policies corresponding to business needs.
- If actually fetching: DNS/IP allowlist, private-address restrictions, resolver-to-connection consistency, and checks on every redirect hop.
- Do not accept candidates that have been arbitrarily URL-decoded/HTML-decoded multiple times.

**A URL parser extracts structure; it is not itself a policy engine**. Parsed strings must be checked against the capability the URL will be used for.

## 30. SSRF: DNS and Redirects Are New Canonicalization Layers

An accepted host string can still resolve to a disallowed IP or change IP over time.

```text
URL parse
   |
   v
Host/scheme/port allowlist
   |
   v
DNS resolution to addresses
   |
   v
Network IP policy
   |
   v
Connect to approved destination
   |
   v
Follow redirect? -> repeat checks for new URL/IP
```

Must handle:

- IPv4 private/loopback/link-local, IPv6 loopback/ULA/link-local, and sensitive address ranges per environment.
- IPv4-mapped IPv6, IPv6 zone identifiers, and textual aliases where parsers support them.
- DNS responses with multiple IPs and DNS rebinding.
- URL redirects across origins or downgrading from HTTPS to HTTP.
- Request headers/credentials automatically forwarded across redirects.
- Proxy environment variables and outbound network egress policy.
- DNS/IP checks using **the exact address being connected to**, avoiding check-host-then-resolve-again.
- Container/cloud metadata endpoints and network namespaces.

**Do not solve SSRF merely with `toLowerCase(host)` or `url.origin`.** URL canonicalization is one part; **network destination authorization** is the next layer.

## 31. Dot Segments in URL Paths

URL paths take forms like:

```text
/public/./readme
/public/a/../readme
/public/%2e%2e/admin
```

Depending on the URL parser/router/proxy, dot segments may be normalized before or after percent decoding, or rejected.

For a router with protected routes:

```text
/admin/*
```

do not authorize based on a raw prefix:

```javascript
// Anti-pattern:
if (!req.originalUrl.startsWith("/admin")) {
  allowGuest();
}
```

because `originalUrl` and route resolution can have different parser semantics; additionally, query suffixes or method/path rewriting can affect it.

Better approach:

1. Let the router own path parsing.
2. Build authorization middleware based on the **actually matched route handler/resource/action**, not raw URI prefixes.
3. Reject ambiguous encoded dots/slashes if the product does not need them.
4. Keep raw-target for auditing per policy, but do not treat raw-target as permission authority.
5. Test end-to-end through the actual proxy/router in use.

## 32. Filesystem Path Canonicalization: A Different Problem from URLs

A filesystem path:

```text
/var/app/templates/report.html
```

is not a URL path:

```text
https://example.test/files/report.html
```

Differences:

- Filesystem separators differ between POSIX and Windows.
- Relative/absolute paths depend on working directory and root.
- Symlinks, mount points, and junctions can change the actual object opened.
- Case sensitivity can differ by filesystem/volume.
- Windows drive letters/UNC paths have their own grammar.
- Filenames can contain Unicode normalization variants.
- A URL path component percent-decoded into `/` can alter segment counts before mapping to the filesystem.

**Do not apply a URL decoder to a filesystem path** just because input contains `%2F`. Conversely, `path.normalize` is not URL canonicalization.

## 33. Path Traversal: Normalize Then Check Containment

A **bad** design:

```python
from pathlib import Path

ROOT = Path("/srv/public")

def get_file_unsafe(user_path):
    if ".." in user_path:
        raise ValueError("Traversal")
    return (ROOT / user_path).read_bytes()
```

Merely searching for the substring `..` can miss platform-specific behaviors, symlinks, and many path structures, while falsely rejecting valid filenames containing two dots.

Better solution when an application **must** accept a relative path:

1. Validate input path grammar/schema per contract.
2. Reject absolute paths and unsupported separators/prefixes.
3. Resolve/canonicalize according to filesystem semantics.
4. Check containment via an API comparing **path components**, not string prefixes.
5. Define policies for symlinks, file types, and races/TOCTOU.
6. Authorize the exact selected resource/object.
7. Prefer opening files with handle-relative APIs if an attacker can modify the filesystem.

**Best practice remains accepting a resource ID**, mapping that ID to a server-owned storage key/path, rather than accepting arbitrary user paths.

## 34. Python `Path.resolve` and Containment: Example with Limitations

In a system that only opens **existing** files, with a server-managed template/storage root:

```python
from pathlib import Path

ROOT = Path("/srv/app/public-docs").resolve(strict=True)

class ForbiddenPath(ValueError):
    pass

def locate_public_file(user_relative: str) -> Path:
    if not isinstance(user_relative, str):
        raise ForbiddenPath("Invalid path type")

    if not (1 <= len(user_relative) <= 240):
        raise ForbiddenPath("Invalid path length")

    relative = Path(user_relative)

    if relative.is_absolute():
        raise ForbiddenPath("Absolute paths not allowed")

    target = (ROOT / relative).resolve(strict=True)

    try:
        target.relative_to(ROOT)
    except ValueError as exc:
        raise ForbiddenPath("Outside allowed root") from exc

    if not target.is_file():
        raise ForbiddenPath("Not a regular file")

    return target
```

**Important security limitations:**

- This code assumes a POSIX environment or a matching platform path policy.
- `resolve(strict=True)` handles existence/symlinks at **check time**, but **does not prevent TOCTOU** if the target is modified before `open()`.
- `relative_to` checks the relationship of **path components**, not string prefixes.
- If users can write to root/subdirs/symlinks, atomic/handle-relative opening or separating trusted directories is needed to prevent races.
- `target.is_file()` is another separate check and can also race.
- There is no user/tenant authorization in the example; it only illustrates path containment.
- On Windows, consider drives, UNC, device paths, reserved names, and separators.
- Passing complex segments from users may be unnecessary if the product uses resource IDs.

**Do not claim `Path.resolve()` makes opening files completely safe inside a directory an attacker can modify.**

## 35. Symlinks and TOCTOU: Use the Same Checked Resource

Scenario:

```text
t0:  /srv/docs/report -> /srv/docs/allowed.txt
     validator resolves + containment PASSES

t1:  attacker swaps symlink (if permitted)

t2:  application open("/srv/docs/report")
     actual file may differ from what was checked
```

This is a **time-of-check/time-of-use race**.

Stronger defenses depend on OS/filesystem:

- Do not grant users permission to modify symlinks/files in template roots.
- Use file descriptors/dirfd and handle-relative operations.
- On Linux, consider `openat2` with resolution flags such as `RESOLVE_BENEATH` or `RESOLVE_IN_ROOT` combined with symlink policy where appropriate; verify kernel/API semantics.
- Use `O_NOFOLLOW`/`openat` per specific requirements; `O_NOFOLLOW` alone does not guarantee all intermediate symlinks are handled properly.
- Operate on the **already-approved open file handle** rather than validating a path and reopening by string.
- Separate upload namespaces from trusted templates/config.
- Use least-privilege OS users/permissions and sandboxing.

**Canonicalization is necessary for containment checks, but file identity and race prevention are separate steps.**

## 36. Windows Paths: Do Not Mechanically Apply POSIX Rules

Windows-specific structures:

```text
C:\data\reports\file.txt
\\server\share\file.txt
C:relative-to-drive
name.txt:alternate_stream
\\?\C:\data\...
```

Requires review:

- Drive-relative vs. absolute.
- UNC shares.
- Backslash separators.
- Reserved device names in certain API/path contexts.
- Trailing dots/spaces and normalization by Windows APIs/filesystems.
- Alternate Data Streams when supported by the sink.
- Case sensitivity per directory/volume.
- Junctions/reparse points and symlink behavior.
- Filename normalization/Unicode.

`pathlib.Path` uses the semantics of **the running OS**. If you validate paths for a Windows server while testing on Linux, a raw string containing `\` may be handled differently.

**Cross-platform validation code needs tests on the actual target platform** or should restrict the format to a portable resource ID without separators.

## 37. Archive Extraction: Path Normalization Must Occur Inside the Extractor Itself

ZIP/TAR entries have names like:

```text
docs/report.txt
../outside.txt
/absolute/path
nested/../../outside.txt
```

An extractor may handle Windows/POSIX separators differently. Avoid:

```text
Validate ZIP entry name as raw text
     |
     v
Extraction library normalizes/resolves differently
     |
     v
Writes file outside root
```

Defenses:

- Reject absolute paths, dot segments, and unsupported separators after parsing entry grammar.
- Canonicalize destination and verify containment using filesystem semantics.
- Disallow symlinks/hardlinks pointing outside arbitrarily.
- Cap file count, extracted bytes, and total size; block archive bombs.
- Do not overwrite configs or privileged files.
- Use an extractor API that supports safe paths and test the library's own behavior.
- Apply OS-level sandboxes/permissions and file-handle defenses where needed.

**Path traversal and decompression resource exhaustion are two independent risks; both must be controlled.**

## 38. File Uploads: Original Filenames Should Only Be Metadata

An uploaded file can carry:

```text
originalFilename = "../../templates/admin.html"
```

Even if the system normalizes the filename, **never use it as a storage path or template lookup**.

Design:

```text
Upload bytes
     |
     v
Server generates object ID/key
     |
     v
Store under approved storage namespace
     |
     v
Original filename saved as display metadata
     |
     v
Filename output encoded by context:
  HTML text / Content-Disposition / logs
```

Protections needed:

- Storage path never comes from the raw filename.
- Display name has a type/length/control-character policy.
- Extension/MIME does not determine execution rights or trusted content.
- Downloads use document ID and authorization.
- `Content-Disposition` uses a dedicated header serializer.
- HTML filename display uses HTML text encoding, not `innerHTML`.

**Canonicalizing a filename does not make it a trusted template source, OS command, or file path.**

## 39. Canonicalization and Resource Names in the Database

A request carries an identifier `username`, `email`, `tenantKey`, or `orderNumber`. If the application normalizes before lookup while the DB unique index compares differently, it can cause:

- Account/tenant collisions.
- Duplicate resources with seemingly identical names.
- Login/authorization pointing to the wrong object.
- Inconsistent cache keys.
- Divergent identification rules across services.
- Security policies behaving differently between write and read paths.

Solution:

1. Define a **canonical identity key** at the domain level.
2. Use it uniformly for create, lookup, update, auth, cache, and audit.
3. Place a uniqueness constraint compatible with the key.
4. Keep the original display name if required by the product, separate from the identity key.
5. Version/migrate the algorithm rather than silently changing it in production.
6. Test collisions and legacy records.
7. Never use canonicalization to skip **SQL parameter binding** or **row-level authorization**.

**Validate identity format, canonicalize per policy, then authorize the actual database resource** — do not authorize raw text and use a different canonical text.

## 40. SQL Injection Is Not Cured by Normalizing Input

A developer tries to prevent SQL injection by doing:

```text
trim(input)
lowercase(input)
replace("'","")
normalize_unicode(input)
```

This is not a mechanism separating data from SQL syntax. It can destroy legitimate content, fails to block all SQL grammar, and is bypassed across different encodings/collations.

Right defense:

```python
cursor.execute(
    "SELECT id FROM users WHERE canonical_username = %s",
    (canonical_username,)
)
```

Assumes a DB-API driver using `%s` placeholders; follow the placeholder syntax of the actual driver. Query data always goes through **bind parameters**, never string concatenation.

If the user chooses a **sort column**, use a server-owned allowlist of identifier fragments; parameterizing values does not mean SQL identifiers can also be bound.

**Canonicalization serves identity matching; parameterization serves grammar isolation.** The two tasks are independent.

## 41. NoSQL Query Objects: Canonicalization Does Not Permit Operator Keys

Example client sends:

```json
{
  "filter": {
    "status": "open"
  }
}
```

Risk arises if the application lets a raw nested structure become a NoSQL query:

```javascript
// Anti-pattern:
collection.find(req.body.filter);
```

A Unicode-normalized value does not make a query object safe if keys or operators remain caller-controlled.

Solution:

- Strict JSON schema for a typed DSL such as `status` enum, `minPrice` number.
- Reject unexpected nested keys/`$` operators.
- Build the database query structure **on the server**, no raw pass-through.
- Authorize tenant/resource scope.
- Limit query complexity/result size.
- Audit log when appropriate.

**Canonicalize before validate** does not replace schema validation of **JSON structure**, especially when object keys carry query-command semantics.

## 42. HTML Entity Decoding: Meaningful Only Inside an HTML Parser

Example:

```text
&lt;div&gt;
```

In an HTML text context, the browser may display `<div>`. In a JSON string or HTTP header, `&lt;` is simply ordinary characters unless a layer actually performs HTML entity decoding.

Do not have a function:

```python
# Anti-pattern if applied to all API strings:
cleaned = html.unescape(user_input)
```

and then validate and pass it into SQL/file paths/URLs, because the application just introduced a transformation **not part of the protocol**.

For HTML:

- If there is valid HTML/rich content source, use an allowlist-based HTML sanitizer and appropriate DOM parser.
- For plain text, keep data intact and **output-encode** at render time.
- For JSON responses, JSON-serialize; do not HTML-entity decode all strings.
- If the client will put text into `innerHTML`, that is the wrong sink for plain text; use `textContent`.

**Only decode HTML entities when processing an HTML representation per contract**; do not treat entity decoding as input validation.

## 43. XSS: Input Canonicalization and Output Encoding Are Two Layers

A string can flow through:

```text
HTTP body JSON
  -> JSON parser converts \u003c to <
  -> schema validation sees string
  -> DB saves text
  -> HTML template renders text
  -> browser HTML parser
```

If user text contains `<`, the JSON parser decoding it is normal JSON grammar behavior. That **does not make the string dangerous at storage time**.

Risk arises if the HTML renderer inserts the text into HTML source without context-appropriate encoding.

Example:

```javascript
labelElement.textContent = userText; // Text, not HTML

// Avoid for plain untrusted text:
labelElement.innerHTML = userText;
```

**Do not use an XSS keyword blacklist on input to replace output encoding.** Characters can be benign in one context yet become syntax in another.

## 44. JSON `\uXXXX` Is JSON Escaping, Not Unicode Normalization

Example JSON source:

```json
{"title":"\u003csection\u003e"}
```

After `JSON.parse`, the `title` value holds the corresponding `<`, `>` characters. The JSON parser performed grammar-level decoding; that is not an "XSS bypass" in itself.

If code runs:

```javascript
const parsed = JSON.parse(jsonText);
const title = parsed.title;
```

then `title` requires semantic validation per field rules. If output to HTML, HTML encoding or `textContent` is required.

**Do not run another pseudo-parser over `\uXXXX` strings when they are already decoded data**, and do not parse arbitrary strings as JavaScript source.

All "normalize before validate" must occur **per the actual format parser**, not by searching every field for escape syntax and transforming it as if it were code.

## 45. Base64, Compression, and Nested Encodings

An API may have a field:

```json
{
  "attachmentBase64": "..."
}
```

If the contract requires Base64, there is an additional boundary:

```text
JSON text bytes
  -> JSON parse
  -> Base64 lexical validation
  -> Base64 decode
  -> decoded bytes size/magic/policy
  -> file parser / isolated storage
```

Requirements:

- Max body bytes and max Base64 text length **before decoding**.
- Base64 syntax/variant/padding policy.
- Max decoded bytes **after decoding**.
- File content parser limits/sandbox if content is untrusted.
- Never allow raw bytes to become template/source/command.
- If compressed too, max decompressed bytes.
- Dedicated output encoding if data is displayed.

**Base64 validity does not prove safety of decoded content**. Canonicalization and validation repeat per **explicit format layer**, not via encoding-guessing heuristics.

## 46. Canonicalization and Systems with Digital Signatures/MACs

A dangerous bug is altering bytes **after verifying a signature** yet **before executing the action**, or verifying on a different representation than what business logic uses.

Example:

```text
Client sends signed request bytes
         |
         v
Verifier checks MAC over RAW bytes
         |
         v
Application unexpectedly normalizes body/URL
         |
         v
Business action uses changed meaning
```

There is no universal rule "always normalize before signature." You must follow the **actual protocol's signing specification**:

- If the protocol signs raw payload bytes, verify raw bytes intact.
- If the protocol signs a **canonical request** (e.g., method/path/query/headers normalized by a specific algorithm), canonicalize using **the exact signing algorithm** before verification.
- After verification, do not reinterpret the request under different semantics from what was signed/authorized.
- Keep method, path, headers, body, and encoding metadata within the signature's scope.
- Reject ambiguous representations where verifier and consumer disagree.
- Enforce clocks/nonces/idempotency/replay per protocol.
- Do not arbitrarily canonicalize via `lowercase`, sorting JSON keys, or stripping whitespace when the protocol does not specify it.

**Signature verification must protect the exact message semantics used**, not a byte string discarded after verification.

## 47. Cache Keys and Canonical Request Routing

A CDN/cache and backend might generate keys from different forms:

```text
Cache key = raw request URL
Backend route = decoded / normalized URL
```

If the cache distinguishes two raw URLs while the backend treats them as the same resource, duplicate cache entries or cache bypasses can occur. If the cache merges two URLs while the backend authorizes/interprets them differently, **cache poisoning / cross-user data exposure** can occur depending on configuration.

Defenses:

1. Define a canonical request key policy.
2. Align normalized path/query handling between cache and origin.
3. Partition cache keys by authorization/tenant when responses are private.
4. Never cache sensitive responses under a public key.
5. Reject ambiguous encodings and duplicate query parameter semantics when needed.
6. Test varied encodings/cases/ports/path changes end-to-end.
7. Maintain `Vary` header/key policies based on data dependencies.
8. Do not trust a normalized URL string as user authorization.

**Cache canonicalization is a security boundary whenever the cache holds content with differing permissions.**

## 48. Duplicate Query Parameters and Parser Mismatches

A URL may contain:

```text
?role=user&role=admin
```

Framework A may take the first value, B the last value, C an array. If the gateway authorizes using A while the backend acts on B, that is **HTTP parameter pollution / interpretation mismatch**.

Do not solve this with Unicode normalization or repeated percent decoding.

Instead:

- Define which fields are allowed to repeat.
- Reject duplicates for **security-critical scalar parameters** (user/role/tenant/action).
- Use parsers/query APIs with explicit semantics.
- Ensure gateway and backend share the same contract.
- If arrays are allowed, validate each element and total size.
- Do not build cache keys differently from backend parameter interpretation.
- Test percent-encoded key names too (e.g., distinct raw names that decode to the same key).

**Canonicalize parameter names per query grammar before checking duplicates/allowlists**, while rejecting malformed/ambiguous syntax early and never re-decoding after decisions.

## 49. HTTP Headers: Canonicalization and Duplicate Names

HTTP header names are largely ASCII case-insensitive, yet raw header parsing, duplicate field folding, and proxy transformations have their own semantics.

Example:

```text
X-Client-Role: viewer
x-client-role: admin
```

If a system trusts a client header to determine permissions, that is a **trust boundary** error even before canonicalization.

Defenses:

- Permissions come from authentication/session/verified identity, not arbitrary forwarded headers.
- If trusting `X-Forwarded-For` or auth headers from a proxy, trust them only from a **trusted proxy** and strip/overwrite headers from the Internet.
- Header names must be parsed by an HTTP library, not an ad hoc case-sensitive map.
- Duplicate/combined header semantics follow RFCs and field-specific policies.
- Reject control characters/CRLF in values.
- When emitting response headers, use structured header APIs, not raw concatenation.
- When signing HTTP messages, canonicalize according to the official **signature profile**.

**Header case normalization does not turn a user-supplied header into a trusted source.**

## 50. Case-Sensitive Content and Identifiers

Not every field should have its case changed:

| Type | Suggested policy |
|---|---|
| Internal ASCII document ID | Exact grammar; can be case-sensitive |
| URL scheme/host | Case-insensitive per URL/DNS rules |
| URL path | Can be case-sensitive; depends on backend/server |
| Email domain | Domain case semantics per DNS/IDNA |
| Email local part | Do not globally lowercase arbitrarily |
| Username | Depends on identity policy and DB uniqueness |
| Password | Do not automatically lowercase or trim |
| Cryptographic token | Usually exact bytes/string |
| Object storage key | Semantics per provider and namespace |
| SQL quoted identifier | Per SQL dialect/case rules |
| Display name/title | Preserve verbatim when needed |

**A blanket `toLowerCase()` step can cause authorization bugs or data loss**. Choose canonicalization by field type and documented business contract.

## 51. Do Not Automatically Strip All Whitespace, Punctuation, and Dots

Operations like:

```text
trim all strings
remove all dots
collapse slashes
lowercase everything
strip non-ASCII
replace backslashes
```

are not a general security policy.

Examples:

- Whitespace can be a valid part of a password or display name.
- Dots are meaningful in filenames, emails, and domains.
- Slashes are separators in URL paths yet can be data in text fields.
- Backslashes are Windows path separators and JSON escape introducers in other contexts.
- Non-ASCII letters are valid data in Vietnamese and many other languages.
- Many URL normalization rules can alter route/resource semantics.

If the business needs to trim/normalize a field, explicitly document **what it is allowed to transform** and test normal data, Unicode, and edge cases.

## 52. Canonicalize Then Reuse Raw Input: A Very Common Bug

An anti-pattern:

```python
canonical = canonical_username(raw)
validate_user_key(canonical)

# Wrong: lookup uses raw value different from the validated representation.
account = repository.find_by_username(raw)
```

Solution:

```python
canonical = canonical_username(raw)
validate_user_key(canonical)

account = repository.find_by_username(canonical)
```

Additional requirements:

- Database lookup must use the same identity-key semantics.
- Authorization applies to the **resolved account**, not merely the user string.
- If canonicalization creates collisions, there must be a uniqueness policy.
- If the application stores/displays the raw form separately, do not use it for identity lookup.
- Do not re-parse/re-normalize after the check in a downstream layer.

**Validation is meaningful only when the consumer uses the same canonical representation or the same resolved object that validation relied on.**

## 53. Normalize in One Service, Use Raw in Another

In a multi-service system:

```text
Gateway validates canonical query
          |
          v
Message queue stores raw request
          |
          v
Worker decodes differently
          |
          v
Database query uses new semantics
```

An event that passed through the gateway is not automatically trustworthy to the worker if:

- The worker receives the raw non-canonical version.
- The gateway validates a string while the worker uses a different nested object.
- Schema/normalization versions differ.
- External producers can publish directly to the queue.
- Old stored data is read by new code.
- One service uses NFKC while another uses NFC.
- The worker re-decodes percent escapes, HTML entities, or Base64 outside the protocol.

Defenses:

1. Events have typed schemas/versions and provenance.
2. Producers send **canonical business fields** separate from raw metadata kept for audit.
3. Consumers revalidate at the trust boundary and use the exact representation.
4. Do not make permission decisions from untrusted event claims.
5. Sync/migrate normalization policies.
6. Write regression tests for gateway→queue→worker→sink.
7. Do not mutate or re-parse raw fields after authorization.

**Second-order injection can happen when stored data enters a new interpreter with different rules than at ingest time.**

## 54. Output Encoding Must Match the Sink, Even When Input Is Canonicalized

A username that passed Unicode NFC, type validation, and authorization can still contain characters meaningful to HTML or JavaScript.

```text
Input username
     |
     v
NFC + username policy
     |
     v
DB parameterized lookup
     |
     v
Username value
     |
     +--> HTML text       -> HTML text encoding
     +--> HTML attribute  -> HTML attribute encoding
     +--> JSON response   -> JSON serialization
     +--> URL component   -> URL component encoding
     +--> Audit log       -> structured logging
```

**Never say:** "Input was already normalized so output doesn't need encoding." Those two mechanisms address two different boundaries.

Template example:

```jinja2
<p>Username: {{ username }}</p>
```

with HTML-text autoescaping keeps `username` as text. If outputting into `href`, you must also check URL destination/route policy and attribute encoding. If outputting into `<script>`, account for the HTML parser before the JavaScript/JSON parser.

**Canonicalization belongs to input meaning and identity; output encoding belongs to the receiving parser.**

## 55. Canonicalization and Template Injection/SSTI

A template engine compiles **template source** and renders **context data**. A Unicode-normalized string still must never become arbitrary template source.

Wrong direction:

```python
# Anti-pattern if template_source is provided by user/user-editable DB.
template_source = "Hello " + user_text
template = jinja_env.from_string(template_source)
output = template.render()
```

Better approach:

```python
# Source is an application-controlled constant:
template = jinja_env.from_string("Hello {{ name }}")
output = template.render(name=user_text)
```

Here `user_text` remains data in context. For HTML templates, environment autoescaping must be configured according to output format.

**NFC does not prevent SSTI**; **data/source separation** is the root defense. Likewise, URL-decoding before validation does not protect if data is concatenated into SQL/LDAP/XPath expression source.

## 56. Command-Line Arguments: Normalizing Strings Does Not Block Option Injection

An application invokes a CLI to process a file:

```text
command /usr/bin/tool [flags] [operand]
```

If a user can influence `operand` and it starts with `-`, a CLI may treat it as an option. Unicode normalization or `path.resolve` does not automatically eliminate **argument injection**.

Defenses:

- Do not use shell string concatenation for untrusted values.
- Use a fixed executable + argument array.
- Enforce an operand-specific allowlist/resource ID.
- If supported by the CLI, use `--` to end options; verify the specific tool's semantics.
- Disallow arbitrary user-supplied flags.
- Enforce OS permissions, bounded outputs/timeouts.
- If passing paths, handle filesystem confinement separately.

Python example:

```python
import subprocess

subprocess.run(
    ["/usr/bin/tool", "--", approved_file_path],
    check=True,
    timeout=10
)
```

`approved_file_path` must be generated/authorized by policy beforehand, not merely a `normalize`d raw path. `/usr/bin/tool` is an illustrative name; do not assume every CLI supports `--` or behaves identically regarding options.

## 57. LDAP/XPath Query Values: Use Appropriate Builders/Bindings

A group name input may contain parentheses, asterisks, slashes, or quotes. Unicode canonicalization does not automatically make that string safe in query grammars.

- For LDAP filters, escape according to RFC/LDAP filter value grammar or use an appropriate builder API.
- For XPath/XQuery, use variable binding or query APIs supporting parameters/typed expressions.
- If an identifier/name selects query structure, use an **allowlist** instead of passing a raw field as an expression.
- Check authorization after the query resolves the resource.
- Do not reuse JSON/HTML escaping for LDAP/XPath.
- Do not design custom "filter special characters" as a complete solution.

**Canonicalization determines whether strings mean the same thing under field policy; query binding determines whether a string is interpreted as syntax or merely data.**

## 58. CRLF and Header Injection: Do Not Unescape Arbitrarily

A filename field used for a download header:

```text
Content-Disposition: attachment; filename*=...
```

If code decodes percent escapes or `\r\n` at the wrong layer and concatenates raw strings into an HTTP header, it can cause header/response splitting or log injection depending on the server.

Better approach:

- Original filename is metadata without authority to define headers.
- Reject control characters and enforce length limits per filename policy.
- Use the framework's header serializer, supporting Unicode `filename*` per RFC/contract.
- Do not invoke URL/HTML decoders multiple times on the filename.
- Use resource IDs to select the file to download.
- Apply appropriate MIME, `Content-Disposition`, and CORS/cache policies.
- Log fields using a structured serializer, not raw newline-bearing strings.

**Header encoding, URL percent encoding, and Unicode normalization are not interchangeable.**

## 59. Canonical Input Keys in Auditing and Observability

When investigating parser mismatches, you sometimes need to know:

- The representation the edge actually received.
- The representation after router parsing.
- The canonical identity key used for DB lookup.
- The validation/authorization decision.
- The actual resource ID resolved.
- The code/config version for the normalization policy.

However, do not log unbounded raw input. An audit event might look like:

```json
{
  "requestId": "opaque-server-id",
  "routeId": "document.detail",
  "decodePolicyVersion": "v2",
  "canonicalId": "DOC-42",
  "decision": "allow",
  "resourceType": "document",
  "source": "server-validated"
}
```

For sensitive values, use tokens/hashes/scoped IDs per policy. Never turn raw URLs/filenames into unbounded metric labels.

**The goal of logging is to prove parser stages interpreted consistently**, not to create a warehouse of untrusted input that can cause log injection/PII exposure.

## 60. Testable Invariants

A sound canonicalization design can assert properties like:

1. **Idempotence (if defined by algorithm):** `C(C(x)) = C(x)` for valid canonical values.
2. **Equivalence:** If the domain defines two representations as equivalent, their canonical keys are equal.
3. **No unsafe widening:** Grammatically invalid input must never silently become another higher-privileged resource.
4. **Round-trip contract:** Encoder/decoder under the same protocol preserve values.
5. **Validation/use consistency:** Consumers use the validated canonical value/handle.
6. **Authorization consistency:** Two forms of the same canonical resource yield the same permission result.
7. **Resource bound:** Canonicalization does not cause unbounded CPU/RAM/bytes.
8. **Stable versioning:** Algorithm changes include migrations for identities/caches/signatures.
9. **Error semantics:** Invalid wire encodings are rejected, not turned into replacements/collisions outside policy.
10. **No later reinterpretation:** No secondary parser introduces new meaning after authorization.

**Not every decode operation is idempotent**. For instance, percent decoding does not satisfy `D(D(x))=D(x)` for many strings; that is precisely why you must not "decode until stable."

## 61. Summary Test Matrix by Context

| Input or scenario | Boundary | Expectation |
|---|---|---|
| `DOC-42` | Route ID | Accepted per grammar |
| `DOC-42/extra` | Route/segment | Rejected because no longer a single ID |
| `DOC-%2Fsecret` | Percent + ID | Rejected after decode |
| `DOC-%252Fsecret` | Double-decode trap | Do not decode further to produce slash |
| `%ZZ` | Raw percent grammar | Reject malformed escape |
| Invalid UTF-8 bytes | Charset decode | Strict reject |
| `C%2B%2B` in query | Form decoding | Becomes `C++` |
| `C++` in form query | Form decoding | Becomes `C  ` per contract |
| Composed/decomposed `é` | Unicode NFC | Same canonical key if domain allows |
| Compatibility character | Unicode NFKC | Do not silently merge outside policy |
| Mixed-case hostname | URL/DNS | Compare canonical hostname/origin |
| Domain suffix lookalike | Host allowlist | Reject if boundary does not match |
| URL with userinfo | Redirect/fetch | Reject if disallowed by policy |
| Redirect to private IP | SSRF | Reject at network destination |
| `../` in file path | FS containment | Reject outside root |
| Symlink swapped after check | TOCTOU | Handle-based protection/deny |
| Windows UNC/ADS | Platform path policy | Does not slip past POSIX-only validator |
| Original filename with slash | Upload metadata | Does not dictate storage key |
| JSON string containing `\u003c` | JSON parser | Decoded as data, not HTML source |
| HTML text containing `&lt;` | HTML parser | Do not HTML-unescape outside protocol |
| Duplicate query keys | Gateway/backend | Reject or unify semantics |
| Raw header with CRLF | HTTP header policy | Reject; do not concatenate raw |
| Signature over raw bytes | Crypto verifier | Verify exact raw bytes/protocol, no arbitrary normalization |
| Input containing SQL metacharacters | DB query | Bind as value, no syntax concatenation |
| Input is template syntax text | Template render | Bind as data, do not compile |
| Queue record normalized in v1 | Worker v2 | Consistent version/migration/validation |

**Test matrices must bind to the exact running parser/library/platform**; evaluating a text string alone cannot replace integration tests.

## 62. Python pytest: Testing Raw URL Components

With `decode_raw_doc_id_component` from Section 12:

```python
import pytest

@pytest.mark.parametrize("raw,expected", [
    ("DOC-42", "DOC-42"),
    ("DOC-%34%32", "DOC-42")
])
def test_raw_component_accepts_valid_ids(raw, expected):
    assert decode_raw_doc_id_component(raw) == expected

@pytest.mark.parametrize("raw", [
    "",
    "DOC-42/extra",
    "DOC-%2Fsecret",
    "DOC-%5Csecret",
    "DOC-%252Fsecret",
    "DOC-%00",
    "DOC-%ZZ",
    "%2e%2e/DOC-42",
    "DOC-%C3%28",
    "DOC-42?",
    "DOC-42#fragment"
])
def test_raw_component_rejects_ambiguous_ids(raw):
    with pytest.raises(InvalidDocumentId):
        decode_raw_doc_id_component(raw)
```

All fixtures are **small, harmless text** requiring no file/network access.

Note:

- `DOC-%34%32` is accepted because after one pass of percent decoding it becomes `DOC-42`, matching the grammar.
- If the business requires a stricter **canonical wire representation**, even encoded ASCII characters can be rejected to reduce aliases; that is a separate policy and must be tested separately.
- Never pass the result into `urllib.parse.unquote` again afterward.
- If the handler receives an already-decoded param, test logic matching the handler rather than calling the raw decoder twice.

## 63. Property-Based Tests for Idempotence and Collisions

Given `canonical_username`:

```python
def test_nfc_normalization_equivalence():
    composed = "\u00e9"
    decomposed = "e\u0301"

    assert canonical_username(composed) == \
           canonical_username(decomposed)
```

However, in the function from Section 20, `is_alnum` runs **after NFC**; both representations become `é` and are valid. This test matches the scope of the example.

If using property-based tools, generate only:

- Unicode code points within supported character tables.
- Strings with valid combining marks.
- Strings near length limits.
- NFC/NFD variants for the same value.
- Invalid control characters and separators.
- Bounded empty/very long strings.
- Collision cases against DB collation.

Properties:

```text
for every accepted input x:
  let c = Canonicalize(x)
  Validate(c) == allow
  Lookup uses c
  Canonicalize(c) == c  (if defined for canonical values)

for every denied input:
  no protected resource access occurs
  no second decoding occurs
  no unexpected filesystem or network target is used
```

**Do not assert idempotence for percent decoders**; `%252F` is a counterexample. Test defined semantic canonicalization rather than forcing "nice properties" onto every transformation.

## 64. JavaScript Tests: URL Origin Policy

Node.js example:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("exact approved HTTPS origin", () => {
  const url = parseAllowedUrl(
    "https://media.example.test/file/42"
  );

  assert.equal(
    url.origin,
    "https://media.example.test"
  );
});

test("reject different hosts and protocols", () => {
  const rejected = [
    "http://media.example.test/file",
    "https://media.example.test.attacker.test/",
    "https://evil-media.example.test/",
    "https://media.example.test:8443/",
    "https://user:pass@media.example.test/"
  ];

  for (const candidate of rejected) {
    assert.throws(() => parseAllowedUrl(candidate));
  }
});
```

These tests only prove **origin validation**, not SSRF prevention if the server fetches the URL. Sandbox integration tests for network policy/DNS/redirects are needed, without accessing real internal IPs or cloud metadata endpoints when testing on shared hosts.

If the product allows subdomains/ports, design and test an explicit allowlist instead of relaxing to `includes`.

## 65. Integration Tests: Real Proxy and Router

A unit test on `decodeURIComponent` reveals nothing about how the reverse proxy/WAF/router behaves.

Test end-to-end in an authorized staging environment:

1. Request URLs with lowercase/uppercase percent hex.
2. Encoded slash `%2F` and backslash `%5C` inside segments.
3. Double-encoded percent `%252F`.
4. Raw/encoded dot segments.
5. Repeated slashes and percent-encoded unreserved characters.
6. Malformed percent triplets.
7. Invalid UTF-8 octets.
8. Query parameter duplicates and `+`/`%2B`.
9. Mixed-case/Unicode hostnames if supported by policy.
10. Redirect location normalization.
11. Cache key variants for private resources.
12. Authorization of the resource after router resolution.

**Assertions must inspect the exact resource ID, route handler, auth decision, and sink path** — not just status 200/403. A test returning 404 does not explain which layer rejected; to prove no double-decoding occurs, instrument the router/handler in a controlled manner.

## 66. Filesystem Tests: Use a Sandbox and Dummy Files

If supporting relative file paths is unavoidable, create a **temporary test root** with harmless fixtures:

```text
temp/
  public/
    report.txt
    nested/hello.txt
  private/
    marker.txt
```

Verify:

- `public/report.txt` is valid (per root policy).
- `../private/marker.txt` is rejected.
- Absolute paths outside root are rejected.
- Prefix matching root name without sharing path components is not allowed through.
- Symlinks inside `public` pointing to `private` are rejected per policy.
- Broken symlinks or missing files return controlled errors.
- Control characters/overlong inputs are rejected.
- On Windows, UNC/drive-relative/ADS/reparse points behave per platform policy.
- On POSIX, symlink races are mitigated by design/handle-based APIs if attackers can modify links.

**Do not use real secret files to test traversal**. Testing containment on dummy markers suffices to prove files outside the permitted namespace are not opened.

## 67. Testing Signatures, Caches, and Second-Order Use

Some security regressions cannot be observed inside a single request handler:

| Workflow | Risk | Key test |
|---|---|---|
| Signed webhook | Verified raw yet processed normalized with altered meaning | Verifier/action use identical semantics |
| API gateway→backend | Different decoding/normalization | Same route/action/resource ID |
| CDN cache→origin | Raw vs. canonical cache key mismatch | No cross-user/tenant content |
| HTTP→queue→worker | Worker decodes again | Field schema/version and lookup consistency |
| Upload→DB→download | Filename becomes path/header syntax | Server-owned storage key, header encoding |
| Signup→login | NFC/case collision | Unique canonical identity key |
| Redirect→HTTP client | Redirects to private destination | Revalidate every hop/address |
| SSR/HTML render | JSON/Unicode data becomes HTML syntax | Context-appropriate output encoding |
| External URL import | DNS rebinding after validation | Address-to-connection consistency |
| Batch archive import | Entry path/size policy shifts after extract | Confinement + aggregate quotas |

**Regression suites should run whenever upgrading frameworks/routers/proxies/parsers/database collations**, since canonicalization semantics can shift even when application validation code does not change.

## 68. Error Handling: Reject Explicitly, Do Not "Auto-Fix" Ambiguously

When encountering malformed encodings:

- Invalid UTF-8.
- Malformed percent triplets.
- Absolute paths violating policy.
- Unsupported URL schemes.
- Duplicate security-critical query keys.
- Invalid Unicode/identifier grammar.
- Paths outside the authorized root.
- Multiple encoded representations outside the contract.

A reasonable error response:

```json
{
  "error": {
    "code": "INVALID_INPUT_REPRESENTATION",
    "message": "Value is not in a supported format.",
    "requestId": "opaque-server-id"
  }
}
```

Never disclose absolute filesystem paths, internal normalization algorithm versions, stack traces, or secret URLs to clients. Internal logs may record event codes/route stages for authorized debugging.

**Do not auto-correct invalid input into an "approximate" value** when used for identity, authentication, or authorization. Transformations such as Unicode replacement, path cleaning, or stripping separators can unintentionally merge two resource IDs into one.

## 69. Safely Logging Raw and Canonical Representations

Sometimes for debugging, teams want to log:

```text
raw_identifier
canonical_identifier
path_after_router
resolved_resource
authorization_decision
```

This is useful, but requires:

- Bounded lengths and control-character-safe serializers.
- Redaction/pseudonymization per PII/secret policy.
- Never logging raw passwords, tokens, or signed secret content.
- Never placing raw URLs or usernames into high-cardinality metric labels.
- Never performing another expensive decode/normalize pass solely for logging.
- Trusted identifiers with explicit source/provenance, not taken from arbitrary headers.
- Event timestamps, service/version, and source stage when investigating parser discrepancies.
- Independent retention and access controls.

**Logs are not an injection-immune sink**. Raw newline/control characters can cause log forging or unsafe HTML dashboard rendering if unstructured.

## 70. Case Study: Document Download Endpoint and Encoded Slash

### 70.1. Context

A service exposes the route:

```text
GET /download/{documentId}
```

Document IDs follow the format `DOC-42`. However, the gateway inspects the raw request path; the framework decodes percent escapes, and then the handler calls `decodeURIComponent` a second time.

The application then concatenates `documentId` into a storage path:

```text
"/srv/documents/" + documentId
```

Thus there are **three independent flaws**:

1. Double decoding alters the ID's structure.
2. Raw path validation and consumer path interpretation diverge.
3. Storage path selection relies on a client-controlled string instead of a server-owned object key.

### 70.2. Conceptual progression

```text
Raw request:       /download/DOC-%252Fsecret
       |
       v
Gateway:           raw path looks like a single segment
       |
       v
Framework decode:  DOC-%2Fsecret
       |
       v
Handler re-decode: DOC-/secret
       |
       v
Storage join:      path structure is altered
```

This is a **logical illustration**, not an assertion that any specific framework or proxy always handles the example string in this exact manner.

### 70.3. Alternative design

```text
Trusted router parsing contract
       |
       v
Validate decoded documentId against ^DOC-[A-Za-z0-9-]{1,32}$
       |
       v
Authenticate & authorize documentId + tenant
       |
       v
DB lookup returns server-owned storageKey
       |
       v
Storage SDK accesses key under fixed namespace
       |
       v
Filename from DB remains display metadata
       |
       v
Download header serializer
```

Do not perform a second percent decode and do not use user IDs as raw filesystem paths.

### 70.4. Regression tests

| Test | Expectation |
|---|---|
| `DOC-42` | Downloads the authorized document |
| `DOC-%34%32` | Accept or reject per canonical wire policy, without unexpectedly changing resource |
| `DOC-%2Fsecret` | Reject |
| `DOC-%252Fsecret` | Reject, do not re-decode |
| `DOC-..` | Reject per ID grammar |
| `DOC-%00` | Reject |
| ID belonging to another tenant | Reject per authz |
| Raw filename containing slash/backslash | Does not affect storage key |
| Response filename containing CRLF | Header serializer rejects/encodes per policy |
| Symlink inside storage root | Cannot be used to escape namespace |
| Cache key variants | Does not mix documents across tenants |
| Proxy/router upgrade | All boundary tests still PASS |

### 70.5. Lesson

**The checked value must be the used value**. Better yet, when resources are access-controlled, use a **server-resolved resource handle/object key** to reduce reliance on path strings passed through multiple decoding layers.

## 71. Case Study: Unicode Usernames and Identity Collisions

### 71.1. Context

An application allows Unicode usernames. Signup stores the raw string, login normalizes to NFC, cache uses lowercase, and database uniqueness uses a different collation.

Consequences can include:

- Two accounts with visually identical usernames.
- Login accesses the wrong account.
- Password reset lookup differs from signup.
- Rate-limit bypass via multiple representations.
- Audit logs fail to group the same identity.
- User lookup and permission cache have different semantics.

### 71.2. Design fix

Choose one **canonical account key** with an explicit algorithm/version, applied uniformly across signup/login/reset/rate-limiting/caching. Separate:

```text
displayName (original/presentation)
identityKey (canonical, unique, versioned)
accountId   (server-owned immutable ID)
```

Authorization and data relationships use `accountId`, not `displayName`. A DB unique constraint guarantees `identityKey` cannot be duplicated. When changing the normalization algorithm, run a collision scan/migration through an approved process.

### 71.3. Tests

- NFC/NFD equivalents.
- Case variants per case policy.
- Visually confusable yet non-Unicode-equivalent characters.
- Invalid/control characters.
- Length before/after normalization.
- Signup/login/reset consistency.
- DB unique index behavior.
- Cache/rate-limit keys.
- Migration conflicts.

**Unicode normalization is an identity decision**, not a "benign" input filter you can turn on for every column.

## 72. Common Misconceptions

### "Canonicalize before validate means decode until no encoded characters remain"

No. Double decoding can introduce new syntax outside the protocol. Each decoding layer must be explicitly defined.

### "Normalized input needs no output encoding"

No. Input canonicalization and output encoding belong to different parsers/sinks.

### "NFC or NFKC blocks XSS"

No. A string can still contain markup or JavaScript syntax in an output context; use HTML escaping and safe DOM APIs.

### "Just checking for `../` on the raw path stops traversal"

No. Path semantics, encoded separators, symlinks, platform differences, and TOCTOU must be evaluated for the filesystem consumer.

### "`Path.resolve` prevents all symlink races"

No. Resolution/checking can occur before open time; use file-handle/OS capabilities when needed.

### "`URL.parse`/URL object automatically prevents SSRF"

No. URL parsing does not verify DNS/IP, redirects, credentials, egress routes, or network-level authorization.

### "Checking that hostname contains the allowed domain is enough"

No. You must compare exact host/origin or intentional subdomain boundaries; substring matching can match other domains.

### "If the API uses HTTPS, redirecting anywhere is safe"

No. Redirects can switch origins/addresses; policy checks are needed for every hop and network connection.

### "One pass of URL decoding is always safe"

No. Encoded delimiters can alter path structure within a single pass; field grammar and router contracts are required.

### "With `Content-Type: application/json`, output injection is impossible"

No. Decoded JSON content can be passed into unsafe HTML/SQL/template/command sinks.

### "Input from DB/queue is always trustworthy"

No. That source can hold older user-supplied data, causing second-order injection.

### "Passwords or tokens need trim/lowercase/NFKC to prevent injection"

No. Preserve the authentication/token contract; query binding prevents SQL injection.

### "All emails should be lowercased and have dots stripped"

No. Domain and local part have different semantics; provider-specific rules are not universal.

### "A valid signature means any subsequent transformation is safe"

No. You must ensure verifier and consumer process identical message semantics.

### "The gateway already validated, so the backend needs no checks"

No. Other entrypoints, parser versions, and service contracts may differ; the backend must still check at its trust boundary.

## 73. Codebase Review Process

1. **Enumerate sources:** HTTP raw path/query/body, forms, JSON, URLs, filenames, user IDs, DB/queue/AI content.
2. **Enumerate consumers/sinks:** router, filesystem, URL client, DB, template, browser, CLI, logs, cache.
3. **Identify representation at each stage:** raw bytes, encoded text, decoded Unicode, canonical key, resolved resource.
4. **Assign an owner to each decoder:** CDN, proxy, router, controller, parser/serializer.
5. **Find repeated decoders:** `decodeURIComponent`, `unquote`, HTML unescape, Base64 decode after validation.
6. **Check malformed encodings:** percent triplets, invalid UTF-8, NUL, controls, separators.
7. **Check Unicode policy:** NFC/NFKC/casefold/IDNA per field; collisions/versioning/DB collation.
8. **Check URL policy:** scheme, exact host/origin, port, userinfo, path segments, DNS/IP, redirects.
9. **Check filesystem policy:** absolute, relative, POSIX/Windows, symlinks, TOCTOU, containment, and permissions.
10. **Check cache routing:** canonical cache keys/tenant partitioning consistent with backend.
11. **Check signature semantics:** raw/canonical bytes per protocol, no further normalization after verification.
12. **Check authz:** on canonical ID or resource handle? Is raw input ever reused?
13. **Check query construction:** SQL bind, NoSQL DSL, LDAP/XPath variable binding, template data/source separation.
14. **Check output encoding:** HTML, JS, URL, CSS, headers, CSV, logs, and JSON contexts.
15. **Check resource limits:** raw/decompressed/decoded bytes, Unicode length, path length, regex, parser time.
16. **Check error semantics:** reject invalid input, no silent replacement/collisions.
17. **Check multi-service boundaries:** schema/protocol versions, queue records, and second-order transformations.
18. **Check integration tests:** real proxy/router/DB/filesystem in controlled staging.
19. **Check observability:** log transformation source/decisions without leaking secrets.
20. **Assign security ownership:** who owns canonicalization policy changes and running migrations when rules change?

**Do not just grep for a `normalize` function**. Draw the **parser chain and authorization decision points** to pinpoint where values change meaning.

## 74. Implementation Checklist: Canonicalize Before Validate

- [ ] Identified which fields need canonicalization and why.
- [ ] Do not apply generic normalization to passwords/tokens/display text.
- [ ] Enforce raw-byte caps and strict wire syntax checks before decoding.
- [ ] Each percent/Base64/JSON/HTML decoding happens only at the protocol-designated stage.
- [ ] No double-decoding of raw URL/path/query parameters.
- [ ] Reject malformed percent encodings and invalid UTF-8 per policy.
- [ ] Encoded slash/backslash/dot segments cannot alter resource scope unexpectedly.
- [ ] URL path/query/form-urlencoded have dedicated parsers/grammars.
- [ ] Gateway/proxy/router/backend agree on a single URL normalization contract.
- [ ] Duplicate query keys and encoded key aliases have explicit policies.
- [ ] Unicode NFC/NFKC chosen per domain identity semantics.
- [ ] Case folding/locale handling and DB uniqueness are aligned.
- [ ] Do not treat Unicode normalization as complete confusable/homograph prevention.
- [ ] Email domain and local part are handled differently per contract.
- [ ] Hostnames are parsed/IDNA-normalized per profile and compared via exact/boundary match.
- [ ] URL allowlists verify scheme, host, port, credentials, and path where required.
- [ ] SSRF controls verify IP/DNS/redirect destinations and the actual connection.
- [ ] Filesystem path containment uses path-component APIs, not string prefixes.
- [ ] Symlink/TOCTOU policies fit attacker write privileges and the OS.
- [ ] Upload filenames are metadata only; storage keys are server-managed.
- [ ] Archive entry paths, sizes, symlinks, and cumulative limits are checked.
- [ ] Canonical identity keys are used consistently for create/lookup/auth/cache.
- [ ] Authorization operates on the resolved resource, not raw path text.
- [ ] Validation and consumer use **the same canonical value or handle**.
- [ ] No re-parsing/re-decoding after an allow decision.
- [ ] SQL/NoSQL/LDAP/XPath queries still use binding/typed structures.
- [ ] Template sources are server-controlled; text is bound as data.
- [ ] HTML/JavaScript/URL/CSV/header outputs have dedicated per-sink encoding.
- [ ] Raw/normalized logging is controlled and does not expose sensitive data.
- [ ] Signed requests are verified against the **exact protocol-defined representation**.
- [ ] Cache keys and origin routing do not mismatch policy/tenant.
- [ ] Background workers and DB/queue consumers revalidate at their boundaries.
- [ ] Property tests exist for equivalence/idempotence where applicable.
- [ ] Negative tests cover `%252F`, `%2F`, invalid percent, Unicode, and duplicate keys.
- [ ] Integration tests traverse actual proxy/router and OS filesystem.
- [ ] Migration/collision testing exists when changing normalization versions.
- [ ] Invalid/ambiguous encoding errors reject before side effects.
- [ ] Decoder/normalizer/validator resource limits are measured against workloads.
- [ ] Rules are documented alongside parser/library/runtime versions.

## 75. Relationship to Other Injection Classes

| Class | Representation that can change after validation | Final defense |
|---|---|---|
| **Path traversal** | URL percent decode → filesystem path separators | Resource IDs, canonical containment, symlink/TOCTOU controls |
| **SSRF/URL injection** | Unicode host/IDNA, redirects, DNS/IP | URL origin/IP policy, network egress restrictions |
| **SQL injection** | Input string → query syntax | Parameterized queries, identifier allowlists |
| **NoSQL injection** | Nested JSON object → query operators | Strict DTO/schema, server-built operators |
| **OS command/argument injection** | Filename/options → shell/argv grammar | No shell concatenation, fixed argv/operand policy |
| **LDAP/XPath injection** | Text → filter/expression language | Grammar-specific binding/escaping |
| **SSTI/template injection** | Data → template source | Trusted template source, data binding |
| **XSS/HTML injection** | JSON/HTML entities → DOM/HTML grammar | Contextual output encoding, safe DOM APIs |
| **CRLF/header injection** | Encoded controls → header lines | Structured headers, reject controls |
| **CSV formula injection** | Text → spreadsheet formula | Formula-safe export policy |
| **Deserialization/XML entity** | Encoded/nested payload → expanded objects/text | Strict decoder limits, disable external resolution |
| **Regex ReDoS** | Canonical text → regex engine | Length/time/engine limits, simple patterns |
| **Prompt injection** | Untrusted document/AI content → instructions | Trust separation, tool action authorization |
| **BOLA/IDOR** | Raw ID → canonical resource identity | Authorize resolved resource/tenant |

**Canonicalization is not a firewall against all injections**. It is the step that clarifies **the actual value each consumer will interpret**, preventing semantic validation and authorization from being misled by differing representations. When a consumer proceeds to interpret data under a new grammar, syntax/data separation and context-appropriate encoding remain necessary.

## 76. Summary

**Canonicalize before validate** means: **do not check one representation and let another parser interpret a different meaning at the point of use**. Identify which parser owns decoding, define a canonical representation per business domain, validate and use **that exact approved value**.

Six takeaways:

1. **Early limits/syntax checks, timely semantic validation.** Raw bytes, formats, and resource budgets may need checking before decoding; semantic equality/allowlists are checked on the canonical value.
2. **Normalize by field and consumer.** URLs, paths, Unicode usernames, DNS hostnames, emails, passwords, and signed payloads do not share one policy.
3. **Never double-decode or normalize arbitrarily.** One decode pass can alter delimiters; multiple passes can turn data into unanticipated syntax.
4. **Carry the exact representation all the way to the sink.** Reuse canonical IDs/typed URLs/resolved resource handles; avoid validating copy A and using raw copy B.
5. **Keep authorization and query construction independent.** Canonicalization does not replace resource permissions, SQL parameter binding, filesystem containment, or network access policies.
6. **Output encoding remains mandatory.** When data flows to HTML/JS/CSS/URL/headers/CSV/logs or another interpreter, apply the controls keeping it as data under the new grammar.

A practical workflow is **bounded raw input → strict protocol parsing → field-specific canonicalization → schema/semantic validation → resource authorization → use the exact same approved representation → sink-specific output encoding → multi-layer regression tests**.

The ultimate goal is not turning every string into a single "clean string," but establishing **provable consistency among the validated data, granted permissions, and actual operations executed**. Then encoded syntax, Unicode aliases, or parser differentials can no longer easily become injection vulnerabilities caused by checking one thing and using another.
