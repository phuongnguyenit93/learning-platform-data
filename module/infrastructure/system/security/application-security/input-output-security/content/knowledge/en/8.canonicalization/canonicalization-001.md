# Canonicalization Before Comparison or Policy Enforcement

Canonicalization is the process of converting different representations of the same value into a single canonical form according to defined rules. Applications need to canonicalize before comparing, looking up, checking allowlists/denylists, or enforcing policies, because the same resource can be represented in multiple ways.

If one layer inspects a raw string while a downstream layer decodes, changes letter case, or resolves paths, the two layers may reach different decisions. As a result, a value might be rejected by policy in one form yet accepted after transformation, or the application might check one resource and then operate on a different one.

Canonicalization must be tied to the semantics of each data type. There is no single generic normalize function that is safe for all strings. Define the canonical form, the parsing/decoding order, the allowed transformations, and the final point of use before writing policy logic.

## Learning Outcomes

After this lesson, you can:

- Explain why canonicalization must happen before comparison or policy enforcement.
- Distinguish parsing, decoding, canonicalization, validation, and output encoding.
- Construct canonical forms for URLs, hostnames, IP addresses, Unicode, identifiers, and file paths according to their semantics.
- Avoid double decoding, path traversal, allowlist bypasses, and interpretation discrepancies across proxies, frameworks, and applications.
- Apply the same algorithm to both input data and policy values.
- Design tests to detect equivalent representations, edge cases, and cross-layer discrepancies.

## 1. Why Canonicalization Must Preceded Comparison

A policy typically compares data against a set of values or conditions: which hosts are allowed, which directory may be accessed, which username already exists, which schemes are accepted, which IPs belong to a trusted network, or which resource names are permitted for an operation.

Comparison is only reliable if both sides are represented using the same rules. For example, a hostname may appear in uppercase or lowercase; a URL may contain percent-encoding; a Unicode name may take a precomposed character form or a base character followed by combining marks. If a policy compares raw strings, different representations can evade checks even though they carry the same meaning at the consuming layer.

Consider a policy that only permits access to a storage directory:

~~~text
Allowed root: /srv/app/uploads
Requested path: /srv/app/uploads/../secrets/key.txt
~~~

If the check only verifies that the string starts with `/srv/app/uploads`, the application may accept the path and the operating system will resolve it to `/srv/app/secrets/key.txt`. The check was applied to an unresolved representation, while the file operation used a different path.

The core rule is:

1. Parse data according to the published format.
2. Decode the transport layer exactly once at the responsible layer.
3. Canonicalize according to the field's semantics.
4. Validate the canonical form and value domain.
5. Compare or enforce policy on the canonical form.
6. Perform the operation using the exact validated value with an appropriate API.

If the final operation interprets or transforms the value differently, resolve that discrepancy before considering the policy effective.

### Examples of Equivalent Representations

| Data Type | Possible Forms | Risk When Comparing Raw Strings |
|---|---|---|
| Hostname | EXAMPLE.COM, example.com | Misses case-insensitivity under DNS rules |
| URL path | /a/../admin, /admin | Prefix checks run before removing dot segments |
| Percent-encoding | %2e%2e and .. | Checking before decoding can miss the actual path |
| Unicode | Precomposed and combining characters | Two visually identical names have different bytes |
| IP address | Multiple textual forms of the same address | Policies and network libraries interpret inconsistently |
| UUID | Uppercase or lowercase | String comparison may treat the same ID as two values |
| Windows path | Forward slashes or backslashes | One layer checks one form; the OS interprets another |

Not all forms that look alike have the same meaning. Canonicalization must be based on standards and the semantics of the data type, not visual perception.

## 2. Distinguishing Parsing, Decoding, Canonicalization, and Validation

These steps are related but not synonymous:

| Step | Role | Example |
|---|---|---|
| Parsing | Convert data from transport format into a typed structure | Parse request URL into scheme, host, path, and query |
| Decoding | Decode the representation of one format layer | Percent-decode a path segment or unescape JSON strings |
| Canonicalization | Choose a single canonical representation for the same semantics | Normalize hostname to lowercase and IDNA ASCII |
| Validation | Check that the value satisfies schema and business rules | Reject schemes other than HTTPS or hosts outside the allowlist |
| Authorization/policy | Decide whether an actor is allowed to perform an action on a resource | Allow a user to read documents within their tenant |
| Output encoding | Safely represent data within an output context | HTML-attribute-encode when rendering a URL |

Canonicalization does not itself decide whether a value is allowed. It makes comparisons meaningful and consistent. Validation and policy enforcement must still be performed afterward.

For example, converting a hostname to lowercase does not mean that host is permitted. Normalizing a path does not grant permission to read a file. Successfully parsing a UUID does not prove the actor is authorized to access the record.

## 3. Defining the Canonicalization Contract

Before writing a normalization function, answer the following questions for each field:

- **Data type:** Is this a URL, hostname, IP, filesystem path, username, email, UUID, or free-form text?
- **Equivalence semantics:** Which representations are considered the same value under product requirements?
- **Encoding sources:** Which layer decodes percent-encoding, Unicode escapes, form encoding, or custom encodings?
- **Ordering:** At which layer do parsing and decoding happen, before or after which step does canonicalization occur, and on which value does policy run?
- **Case sensitivity:** Is the value case-sensitive?
- **Unicode:** Should NFC, NFKC, or another rule be used? Why?
- **Separators and dot segments:** Are there canonical rules for slashes, backslashes, dots, ports, or trailing dots on hostnames?
- **Stability:** Is the algorithm version pinned across services and policies?
- **Invalid values:** How are unparseable or uncanonicalizable forms rejected?

Define a dedicated normalization function per data type rather than creating a generic function that accepts any string. Function names should express semantics, such as `canonicalizeHost`, `canonicalizeUuid`, or `resolveUploadPath`.

### Desirable Properties

A reliable canonicalization algorithm typically has these properties:

- **Deterministic:** The same input and the same rule version always yield the same output.
- **Idempotent:** Canonicalizing an already canonicalized value does not change it further.
- **Explicit:** Every transformation is explicitly defined; no implicit dependence on locale or machine configuration.
- **Consistent:** Request values and policy values are processed using the same rules.
- **Fail closed:** If parsing or canonicalization fails, reject rather than guess.
- **Traceable:** It is possible to determine which rule version was used during inspection and policy execution.

Idempotence can be expressed as:

\[
C(C(x)) = C(x)
\]

Where C is the canonicalization function. This property helps detect pipelines that accidentally keep transforming a value across multiple layers. However, idempotence does not prove the algorithm is semantically correct; an incorrect transformation can still be idempotent.

## 4. Decoding Order and Preventing Double Decoding

A common mistake is inspecting a string before all encoding layers are handled, or allowing multiple layers to decode the same value.

For example, the following percent-encoded string:

~~~text
%252e%252e%252fadmin
~~~

After one percent-decode becomes:

~~~text
%2e%2e%2fadmin
~~~

If another layer decodes it a second time, it becomes:

~~~text
../admin
~~~

A filter checking the string after the first decode may not see real dots and slashes. A downstream layer then sees a traversal path.

### Processing Rules

- Identify which parser is responsible for decoding each layer. The router handles URL paths, the form parser handles form encoding, and the JSON parser handles JSON escapes.
- Decode the exact number of times specified by the format. Do not call decode again just "to be sure."
- Do not decode recursively until no percent characters remain. Percent characters may be valid data in some contexts.
- After parsing/decoding, canonicalize and validate the canonical form. If the form remains ambiguous or contains disallowed encoding, reject it.
- Pass typed parsed values across layers. Avoid passing raw strings and letting each layer decode them on its own.
- Ensure proxies, gateways, frameworks, and applications share the same expectations for path normalization and separators.

