# Oversized Payloads, Deep Nesting, and Verification Resource Exhaustion

## 1. JWTs Can Become Inputs That Exhaust Resources

JWTs are typically sent on every request for resource servers to verify identity and permissions. Token processing can include reading headers, Base64url decoding, JSON parsing, key lookup, signature verification or JWE decryption, decompression, and claim validation.

Every step consumes CPU, memory, I/O, or shared resources. Without limits, an attacker can craft tokens designed to force the server to:

- Allocate huge buffers during Base64url decoding.
- Parse JSON payloads with millions of elements or extreme nesting depth.
- Perform many signature verifications or try numerous keys.
- Continuously fetch JWKS by sending random `kid` values.
- Process JWEs with many recipients or JWS JSON Serializations with many signatures.
- Decompress payloads with extreme compression ratios and huge uncompressed sizes.
- Recursively unwrap many layers of nested JWTs.
- Log or trace oversized tokens, inflating storage and processing overhead.

This is the **resource exhaustion / denial of service (DoS)** risk class. A token does not even need a valid signature to consume resources: size checks, segmentation, Base64url decoding, and JSON parsing can burn resources before the server ever verifies a signature.

This lesson belongs to the **JWT Attacks** chapter of the **Security - JSON Web Token (JWT)** module (`SECURITY_TOKEN_SECURITY_JWT`). It focuses on resource limits and safe token handling under general JWT/JOSE standards, independent of Java or Spring Security.

## 2. Processing Stages That Can Be Exploited

A token verification flow typically includes the following stages:

```mermaid
flowchart TD
    A[HTTP request receives token] --> B[Check size and structure]
    B --> C[Base64url decode and parse header]
    C --> D[Select key from trust store]
    D --> E[Verify JWS or decrypt JWE]
    E --> F[Decompress if profile allows]
    F --> G[Parse payload and validate claims]
    G --> H[Authorization]
    B -->|Exceeds limit| X[Reject early]
    C -->|Malformed or too deep| X
    D -->|Anomalous key lookup| X
    E -->|Invalid signature or tag| X
    F -->|Exceeds decompression budget| X
    G -->|Claims exceed limits| X
```

Structural bounds must apply before expensive steps. Only after the token passes cryptographic verification may the application trust claims and use them for authorization.

Distinguish two phases:

- **Pre-verification input bounds:** check byte counts, segment counts, segment lengths, structural depth, and parser bounds only. Passing these checks does not make the token trustworthy.
- **Post-verification content checks:** use authenticated claims to check issuer, audience, tenant, expiration, scopes, and permissions.

Never use unverified claims to raise quotas, bypass rate limits, or grant extra resources to a request.

## 3. Oversized Payloads

### 3.1. Why Do Large Tokens Burn Resources?

Compact JWTs use Base64url encoding for segments. In JWS, the payload is Base64url-encoded; in JWE, ciphertext is encoded similarly. Wire sizes exceed original binary data, and the server may allocate multiple copies during decoding and parsing.

An oversized token imposes cost across multiple layers:

- Reverse proxies and web servers receive, buffer, and forward headers.
- Middleware splits the token into segments.
- Base64url decoders allocate memory for binary buffers.
- JSON parsers allocate strings, maps, lists, and objects.
- Cryptographic libraries allocate input and output buffers.
- Logs, tracing, and exception handlers may copy the token again.

Do not place limits solely at the JSON parser layer. By the time the parser runs, the server may already have buffered huge inputs.

### 3.2. Size Limits Across Multiple Layers

Define both overall and per-segment limits:

| Location | Limit to consider | Goal |
| --- | --- | --- |
| HTTP request | Total headers, cookies, and body | Block oversized requests early |
| `Authorization` header/cookie | Maximum token length | Prevent bloated tokens on every request |
| Compact JWT | Total bytes and segment count | Reject malformed structures |
| Individual segments | Protected header, payload/ciphertext, signature/tag, encrypted key | Prevent any single segment from hogging memory |
| JSON parser | Depth, member count, array count, string/number length | Cap structural complexity |
| Claims | Count and size of claims, roles, groups, scopes | Avoid bloated token payloads |
| JWE JSON Serialization | Recipient count and per-recipient header size | Cap key-management work |

