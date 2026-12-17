# Canonicalize Once Before Policy Decisions

Untrusted data can have multiple representations for the same value or multiple ways a parser interprets the same string. URL percent-encoding, Unicode normalization, path separators, internationalized hostnames, duplicate headers, and numeric formats can all create discrepancies between layers. If one layer checks one representation while a downstream layer decodes or normalizes again, security decisions can be bypassed.

Canonicalization is the process of converting data into a standard representation according to the rules for that data type. The key principle is to perform parsing, decoding, and canonicalization at one clearly defined trust boundary, then make policy decisions on the canonical value and use that exact checked value for the subsequent operation. Do not let proxies, frameworks, services, or libraries perform an extra decode pass under different rules.

Canonicalization is not a generic decode function for all inputs. URLs, filesystem paths, Unicode identifiers, HTTP headers, JSON, and numbers have different grammars. Each type requires an appropriate parser and normalization rule. Certain data must be preserved byte-for-byte, such as tokens or signed payloads; do not normalize them if the protocol requires verification over the original bytes.

This lesson sits within the reference architecture scope for controlling untrusted data. The focus is on defining boundaries, normalizing once, making policy decisions on the same representation that gets used, preventing double-decoding and parser differentials, and testing ambiguous encoding cases.

## Learning Outcomes

After this lesson, developers will be able to:

- Explain why the same data can have multiple representations.
- Distinguish parsing, decoding, canonicalization, validation, sanitization, and output encoding.
- Choose the trust boundary and the owner responsible for canonicalization.
- Apply single-decode rules according to protocol and field type.
- Make policy decisions on canonical values.
- Pass parsed/validated values across layers without re-decoding.
- Handle URLs, paths, Unicode, hostnames, headers, JSON, and numeric inputs.
- Identify double-encoding, parser differentials, and time-of-check/time-of-use issues.
- Know when raw bytes must be preserved for signature verification or audit.
- Design regression tests for equivalent and ambiguous representations.

## 1. Why Must Canonicalization Precede Policy Decisions?

A policy is meaningful only if the application knows the exact value it is evaluating. If the validator sees string A while the resource access or filesystem API uses string B after decoding, the policy may be applied to the wrong object.

For example, a URL path may contain percent-encoded separators or dot segments. A gateway might decode once, the framework might decode a second time, and then the router normalizes the path. If an allowlist runs before those steps complete, a path that looked valid can turn into a different path by the time it reaches the handler.

Similar situations occur with:

- Unicode identifiers in NFC and NFD forms.
- Unicode hostnames and punycode.
- Forward slashes, backslashes, and encoded separators.
- Duplicate query parameters where parsers pick the first or last value.
- Duplicate HTTP headers.
- Numbers with leading zeros, plus signs, or exponents.
- Duplicate JSON keys.
- XML entities and namespaces.
- File paths with symlinks or relative segments.

### 1.1 Core Rules

1. Identify the protocol and data type.
2. Parse according to the protocol grammar using a chosen parser.
3. Decode exactly once at the designated boundary.
4. Reject malformed, ambiguous, or unsupported encodings.
5. Canonicalize according to the field's specific policy.
6. Validate and make policy decisions on the canonical value.
7. Use that exact canonical value for resource access or the operation.
8. Do not decode or normalize again in downstream layers.

This does not mean all data must be altered. If a representation is already canonical or the protocol mandates preserving raw bytes, canonicalization may be a validation/parsing step without transforming the content.

### 1.2 What Is a Policy Decision?

Policy decisions include decisions such as:

- Is the caller permitted to access this path/resource?
- Is the hostname in the allowlist?
- Is the scheme permitted?
- Does the identifier collide with an existing account?
- Does the file reside within an allowed storage area?
- Is the field permitted to appear in the response?
- Is the message type accepted by the consumer?
- Is the request within quota or rate limits?

If policy evaluates raw input while the subsequent operation uses a different canonical value, the check and the usage no longer operate on the same target.

## 2. Distinguishing Processing Steps

