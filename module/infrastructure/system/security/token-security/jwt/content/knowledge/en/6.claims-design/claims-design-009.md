# Limiting Payload Size and Complexity

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Claims Design. This article applies to JWT systems in general, independent of programming language, platform, or framework.

## 1. Why Limit JWT Payload Size?

A JWT payload typically contains a Claims Set formatted as JSON. When an issuer adds numerous claims, long strings, large arrays, or deeply nested objects, the token grows in size, and generating, transmitting, parsing, verifying, caching, and logging the token all consume more resources.

An oversized or overly complex payload can cause:

- requests exceeding header limits of clients, proxies, gateways, or resource servers;
- cookies exceeding limits accepted by browsers or infrastructure;
- increased bandwidth and latency on every request carrying a bearer token;
- increased temporary memory, Base64URL decoding CPU, JSON parsing, signature verification, or JWE decryption overhead;
- larger cache keys, logs, messages, and telemetry payloads;
- parser abuse via deeply nested objects, huge arrays, giant strings, or excessive claim counts;
- inconsistent token rejections across components because each layer enforces different limits.

**Payload limiting is part of security and operational design**, not merely a performance optimization. JWTs are typically sent repeatedly across many requests; a few extra kilobytes in one token can multiply into substantial traffic volume at high API throughput.

The goal is to issue tokens containing sufficient information for the recipient to make accurate decisions within the required scope, while enforcing explicit bounds on data size and complexity.

## 2. Distinguishing Payload Size and Compact Token Size

These two metrics are related but not identical:

- **Payload size:** the byte length of the JSON Claims Set after UTF-8 serialization.
- **Compact token size:** the total character count of the JWT string after Base64URL encoding and joining segments with dots.

For JWS Compact Serialization:

~~~text
token = BASE64URL(protected_header)
      + "."
      + BASE64URL(payload)
      + "."
      + BASE64URL(signature)
~~~

Base64URL expands data. For input data of `n` bytes, the Base64 size is approximately:

\[
L_{b64} \approx 4 \times \lceil n/3 \rceil
\]

JOSE omits trailing padding, so actual length can be slightly shorter. As a quick estimate, Base64URL adds roughly one-third to the input byte size.

Therefore, a 3 KB JSON payload does not mean the compact JWT is only 3 KB long. The token also includes the protected header, signature, two dots, and encoding overhead.

For JWE Compact Serialization, the token has five segments: protected header, encrypted key, IV, ciphertext, and authentication tag. Ciphertext is usually close in size to plaintext for modern encryption modes, yet IV, tag, encrypted key, header, and Base64URL enlarge the token further. Do not assume JWE is smaller than JWS.

### 2.1. Measure Accurately at the Byte Level

String character length does not always equal transmitted byte count. A JSON payload may contain Unicode:

~~~json
{
  "display_name": "Nguyễn Văn An",
  "department": "Nghiên cứu và Phát triển"
}
~~~

A single Unicode character can occupy multiple bytes in UTF-8. Therefore, schemas and limits must specify measuring in **UTF-8 bytes after serialization**, not merely counting characters or fields.

Measure separately:

- UTF-8 JSON payload byte count;
- UTF-8 protected header JSON byte count;
- compact token character count;
- actual HTTP header or Cookie byte size once packaged;
- total request size when the token travels alongside other headers.

### 2.2. There Is No Universal JWT Size Limit

JWT/JWS/JWE do not specify a universal token size limit across all systems. Practical limits depend on:

- HTTP servers and clients;
- reverse proxies, load balancers, API gateways, and WAFs;
- how tokens are transmitted in Authorization headers, cookies, or messages;
- browser/cookie store constraints;
- JOSE/JWT libraries and JSON parsers;
- caching, logging, and message broker architectures.

Consequently, do not rely on a generic number found online to conclude your system's tokens will work. Set internal limits and test across the real end-to-end path.

## 3. Factors That Bloat Payloads

Several claim patterns tend to inflate token size:

| Component | Example | Risk |
| --- | --- | --- |
| Long role lists | Hundreds of groups or roles | Payload growth, hard-to-govern and stale privileges |
| Fine-grained permission lists | Per-record permissions | Huge tokens, rapid staleness of permission snapshots |
| User profiles | Name, address, phone, photo, org attributes | Data exposure and repetition on every request |
| Tenant lists | All organizations a user ever joined | Does not reflect the currently selected tenant |
| Business data | Orders, configs, payment details | Turns JWT into an inappropriate data store |
| Nested objects | Profile → organization → teams → permissions | Heavy parser cost, complex schemas |
| Duplicate custom claims | Multiple copies of the same info under different names | Waste and potential conflicts |
| Unbounded strings | Metadata, description, user-agent | Can be abused to create huge tokens/requests |