Exact numbers depend on profiles, infrastructure, and real-world needs. No single byte cap fits all JWTs. Set thresholds accommodating your largest legitimate token with safety margin, and test across the full path through proxies, gateways, and services.

For instance, if an access token needs only `iss`, `sub`, `aud`, timestamps, tenant, scope, and minor metadata, a payload embedding thousands of groups or full user profiles is a design smell worth revisiting.

### 3.3. Store Large Data in the Right Place

JWTs travel repeatedly on requests. Stuffing large permission lists, hundreds of tenants, profiles, configs, or business data into tokens makes every request heavier.

Instead of embedding everything:

- Keep only claims needed by resource servers to make decisions.
- Use concise, well-defined scopes.
- Use resource references or lookup APIs for large or fast-changing data.
- Consider opaque tokens with introspection when centralized state control is required.
- Never turn JWTs into database replicas or full session profiles.

References inside tokens still require access control checks. Replacing large payloads with IDs does not by itself resolve IDOR/BOLA.

## 4. Deeply Nested JSON and Complex Structures

### 4.1. Deep Nesting

JSON permits nested objects and arrays. Payloads can be crafted with many layers:

```json
{
  "a": {
    "b": {
      "c": {
        "d": {
          "e": {
            "value": "..."
          }
        }
      }
    }
  }
}
```

Such structures can drive recursive parsers into heavy stack or CPU usage. Without depth limits, deep nesting can cause stack overflows, parser crashes, or prolonged resource consumption.

Configure limits on:

- Maximum JSON nesting depth.
- Maximum object member count.
- Maximum array item count.
- Maximum field name and string length.
- Maximum numeric length and range.
- Parsing time or budget if supported by the library.

If a JSON library lacks necessary bounds, switch parsers or enforce pre-parse structural limits. Never replace standard parsers with hand-rolled simple JSON parsers.

### 4.2. Excessive Claims or Huge Arrays

A `groups` claim might hold tens of thousands of entries; `permissions` might carry a massive string; custom claims might contain complex objects.

Even as valid JSON, this data can:

- Slow down parsing and policy evaluation.
- Trigger floods of database lookups when mapping each group to permissions.
- Bloat caches when claims are stored alongside sessions.
- Swell logs and audit trails.
- Slow down every request presenting the token.

Cap element counts and total claim sizes per profile. For huge permission sets, consider policy services or on-demand permission lookups.

### 4.3. Duplicate JSON Member Names

JSON parsers may handle duplicate member names differently. For example:

```json
{
  "tenant_id": "tenant-A",
  "tenant_id": "tenant-B"
}
```

One parser may keep the last value, while another keeps the first or rejects. If a gateway and resource server diverge, an attacker can induce claim or header disagreements.

RFC 7519 requires JWT parsers to handle duplicate claim names deterministically: reject or use the last lexical occurrence per the RFC's JSON rules. In security profiles, rejecting duplicate names avoids cross-component discrepancies.

Standardize parsers and policies system-wide. Never let a gateway authorize one tenant while a downstream service reads a different tenant from the same payload.

## 5. Nested JWTs and Depth Limits

### 5.1. Valid Nested JWTs May Be Needed

A nested JWT wraps one JWT inside another. Common pattern:

1. Issuer signs claims into a JWS.
2. Issuer encrypts the JWS into a JWE.
3. Recipient decrypts the JWE and verifies the inner JWS.

This combines JWE confidentiality with JWS origin authentication.

### 5.2. Never Recurse Without Bounds

If an application automatically keeps parsing whenever decoded/decrypted output looks like a JWT, an attacker can stack many nested layers. Every layer triggers additional parsing, key lookup, cryptographic verification, or decryption.

Mitigations:

- Permit nesting strictly according to defined profiles.
- Set a small, explicit `max_nesting_depth`; if a profile allows only a JWE wrapping one JWS, disallow arbitrary extra layers.
- Check `cty` and content types against the contract without treating unverified headers as trust proof.
- Never auto-retry multiple parse modes or token types until one succeeds.
- Cap total cryptographic operations per request.
- Reject tokens exceeding depth before recursing further.

### 5.3. `cty` Is Not a Recursion Command