| Step | Purpose | Example |
|---|---|---|
| Parsing | Analyze input according to grammar | Parse URL, JSON, HTTP request |
| Decoding | Convert encoding to the protocol's representation | Percent-decode a URL component |
| Canonicalization | Select a standard representation | Unicode NFC for identifiers per policy |
| Validation | Check contract and value domain | Host is in the allowlist |
| Authorization/policy | Decide permissions on a resource | User may read a tenant's resource |
| Sanitization | Preserve allowed structure | Rich-text HTML allowlist |
| Output encoding | Keep data treated as data at the sink | HTML attribute encoding |

Do not use output encoding in place of canonicalization. Do not use canonicalization in place of authorization. Do not use a sanitizer to verify whether a caller has permission to read an object.

### 2.1 Canonicalization Is Not Unbounded Decoding

Some strings can be encoded multiple times. For instance, a slash can be percent-encoded and then percent-encoded again. If the first layer decodes once, the result can still contain another encoded sequence. A downstream layer decoding again will alter the meaning.

Do not loop decoding until a string "looks clean." Specify the decode count per protocol and reject inputs that still contain invalid or disallowed nested encodings.

### 2.2 Do Not Normalize Every Field with the Same Rule

- Passwords and cryptographic tokens usually must preserve their exact representation per the contract.
- Display names may require Unicode preservation.
- Login identifiers may require a published normalization/case policy.
- URLs must be parsed according to the URL standard.
- Filesystem paths must be resolved according to OS and filesystem semantics.
- Signed payloads must follow the protocol's raw-bytes signing or canonical serialization rules.

A single generic normalize function can corrupt data, introduce collisions, or break signatures.

## 3. Defining the Trust Boundary and Owner

Canonicalization should happen at a clear boundary where the application converts external representations into internal data types.

Example boundaries:

- Reverse proxy/API gateway receiving HTTP requests.
- HTTP framework parsing path, query, headers, and body.
- Message consumer receiving bytes from a broker.
- File service receiving filenames and metadata.
- Identity service receiving usernames/emails.
- Webhook receiver receiving signed payloads.
- Import pipeline receiving CSV/XML/JSON.

### 3.1 One Owner Per Representation

Each field or protocol needs an owner responsible for parsing/canonicalizing. Downstream layers receive a parsed data type rather than re-interpreting raw strings.

Example:

~~~ts
type CanonicalAccountId = {
  readonly value: string;
  readonly kind: "CanonicalAccountId";
};

function parseAccountId(raw: unknown): CanonicalAccountId {
  if (typeof raw !== "string") {
    throw new ValidationError("Invalid account identifier");
  }

  const normalized = raw.normalize("NFC");

  if (!/^[a-z0-9][a-z0-9_-]{2,31}$/.test(normalized)) {
    throw new ValidationError("Invalid account identifier");
  }

  return {
    value: normalized,
    kind: "CanonicalAccountId"
  };
}
~~~

This example assumes account identifiers are specified as lowercase ASCII and NFC normalization is applied before validation. Do not apply the same regex to human names or arbitrary Unicode content.

Dedicated types help code express that a value has passed through the parser. In strongly typed languages, use opaque/branded types; in other languages, use wrapper objects or module APIs that restrict construction.

### 3.2 Do Not Mix Raw and Canonical Values

Use clear names and types:

- `rawRequestTarget`: initial request bytes/string as provided by the framework.
- `parsedPathSegments`: list of parsed segments.
- `canonicalResourceId`: canonical identifier.
- `validatedDestination`: URL verified against an allowlist.
- `displayText`: text validated against the contract.

Do not use generic names like `input` or `safeValue` across multiple representations. Do not let services decide on their own whether to decode further.

### 3.3 When the Framework Has Already Parsed

The framework may already have decoded the path or query before the route handler runs. Read the documentation and test the behavior of the specific version in use. Do not call `decodeURIComponent` again if the framework already supplies decoded values.

If the raw request target is needed for signature verification or auditing, use the official API that exposes raw bytes/target and keep it separate from values used for policy. Do not reconstruct the raw representation from parsed values.

## 4. URL Percent-Encoding and Double-Decoding