JWTs should generally contain identifiers and concise authorization data needed for the audience, rather than carrying all data the system can query.

### 3.1. Permission Claims Should Not Enumerate Every Object

Bad example:

~~~json
{
  "sub": "user-84",
  "orders_allowed": [
    "order-000001",
    "order-000002",
    "order-000003",
    "order-000004"
  ]
}
~~~

If a user has thousands of orders, the list bloats the payload and goes stale quickly. Instead, the token can carry scope and tenant context:

~~~json
{
  "sub": "user-84",
  "aud": "https://api.example.net/orders",
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

The Orders API checks permissions on each individual order. The token indicates action category and context; detailed relational data is verified at the resource server.

## 4. Claims Minimization Principles

The most effective way to shrink payloads is **not putting unnecessary claims into the token**.

Before adding a claim, ask:

1. Does the receiving resource server or client genuinely need this claim?
2. Can the claim be safely derived from another claim or fetched from an internal source?
3. Does the claim contain personal data or sensitive business data?
4. Does the value change frequently, causing the token to become stale quickly?
5. Is the claim needed on every request or only for rare operations?
6. Can a short identifier/reference be used with a server-side lookup instead?
7. Could the claim leak internal structure, tenant lists, or user permissions?

A claim useful to only one API should not automatically appear in tokens intended for other APIs. Audience-specific design limits both privileges and disclosed data.

### 4.1. Prefer Minimal Data with Clear Semantics

Prefer:

- stable subject identifiers instead of full profiles;
- concise scopes/permissions instead of long descriptive lists;
- one currently selected tenant instead of all tenants;
- small boolean or enum claims when genuinely needed;
- minimal timestamps and state serving decisions;
- custom claims with clear contracts and size bounds.

Avoid placing in tokens:

- passwords, OTPs, recovery codes, or secrets;
- private keys, client secrets, API keys;
- full profiles or unnecessary personal data;
- business payloads such as orders, invoices, transactions;
- large lists of objects or per-record permissions;
- data that can be queried quickly and safely at the resource server.

JWS payloads are signed, not encrypted. Anyone holding the token can read header and payload segments after Base64URL decoding. JWE protects confidentiality, yet does not justify carrying redundant data.

## 5. Defining Structural Limits, Not Only Total Byte Limits

Setting only a total size limit is insufficient. A small payload can still have complex structure that makes parsers or policy engines expensive to run.

Each token profile schema should enforce these limits:

| Limit | Meaning |
| --- | --- |
| Maximum payload bytes | Max UTF-8 bytes of the JSON Claims Set |
| Maximum compact token length | Max total transmitted token length |
| Maximum header bytes | Max protected header size |
| Maximum claim count | Max number of members in the Claims Set |
| Maximum string length | Max length per string or claim group |
| Maximum array items | Max elements in each array |
| Maximum object depth | Max nesting depth of objects/arrays |
| Maximum numeric range | Valid value domain for numeric claims |
| Maximum nesting/extension size | Bounds on extensions or nested structures |
| Maximum parsing time/resources | CPU/memory budget for token processing |

Limits must be enforced at both **issuance** and **consumption**. The issuer must not sign tokens exceeding limits that resource servers cannot accept; resource servers must never assume every incoming token from an issuer is small and simple.

### 5.1. Limiting Claim Count

Every claim adds a name, separators, value, and encoding overhead. Many short claims can still produce an oversized, hard-to-manage payload.

- Define a per-profile claim allowlist.
- Never let clients add arbitrary claim names.
- Bound the number of custom claims.
- Avoid repeating the same information across overlapping claims.
- Reject or ignore unsupported extensions per profile policy.
- Never dynamically create claims from arbitrary user data.

### 5.2. Limiting String Lengths

Fields like `sub`, `iss`, `aud`, `scope`, `client_id`, and custom claims need appropriate bounds. Limits should reflect format and contract, without silently truncating strings.

Never truncate a subject or audience to make it fit, as that can alter the identifier or collapse two distinct values into one. If a field exceeds its limit, reject the input or redesign the claim.

### 5.3. Limiting Arrays and Nested Objects

Large arrays and deep objects increase parsing operations, memory allocations, and authorization overhead. If a profile does not need nested objects, restrict the schema to simple types.

For example, instead of:

~~~json
{
  "identity": {
    "organization": {
      "units": [
        {
          "name": "Unit A",
          "teams": [
            {
              "name": "Team 1",
              "permissions": ["read", "update", "approve"]
            }
          ]
        }
      ]
    }
  }
}
~~~

concise claims can be used:

~~~json
{
  "sub": "user-84",
  "tenant_id": "tenant-a",
  "scope": "orders:read orders:update"
}
~~~

If the recipient needs organizational details or fine-grained permissions, query an authoritative service or use a controlled reference.

## 6. Choosing Embedded Claims vs. Server-Side Data References

Not all data belongs inside a JWT. There are two design approaches:

- **Self-contained claims:** the JWT carries claims needed for the resource server to verify and decide locally.
- **Reference-based / opaque reference:** the token carries an identifier or reference; the resource server looks up data/permissions server-side.

| Criterion | Self-Contained JWT | Token/Reference with Lookup |
| --- | --- | --- |
| Token size | Grows with number of claims | Typically smaller |
| Request latency | Can verify offline | Adds query or introspection call |
| Permission updates | Claims are snapshots until expiry/revocation | Can reflect new state faster |
| Availability during backend failure | Can keep verifying if external state unneeded | Depends on lookup service |
| Privacy | Payload may expose substantial info | May expose only a reference; data stays server-side |
| Operations | Must manage TTL, audience, and payload | Must secure, scale, and monitor state store |

A hybrid model can be used: the JWT carries subject, issuer, audience, timestamps, and a small set of scopes; fine-grained permissions or profiles are looked up at the resource server.

A reference must never become a guessable ID granting data access. The resource server must still verify the token and authorization; knowing a reference does not mean permission to read the data.

## 7. Impact on HTTP Headers, Cookies, and Transport

JWTs are commonly transmitted in the HTTP Authorization header:

~~~http
Authorization: Bearer <compact-jwt>
~~~

This header may pass through clients, CDN/WAFs, reverse proxies, load balancers, API gateways, and application servers. Each component enforces its own limits on total headers, individual fields, and request lines.

If a token is too large:

- proxies may reject the request before it reaches the application;
- a gateway may reject it while an internal call path still accepts it;
- headers may be fragmented or handled differently across layers;
- logs/traces may bloat if headers are inadvertently recorded;
- HTTP/2 or HTTP/3 header compression does not eliminate logical size limits or large-token risks.

When transmitting JWTs in cookies, account for browser cookie limits, per-domain total cookie limits, and the Cookie header size sent back to servers. Large tokens can cause cookies to be rejected, truncated, or cause every same-domain request to carry excess data.

There is no single header/cookie limit shared by all browsers and proxies. Identify the smallest threshold along the actual path and keep tokens comfortably below it with headroom.

### 7.1. Do Not Move Large Tokens into URLs

Moving bearer tokens into query strings or URL paths does not solve size issues. URLs can be saved in browser history, server logs, analytics, referrers, or monitoring systems. URLs also have varying length limits across clients and infrastructure.

Use transport channels designed for credentials (e.g., Authorization headers or cookies with appropriate security attributes) and keep tokens reasonably sized. Never use URLs to hold tokens just because headers became too large.

### 7.2. Handling Size Errors at the HTTP Layer

If request headers exceed limits, an HTTP server or intermediary may reject the request before the JWT parser ever runs. HTTP 431 Request Header Fields Too Large is defined for oversized headers, yet actual behavior depends on infrastructure. Never assume every component returns the same status code.

Observe responses from each layer and align configurations. Never raise gateway limits endlessly to "fix" bloated tokens; first identify which claims are unnecessary.

## 8. Impact on Performance and Scalability

Every byte of a JWT is re-transmitted on many requests. When an API is called frequently, large tokens increase:

- network egress/ingress;
- TLS record and data transmission overhead;
- memory for request contexts and buffers;
- CPU for Base64URL decoding, JSON parsing, and schema checks;
- signing/verification or encryption/decryption cost;
- cache key size and storage cost;
- latency and timeout risk under high request concurrency.

If a token accompanies every request, trimming a few KB makes a measurable difference at high traffic. Measure at realistic request levels, not just isolated JWT creation microbenchmarks.

### 8.1. Proper Measurement

Track size distributions rather than averages alone:

- p50, p90, p95, and p99 of compact token length;
- payload byte size by token profile and audience;
- number of tokens rejected for exceeding limits;
- parse, verify, decrypt, and authorization latency;
- oversized-header error rates at gateways/proxies;
- share of tokens containing large custom claims or high-cardinality arrays.

Never use raw tokens, subjects, or sensitive claim values as high-cardinality metric labels. Record only size buckets, token profiles, audience classes, or appropriate reason codes.

## 9. JWS, JWE, and Payload Compression

### 9.1. JWS Does Not Compress Payloads

JWS signs content; Base64URL only encodes byte representations without compression. A large JSON payload produces an even larger token after Base64URL encoding.

Do not manually compress JSON and stuff compressed bytes into a JWS payload unless the receiving profile defines how to process it. Doing so breaks interoperability and creates a custom format that is hard to validate.

### 9.2. JWE Supports the zip Parameter in Certain Profiles

JWE defines the `zip` header parameter for compressing plaintext prior to encryption in supported cases, such as DEFLATE. Compression can reduce size if payloads contain repetitive strings, yet it should not replace claims minimization.

Keep in mind:

- JWE headers and segments still add overhead;
- random or already-compressed data may not shrink;
- recipients must support the exact compression algorithm/profile;
- decompression requires output-size and resource limits to defend against decompression bombs;
- compressing attacker-controlled input alongside secrets in an encrypted message can create length-based side channels in some designs;
- never automatically accept `zip` from an untrusted header unless permitted by the profile.

### 9.3. Compression Does Not Hide JWS Content

Base64URL is not security encryption. With JWS, payloads remain readable. If sensitive data must not be exposed to token holders, remove it or use an appropriate encryption design. Do not add unnecessary sensitive information just because JWE is used.

## 10. Process for Setting and Enforcing Limits

A practical workflow:

1. **Classify token profiles:** access token, ID token, assertion, internal token, or single-use token.
2. **Identify transport:** Authorization header, cookie, message, or another channel.
3. **Measure baseline:** collect current token sizes and claim distributions per audience.
4. **Set limits:** payload bytes, compact token length, header, claim count, string length, array cardinality, nesting depth, and parse budget.
5. **Minimize:** drop unneeded claims, tighten scopes, avoid embedding large lists.
6. **Align configuration:** issuer, gateway, proxy, client, and resource server use compatible limits.
7. **Validate on issuance:** refuse to sign tokens exceeding schema/limits.
8. **Validate on receipt:** reject oversized or overly complex tokens early before costly processing.
9. **Monitor and tune:** track errors, latency, and size shifts across versions.

Diagram:

~~~mermaid
flowchart TD
    A["Select token profile and audience"] --> B["Identify token transport channel"]
    B --> C["Measure current payload/token sizes"]
    C --> D["Define byte, count, depth, and time limits"]
    D --> E["Minimize claims"]
    E --> F["Validate schema before signing"]
    F --> G{"Payload/token within limits?"}
    G -- "No" --> X["Reject issuance and log reason code"]
    G -- "Yes" --> H["Sign or encrypt per profile"]
    H --> I["Enforce checks at gateway/resource server"]
    I --> J["Monitor size, errors, and latency"]
~~~

### 10.1. Enforce Limits at Both Issuer and Resource Server

The issuer controls the tokens it creates and must enforce limits prior to signing. The resource server must independently bound inputs because:

- tokens may arrive from external issuers;
- gateways may be bypassed;
- tokens may be sent to the wrong endpoint;
- parsers must resist malformed input even when the signature ultimately fails.

Do not validate only after full parsing. Bound total length and segments before allocating large buffers or decoding; bound JSON depth/members in the parser; then verify cryptography and profile claims.

## 11. Payload Design Example Before and After Minimization

### 11.1. Bloated Payload

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": [
    "https://api.example.net/orders",
    "https://api.example.net/payments",
    "https://api.example.net/users"
  ],
  "profile": {
    "name": "Nguyễn Văn An",
    "email": "an@example.net",
    "phone": "+84...",
    "address": "...",
    "department": "...",
    "avatar": "..."
  },
  "tenants": [
    "tenant-a",
    "tenant-b",
    "tenant-c"
  ],
  "all_roles": [
    "employee",
    "manager",
    "auditor",
    "support",
    "..."
  ],
  "all_permissions": [
    "orders:read",
    "orders:update",
    "orders:refund",
    "users:read",
    "users:manage",
    "..."
  ],
  "exp": 1900000900
}
~~~

