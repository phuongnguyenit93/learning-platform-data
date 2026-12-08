# Canonicalization before policy checks

## 1. Why canonicalize before checking policies?

An input value can have multiple representations yet be interpreted by the system as the same resource or identity. For example, a URL can contain percent-encoding; a path can contain `.` and `..` segments; a domain name can use Unicode or Punycode; a Unicode string can be represented by different combinations of code points; a request can contain duplicate parameters or headers formatted in multiple ways.

If the API enforces permissions on one representation while the router, proxy, cache, filesystem, or dependency uses another, an attacker can create a **parser differential**: each component interprets the request differently. In that case, the policy may allow one value while the execution component accesses a different resource.

Canonicalization is the process of converting data into a standard, consistent representation according to protocol or business semantics. In API security, the goal is to ensure every subsequent step sees the same value parsed and normalized under the same rules.

Examples:

- Policy checks the path `/public/../admin` before normalization and concludes it lies under `/public`; the router normalizes it to `/admin`.
- The gateway checks a lowercased host, while the backend uses a different `Host` or an unverified `X-Forwarded-Host` to build URLs.
- The cache uses the first query parameter while the application uses the last value when duplicate parameters appear; the cache and authorization no longer agree on the resource.
- One layer decodes `%252e%252e` once, and another layer decodes it again to get `..`, changing path boundaries.
- Policy compares usernames in Unicode NFC form while a database or another service compares unnormalized strings, causing two identities to be treated as identical in one place and distinct in another.

Core rule: **parse strictly, canonicalize once according to the right semantics, validate on the canonicalized value, and then use that exact value for authorization, routing, and data operations.**

## 2. Distinguishing parsing, canonicalization, validation, and authorization

These steps are related but answer different questions:

| Step | Question | Example |
|---|---|---|
| Parsing | Do the input bytes have valid protocol structure? | Parsing request target, JSON, headers, and encoding |
| Canonicalization | Are there equivalent representations that must be reduced to one form? | Normalizing path, Unicode, or hostname per chosen rules |
| Validation | Does the parsed/canonicalized value satisfy schema and constraints? | Properly formatted UUID, page size within limits |
| Authorization / policy | Is the principal permitted to perform the action on this resource/value? | User has permission to read the corresponding object and fields |
| Business rule | Is the operation valid in the current business state? | A shipped order cannot change its shipping address |

Canonicalization does not replace validation. A canonicalized URL can still point to a disallowed host. A valid path can still belong to a different tenant. A normalized Unicode string can still contain characters unacceptable to the business logic.

Authorization also cannot inspect only raw strings. The policy must receive the exact resource representation that the execution layer will use. If the router, cache, or repository interprets it differently, permission checks can become meaningless.

## 3. Secure processing pipeline

A general pipeline for API requests:

~~~text
Raw HTTP bytes
     |
     v
Size limits / framing / encoding
     |
     v
Strict protocol-compliant parsing
     |
     v
Data-type-specific canonicalization
     |
     v
Schema + syntax + semantic validation
     |
     v
Authentication / principal context
     |
     v
Authorization on canonical resource and action
     |
     v
Business invariant + transaction
     |
     v
Execute using the exact checked value
~~~

In practice, authentication can occur before or in parallel with parsing some components, but unverified input must never be used as identity. Body/header limits must be applied before parsers allocate large resources. The critical point is that the policy must not inspect one representation while the execution layer re-parses or re-normalizes it differently.

Implementation principles:

1. Limit raw request bytes and structure at both the edge and the application.
2. Use standard, strict, consistent parsers; reject ambiguous framing or encoding.
3. Convert input into structured data types rather than passing raw strings through multiple layers.
4. Canonicalize per data type; do not use a single normalize function across all fields.
5. Validate on the canonical value and enforce length/size limits after normalization.
6. Check permissions on the exact object, tenant, property, and action that will be used.
7. Pass canonical values or typed objects down to the router/service/repository; never decode again.
8. Log safe representations or fingerprints, never secrets or sensitive raw payloads.

## 4. Canonicalization rules must match semantics

No single normalization fits every string. Rules depend on whether the data is a path, hostname, username, email, monetary amount, token, query parameter, or free-form content.