The `cty` header describes content type, such as `JWT` for nested JWTs. However, `cty` does not entitle a token to demand arbitrary recursion depth from the server.

The application must decide beforehand which profile an endpoint accepts. If an endpoint accepts only JWS access tokens, never switch to nested JWE mode because a header suggested it. If an endpoint accepts nested JWTs, specify the exact layer order and count permitted.

## 6. JWE Compression and Decompression Bombs

### 6.1. Compression Can Expand Into Huge Data

JWE supports the `zip` header parameter to compress plaintext before encryption. Upon decryption, the recipient recovers compressed plaintext and decompresses it to obtain the original content.

A tiny compressed payload can expand into enormous output. If the server decompresses without output limits, attackers can trigger decompression bombs spiking CPU and memory.

Notably, under public-key encryption, anyone holding the recipient's public key can craft a fresh JWE targeting that recipient. Thus a valid JWE authentication tag does not guarantee the payload is safe in size or complexity.

### 6.2. Authenticate First, Decompress Second

For authenticated-encryption JWEs, recipients must verify the authentication tag successfully before touching plaintext. Never feed unauthenticated plaintext into parsers or decompressors.

Even after authentication succeeds, still cap:

- Maximum decompressed size.
- Ratio between decompressed and compressed sizes.
- CPU time spent decompressing.
- Memory and buffer allocations.
- JSON depth after decompression.

If a library decompresses internally without exposing output limits, disable `zip` support on untrusted input or pick a library/API with proper resource controls.

### 6.3. Accept Compression Only per Profile

- Allow only compression algorithms explicitly specified by the profile.
- In JWE, `zip` must reside in the protected header per RFC 7516.
- Never let tokens pick non-allowlisted compression schemes.
- Avoid compressing secrets alongside attacker-controlled data where compression ratios can leak size side-channels.
- Never use compression as a workaround for oversized tokens; trim claims or move large data to dedicated APIs.

## 7. Multi-Recipient JWE and JWS JSON Serialization

JWE JSON General Serialization can hold multiple recipient entries. JWS JSON Serialization can hold multiple signature entries. These are valid JOSE features that also expand parsing and verification workload.

An attacker can submit JSON Serialization containing:

- Massive `recipients` arrays.
- Many per-recipient headers.
- Oversized encrypted keys.
- Many signature entries.
- Complex protected/unprotected headers.
- Repeated or inconsistent fields.

If the application needs only one recipient or one signature, reject multi-recipient/multi-signature structures. When support is required, cap entry counts and per-entry sizes. Never iterate across unbounded recipient keys or signature algorithms without a budget.

In particular, never let token-supplied recipient entries trigger key fetches from arbitrary URLs. Key resolution must use trust stores and JWKS endpoints configured for the issuer/recipient.

## 8. Key Lookup and Signature Verification Cost

### 8.1. Random `kid` Values Can Cause Key-Fetch Storms

Some verifiers fetch JWKS whenever encountering a `kid` absent from cache. If every token carries a different random `kid` and each triggers a fetch, an attacker can flood the identity provider with outbound requests.

Mitigations:

- Use only trusted JWKS URIs configured per issuer.
- Never use `jku` or `x5u` from tokens to fetch arbitrary keys.
- Cache JWKS with appropriate TTLs.
- Coalesce concurrent refreshes (single-flight) so waves of unknown `kid` values trigger at most one fetch.
- Keep short negative caches for non-existent `kid` values.
- Rate-limit key-set refreshes and cap network timeouts.
- When key services fail, follow explicit policy; never fall back to untrusted key sources.

### 8.2. Never Try Every Algorithm and Every Key

A verifier must never loop through algorithms or entire key sets until one verifies successfully.

Instead:

- Configure algorithm allowlists per issuer and token profile.
- Bind key type, key use, and algorithm together.
- Use `kid` to select from the trusted key set; validate key metadata.
- Bound candidate keys when profiles allow multiple keys.
- Never fall back to `none`, HMAC, or other algorithms on verification failure.
- Never repeat expensive verification checks multiple times within one request.

Invalid signatures still burn CPU. Therefore, enforce input size bounds, rate limits, and concurrency caps even when every incoming token is rejected.

### 8.3. Timeouts and Concurrency Limits