A URL has multiple components with different rules: scheme, authority, path, query, and fragment. Percent-encoding may appear in individual components, yet it should not be decoded by a single function across the entire URL.

For instance, query parameters can contain encoded characters. The URL parser already separates components; applications should use `URLSearchParams` or equivalent APIs rather than manually decoding the entire URL string.

### 4.1 Safe Flow

- Parse the full URL with a standard URL parser.
- Read only the required components.
- Let the parser handle percent-encoding according to component semantics.
- Reject malformed percent sequences or inputs that parsers handle inconsistently.
- Canonicalize hostname/scheme per the URL standard and application policy.
- Check scheme, host, port, and path on the parsed values.
- Use the parsed/canonical URL for requests or navigation.
- Do not re-decode at downstream routers, proxies, or services.

### 4.2 Destination Validation Example

~~~ts
function parseApprovedDestination(raw: string): URL {
  let url: URL;

  try {
    url = new URL(raw);
  } catch {
    throw new ValidationError("Invalid URL");
  }

  if (url.protocol !== "https:") {
    throw new ValidationError("Unsupported scheme");
  }

  const allowedHosts = new Set([
    "docs.example.test",
    "support.example.test"
  ]);

  if (!allowedHosts.has(url.hostname)) {
    throw new ValidationError("Unsupported host");
  }

  if (url.username || url.password) {
    throw new ValidationError("URL userinfo is not allowed");
  }

  return url;
}
~~~

Do not check hosts using substring or loose suffix checks. Use the parsed hostname and an exact allowlist. If IDNs are involved, define the policy for Unicode display form and ASCII/punycode representation according to the URL standard; do not write custom IDNA conversion.

### 4.3 Testing Double-Encoding

The test corpus should include:

- Plain slash.
- Percent-encoded slash.
- Double-encoded slash.
- Dots and dot segments.
- Percent-encoded dot.
- Malformed percent sequences.
- Encoded backslash.
- Mixed case in hex escapes.
- Query values containing a literal percent sign.

The goal is not to decode every variant until they look identical. The goal is for the application to enforce one clear rule: accept valid representations and reject ambiguous/unsupported ones.

## 5. Filesystem Paths and Resource Containment

Path traversal often exploits discrepancies between the user-supplied path, the decoded path, and the path the filesystem actually opens. Policy must be evaluated on the path that the file operation will use.

### 5.1 Do Not Concatenate a Base Directory with Raw Input

Dangerous pattern:

~~~ts
const target = baseDirectory + "/" + request.query.file;
readFile(target);
~~~

Raw input may contain separators, dot segments, encodings, or special filenames. Checking the string before filesystem resolution may not reflect the file ultimately opened.

### 5.2 Use Logical Identifiers Instead of Arbitrary Paths

A better design accepts a file ID or logical key, checks access permissions, and looks up the internal storage key:

~~~ts
const fileRecord = await repository.findByPublicId(request.params.fileId);

if (!fileRecord || fileRecord.tenantId !== viewer.tenantId) {
  throw new NotFoundError();
}

const bytes = await storage.readByObjectKey(fileRecord.storageKey);
~~~

Clients should not choose filesystem paths. The storage service manages keys and access control.

### 5.3 When Relative Path Segments Must Be Accepted

If a use case must accept a relative path:

- Parse according to target OS and filesystem semantics.
- Reject absolute paths if the contract forbids them.
- Reject dot segments or unsupported separators.
- Canonicalize the path in one explicit pass.
- Verify the path resides within the permitted root.
- Use the exact checked canonical path/handle to open the file.
- Handle symlinks and mount boundaries according to the threat model.

Do not just call `realpath` to check and then reopen the path string in a separate operation afterward. Symlinks or filesystem state may change between check and use. Prefer relative operations on directory handles, no-follow flags, or equivalent platform-safe mechanisms where available.

### 5.4 Testing Path Canonicalization

- Normal relative paths.
- Absolute paths.
- Dot segments and parent segments.
- Encoded separators.
- Backslashes and slashes.
- Double-encoded segments.
- Unicode separators/lookalikes.
- Symlinks pointing outside root.
- Filesystem case sensitivity.
- Overly long paths.
- File replaced between check and open if the system has concurrency.

