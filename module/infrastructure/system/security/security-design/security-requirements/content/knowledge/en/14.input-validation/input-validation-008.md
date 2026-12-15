# Canonicalization

## 1. Why can the same data have multiple representations?

A system allows users to download reports belonging only to their own tenant. The gateway inspects the received path string, yet the file-download service decodes the string one more time before opening the resource. If two components interpret the same input differently, the security decision at the gateway may no longer match the actual resource accessed.

Similar issues arise when an account name has two visually identical Unicode forms, project codes are compared case-insensitively in the database yet case-sensitively in cache, or a signature-verification service uses a different JSON serialization than the one the sender signed.

**Canonicalization**, or converting to a canonical representation, is the process of selecting a consistent representation for values that a protocol or business domain has defined as equivalent. It enables components to validate, compare, and act on a single meaning of data.

It is not a trick that turns every input into "safe data." Before writing a normalization function, security requirements must answer:

- What type is the data and under which protocol was it decoded?
- Which representations are genuinely considered the same value?
- Which transformations are permitted, and which cases must be rejected?
- Which component owns canonicalization?
- Which value is used for authorization and resource access?
- Do any further transformations happen after the security decision?

In security requirements design, canonicalization adds value when it eliminates ambiguity between **what was checked** and **what is used**.

## 2. Distinguishing operations often lumped together as "normalize"

| Operation | Purpose | Example | What must not be inferred |
|---|---|---|---|
| Decoding | Convert protocol representation to underlying data | Decode percent-encoding in the appropriate URI component | Every string containing `%` needs decoding |
| Parsing | Read data per structure and type | Parse JSON into objects or parse numbers per contract | Successful parse means business validity |
| Canonicalization | Pick a representative for an equivalence class | Case-insensitive ASCII project code stored lowercase | Every field shares the same equivalence rule |
| Validation | Check whether data meets policy | Project code is 3–32 chars and in allowed alphabet | Valid input means the caller is authorized |
| Sanitization | Remove or modify content per separate policy | Strip forbidden HTML elements in rich text | Arbitrary "fixing" of an identifier is allowed |
| Output encoding | Encode data when placing it into an output context | Escape data when rendering in HTML | Can be replaced by Unicode normalization |
| Authorization | Determine which subject may act on which resource | User may read only projects in their tenant | Syntactically valid identifier grants access |