Problems:

- the token targets multiple audiences even though the request only needs the Orders API;
- profile contains data unnecessary for authorization;
- lists of tenants and roles do not reflect the active selected context;
- permissions are overly broad and can quickly become stale;
- the token exposes personal data to anyone able to read the JWS payload.

### 11.2. Minimal Per-Resource Payload

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": "https://api.example.net/orders",
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "iat": 1900000000,
  "exp": 1900000900
}
~~~

The token is shorter, the audience is specific, and permissions are scoped by tenant. The Orders API looks up profiles or checks ownership when needed; the token does not carry all user data.

### 11.3. When Many Fine-Grained Permissions Are Needed

If an application requires hundreds of permissions across many objects, do not dump the whole list into a JWT by default. Options include:

- using coarse action/resource scopes;
- evaluating policy decisions at the resource server;
- looking up permissions by subject, tenant, and object;
- using token references or introspection when fresh state is needed;
- splitting requests into audience-specific tokens;
- designing time- and scope-bounded grants.

Choose based on trade-offs among JWT autonomy, lookup latency, and revocation requirements.

## 12. Pseudocode for Validating Size and Complexity

The pseudocode below illustrates pre-signing limits:

~~~text
function validatePayloadBudget(claims, profile):
    serialized = safeJsonSerializeUtf8(
        claims,
        rejectDuplicateMemberNames = true
    )

    require serialized.byteLength <= profile.maxPayloadBytes
    require countTopLevelClaims(claims) <= profile.maxClaimCount
    require jsonDepth(claims) <= profile.maxNestingDepth

    for each (name, value) in claims:
        require name.length <= profile.maxClaimNameLength
        require valueWithinTypeSpecificLimits(
            name,
            value,
            profile.claimRules[name]
        )

    require noForbiddenClaims(claims, profile)
    return serialized