## 6. Unicode Normalization and Identifiers

Unicode allows certain characters to look identical while having different representations. An accented character can be represented by a single precomposed code point or a base character followed by a combining mark.

NFC and NFD handle canonical equivalence; NFKC/NFKD can also alter compatibility characters. Choose normalization based on the field type and contract rather than applying it blindly.

### 6.1 Identifiers

For usernames or account identifiers:

- Choose a normalization form and document it in the contract.
- Specify case sensitivity/case folding.
- Check for confusables/lookalikes if impersonation risk exists.
- Enforce uniqueness constraints on the canonical value.
- Store or index a consistent representation.
- Use the same canonical value for lookup, authorization, and audit.

Do not canonicalize only at registration time. Login, password reset, invites, lookups, updates, and migrations must all apply the same rules.

### 6.2 Display Text and Passwords

Display names often need to preserve original Unicode data or normalize per display policy; do not apply NFKC arbitrarily as it may alter content.

Passwords must follow the published authentication policy. Do not silently trim, lowercase, or normalize passwords in one layer unless all other layers do the exact same thing. Changing normalization can lock users out or introduce collisions. If a change is required, plan migrations and compatibility tests.

### 6.3 Unicode Security Tests

Test:

- NFC and NFD equivalence.
- Leading/trailing combining marks.
- Compatibility characters.
- Full-width characters.
- Cross-script confusables.
- Zero-width and bidi controls.
- Unicode whitespace.
- Surrogates/invalid sequences at byte boundaries.
- Length by code point and by byte.
- Locale-dependent case folding.

Do not strip all invisible Unicode characters with one generic regex. Some characters have valid roles in certain languages; policy should be tied to the field and risk.

## 7. Hostnames, IDNs, and Origins

Internationalized hostnames can appear in Unicode or ASCII-compatible encoding. If an allowlist checks one form while an HTTP client or browser connects using another, policy checks can fail.

Rules:

- Parse the URL before checking the host.
- Use the platform's standard URL/IDNA implementation.
- Compare canonical hostnames per policy.
- Define rules for trailing dots, ports, and subdomains.
- Do not use substring matching.
- Do not write custom Unicode/punycode conversion logic.
- Keep the display form separate from the comparison form if display is needed.
- Apply the same policy to redirects and outbound requests.

Test IDNs, punycode, trailing dots, case variations, userinfo, IPv4/IPv6, and spoofed hostnames carrying suffixes resembling valid domains.

## 8. HTTP Headers and Duplicate Parameters

HTTP header names are case-insensitive per protocol rules, yet many headers have differing semantics around repetition. Some proxies/frameworks merge them, keep the first value, or keep the last value.

If the gateway and application interpret duplicate headers differently, policy decisions can be bypassed.

### 8.1 Handling Rules

- Use a maintained HTTP server/parser.
- Know which headers allow multiple values and how they combine.
- Reject duplicates for sensitive fields if semantics are ambiguous.
- Do not manually parse raw headers with simple string splitting.
- Normalize header names via the parser.
- Preserve the semantics of header values.
- Do not arbitrarily decode headers.
- Verify that the gateway and origin server interpret them consistently.

Sensitive headers to examine include `Host`, `Content-Length`, `Transfer-Encoding`, `Authorization`, `Cookie`, `Origin`, and custom application-defined headers.

### 8.2 Duplicate Query Parameters

A URL may contain the same query key multiple times. APIs might select the first value, last value, an array, or reject. Gateway, framework, and business layers must agree.

For parameters affecting permissions, redirects, sorting, filtering, or tenants, reject duplicates if the contract permits only a single value.

Test:
- Single value.
- Two identical values.
- Two distinct values.
- Empty leading/trailing values.
- Key case variations if the parser is case-sensitive.
- Encoded keys and plain keys that become identical after decoding.

Never allow one layer to authorize using the first value while the execution layer uses the last value.

## 9. JSON, XML, and Parser Differentials

Canonicalization also relates to parser behavior. A payload can be interpreted differently if layers handle duplicate keys, numbers, Unicode, or namespaces differently.