| Data type | Possible canonicalization needed | What to avoid |
|---|---|---|
| URI/path | Rule-based percent-decoding, dot-segment handling, path policy | Repeated decoding, inconsistent segment boundary changes |
| Hostname | Lowercase DNS name, IDNA/Punycode per policy | Trusting arbitrary `Host` headers or inconsistent Unicode comparisons |
| Unicode identifier | NFC or published Unicode/PRECIS profile | Applying NFKC arbitrarily to free text or secrets |
| Query parameter | Rules for duplicates, order, encoding, and data type | Letting proxy and application pick different values |
| JSON | Strict parser, duplicate-key policy, clear numeric types | First-wins vs. last-wins discrepancies across libraries |
| HTTP header | HTTP-compliant parser, standard OWS and duplicate header handling | Custom splitting or joining headers with ad-hoc rules |
| IP address | Parse into binary address type, handle IPv4-mapped IPv6 | Textual string comparison or accepting ambiguous numeric forms |
| File path | Resolve within allowed root and check symlinks | Filtering only `../` strings |
| Token/secret | Preserve exact bytes/string per protocol format | Lowercasing, Unicode normalizing, or trimming arbitrarily |

Do not sanitize all inputs by stripping unusual characters. Doing so can turn two distinct values into one valid value unexpectedly, breaking signatures, identities, or policies. For ambiguous representations, rejecting is usually safer than guessing intent.

## 5. URI and path: percent-encoding, dot segments, and double decoding

### 5.1 Percent-encoding

URIs can represent a byte using `%HH`. For example, `%2F` is the slash byte `/`, and `%2E` is the dot `.`. Request-processing components may decode at different stages. If the gateway, router, and application do not agree, a string can change structure after the policy has run.

Examples:

~~~text
/files/public/report.pdf
/files/public%2Freport.pdf
/files/public/%2e%2e/private/secret.txt
/files/%252e%252e/private/secret.txt
~~~

After one decode, `%252e` becomes `%2e`; if a downstream component decodes again, it becomes a dot. This is a form of double decoding. Never decode recursively until a string looks normal.

Safe rules:

- Use a maintained, protocol-compliant URI parser.
- Explicitly define which component decodes the path and how many times.
- Reject malformed percent-encoding, invalid bytes, or representations unsupported by the endpoint.
- Do not decode segment delimiters if a downstream router might interpret them differently; consider rejecting encoded slashes/backslashes.
- Do not concatenate a raw path with a filesystem path or route before checking.
- Pass the parsed/canonicalized path into authorization and routing.

### 5.2 Dot-segments and path traversal

Paths containing `.` and `..` can change location after normalization. Example:

~~~text
/api/public/../admin/users
~~~

If the policy only checks the prefix `/api/public` on the raw string, while the router removes `public/..`, the request can reach `/api/admin/users`.

Do not rely solely on `startsWith("/public")`. Parse the path into segments, apply a uniform dot-segment rule, and check boundaries by segment. `/publicity` is not a child of `/public`; simple string prefix matching is error-prone.

For API routes, it is best to reject paths containing dot segments if the application has no valid need for them. If they must be supported, normalize before routing and ensure proxy and backend produce the same result.

### 5.3 Backslashes and other separators

Some runtimes or filesystems treat backslash as a path separator; some URI parsers treat only slash as a separator. Windows paths can have drive letters, UNC paths, or device namespaces. Do not assume slash and backslash have the same semantics across all layers.

If an endpoint accepts a filename or path:

- Prefer accepting a server-generated file ID instead of an arbitrary path.
- If a path is required, parse according to the target filesystem and reject disallowed drive/UNC/device paths.
- Resolve the path under a fixed root and verify the result remains inside that root.
- Handle symlinks and race conditions; checking strings before opening a file is insufficient.
- Open files using handle-safe APIs if the platform supports them, avoiding TOCTOU between checking and using.

### 5.4 Do not normalize twice

A common bug is the gateway decoding the path for policy checks, and then the framework decoding it again when routing. Choose one layer as the canonical parser or ensure layers share compatible configuration and tests. If the application only receives the raw URI, do not assume the proxy already normalized it unless the cross-hop contract is defined and verified.

## 6. Unicode and identifiers

Unicode allows the same visible character to be represented by a precomposed code point or a sequence of a base character plus combining marks. For example, an accented character can have composed or decomposed forms. Two visually identical strings can have different bytes and different comparison outcomes.

### 6.1 NFC and NFKC

- **NFC** normalizes canonically equivalent sequences into one composed standard form.
- **NFKC** also applies compatibility mapping, which can collapse compatibility characters such as certain full-width or presentation forms.