function issueJwt(context):
    profile = tokenProfiles.require(context.tokenType)
    claims = buildMinimalClaimsFromTrustedSources(context)

    payloadBytes = validatePayloadBudget(claims, profile)
    header = buildProtectedHeaderFromPolicy(profile)

    token = joseSigner.sign(header, payloadBytes, profile.signingKey)
    require token.length <= profile.maxCompactTokenLength

    return token
~~~

The issuer should check both payload bytes and compact token length after signing because final size also depends on header, signature, algorithm, and encoding. If limits are exceeded, do not return the token; adjust the schema or claim representation.

Pseudocode on the resource server:

~~~text
function acceptIncomingToken(token, endpointPolicy):
    require token is a string
    require token.length <= endpointPolicy.maxCompactTokenLength

    parts = splitPreservingEmptySegments(token, ".")
    require parts.count in endpointPolicy.allowedSegmentCounts

    enforceSegmentLengthLimits(parts, endpointPolicy)
    parseHeaderWithLimits(parts[0], endpointPolicy.jsonLimits)

    verifiedObject = verifyOrDecryptWithTrustedJosePolicy(
        token,
        endpointPolicy
    )

    claims = parseVerifiedClaimsWithLimits(
        verifiedObject.payload,
        endpointPolicy.jsonLimits
    )

    require claims.byteLength <= endpointPolicy.maxPayloadBytes
    require countClaims(claims) <= endpointPolicy.maxClaimCount
    require jsonDepth(claims) <= endpointPolicy.maxNestingDepth

    return validateClaimsAndAuthorize(claims, endpointPolicy)