### 9.1 JSON

Specify:

- Whether duplicate object keys are rejected or given defined semantics.
- Whether unknown fields are rejected or ignored.
- Number range and precision.
- How `null` differs from missing.
- Unicode escapes and invalid sequences.
- `Content-Type` and charset.
- A single JSON parser or compatible parsers across layers.

If a gateway validates with one JSON parser while the application parses with another, test the same corpus against both.

### 9.2 XML

Specify:

- XML parser and encoding.
- Namespace URIs and prefix handling.
- Duplicate element/attribute semantics.
- Entity expansion and DTD policy.
- External entity/resource loading.
- Whitespace and canonical XML if signed.
- XSD validation and version.

Do not use regexes to canonicalize XML. If XML signatures are used, follow the XML Signature and Canonical XML specifications strictly; do not re-serialize a document and sign it with a custom approach.

### 9.3 Message Formats and Schemas

For JSON, Avro, Protobuf, or other message formats, producers and consumers must agree on schema/version and semantics. Do not let consumers decode or normalize fields under different rules than the producer or policy service.

## 10. Numeric and Date Canonicalization

Numbers have multiple representations: leading zeros, plus signs, exponents, locale decimal separators, negative zero, and overflow. Dates/times may or may not carry a timezone.

### 10.1 Numeric Values

If an API requires an integer, parse the entire input according to the published integer grammar. Do not use `parseInt` and ignore trailing suffixes. Check range before narrowing into a smaller type.

Example:

~~~ts
function parsePageSize(raw: unknown): number {
  if (typeof raw !== "string" || !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new ValidationError("Invalid page size");
  }

  const value = Number(raw);

  if (!Number.isSafeInteger(value) || value < 1 || value > 100) {
    throw new ValidationError("Page size out of range");
  }

  return value;
}
~~~

Here the policy rejects plus signs, leading zeros other than `0`, whitespace, and exponents. If the contract permits other forms, specify them explicitly and canonicalize once.

### 10.2 Date/Time

- Parse according to the published format.
- Require a timezone if business logic needs an instant.
- Convert to UTC or the canonical representation per contract.
- Do not rely on the server's default locale.
- Check range and precision.
- Use the canonical instant for authorization, expiry, and ordering.
- Retain the raw input separately if needed for audit.

Do not parse a timestamp at the gateway in local time and re-parse it at the service in UTC. The same string can become two different points in time.

## 11. Cryptographic Signatures and Canonicalization

Some protocols sign raw bytes; others define a canonical representation before signing. Do not invent an ordering different from the specification.

### 11.1 Signing Raw Bytes

If the signature is computed over the exact received bytes:

1. Preserve the raw bytes.
2. Verify the signature over the raw bytes per the protocol.
3. Parse the payload only after verification succeeds.
4. Validate schema and business rules.
5. Do not re-serialize and compare signatures as though the bytes were equivalent.

Parsing and re-serializing can alter whitespace, key order, or escaping and change the bytes.

### 11.2 Signing a Canonical Representation

If the protocol defines canonicalization:

- Use the exact standard and version.
- Use a maintained library.
- Verify parser/canonicalizer consistency between producer and consumer.
- Reject ambiguous structures or duplicate keys.
- Test Unicode, numbers, whitespace, and field order per specification.
- Do not write custom canonical JSON/XML by simply sorting keys.

Canonicalization for signatures is part of the cryptographic protocol. Do not substitute arbitrary application normalization.

## 12. Canonicalization and Authorization

Authorization must use the exact resource identity that the subsequent operation will use. This is especially critical for paths, URLs, tenant keys, and account identifiers.

Incorrect example:

~~~ts
if (isAllowedPath(rawPath)) {
  const decodedAgain = decodeURIComponent(rawPath);
  return readFile(decodedAgain);
}
~~~

Policy checks `rawPath` while the operation uses `decodedAgain`. The two values do not necessarily refer to the same resource.

Architecturally sound example:

~~~ts
const resource = parseAndCanonicalizeResource(rawPath);
authorize(viewer, resource);
return resourceStore.read(resource);
~~~