OWASP recommends protocol-level decoding before checking field rules, validating the exact representation actually used, and avoiding re-decoding downstream. Access control, parameterized queries, and output encoding remain separate defense layers. [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html#parse-safely-then-validate)

Normalization should be a scoped decision: "case-insensitive ASCII project code," rather than "trim, lowercase, and URL-decode all input."

## 3. Defining the equivalence relation before choosing an algorithm

Write `x ~ y` if a field's contract treats `x` and `y` as the same value. The normalization function `C` must align with that relation.

Two key properties:

~~~text
If x ~ y then C(x) = C(y).

If C(x) = C(y) then treating x and y as identical
must be permitted by the field's policy.
~~~

The first property prevents a resource from having inconsistent multiple identifiers. The second prevents overly aggressive normalization from merging two values that must remain distinct.

Examples:

- If project codes are case-insensitive, `Team-A` and `team-a` can share a canonical key.
- If filenames on a system are case-sensitive, do not treat `Report.csv` and `report.csv` as identical.
- For money, `10.00` and `10` may have the same numeric value, yet decimal digit count can still carry meaning in the contract.
- For secret token strings, do not auto-trim or change case unless the protocol specifies it.
- For user display names, preserving accents and casing may be a key business requirement, even if a secondary search key handles them differently.

A pure normalization step should typically be idempotent:

~~~text
C(C(x)) = C(x)
~~~

However, an entire protocol-decoding pipeline is not a function to call repeatedly at will. Percent-decoding twice can change meaning; idempotency of a normalization step does not grant permission to re-decode the whole input.

Canonicalization can also be undefined on certain inputs: malformed encoding, ambiguous input, or out-of-domain values must be rejected rather than always "fixed" into some value.

## 4. Safe pipeline and ownership boundaries

General model:

~~~mermaid
flowchart LR
    A[External bytes] --> B[Enforce size limits and framing]
    B --> C[Decode and parse per protocol]
    C --> D[Canonicalize per field profile]
    D --> E[Check syntax and semantics]
    E --> F[Look up and check permissions]
    F --> G[Use the same identified value or resource]
~~~

Each step may carry its own protective checks. For example, size limits must precede the parser, whereas "end date after start date" makes sense only after parsing dates.

A concrete pipeline might be:

~~~text
Bounded HTTP body
    -> strict UTF-8 read
    -> parse JSON per schema
    -> extract projectCode as String
    -> check published input alphabet
    -> normalize code to lowercase
    -> construct CanonicalProjectCode type
    -> look up by tenant and canonical code
    -> check permissions on project
    -> act using the resolved project ID
~~~

Do not force every validation into a single location. There are byte validity checks, pre-transform checks, and canonical-value checks. What is mandatory is that decisions made on transformed data inspect the exact representation used at the end.

Responsibility assignment should be concrete:

| Component | Illustrative responsibility |
|---|---|
| HTTP server or ingress | Bounds requests, enforces route policy and unified URI handling |
| JSON parser | Parses JSON, handles encoding/syntax errors and duplicate-field policy |
| API adapter | Applies normalization profile to the designated fields |
| Domain service | Receives canonicalized types; checks business rules and permissions |
| Repository | Queries using the same canonical key and same tenant |
| Cache | Uses keys consistent with the identifiers used by repository and authorization |

If the framework already decoded route parameters, the domain service must not assume it still holds a raw URI and invoke a decoder again.

"Decode once" should be understood as once for **each encoding layer declared by the protocol**. HTTP framing, JSON escapes, and a value separately defined as Base64 can be legitimate distinct layers. The danger is re-decoding the same layer or auto-detecting and decoding when the contract forbids it.

## 5. Percent-encoding and double decoding

Consider a string in a URI context:

~~~text
%252e%252e%252f
    -- decode percent once  --> %2e%2e%2f
    -- decode percent again --> ../
~~~

If the checker sees only the intermediate representation while the file opener sees the final representation, the validation decision can be bypassed.

Not every endpoint must reject every `%` character. Policy depends on field type:

- ASCII project code without `%`: reject if post-parse value contains `%`.
- Free-form comment text: `%` can be completely valid and must not be decoded arbitrarily.
- User-supplied URI: parse with a URI library and per-component rules.
- Opaque blob: preserve verbatim per the blob's contract.

In RFC 3986, reserved characters carry structural roles. A percent-encoded reserved character cannot be assumed equivalent to its unencoded form, as changing it can alter URI interpretation. [RFC 3986, Sections 2.2 and 6](https://www.rfc-editor.org/rfc/rfc3986.html#section-2.2)

For example, a literal `/` can separate two path segments, whereas `%2F` might be kept inside a segment by one component or decoded into a separator by another. The API must align behavior across ingress, router, and application; reject unsupported cases early.

### Do not use `URLDecoder` for every URL string

`java.net.URLDecoder` is a decoder for `application/x-www-form-urlencoded`. In that context, `+` turns into a space. It is not a general-purpose normalizer for every part of a URI. [Java URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html)

Compare cases:

| Context | Input | Semantics to obey |
|---|---|---|
| URL-encoded form | `name=A+B` | Form decoder can yield `A B` |
| JSON value | `{"name":"A+B"}` | `+` is literal data of the JSON string |
| JSON value | `{"name":"%2F"}` | JSON does not specify percent-decoding |
| URI path | `/items/A+B` | Do not use form rules to turn `+` into space |
| JSON string with escape | `"\u0061"` | JSON parser produces character `a` |
| JSON string with literal backslash | `"\\u0061"` | Post-parse remains backslash-u characters; do not unescape further arbitrarily |

A helper function "decode to clean up" placed in every service frequently breaks these boundaries.

## 6. Unicode normalization: equivalence is not just looking alike

An accented letter can be represented as a precomposed character or as a base letter plus combining mark. For instance:

~~~text
U+00E9             : é
U+0065 U+0301      : e + combining acute accent
~~~

Two strings can render identically yet differ in code point sequences and bytes.

Unicode defines four normalization forms:

| Form | General processing |
|---|---|
| NFC | Canonical decomposition followed by canonical composition where possible |
| NFD | Canonical decomposition |
| NFKC | Compatibility decomposition followed by canonical composition |
| NFKD | Compatibility decomposition |

Compatibility forms can strip distinctions an application needs to preserve, such as certain character variants or formatting. Thus, choosing NFC or NFKC must be a data profile decision. [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/)

Java example:

~~~java
import java.text.Normalizer;

String precomposed = "\u00E9";
String combining = "e\u0301";

String first = Normalizer.normalize(precomposed, Normalizer.Form.NFC);
String second = Normalizer.normalize(combining, Normalizer.Form.NFC);

boolean sameCanonicalValue = first.equals(second); // true
~~~

`java.text.Normalizer` supports Unicode normalization forms. Selecting one remains the application's responsibility rather than a library decision made on behalf of business logic. [Java Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html)

### What NFC does not solve

- NFC does not automatically turn all visually similar characters into the same character.
- Latin `a` and Cyrillic `а` do not become identical just because they look alike.
- NFC is not a case-folding rule.
- NFC does not decide whether to strip Vietnamese tone marks, zero-width characters, or bidirectional control characters.
- NFC does not prevent SQL injection, XSS, or authorization abuse.

For example, a display name might be stored in NFC while still allowing broad Unicode. A technical identifier used for authorization might be restricted to ASCII. Two fields do not have to share the same policy merely because both have type `String`.

The system must also distinguish "length" in UTF-8 bytes, UTF-16 code units, Unicode code points, and display units. `String.length()` in Java does not default to user-perceived characters.

## 7. Case, whitespace, and lossy transformations

Lowercasing, trimming, accent stripping, and separator replacement often appear together in one normalize function. They are safe only when the field's equivalence relation allows them.

### Case-insensitive technical codes

If the alphabet is restricted to ASCII and business logic is case-insensitive, lowercasing is a clear choice. With general Unicode, lowercasing is not synonymous with full case-insensitive comparison rules; there are also case folding and language-specific differences.

`Locale.ROOT` avoids default-locale dependence when changing case for technical purposes, yet does not turn lowercasing into a complete Unicode identity profile.

### Whitespace

`"team-a"` and `" team-a "` should merge only if the contract permits stripping outer whitespace. Rejecting whitespace in project codes may be chosen so client errors are surfaced clearly.

Do not assume every space-like character is handled identically by `trim`. Nor should every whitespace type be collapsed into a single space on data where whitespace carries meaning, such as signed content, passwords, or user-supplied files.

### Fields that must not be auto-normalized

For API keys, tokens, recovery codes, signed strings, or passwords, follow the exact published protocol/workflow. Do not auto-lowercase or strip whitespace to make authentication "succeed more easily." If a system designs a credential normalization rule from the start, that rule must be consistent at both creation and verification.

Email addresses should also not be lowercased wholesale by a single default rule across all providers. Address behavior, account identifiers, and ownership verification must be specified separately.

The principle is: permit a transformation because **the data contract allows it**, not because it is convenient when writing a shared helper.

## 8. Example profile for a project code

Suppose the platform has an API for managing projects and downloading reports. A user in tenant A may act on projects granted access within tenant A.

Illustrative profile for `projectCode`:

| Attribute | Chosen rule |
|---|---|
| Input type | JSON string |
| Input alphabet | ASCII letters, digits, hyphens, and underscores |
| Length | 3–32 ASCII characters |
| First character | Letter or digit |
| Case sensitivity | Case-insensitive |
| Canonical form | Lowercase ASCII |
| Outer whitespace | Reject; do not trim |
| Percent-decoding | Do not perform on JSON-parsed values |
| Unicode compatibility mapping | Do not apply |
| Identifier key | Pair `(tenant_id, canonical_project_code)` |
| Conflict rule | Two codes with the same canonical form in the same tenant do not create two distinct projects |

Examples:

| JSON-parsed value | Outcome |
|---|---|
| `Team-A` | Accepted, canonical is `team-a` |
| `team-a` | Same canonical identity as `Team-A` |
| `TEAM_A` | Accepted, canonical is `team_a` |
| `team-a ` | Rejected due to whitespace |
| `team%2Da` | Rejected; do not decode to `team-a` |
| `Ｔｅａｍ-A` | Rejected per alphabet; do not use NFKC to convert to ASCII |
| `../team-a` | Rejected per grammar |
| `ab` | Rejected because too short |

These bounds are chosen for a **technical code**. Do not copy them onto display names, personal names, or comments, as that would break legitimate linguistic needs.

A different profile for `displayName` might allow broad Unicode, apply NFC, forbid inappropriate control characters, and limit post-normalization code points. That field must not implicitly become an authorization identifier.

### Java example with a canonical representation type

~~~java
import java.util.Locale;
import java.util.regex.Pattern;

public record ProjectCode(String value) {
    private static final Pattern RAW =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9_-]{2,31}");

    private static final Pattern CANONICAL =
            Pattern.compile("[a-z0-9][a-z0-9_-]{2,31}");

    public ProjectCode {
        if (value == null || !CANONICAL.matcher(value).matches()) {
            throw new IllegalArgumentException(
                    "ProjectCode requires canonical ASCII form");
        }
    }

    public static ProjectCode fromRaw(String raw) {
        if (raw == null || raw.length() > 64) {
            throw new IllegalArgumentException("Invalid project code");
        }

        if (!RAW.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid project code");
        }

        String canonical = raw.toLowerCase(Locale.ROOT);
        return new ProjectCode(canonical);
    }
}
~~~

The 64-character check before the regex acts as an early cap on this function's argument; the grammar still caps valid values at 32 characters. Request limits before reading the body are a separate layer and must not be replaced by a length check after the entire body has been buffered.

The compact constructor guarantees that even calling `new ProjectCode(...)` directly cannot construct an object holding a non-canonical representation. An immutable type ensures downstream services do not receive a raw string again and normalize it differently.

Usage example following the design:

~~~java
ProjectCode code = ProjectCode.fromRaw(request.projectCode());

Project project = repository.findByTenantAndCode(
        authenticatedTenantId,
        code.value()
);

authorization.requireCanRead(currentPrincipal, project.id());

return reportService.readProjectReport(project.id());
~~~

This code illustrates data flow; repository and service APIs represent architectural responsibilities. The key point is that the tenant comes from authenticated context, lookup uses the canonical code, authorization binds to the resolved project, and the same project ID is used onward.

Never write a flow where `requireCanRead` receives `code.value()` while `readProjectReport` receives raw input and looks it up again under different rules.

## 9. Identifier collisions, databases, and caches

Canonicalization can map two different inputs onto the same canonical key. For `Team-A` and `team-a`, that is the intended outcome of the profile. The system must still handle two users concurrently creating the same identity.

Related requirements:

1. Unique constraints apply to the key business logic actually uses, e.g., `(tenant_id, canonical_project_code)`.
2. Database comparison/collation matches the profile; do not silently merge values the application wants to distinguish.
3. Creation races are handled via atomic constraints in the data store or equivalent mechanisms.
4. Collisions must never overwrite an existing project.
5. Caches, rate limits, and audits use identities consistent with the business lookup path.

Checking "this code does not exist yet" in the application before inserting is insufficient, since two concurrent requests can both pass the check.

### Caches must scope accurately

Example of a good cache key matching the profile:

~~~text
project:<tenant-id>:<canonical-project-code>
~~~

Do not use `project:team-a` alone if tenant A and tenant B are allowed to share the same code. Nor should the cache use raw codes while the database uses canonical codes and expect consistent behavior across layers.

Overly aggressive normalization in caches is also risky. If the database distinguishes accents while the cache strips them, two distinct resources can collide on the same entry.

### Store raw or canonical?

You can store separately:

- Canonical key: for identity, unique constraints, and lookups.
- Display value: for presentation if business logic needs to preserve original spelling.
- Policy version: for controlling rule changes in systems needing migrations.

Storing the raw request is not always necessary. Raw input may contain sensitive data or control sequences; investigative needs do not automatically grant permission to retain entire payloads indefinitely.

## 10. Resource paths: lexical normalization is insufficient

Paths are where canonicalization is easily mistaken for a single "path-fixing function." Separate at least three concerns:

- Path representation in the URI.
- OS/filesystem path rules.
- Actual file access permissions at open time.

For a download API, design is usually simpler if the client sends a server-issued report ID; the server maps that ID to a storage location under its control. There is no need to let clients send an arbitrary filesystem path when the business goal is simply picking a report.

If the application genuinely accepts relative paths, the contract must specify:

- Whether `.`, `..`, absolute paths, alternate separators, or encoded separators are allowed.
- Which filesystems it runs on, and whether they are case-sensitive.
- Whether symlinks/junctions or mounts outside the data area are allowed.
- Who may modify directory structures while the application is processing.
- Whether the file-opening mechanism guarantees staying within the permitted area.

In Java, `Path.normalize()` processes paths lexically without touching the filesystem. It does not replace link resolution and real file checks. `toRealPath()` accesses the filesystem for existing paths, yet does not solve every race between check and open on its own. [Java Path](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html)

A classic mistake is checking containment via string prefix:

~~~text
base      = /data/exports
candidate = /data/exports-private/secret.csv
~~~

`candidate` starts with the same character sequence yet does not lie inside `/data/exports` structurally.

Even path-segment containment is only one piece. A symlink inside a valid directory can point outside; or the resource may be swapped after checking. Depending on the threat model, combine filesystem permissions, symlink-modification restrictions, sandboxing, or directory-handle-relative open APIs with appropriate guarantees.

Never write a requirement saying "normalize then `startsWith` prevents path traversal." A sound requirement ties the validation result to **the file actually opened**, under the defined environment and concurrency model.

## 11. Structured data and parser ambiguity

Canonicalization of a single string field cannot fix object-level ambiguity.

Consider JSON:

~~~json
{
  "projectCode": "team-a",
  "projectCode": "team-b"
}
~~~

If the validation layer picks the first value while the processing layer picks the last, normalizing both strings does not solve the flaw. For security-sensitive APIs, specify rejecting duplicate fields and verify the parser enforces that policy.

Additional cases needing specification:

| Case | Decision required |
|---|---|
| Duplicate fields | Reject, or enforce a single provably consistent behavior |
| Unknown fields | Reject or ignore per schema; never let downstream layers infer extra permissions |
| `null` vs. omitted field | Same meaning or different |
| JSON keys differing in case | Case-sensitive or not; do not fold all keys if schema is case-sensitive |
| Key names colliding after mapping | Detect and reject if profile applies mapping |
| Large numbers or numbers with exponents | Parse per defined type and range |
| Dates and times | Choose accepted formats, timezones/offsets, and value semantics |
| URLs inside objects | Parse per dedicated contract, not normalized like free text |

For example, `1`, `1.0`, and `1e0` can share a numeric value under one parser while differing in bytes. If the data also participates in digital signatures or idempotency keys, clarify which layer compares by value and which compares by representation.

Do not strip unrecognized characters and keep processing a different object from what the caller sent. If conversion is chosen, the contract must describe the result and control resulting collisions.

## 12. URLs, signatures, and opaque data need separate profiles

### URLs

Lowercasing an entire URL can alter case-sensitive paths or queries. Parse the URL into components before applying the right rule to each component.

If a URL is a server-side outbound request target, canonicalization only aids identification. It does not replace scheme, host, port, redirect, DNS, and actual destination-address controls. A validly parsed URL can still point to disallowed internal resources.

For internationalized hostnames, use protocol-appropriate domain handling rather than running Unicode NFC over the whole URL string. Nor should IDNA or trailing-dot stripping be applied arbitrarily without aligning with the contract and components using the hostname.

### Signatures or MACs

Two contracts are common:

1. **Sign raw bytes:** the receiver verifies the exact signed byte sequence before any transformation not permitted by the protocol.
2. **Sign a protocol-defined canonical representation:** both sides run the exact protocol canonicalization algorithm before signing and verifying.

Do not parse JSON, sort keys, re-serialize, and call that canonical JSON unless the protocol defines how numbers, escaping, duplicate fields, and all related details are handled.

Signature verification does not bypass upstream size limits. And parsing signed data still needs safe parsers and validation per contract.

### Credentials and opaque data

Opaque strings may contain `+`, `/`, `=`, uppercase, lowercase, or spaces meaningful to the protocol. Only the matching protocol decoder should process them.

For example, a token carried inside JSON does not mean you should URL-decode the token after the JSON parser returns the string. An extra decode pass can turn the credential into another value or create mismatches across verifiers.

## 13. Sample security requirement set

The requirements below apply to the illustrative project API, not as default settings for every system.

| ID | Requirement | Expected acceptance evidence |
|---|---|---|
| CAN-01 | Every field participating in identity, routing, or access control has a published normalization profile | Field → input type → transformation → canonical form mapping exists |
| CAN-02 | Adapter tracks which encoding layer data is in and does not re-decode the same layer post-validation | Trace values across ingress, parser, service, and sink with double-encoded cases |
| CAN-03 | Authorization decisions and resource operations use the exact same resolved identity | Trace shows the checked project ID is the ID used |
| CAN-04 | `projectCode` follows the 3–32 ASCII and canonical lowercase profile | Valid variants yield the same key; out-of-grammar Unicode/space/percent are rejected |
| CAN-05 | Canonical key duplicates within the same tenant never create or overwrite two projects | Unique constraint and concurrent creation cases |
| CAN-06 | Cache uses the same tenant scope and equivalence relation as the repository | Two tenants never share entries; valid code variants behave consistently |
| CAN-07 | Malformed encoding or structure is not silently fixed differently across layers | Malformed bytes, duplicate fields, and bad escapes follow contract |
| CAN-08 | Quotas exist before parsing and after steps that can expand representations | Oversized inputs are rejected before exhausting budgeted resources |
| CAN-09 | Credentials, signed payloads, and opaque fields undergo no out-of-protocol transformations | `+`, case, and whitespace cases preserve published semantics |
| CAN-10 | Profile changes do not silently merge two identities or transfer permissions between them | Migration detects collisions with an approved resolution plan before rollout |

CAN-08 needs concrete per-API metrics. For a small endpoint, one might set body max 16 KiB, `displayName` max 1,024 UTF-8 bytes before normalization and max 80 code points after NFC. These values merely illustrate setting limits; they do not replace real resource and product assessments.

If requests are compressed, wire-byte caps do not bound decompressed size. Parsers may also need depth and item-count limits. Do not wait until string normalization to apply all limits.

## 14. Acceptance case matrix

Build corpora by **context**, not just a shared list of "dangerous" payloads. The same string can be valid in a comment and invalid in a project code.

| Category | Input case or event | Expected result under illustrative profile |
|---|---|---|
| ASCII case | `Team-A` and `team-a` | Same canonical project code |
| Whitespace | ` team-a` | Rejected for project code |
| Unicode canonical | Two representations of `é` in display name | Same NFC if display name profile selects NFC |
| Unicode compatibility | Fullwidth in project code | Rejected; not NFKC-converted to ASCII |
| Confusable | Latin `a` and Cyrillic `а` | Not treated as identical just for looking alike |
| Literal percent in JSON | `team%2Da` | Rejected for project code; not percent-decoded |
| Plus in JSON | `"A+B"` in permitted text field | Plus sign preserved |
| Double encoding | `%252e%252e%252f` in restricted report ID field | Rejected per grammar; not decoded again |
| Structure | JSON with duplicate `projectCode` | Rejected per API parser policy |
| Concurrency | Two requests creating `Team-A`/`team-a` in same tenant | Only one identity created |
| Tenant | Same code in different tenants | No shared cache or permissions |
| Authorization | Valid code for a project outside caller's access | Resource access denied |
| Resource mutation | Symlink/file swapped between check and open | Does not open resource outside permitted area under deployment model |
| Limits | Very long string before NFC or post-transform | Rejected per chosen quotas |
| Locale | Run under two different default locales | ASCII project code yields identical canonical form |
| Signatures | Payloads with same value but different bytes | Handled per signature contract, not application guesswork |

Scenarios should include all of:

- **Positive cases:** valid variants for the same value still work.
- **Negative cases:** out-of-contract variants are rejected.
- **Collision cases:** values mapped to the same key are handled properly.
- **Cross-component cases:** ingress, framework, service, cache, and storage interpret consistently.

This matrix describes evidence needed for design sign-off. It is not a report that tests have been executed.

### Consistency test scenario

**Given:** user may read the project with canonical code `team-a` in tenant A.

**When:** request uses `Team-A` and the adapter converts it to `team-a`.

**Then:** repository, authorization check, cache, and final operation all bind to the same project ID in tenant A.

**And:** no downstream step takes raw input and resolves it to a different identity.

### Collision test scenario

**Given:** tenant A already has project `team-a`.

**When:** client creates a new project with code `TEAM-A`.

**Then:** the system handles the conflict per contract; it does not overwrite, transfer owner, or grant the old project's permissions to a new object.

## 15. Changing a profile changes identity

Suppose the system was previously case-sensitive and now wants to become case-insensitive. Two existing projects `Team-A` and `team-a` can collapse onto one canonical key.

Do not handle this with a naive "lowercase every row" migration that ignores conflicts. Consequences can include data loss, owner mix-ups, wrong resource caching, and misassigned permissions.

A change plan needs to:

1. Identify old and new profiles, plus every place using the identity.
2. Dry-run compute new canonical keys across eligible data.
3. List collisions and assess owners/permissions of affected objects.
4. Obtain business-approved conflict resolution before writing data.
5. Synchronize database constraints, application code, caches, and integrations.
6. Control the window when two application versions run concurrently.
7. Prepare a rollback that does not corrupt permission and identity relationships.

Upgrades to Unicode libraries, parsers, or database collations also require assessing potential shifts in equivalence relations. Not every upgrade changes identity, yet never assume they are harmless when profiles rely on those components.

If policy versions are used, versions must govern actual data and application behavior rather than serving as unused metadata fields.

## 16. Common mistakes in canonicalization specs

| Practice | Why it is problematic | What to re-specify |
|---|---|---|
| "Decode until string stops changing" | Can turn literal data into new structure | Declared encoding layers and decoding owner |
| "NFKC entire request" | Can merge values that must stay distinct | Per-field profile |
| "Lowercase everything for easy comparison" | Can alter paths, tokens, or signed data | Case rules per data domain |
| "Trim is harmless" | Can mutate credentials or hide ID bugs | Explicit whitespace policy |
| "NFC prevents spoofed characters" | Normalization is not confusable detection | Identifier and display controls per need |
| "Normalize before all processing is enough" | Parsers can exhaust resources before reaching that step | Per-layer limits |
| "Database handles comparison" | Database and cache may use different relations | Consistent profile and collation/indexes |
| "Validate one copy, use raw copy" | Security decision disconnected from execution data | Pass canonical value or resource ID end-to-end |
| "Normalize path prevents traversal" | Ignores symlinks, filesystem semantics, and races | Bind to the file actually opened |
| "Valid input grants access" | Validation does not determine permissions | Authorization on resolved resource |

Canonicalization often surfaces business decisions left unwritten before: which two names count as one, what must be preserved, and what the system does when input cannot be understood unambiguously.

## 17. Exercise: turning into security requirements

Design an endpoint receiving:

~~~json
{
  "projectCode": "Team-A",
  "displayName": "Báo cáo doanh thu",
  "reportId": "rpt-7f82"
}
~~~

Write three separate profiles instead of one generic normalize function. For each field, define:

1. Input type and encoding; who parsed or decoded beforehand.
2. The equivalence relation accepted by the business.
3. Permitted transformations and execution order.
4. Limits before and after transformation.
5. Handling for invalid, ambiguous, or colliding input.
6. Values used for lookup, authorization, caching, and storage.
7. At least one positive case, one negative case, and one cross-component case.

A sufficiently clear canonicalization requirement lets anyone trace the exact same data meaning from the request boundary to the final resource. Whenever two components could arrive at two interpretations, fix the contract or reject the ambiguity before relying on that data for security decisions.