### Duplicate Fields and Parser Differentials

Canonicalization cannot fix a request that different layers have parsed into different structures. For example, a query containing two parameters with the same name may have the first value selected by the gateway, the last value selected by the framework, or an array received by the application. For policy-relevant fields such as redirect targets, tenant IDs, or roles, require a single value and reject duplicate fields.

If proxies and backends can interpret URLs differently, inspect the actual configuration of the entire processing chain. A backend policy cannot protect a request if the proxy routes it to a different resource beforehand.

## 5. Canonicalizing URLs Before Policy Enforcement

A URL is a structure consisting of scheme, authority, host, port, path, query, and fragment. Do not validate URLs using string concatenation or simple regexes. Parse using the platform's URL library, then apply rules to each component.

### Hostname

DNS domain names are case-insensitive. A canonical form typically includes:

1. Parse the hostname via the URL parser.
2. Convert Unicode hostnames to ASCII according to the supported IDNA policy.
3. Normalize to lowercase.
4. Handle trailing dots according to DNS rules and application policy.
5. Compare the host exactly against an allowlist canonicalized by the same algorithm.

Do not use checks like `endsWith("example.com")` without checking label boundaries. Strings such as `evil-example.com` or `example.com.attacker.invalid` are not valid subdomains of `example.com`. If subdomains are allowed, check the hostname by label comparison—for example, `host === "example.com"` or `host.endsWith(".example.com")`.

Hostname canonicalization does not replace DNS resolution controls or SSRF protections. An allowed host can still resolve to an internal IP or change DNS records over time. If the server will connect to the host, a separate policy is needed for resolved IP addresses, redirects, proxies, and allowed network ranges.

### Scheme and Port

Schemes are usually normalized to lowercase during URL parsing. Policies should check the scheme after parsing—for example, allowing only HTTPS. Default ports may be represented differently by a parser than explicit ports; if a policy treats two URLs pointing to the same endpoint as equivalent, compare using the effective port after parsing.

Do not strip ports arbitrarily. HTTPS on port 443 and HTTPS on port 8443 may be two different services. Policies must explicitly state which ports are permitted.

### Path and Query

URL parsers may normalize dot segments in paths, but rules for percent-encoding, slashes, and backslashes can vary across proxies, servers, and frameworks. Test against the exact actual parser and routing stack. Do not perform extra decoding after the parser has processed the URL.

Query parameters may repeat, and order may be significant depending on the API. Only reorder query parameters when the contract specifies that order is not meaningful. Do not arbitrarily strip duplicate parameters or rewrite syntax if the destination server interprets them differently.

### Redirect Validation Example

~~~javascript
const target = new URL(input.returnUrl);

const host = target.hostname.toLowerCase();
const allowed = allowedHosts.has(host);

if (
  target.protocol !== "https:" ||
  !allowed ||
  target.username !== "" ||
  target.password !== "" ||
  !allowedPorts.has(target.port || "443")
) {
  throw new Error("Redirect target is not allowed");
}

return target.href;
~~~

This example assumes `allowedHosts` and `allowedPorts` have been canonicalized using the same rules, and that the runtime's URL parser is the standard parser for the application. If subdomains are permitted, use exact DNS label checks. If redirecting to a relative URL, explicitly define how to resolve it against a trusted base URL. Never use a client-supplied URL as its own base URL.

## 6. Unicode: Normalizing by Field Semantics

Unicode allows certain characters to be represented by multiple code point sequences. For example, an accented letter can be represented by a precomposed character or a base character plus a combining mark. Two strings may look identical while having different bytes.

### NFC and NFKC

- **NFC** combines canonically equivalent sequences into precomposed form where possible. This is usually the right choice when comparing Unicode text in canonical form while staying close to character meaning.
- **NFKC** additionally applies compatibility mappings, collapsing full-width characters, ligatures, or presentation forms. This can be useful for certain search fields or identifiers, but can also alter meaning and distinctions that the product wants to preserve.