For identifiers such as usernames or tenant slugs, an organization may choose NFC or an appropriate Unicode/PRECIS profile and apply it consistently during registration, login, lookup, and comparison. NFKC can be useful in some identifier policies but can also alter data meaning; do not apply it arbitrarily.

For free-form content such as display names, notes, or user text, it is usually best to preserve original content for display and generate a separate representation for search/comparison under a distinct policy.

### 6.2 Case folding and locale

Do not use default-locale `toLowerCase()` to normalize identifiers. Some languages have different upper/lowercase rules. Use locale-independent case folding or the chosen profile for the identifier type.

Do not lowercase every string. Passwords, API tokens, signatures, case-sensitive codes, and binary data must be preserved in their original format. Email local-parts also have specific rules; if the product wants case-insensitive comparison, define a business policy and apply it consistently rather than arbitrarily lowercasing the entire address.

### 6.3 Confusables and mixed-script

Certain characters from different scripts look nearly identical, such as Latin and Cyrillic letters. Canonicalization cannot fully solve homograph issues. For domains, usernames, tenant slugs, or security-sensitive identifiers:

- Restrict allowed scripts if the business permits.
- Detect mixed-script or confusable characters following Unicode security guidance.
- Display Punycode or warnings when needed for internationalized hostnames.
- Never use display form as the authorization key; use the verified canonical identifier.
- Consider review/claim workflows for tenant names and domains.

## 7. Hostnames, IDNA, and the Host header

Hostnames can be represented in uppercase/lowercase, with a trailing dot, in Unicode, or in Punycode. DNS names are case-insensitive, but URL strings and application configs may have different rules.

For hostnames used in allowlists or routing:

1. Parse the URL using a URI parser; never split host manually with `split(":")` because IPv6 and userinfo complicate syntax.
2. Extract the hostname from the parsed URL structure.
3. Convert internationalized domains through the chosen IDNA profile to obtain a uniform ASCII/Punycode form.
4. Normalize casing per DNS semantics and handle trailing dots per policy.
5. Compare domains on label boundaries; `example.com.attacker.test` does not belong to `example.com`.
6. Check port, scheme, userinfo, and hostname against the allowlist.
7. Use the verified canonical hostname for policy and connections.

Do not use a simple `host.endsWith("example.com")` check. It can accept `notexample.com`. If subdomains are allowed, compare exact `host == example.com` or a suffix preceded by a dot, according to policy.

The `Host` header affects virtual hosting, redirects, absolute URLs, and caches. Accept only configured public hosts. Edge reverse proxies must strip or overwrite client-sent forwarding headers; the backend must trust `Forwarded`/`X-Forwarded-Host` only from authenticated proxies. Never build password-reset links, callback URLs, or origin policies from an arbitrary `Host`.

## 8. Query parameters and duplicate parameters

A URL can contain repeated parameters:

~~~text
/api/users?role=user&role=admin
~~~

Frameworks may:

- Take the first value.
- Take the last value.
- Return a list of multiple values.
- Reject requests with duplicates.

If the gateway checks the first value (`user`), while the application uses the last value (`admin`), the policy can be bypassed.

For each endpoint, clearly define:

- Which parameters are allowed to appear multiple times, such as filters or ID lists.
- Which scalar parameters must appear at most once.
- Whether parameter order is meaningful.
- How empty values, missing values, and encoded separators are handled.
- Whether both encoded and unencoded parameter names are accepted.

For sensitive scalar parameters such as `tenant`, `role`, `redirect_uri`, `sort`, `pageSize`, or `signature`, reject duplicates instead of picking one value. Parse into a structured map/list and validate; do not re-parse the query string in the service layer.

Do not assume `+` always equals space. That rule belongs to form URL encoding (`application/x-www-form-urlencoded`); general URI queries can carry literal plus signs. Use a parser matching the `Content-Type`/context and test against the framework's actual parser.

## 9. JSON, duplicate keys, and data types

In practice, JSON objects can contain duplicate member names:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Different parsers may keep the first value, keep the last value, or reject it. If the WAF and application behave differently, attackers can exploit parser differentials. For sensitive requests, use a strict parser that rejects duplicate keys.

Points to define:

- Limits on body size, nesting depth, string length, number of properties, and array element count.
- Reject invalid encodings and unsupported `Content-Type`s.
- Avoid ambiguous type coercion, such as string `"true"` to boolean or `"001"` to number if the contract disallows it.
- Clearly specify numeric types, precision, and limits; avoid floating-point for money.
- Handle `null`, missing fields, and fields with default values distinctly.
- Reject unknown fields for sensitive requests or use an allowlist schema.
- Disallow duplicate properties after applying aliases or naming strategies.

For money, quotas, IDs, or high-precision values, use decimal/integer types with explicit bounds. Do not let `1`, `1.0`, `1e0`, `-0`, or out-of-range numbers be interpreted differently across validator, application, and database.

If the API signs JSON payloads, use the exact canonicalization algorithm specified by the signing protocol. Never re-serialize JSON with arbitrary field order or number formatting and expect the signature to retain the same semantics.

## 10. HTTP headers and request framing

Headers have their own rules for names, whitespace, repeated values, and hop-by-hop headers. Header names are case-insensitive in HTTP, while many header values have specific semantics and cannot be arbitrarily lowercased.

Risks:

- Duplicate `Content-Length` or conflicting `Content-Length` and `Transfer-Encoding`.
- Client-sent forwarding headers appended rather than stripped by a proxy.
- `Host` and `:authority` differing between HTTP/1.1 and HTTP/2.
- Proxy and backend folding repeated headers differently.
- Whitespace or control characters handled inconsistently by parsers.

Use maintained HTTP parsers/proxies; reject ambiguous request framing; do not manually concatenate sensitive headers. In particular, never let a WAF inspect one body boundary while the backend uses a different boundary. Test HTTP/1.1, HTTP/2, HTTP/3 paths, and protocol downgrades if the architecture supports them.

For bearer tokens in `Authorization`, preserve the exact token value per protocol syntax. Do not lowercase, Unicode-normalize, or put tokens in URLs. Never use custom client-sent headers to override a verified principal or tenant context.

## 11. IP address canonicalization and SSRF

IP addresses have multiple textual forms. IPv6 can use upper/lowercase, zero compression, or IPv4-mapped IPv6. Some legacy parsers also accept integer, octal, or hexadecimal IPv4 forms. If an allowlist compares strings, alternate representations can bypass checks.

### 11.1 Parse IPs into address types

When checking IPs:

- Use a standard IP parser and convert to a binary representation/address type.
- Accept only system-supported IPv4/IPv6 syntax; reject ambiguous legacy forms.
- Normalize IPv4-mapped IPv6 per policy so private IPv4 addresses are not missed.
- Match subnets using CIDR operations on parsed addresses, not string prefixes.
- Classify loopback, private, link-local, multicast, unspecified, reserved, and metadata addresses by environment.

### 11.2 URL fetch and SSRF

For image fetch, webhook test, URL import, or link preview endpoints, canonicalization is part of SSRF defense:

1. Parse the full URL; allow only required schemes, typically HTTPS.
2. Reject userinfo, fragments, or disallowed ports if unnecessary.
3. Canonicalize the hostname via IDNA and check allowlists/domain boundaries.
4. Resolve all A/AAAA records and check every address; reject private, loopback, link-local, metadata, or disallowed internal network destinations.
5. Connect to the exact checked address or enforce equivalent egress policy; prevent DNS rebinding between check and connection.
6. Disable redirects or re-validate every redirect from scratch, including scheme, hostname, DNS, and target IP.
7. Bound connect/read timeouts, redirect count, response size, and transfer duration.
8. Do not forward user `Authorization`/cookies to target hosts.

Checking only the initial URL is insufficient. DNS may return a different address on the next resolution; a redirect can move from a public host to an internal address. Network egress policy is a vital supplementary defense.

Do not use `startsWith` or simple regexes to check hosts. Do not resolve and check the IP only to let the HTTP client re-resolve the domain independently without pinning to the verified address.

## 12. File path canonicalization

If an API accepts filenames or paths, do not concatenate input directly onto the storage directory:

~~~java
Path target = baseDirectory.resolve(userInput);
~~~

That snippet is only safe with proper parsing, normalization, and containment checks. A conceptual pattern:

~~~java
Path root = baseDirectory.toRealPath();
Path candidate = root.resolve(validatedRelativePath).normalize();

if (!candidate.startsWith(root)) {
    throw new AccessDeniedException("Invalid path");
}
~~~