`parseAndCanonicalizeResource` must be the sole parser per contract. The resulting resource object is immutable and passed to both authorization and storage operations.

### 12.1 Tenant and Object Identity

If a tenant ID or resource ID has multiple representations, canonicalize before lookup and authorization. Do not authorize tenant A using one representation and then query tenant B after normalizing differently.

Use database constraints/indexes on the appropriate canonical key. If canonicalization policy changes, plan a migration and check for collisions before rollout.

### 12.2 Do Not Infer Permissions from a Normalized String

Canonicalization only clarifies an identifier. It does not confirm the caller owns that identifier. After canonicalization, authentication, authorization, tenant scoping, and business rules are still required.

## 13. TOCTOU and Using the Exact Checked Value

Time-of-check/time-of-use occurs when an application checks one object and then operates on a different object or altered state.

Filesystem example:
- Canonicalize the path and verify it is inside root.
- A symlink or file mapping changes.
- The application opens the path using the original name after the check.
- The actual file opened can differ from the checked file.

Mitigate risk by using safely opened handles/descriptors, relative operations on trusted directory handles, and verifying object identity as supported by the platform. Avoid checking by path and then reopening the raw path.

For databases, use transactions and authorization predicates in queries where appropriate. For object storage, use immutable object keys and check tenant/owner at the service boundary.

## 14. Reference Canonicalization Pipeline

A general pipeline:

~~~text
External bytes/request
        |
        v
Protocol parser
        |
        v
Single decode / parse boundary
        |
        v
Reject malformed or ambiguous representation
        |
        v
Type-specific canonicalization
        |
        v
Validation and allowlist
        |
        v
Authentication / authorization / policy decision
        |
        v
Use the same canonical value
        |
        v
Context-specific output encoding at the final sink
~~~

Steps may differ in order for special protocols, especially signatures or message authentication. In those cases, follow the specification: for instance, verify raw bytes before parsing. What matters is a deterministic order with no implicit decoding/normalization in downstream layers.

### 14.1 Per-Field Contract

Each critical field should document:

| Attribute | Information to record |
|---|---|
| Source | Request, message, database, file, or service |
| Protocol/type | URL path, query, Unicode ID, number, timestamp |
| Parser owner | Gateway, framework, or domain service |
| Decode rule | Whether decoding applies, and the single location where it occurs |
| Canonical form | NFC, lowercase, parsed URL, numeric type |
| Invalid handling | Reject, quarantine, or error |
| Policy | Allowlist, authorization, resource scope |
| Downstream use | API/DB/filesystem/network sink |
| Re-decode | Prohibited or governed by specific protocol rule |
| Tests | Normal, encoded, malformed, duplicate, boundary |

Not every field needs lengthy separate documentation; however, security-sensitive fields need a reviewable contract.

## 15. Testing Single-Pass Canonicalization

Tests must prove both which values are accepted and how they travel through layers.

### 15.1 Testing Decode Count

Use inputs with single-layer and multi-layer encodings:

- Plain character.
- Percent-encoded character.
- Double-encoded character.
- Malformed percent sequence.
- Mixed-case hex digits.
- Encoded separator.
- Literal percent sign.

Assertions:

- Decoding occurs the exact number of times defined by the protocol.
- Ambiguous inputs are rejected if disallowed by the contract.
- No middleware/service decodes again.
- The canonical value used for policy and the operation is identical.

### 15.2 Testing Parser Consistency

Send the same corpus through:

- Reverse proxy.
- API gateway.
- Framework parser.
- Router.
- Service parser.
- Database/storage adapter where relevant.

Verify layers agree on path, query, headers, body, and resource identity. Focus on duplicate headers/keys, encoded separators, Unicode, and malformed inputs.

### 15.3 Testing Policy on Canonical Values

Examples:
- URL host is normalized before allowlist matching.
- Account ID is canonicalized before uniqueness checks and authorization.
- Path is resolved before containment policy and the exact handle is used.
- Timestamp is parsed per timezone contract before expiry checks.
- Numeric values are parsed accurately before quota/range decisions.