- Set timeouts on key retrieval and network-dependent calls.
- Cap concurrent verifications in flight.
- Use queues/bulkheads so floods of bad tokens do not starve all workers.
- Enforce pre-authentication rate limits by IP/connection or reliably observed sources.
- Post-authentication, enforce quotas per principal, client, and tenant.
- Never let an unverified request claim a tenant ID to obtain isolated quota.

## 9. Resource Limits by Layer

A practical policy defines budgets per stage:

| Layer | Budget / limit | Behavior when exceeded |
| --- | --- | --- |
| Proxy / API gateway | Total request/header size, request rate, connections | Reject before forwarding |
| Token parser | Total token bytes, segment count/lengths, JSON depth | Reject token |
| JOSE processor | Algorithms, recipient/signature count, nesting depth | Reject non-compliant token |
| Key resolver | Lookup count, timeouts, refresh rate | Reject or use valid cached key per policy |
| Crypto worker | CPU time, concurrency, queue length | Reject / shed load |
| Decompressor | Output bytes, compression ratio, CPU time | Abort decompression and reject |
| Claims validator | Claim count, array length, string length | Reject oversized claims |
| Authorization / data access | Query count, fan-out, timeouts | Cancel over-budget operations |

Limits must align end-to-end. A 32 KB token limit helps little if the JSON parser allows nesting depths of tens of thousands; a JSON depth cap helps little if the server permits thousands of concurrent verifications.

## 10. Error Handling and HTTP Responses

Reject over-limit tokens at the earliest appropriate layer:

- Oversized requests/headers can be rejected by proxies or servers with `413 Content Too Large` or `431 Request Header Fields Too Large`, depending on placement and limit type.
- Malformed tokens, invalid signatures, or policy-violating claims are normally handled as authentication errors per API contract.
- Never return stack traces, parser internals, key-store details, or token contents to clients.
- Never keep trying other algorithms or key sources once a token violates policy.
- Cancel buffers and in-flight work when possible; stop parsing remaining data once budgets are exceeded.

External error messages should remain generic to avoid turning endpoints into oracles. Internally, categorize rejections like `token_too_large`, `json_depth_exceeded`, `unknown_kid`, `signature_invalid`, or `decompression_limit_exceeded` and emit metrics without storing tokens.

Never log full tokens. If correlation is required, use request IDs or properly designed one-way fingerprints/hashes—never raw bearer tokens as log fields.

## 11. Example Token Limit Policy

This is an illustrative configuration, not a mandatory JWT specification or library default:

```yaml
jwt:
  max_compact_token_bytes: 16384
  max_header_bytes: 2048
  max_payload_or_ciphertext_bytes: 12288
  max_signature_or_tag_bytes: 2048

  json:
    max_depth: 16
    max_object_members: 128
    max_array_items: 256
    max_string_bytes: 4096
    reject_duplicate_names: true

  jose:
    allowed_jws_algorithms:
      - ES256
    allowed_jwe_key_management_algorithms:
      - RSA-OAEP-256
    allowed_jwe_content_encryption:
      - A256GCM
    max_recipients: 1
    max_signatures: 1
    max_nested_jwt_depth: 1
    allow_compression: false

  key_resolution:
    trusted_jwks_only: true
    lookup_timeout_ms: 500
    negative_kid_cache_seconds: 15
    max_refreshes_per_minute: 6

  processing:
    max_concurrent_verifications: 100
    max_crypto_queue_length: 500
    max_decompressed_bytes: 32768
    max_decompression_ratio: 20
```

These numbers illustrate policy structure only. Measure your real legitimate tokens, check proxy and library limits, and calibrate thresholds before load testing. Never copy these values straight into production without load testing.

## 12. Testing Resilience Against Resource Exhaustion

Test not only valid tokens, but extreme inputs and behavior under load.