`startsWith` on `Path` uses filesystem-component semantics, unlike `String.startsWith`, yet this example still does not solve all symlink/TOCTOU risks. If an attacker can create or swap a symlink between the check and opening the file, the path can escape the root after validation. Use handle-safe file-opening APIs/`SecureDirectoryStream` when supported by the platform, control directory write permissions, and avoid directories modifiable by untrusted principals.

Better yet, have the API accept a server-issued file ID and map that ID to an internal object storage key after authorization, rather than accepting filesystem paths.

## 13. Canonicalization and authorization must use the same resource

This is the most critical point in policy design. Every component must agree on the resource being evaluated:

| Component | What must be aligned |
|---|---|
| CDN/reverse proxy | How `Host`, path, query, and request framing are parsed |
| WAF/API gateway | Which routes and parameters are inspected |
| Router/framework | Which canonical path and parameters are actually dispatched |
| Authentication layer | Tokens/credentials parsed per exact protocol |
| Authorization service | Object/tenant/property evaluated by canonical identifier |
| Cache | Key accurately represents resource and policy scope |
| Repository/database | Queries use the exact validated object ID, tenant, and filters |
| Filesystem/HTTP client | Actual destination matches the validated and authorized destination |

Do not check permissions on `/documents/a%2Fb` and then let the repository or file service decode it to `a/b`. Do not authorize a URL for host A and then let redirects/the HTTP client connect to host B. Do not build a cache key from the raw query if the application interprets queries under different rules.

Creating typed value objects such as `CanonicalPath`, `ValidatedHost`, `TenantId`, `NormalizedUsername`, or `ResolvedDestination` separates parsed/validated data from raw strings. Constructors should restrict instantiation so code cannot mark unchecked input as canonical.

## 14. Request signatures and canonicalization

Some APIs sign requests or webhooks using HMAC or digital signatures. A signature verifies data only if client and server construct the same canonical representation.

Components typically signed:

- HTTP method.
- Canonical path and query.
- Selected headers.
- Hash of the request body.
- Timestamp, nonce, or request ID.

Conceptual example:

~~~text
canonicalRequest =
    METHOD + "\n" +
    CANONICAL_PATH + "\n" +
    CANONICAL_QUERY + "\n" +
    CANONICAL_HEADERS + "\n" +
    BODY_HASH
~~~

Do not invent custom canonicalization rules when an official protocol/SDK exists. Strictly follow the specification for header ordering, whitespace trimming, percent-encoding, query sorting, body representation, and hash algorithms. If the client signs raw bytes while the server re-signs parsed JSON, the two sides can compute different signatures or introduce verification flaws.

Workflow:

1. Bound and parse the request strictly per protocol.
2. Build the canonical representation matching the signature specification.
3. Verify the signature in constant time when comparing MACs.
4. Check timestamp, nonce, and replay window.
5. Only after verification, trust claims about the sender.
6. Continue business validation and authorization; a valid signature does not mean the sender can access every resource.

Canonicalization for signatures and canonicalization for routing may have different goals. Define each clearly and do not substitute one's output for the other unless permitted by the specification.

## 15. Canonicalization, cache keys, and idempotency

If the cache, rate limiter, or idempotency store uses a different representation from the application, the same business request can produce multiple keys, or distinct requests can collide incorrectly.

Example:

~~~text
/api/orders?status=OPEN&page=1
/api/orders?page=1&status=OPEN
~~~

If query order does not affect semantics, both requests can share the same canonical query key. However, if duplicate parameters are allowed or order is significant, do not sort or drop duplicates arbitrarily.

For idempotency:

- Derive the request fingerprint from principal/tenant, operation, canonical parameters, and body hash per contract.
- Do not include raw tokens in the idempotency key.
- Partition keys by tenant or appropriate principal to avoid cross-customer collisions.
- Reject reusing the same key with a different payload if required by the contract.
- Keep the same canonicalization version for the lifetime of the key.

For caching:

- Canonicalize before building the key.
- The key must reflect tenant, principal/policy scope, and response variants that genuinely alter content.
- Do not store sensitive responses in a shared cache merely because the URL matches.
- Do not let a cache hit bypass authorization if data depends on current permissions.

## 16. Pipeline example in Java/Spring

The example below illustrates structure, not a universal canonicalization library for every endpoint:

~~~java
public record CanonicalDocumentPath(String value) {
    public static CanonicalDocumentPath parse(String raw) {
        ParsedPath parsed = strictPathParser.parse(raw);

        if (parsed.hasMalformedEncoding()
                || parsed.hasUnsupportedSeparator()
                || parsed.hasAmbiguousDotSegment()) {
            throw new BadRequestException("Invalid document path");
        }

        String canonical = parsed.canonicalValue();
        if (!canonical.startsWith("/documents/")) {
            throw new BadRequestException("Invalid document path");
        }

        return new CanonicalDocumentPath(canonical);
    }
}
~~~

Controller/service using the canonical value:

~~~java
public DocumentResponse getDocument(
    Principal principal,
    String rawPath
) {
    CanonicalDocumentPath path =
        CanonicalDocumentPath.parse(rawPath);

    Document document = repository
        .findByTenantAndCanonicalPath(principal.tenantId(), path)
        .orElseThrow(NotFoundException::new);

    policy.requireCanRead(principal, document);
    return responseMapper.toAllowedView(principal, document);
}
~~~

Key takeaways:

- `strictPathParser` is a specifically chosen and configured parser; do not write a custom parser using string replace.
- Tenant is obtained from the verified principal/context, not from the raw path or body.
- The repository receives a typed canonical path and tenant scope.
- Authorization checks the loaded object within the right tenant.
- The response mapper returns only allowed properties.
- Do not pass `rawPath` down to another service for it to decode again.

If the routing framework already decodes paths before the controller runs, understand clearly whether the framework provides the raw URI or decoded path. Place canonicalization at a boundary with sufficient information and test through the actual running proxy/router.

## 17. Testing canonicalization and parser differentials

Tests must cover valid values, equivalent representations, and ambiguous inputs:

| Category | Example input | What to verify |
|---|---|---|
| Percent encoding | `%2F`, `%2e`, `%252e` | Different layers do not decode a different number of times |
| Dot segment | `a/../admin`, `./file` | Policy and router use the same path |
| Backslash | `..\secret`, `%5c` | Cannot escape root or switch routes |
| Unicode | NFC/NFD, full-width, mixed-script | Identifiers compare consistently; free text is preserved |
| Hostname | Uppercase, trailing dot, IDN/Punycode | Allowlist compares exact domain boundaries |
| Query duplicate | `role=user&role=admin` | Duplicate scalars are rejected or handled per contract |
| Query encoding | `%26`, `%3D`, `+` sign | Parser does not split parameters differently between gateway and app |
| JSON duplicate | Two `role` keys | Strict parser rejects |
| JSON number | `1`, `1.0`, `1e0`, `-0` | Schema and business logic use the same type/precision |
| Header | Repeated headers, whitespace, conflicting framing | Proxy and backend reject/interpret consistently |
| IP | IPv4-mapped IPv6, private IPv6, legacy formats | Allowlist operates on parsed addresses |
| URL fetch | Redirects, DNS changes, private IPs | Cannot connect to out-of-policy destinations |
| File path | Symlinks, UNC, drive paths, traversal | Actual opened file remains within the allowed root |
| Signature | Altered header/query/body encodings | Client/server canonicalize per exact specification |

### 17.1 End-to-end testing across all hops

Send requests through the CDN, WAF, gateway, reverse proxy, and application just like production. Record the canonical route or request ID at each hop to verify the same request is understood identically. Do not rely solely on calling controllers directly or mocking parsers.

Test in both directions: rejected requests must produce no side effects; valid requests must act on the exact authorized object. Also test caches, audits, file storage, and outbound connections when endpoints have those dependencies.

### 17.2 Property-based and fuzz testing

Generate variants of percent-encoding, Unicode normalization, duplicate queries, header ordering, path separators, and JSON members to uncover parser differentials. For each canonical input, verify equivalent representations follow a single rule; ambiguous or invalid representations must be rejected consistently.

Do not run fuzzing in production in ways that generate load or touch real resources. Run tests in test environments with synthetic data and resource limits.

## 18. Logging and observability

To investigate parser differentials, observe how requests are parsed without storing secrets:

- Request ID/correlation ID across hops.
- Canonicalized route/template, without necessarily storing the full raw path.
- Parser/canonicalization version or policy version.
- Validation outcomes: malformed encoding, duplicate parameter, invalid host, or path ambiguity.
- Verified host/scheme and trusted peer proxy.
- Cache status, actual route, and selected upstream.
- Policy decision: principal, tenant, action, controlled resource ID, and allow/deny outcome.