Do not assert solely that a canonicalization helper returns an expected string; verify that the service actually uses that value.

### 15.4 Bypass Regression Tests

Every fixed double-decoding or parser differential bug should retain its reproducing input as a regression test. Verify both that the request is rejected and that there are no side effects: no file reads, no database writes, no published messages, and no unintended outbound requests.

## 16. Logging and Audit

For investigation, raw input and canonical values might be useful, yet storing both can create data exposure and log injection risks.

Rules:

- Do not log tokens, passwords, sessions, or secrets.
- Do not log full raw bodies by default.
- If needed for audit, store selected fields with length limits and redaction.
- Escape control characters in logs.
- Parser result codes and masked canonical identifiers may be logged.
- Attach a request/correlation ID.
- Restrict access and retention.
- Do not use unbounded raw client input as log keys or metric labels.

Do not write raw paths or URLs containing query tokens into external telemetry. When investigating canonicalization issues, use synthetic fixtures or controlled diagnostic records per process.

## 17. Common Implementation Mistakes

- **Validate raw then decode later:** policy checks one value while the operation uses another.
- **Decode in a loop until stable:** can turn encoded separators into syntax.
- **Each layer decodes on its own:** gateway, framework, and service interpret differently.
- **Use one normalize function for every field:** breaks passwords, tokens, or Unicode text.
- **Use regex instead of URL/path parsers:** misses grammar and platform behavior.
- **Compare hostnames by substring:** accepts spoofed domains.
- **Check `realpath` then reopen raw path:** creates TOCTOU or symlink races.
- **Authorize before canonicalization:** resource identity can change after the policy decision.
- **Canonicalize after signing contrary to protocol:** signature no longer verifies the proper bytes.
- **Ignore duplicate query/header/JSON keys:** parsers may select different values.
- **Store canonical value but look up by raw value:** inconsistent uniqueness and authorization.
- **Normalize passwords arbitrarily:** alters credential semantics.
- **Assume database data is already canonical:** legacy/imported data may use different representations.
- **Fail to test proxy and application with the same corpus:** parser differentials persist.
- **Log unbounded raw input:** causes log forging or secret exposure.

## 18. Pre-Release Checklist

- [ ] Every security-sensitive field has a clear protocol/type and parser owner.
- [ ] Decode/canonicalization boundary is defined.
- [ ] No implicit decoding across multiple layers.
- [ ] Malformed and ambiguous encodings are rejected per contract.
- [ ] Canonicalization matches data type without a generic helper.
- [ ] Validation/allowlists run on canonical values.
- [ ] Authorization/policy decisions use the exact same resource identity.
- [ ] Downstream operations use the exact checked canonical value.
- [ ] URLs are parsed per standard and host/scheme are allowlisted.
- [ ] Filesystem access enforces containment and handles symlinks/TOCTOU appropriately.
- [ ] Unicode normalization/case policy is published for identifiers.
- [ ] Passwords, tokens, and signed bytes are not normalized contrary to contract.
- [ ] Duplicate headers/query params/JSON keys have explicit policies.
- [ ] Gateway, framework, and service parsers are tested for consistency.
- [ ] Signature verification complies with raw-byte or canonical-form specifications.
- [ ] Database uniqueness/indexes use appropriate canonical identities.
- [ ] No raw secrets or unbounded data are logged.
- [ ] Tests cover plain, encoded, double-encoded, malformed, and boundary cases.
- [ ] Regression tests confirm no side effects when input is rejected.
- [ ] Reviews are triggered when changing parsers, frameworks, proxies, or normalization policies.

## Conclusion

Canonicalizing once before policy decisions ensures the application evaluates and uses the exact same representation of data. Define trust boundaries, parse with the proper grammar, decode once according to rule, reject ambiguous inputs, canonicalize by field type, and then validate and authorize on the canonical value. Pass that exact checked value to subsequent operations without letting downstream layers decode again. URLs, paths, Unicode, headers, JSON, XML, numbers, and signatures each need dedicated rules; there is no single universal normalize function. Test parser consistency, double-encoding, TOCTOU, and side effects to prove policy is enforced on the right resource.