| Test case | What to verify |
| --- | --- |
| Token larger than limit | Rejected before expensive decode/parse |
| Single segment over limit | No unnecessary buffer allocation |
| Deeply nested JSON | Parser rejects within configured depth |
| Over-large array/claim | Rejected without building massive object graphs |
| JSON with duplicate member names | Rejected or handled consistently per profile |
| Nested JWT exceeding max depth | Recursion halts immediately |
| JWE compressed payload expanding heavily | Decompressor stops at output limit |
| JWE with excessive recipients | Rejected before trying multiple keys |
| JWS JSON with many signatures | Bounded per profile |
| Continuous random `kid` values | No JWKS fetch storm |
| Invalid signature on max-sized token | CPU and concurrency remain within budget |
| High concurrent request burst | Queues, timeouts, and rate limits keep service stable |
| Parser or key-service timeout | Requests terminate cleanly without hanging workers |
| Logs/traces on malformed tokens | Contain no raw tokens or sensitive payloads |

Use fuzzing on parser/JOSE boundaries, property-based tests on structural limits, and load tests measuring CPU, memory, outbound key lookups, and concurrency. Run tests in controlled environments with synthetic data—never fire DoS payloads at production.

### 12.1. Metrics to Monitor

- Token rejections broken down by reason and endpoint.
- Distribution of token sizes and per-segment sizes.
- Latency of parsing, verification, decryption, and decompression.
- Rate of unknown `kid` tokens.
- JWKS refresh counts and cache hit/miss ratios.
- Crypto worker queue lengths, concurrency, and timeouts.
- Memory usage and parser/decompressor limit hits.
- Auth failure rates by client/IP/tenant once those identifiers are verified.

Metrics must not embed tokens, personal claims, or sensitive tenant data. Avoid high-cardinality labels like raw tokens or unique user IDs.

## 13. Mistakes to Avoid

- Capping sizes only at the frontend while leaving gateways/services unbounded.
- Parsing full payloads before checking total token size.
- Allowing unbounded JSON nesting.
- Automatically decompressing all JWEs without output limits.
- Letting tokens supply `jku`/`x5u` and trigger arbitrary outbound requests.
- Trying multiple algorithms or all keys upon verification failure.
- Recursing into nested JWTs without a `max_depth`.
- Allowing unbounded recipients/signatures in JSON Serialization.
- Stuffing full user profiles, permission lists, or large business payloads into JWTs.
- Logging tokens or payloads when parsers/crypto fail.
- Rate-limiting only post-authentication, turning parse/verify into a pre-auth DoS target.
- Returning stack traces or parser/crypto details to callers.

## 14. JWT Verification Resource Protection Checklist

- [ ] Total byte limits enforced on HTTP requests and JWTs prior to decoding.
- [ ] Per-segment limits enforced on header, payload/ciphertext, signature/tag, and encrypted key.
- [ ] JSON parser enforces depth, member count, array size, and string length bounds.
- [ ] Duplicate JSON member names handled consistently; prefer rejection in security profiles.
- [ ] Claims remain concise and bounded; large business data excluded.
- [ ] Nested JWT types and max depths explicitly bounded.
- [ ] JWE compression disabled when unnecessary; if enabled, output/ratio/time caps enforced.
- [ ] Authentication tags verified prior to reading plaintext or decompressing.
- [ ] Recipient and signature entry counts capped in JOSE JSON Serialization.
- [ ] Algorithms and key types restricted by configured allowlists.
- [ ] JWKS fetched solely from trusted sources; `kid` cannot trigger fetch storms.
- [ ] Timeouts, negative caching, concurrency caps, and rate limits protect key lookups.
- [ ] Cryptographic verification enforces CPU, queue, and concurrency budgets.
- [ ] Pre-auth rate limits and post-auth quotas enforced.
- [ ] Over-limit inputs fail fast with no continued processing or fallback.
- [ ] Logs, traces, and metrics exclude tokens and sensitive claims.
- [ ] Fuzz tests, boundary tests, and load tests cover extreme inputs.

**Conclusion:** JWTs can be abused as resource-exhaustion vectors burning CPU, memory, I/O, and network capacity even when tokens are invalid. Systems must cap sizes prior to decoding, bound JSON complexity and nesting depth, restrict recipient/signature counts, lock down JWKS sources, allowlist algorithms, and budget verify/decrypt/decompress work. For JWE compression, authenticate tags before touching plaintext and cap decompressed sizes. Rate limits, concurrency controls, safe logging, and boundary testing keep services resilient under malicious tokens.

### Standards and Guidelines

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html)