Do not log `Authorization`, cookies, full signed URLs, query tokens, or sensitive bodies. If comparing raw and canonical representations is needed, use keyed fingerprints or redacted data; restrict log access and retention.

Monitor for signals:

- A request allowed by the edge but rejected by the backend due to differing path/host.
- Rising rates of malformed encoding or duplicate parameters.
- Mismatches between cache keys and canonical routes.
- Non-allowlisted hosts or frequent redirects toward internal networks.
- A principal repeatedly probing encoding variants around a resource ID.
- Request signature failures after proxy/parser changes.

## 19. Common design mistakes

1. **Authorizing before canonicalization:** policy inspects a different string than the actual resource.
2. **Decoding multiple times:** `%252e` can turn into a dot across multiple layers.
3. **Using regex instead of a URI parser:** misses IPv6, userinfo, encoding, or segment boundaries.
4. **Checking only string prefixes:** `/publicity` can be mistaken for a child of `/public`.
5. **Ignoring duplicate parameters/keys:** gateway and backend pick different values.
6. **Normalizing all strings identically:** alters passwords, tokens, signatures, or free-form content.
7. **Relying on an unverified `Host` header:** generates redirects or URLs to an attacker's domain.
8. **Checking DNS then letting the client re-resolve:** opens DNS rebinding/SSRF.
9. **Filtering IPs by string prefix:** misses IPv6 or equivalent address forms.
10. **Normalizing paths without handling symlinks:** actual files can still escape the root.
11. **WAF and backend using different parsers:** enables request smuggling or route bypasses.
12. **Re-canonicalizing in a later layer:** the checked value and used value diverge.
13. **Unit-testing only the parser:** misses actual proxy, cache, router, and dependency behavior.

## 20. Canonicalization review workflow per endpoint

For each endpoint:

1. List all inputs affecting resource identification, routing, caching, filesystem, outbound network, and policies.
2. Define parsers and canonicalization rules for each data type; document the responsible component.
3. Bound raw bytes, headers, body, nesting, and element counts before parsing.
4. Reject malformed encodings, duplicate scalars, or ambiguous representations unsupported by the contract.
5. Construct typed canonical values; do not pass raw strings across layers for re-interpretation.
6. Validate schema, syntax, semantic constraints, and business limits on the canonical value.
7. Verify principal/tenant, then authorize the exact resource, property, and action.
8. Use the exact same canonical value for routing, repositories, cache keys, signatures, and execution per each protocol's semantics.
9. Verify downstream components do not re-decode, re-normalize, or re-resolve differently.
10. Write tests spanning the full proxy/router/service/dependency path; add fuzz/property-based tests.
11. Log policy/parser outcomes safely and monitor for parser differentials.
12. When upgrading frameworks, proxies, or parser libraries, re-run compatibility tests before rollout.

## 21. Review checklist

- [ ] Parsing, canonicalization, validation, authorization, and business rules are clearly separated.
- [ ] Raw requests are bounded before parsers allocate large resources.
- [ ] Each input type has its own documented canonicalization rule.
- [ ] URIs/paths are parsed and decoded under a single consistent rule; no double decoding.
- [ ] Dot segments, encoded separators, backslashes, and path traversal are handled consistently.
- [ ] Unicode identifiers have clear normalization/case policies; passwords/tokens/free text are not arbitrarily normalized.
- [ ] Hostnames undergo IDNA processing and allowlist comparison on label boundaries.
- [ ] Scalar query parameters and JSON duplicate keys have clear policies, preferring rejection of ambiguity.
- [ ] Headers/framing are parsed consistently by proxy and backend.
- [ ] IPs are parsed into address types before applying CIDR/SSRF policies.
- [ ] URL fetching validates scheme, host, DNS/IP, redirects, and egress.
- [ ] File paths are resolved under root, accounting for symlinks and TOCTOU.
- [ ] Authorization, caching, routing, and data operations use the same canonical resource.
- [ ] Request signatures strictly follow protocol canonicalization.
- [ ] End-to-end tests, negative tests, and fuzz/property-based tests are in place.
- [ ] Logs exclude tokens, cookies, signed URLs, or sensitive payloads.

Canonicalization before policy checks ensures all API layers agree on the resource and values being processed. When parsers are strict, normalization rules match semantics, and validation and authorization share a single canonical representation, discrepancies between proxies, gateways, frameworks, caches, and dependencies are far harder to exploit as security bypasses.