Do not choose NFKC merely because it is "stronger." For usernames, account names, or identifiers, define an explicit policy taking Unicode security profiles and confusable characters into account. Unicode normalization does not eliminate visually similar characters across different scripts.

### Case Folding and Locale

Lowercasing with a locale-dependent function can produce different results across environments. For case-insensitive identifiers, use the case folding rules defined for that field type rather than arbitrarily calling a machine-locale lowercase function.

Email also requires its own policy: the domain is case-insensitive per DNS, while the local part has complex technical rules and mail systems may handle it differently. Do not blindly lowercase an entire email address and assume that canonicalization is valid for every provider.

### Preserving the Display Value

If a username needs to be canonicalized for comparison, you can store both the original display value and the canonicalized comparison key, under explicit rules. Do not overwrite display data with the canonical form if doing so loses the user's intended spelling.

Example:

~~~text
displayName = originalUserInput
comparisonKey = canonicalizeUsername(originalUserInput)
~~~

A unique constraint should be placed on `comparisonKey` if the identity policy treats canonically equivalent forms as the same username. Race conditions must be handled at the database level, not just by checking before inserting.

## 7. IP Addresses and Network Policies

IP addresses are typically received as text, but network policies should be applied to the parsed binary address structure.

### IPv4 and IPv6

An address can have multiple valid textual representations, especially in IPv6: uppercase/lowercase hex digits, zero-compression groups, and canonical formatting rules. Use an IP parser library to convert to binary form or an address object, then compare against parsed CIDRs.

Do not parse IPs manually with regexes or by splitting strings on dots/colons. Some runtimes support shorthand IPv4 forms or special representations; if the application only allows standard dotted-decimal IPv4, require that exact form via the parser and reject others.

### IPv4-Mapped IPv6

An IPv4 address can be represented as an IPv4-mapped IPv6 address in some network APIs. If a policy applies to both IPv4 and IPv6, define how this address type is handled. One layer may treat the address as IPv6 while another converts it to IPv4; CIDR policies must be consistent.

### Do Not Trust Arbitrary Proxy Headers

Headers such as `X-Forwarded-For` or `Forwarded` may contain client-supplied addresses. Read them only from configured trusted proxies; parse the list according to protocol rules and determine the client address along the trusted proxy chain. Canonicalize the address before comparing against network policies, and never let clients self-declare IPs used for authorization or rate limiting.

## 8. File Paths: Canonicalize Before Directory Checks

File paths are one of the canonicalization cases with direct security impact. Operating systems and filesystems may interpret separators, dot segments, symbolic links, reserved names, and case sensitivity according to their own rules.

A simple string check such as "the path starts with the upload directory" is not enough to prevent path traversal.

### Forms to Watch Out For

- Dot segments: `../` or `./`.
- Percent-encoded separators or dots: `%2f`, `%5c`, `%2e`.
- Windows separators: backslash and forward slash.
- Absolute paths or drive prefixes such as `C:`.
- UNC paths or network shares.
- Names with trailing dots/spaces that the filesystem may handle specially.
- Symbolic links pointing outside the root directory.
- Case sensitivity differences between the filesystem and application-level comparisons.

### How to Handle Them

Prefer a design where the client sends a server-issued storage key instead of an arbitrary path. The server maps the key to a private storage location without concatenating client-supplied names directly into filesystem paths.

If the business logic genuinely requires accepting a relative path:

1. Parse according to the target operating system/runtime rules.
2. Reject absolute paths, drive prefixes, UNC paths, and disallowed components.
3. Resolve the path relative to a fixed root directory.
4. Verify the resolved path lies inside the root using a path-aware comparison, not a simple string prefix check.
5. Account for symbolic links and filesystem permissions; ensure the file open operation uses the exact checked target.
6. Enforce access permissions and restrict allowed file operations.

Pseudocode example:

~~~text
root = realPath(configuredUploadRoot)
candidate = resolve(root, validatedRelativePath)
resolved = realPath(candidate)

if not isWithinDirectory(resolved, root):
    reject()

openFileSafely(resolved)
~~~

This illustrates the principle, not a complete implementation. `realPath` can fail if the file does not yet exist; symlink checks and race conditions require appropriate filesystem APIs. Between the check step and the open step, another process could swap a symlink or entry. For sensitive systems, use APIs that open relative to a directory handle (such as `openat` with appropriate flags on supported platforms), avoid unintended symlink traversal, and operate on the opened file descriptor.

### Archive Extraction

When extracting ZIP or other archives, each entry may contain relative paths, cross-platform separators, or dot segments. Canonicalize each entry according to the target filesystem rules and verify it lies inside the extraction directory. Do not trust entry names simply because the archive was uploaded by a legitimate user. Limit the number of entries, total extracted size, compression ratio, and processing time to mitigate zip bombs.

## 9. Applying the Same Canonicalization to Policy and Data

A subtle bug occurs when the request is canonicalized while the policy stays raw, or vice versa. For example, the request hostname is lowercased and IDNA-converted, whereas the allowlist contains unconverted Unicode. Comparisons may fail or create unintended exceptions.

Establish a policy management workflow:

1. When a policy is entered or configured, parse and canonicalize policy values using the same library and version used for requests.
2. Validate the policy before activation. Reject ambiguous or uncanonicalizable entries.
3. Store the canonical form, or store both the raw value and canonical value for auditing.
4. When a request arrives, canonicalize using the same rules.
5. Compare the canonical value against the canonical policy value.
6. When updating the algorithm, version the policy or migrate data in a controlled manner; never leave half the system using old rules and the other half using new rules.

Host allowlist example:

~~~text
configuredHosts = [
    "EXAMPLE.COM",
    "api.example.com."
]

canonicalAllowedHosts = configuredHosts.map(canonicalizeHost)

requestHost = canonicalizeHost(parsedUrl.hostname)

if requestHost not in canonicalAllowedHosts:
    deny()
~~~

In a real implementation, `canonicalizeHost` must explicitly define IDNA, trailing dot, and hostname rules. If a policy allows all subdomains, represent the policy with an explicit rule type rather than storing an ambiguous suffix string.

### Do Not Enforce Policy on the Display Form

The display value and the policy value may differ. For example, a user may want to preserve original casing in their name, while the comparison policy uses NFC and case folding. Name variables clearly to avoid confusion:

~~~text
rawInput
parsedValue
canonicalValue
displayValue
policyDecision
~~~

Do not reuse `displayValue` for authorization checks if it has not been canonicalized per policy. Nor should `canonicalValue` be used as display content if it alters the user's intended spelling.

## 10. Canonicalization and Other Points of Use

Canonicalization enables accurate comparison, but does not replace protections at sinks:

- **SQL:** Canonicalize business identifiers before lookup if required by the contract, but always use parameterized queries for values. Never concatenate canonicalized strings into SQL.
- **HTML/JavaScript:** Canonicalizing names or content for comparison does not make them safe to render. Still apply appropriate output encoding or DOM APIs.
- **URL:** Canonicalize and validate URLs before deciding to redirect or fetch. When placing a URL inside an HTML attribute, still encode the attribute.
- **Shell:** Canonicalizing a key or resource name does not make it a safe command argument. Avoid shell invocation and pass separate arguments against an allowlist.
- **Log:** Log structured canonicalized values when correlation is needed, while safely representing control characters and masking sensitive data.
- **Signatures and hashes:** If multiple systems sign the same JSON object, a consistent canonical serialization rule is required—such as standardizing key ordering and number representation per a chosen specification. Do not sort or stringify arbitrarily and assume signature equivalence.

Every sink still needs its own protective API. Canonicalization is not a sanitizer, output encoding, or authorization mechanism.