~~~

Pre-verification header parsing serves only to select candidate algorithms/keys from an allowlist. For JWE, never parse plaintext before authentication tag verification and decryption succeed. Use vetted JOSE libraries rather than hand-rolling signing or encryption primitives.

## 13. Testing Limits and Boundary Cases

Test suites should verify both valid cases and out-of-bounds inputs:

| Category | Case | Expected Outcome |
| --- | --- | --- |
| Payload bytes | Exactly at max threshold | Processed if all other limits pass |
| Payload bytes | Exceeds by one byte | Rejected at issuance/receipt per policy |
| Compact length | Token exceeds total limit | Rejected early |
| Unicode | Multi-byte strings push payload over limit | UTF-8 bytes counted accurately |
| Claim count | At threshold and over threshold | Boundary handled consistently |
| String | Claim string too long | Rejected, never silently truncated |
| Array | Huge permission list | Rejected or data model redesigned |
| Nesting | Abnormally deep JSON | Parser rejects within resource budget |
| Duplicate | Duplicate claim names | Rejected per parser policy |
| JWE | Huge ciphertext or oversized decompression output | Decryption/decompression bounded |
| HTTP | Authorization header exceeds proxy limit | Proper error observed at infra layer |
| Cookie | JWT pushes Cookie header over limit | Not issued/configured past client capacity |
| Compatibility | Issuer-generated token traverses all proxies/APIs | All layers accept consistently |
| Performance | High concurrency with near-threshold tokens | CPU/memory/latency within budget |