## 11. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing before decoding/canonicalizing | Alternate representations can bypass policy | Parse and canonicalize per format before comparing |
| Decoding multiple times | Value changes after inspection | One layer responsible for each encoding layer |
| Using generic regexes for all URLs/paths | Misses parser and filesystem rules | Use standard parsers, path-aware APIs, and typed policies |
| Lowercasing every string | Alters case-sensitive identifiers | Only case-fold fields with case-insensitive semantics |
| Using NFKC for all content | May collapse characters and alter meaning | Select normalization form by field type and policy |
| Canonicalizing requests but not allowlists | Inconsistent comparisons | Canonicalize both policy data and input data with the same algorithm |
| Checking paths with string prefixes | Path traversal or symlinks can escape root | Resolve paths and check per filesystem semantics |
| Checking one file and reopening by another path | TOCTOU or symlink race | Open safely and operate on the checked handle |
| Using canonicalized host while ignoring DNS/redirects | SSRF or off-policy network access | Control target IPs, redirects, and proxies at connection layer |
| Assuming canonicalized data is safe | XSS, SQL, or command injection can still occur | Protect specifically at each sink |

## 12. Testing Canonicalization and Policy

Testing should not rely solely on one valid string and one invalid string. Construct equivalence classes, boundary groups, and inputs that are interpreted differently across layers.

### Minimum Test Suite

- **Idempotence:** `canonicalize(canonicalize(x))` must equal `canonicalize(x)`.
- **Equivalence:** Forms considered equivalent by policy must yield the same canonical value.
- **Distinction:** Values considered distinct by business logic must not be erroneously collapsed.
- **Invalid input:** Unparseable values must be rejected; never return a default value that could bypass policy.
- **Decode count:** Double-encoded strings must not transform unexpectedly across layers.
- **Policy parity:** The same normalization function must be used for policy entries and request values.
- **Cross-layer parity:** Proxies, routers, frameworks, and applications must agree on the path/host/URL protected by policy.
- **Filesystem race:** Test symlinks, entry swaps between check and open, and archive traversal paths.

### Example Test Cases

| Case | Input A | Input B | Expected |
|---|---|---|---|
| Hostname case | EXAMPLE.COM | example.com | Same canonical host |
| Unicode NFC | Composed form | Equivalent decomposed form | Same comparison key if policy selects NFC |
| Case-sensitive opaque ID | AbC123 | abc123 | Distinct if contract is case-sensitive |
| URL dot segment | /a/../admin | /admin | Same path after standard parser if URL semantics specify |
| Double encoding | %252e%252e%252f | ../ | Must not decode multiple times into a different path after inspection |
| File path traversal | uploads/../secret | secret | Reject if resolved outside upload root |
| IPv6 notation | Two valid forms of the same address | Equivalent compressed form | Same address object after parsing |
| Host suffix | example.com.attacker.invalid | example.com | Must not be treated as an allowed subdomain |

Expectations in this table depend on each field's contract. For example, a URL parser may normalize dot segments, whereas a filesystem policy must follow filesystem semantics. Tests must verify the application's actual parser and runtime.

### Testing Policy Changes

When modifying a canonicalization algorithm, run tests across all existing policy entries before rollout. A change in Unicode, IDNA, or path normalization can cause two old entries to converge into a single value, triggering unique constraint collisions or expanding policy scope. Plan for collision detection, duplicate entry handling, and controlled rollout of the new version.

## Conclusion

Canonicalization must take place before comparison or policy enforcement so that all layers evaluate a representation with consistent semantics. Parse and decode exactly once, canonicalize according to the semantics of each data type, apply the same algorithm to both requests and policies, and then validate and authorize on the canonical value. For URLs, Unicode, IPs, and file paths, use specialized parsers/APIs and test for cross-layer differentials. Canonicalization makes policy decisions more reliable; it does not replace validation, authorization, sanitization, or output encoding.