Test with realistic large payloads, Unicode, large arrays, deep objects, and custom claims. Fuzz testing can uncover parser resource exhaustion or faulty boundary checks.

### 13.1. End-to-End Path Testing

Do not test only in issuer unit tests. Send near-limit tokens through:

1. real clients;
2. CDN/WAF or edge gateways;
3. reverse proxies/load balancers;
4. API gateways;
5. HTTP servers;
6. resource servers and JOSE/JWT libraries;
7. caches, tracing, and logging if tokens traverse them.

Set limits based on the component with the lowest threshold, leaving headroom for other headers. A token that barely fits a proxy's maximum limit may fail when requests also include Cookies, trace headers, or business headers.

## 14. Error Handling and Monitoring

When a payload or token exceeds limits:

- reject before performing unnecessary expensive work;
- return protocol-appropriate errors without leaking claim contents;
- never truncate payloads, drop claims, or modify tokens to make them fit;
- log reason codes such as `payload_too_large`, `token_too_large`, `claim_count_exceeded`, or `nesting_limit_exceeded`;
- do not log raw JWTs;
- track over-limit rejection rates by profile/audience and schema version;
- alert when p95/p99 size spikes after a claim change.

If a new version adds claims that enlarge tokens, roll it out carefully. Resource servers must be ready for the new schema/limits before issuers emit tokens in the new format.

Never raise limits indefinitely to mask a poorly designed claim. First determine which data is truly necessary and whether it can be referenced or queried at the resource server.

## 15. Mistakes to Avoid

- Limiting character count only without measuring UTF-8 bytes and compact token length.
- Assuming JWT has one standard size limit applicable to every environment.
- Forgetting Base64URL, protected header, signature, IV, or authentication tag overhead.
- Cramming full profiles, role lists, permissions, and tenants into tokens.
- Using JWT payloads as a business-data cache.
- Bounding total bytes while leaving claim count, string length, array size, and nesting depth unbounded.
- Validating only at the issuer without bounding incoming tokens at the resource server.
- Increasing proxy limits without evaluating memory, CPU, and request concurrency impact.
- Moving large tokens into URL query strings.
- Treating JWS Base64URL as security encryption.
- Using compression instead of minimizing claims or failing to bound decompression.
- Silently truncating strings or dropping claims when tokens exceed limits.
- Logging full JWTs to investigate size errors.
- Rolling out new claims without end-to-end testing through gateways and consumers.

## 16. Payload Design Checklist

**Claims design:**

- [ ] Every claim has a clear purpose for the receiving audience.
- [ ] Payload contains no unnecessary profiles or business data.
- [ ] Scopes/permissions are minimized and do not enumerate bulk objects.
- [ ] Custom claims have explicit allowlists, types, and limits.
- [ ] Safely queryable data is not redundantly embedded in tokens.

**Structural limits:**

- [ ] Max payload bytes defined over UTF-8 serialization.
- [ ] Max compact token length and max protected header bytes defined.
- [ ] Max claim count, string length, array items, and nesting depth defined.
- [ ] Parse time, memory, and decompression size limits enforced if JWE compression is supported.
- [ ] Limits enforced both before signing and upon receipt.

**Compatibility and operations:**

- [ ] Verified limits across clients, browsers, cookies, proxies, gateways, and servers.
- [ ] Tokens kept below the smallest path threshold with headroom.
- [ ] Tests cover near-limit and over-limit tokens.
- [ ] Metrics track size distributions, parser errors, and latency.
- [ ] Logs contain no raw tokens or sensitive claims.
- [ ] Schema/claim changes rolled out in coordination with consumers.

## 17. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and Claims Set.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact Serialization and Base64URL.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Compact Serialization, encrypted payloads, and `zip` compression parameter.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms, IV, tag, and encryption parameters.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP 431 Request Header Fields Too Large.
- [RFC 4648 — The Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL encoding.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics and header handling.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource limits and DoS mitigation.

**Takeaway:** Bound both payload size and complexity. Measure UTF-8 bytes and compact token size, minimize claims per audience, bound strings/arrays/nesting depth, enforce checks at both issuers and resource servers, and verify traversal across the full infrastructure. Small, purposeful, schema-bounded JWTs reduce transmission cost, parser abuse, and data-exposure risks.
