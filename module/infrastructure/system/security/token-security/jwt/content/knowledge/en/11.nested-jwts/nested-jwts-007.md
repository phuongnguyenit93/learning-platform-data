# Limiting Nesting Depth and Token Size

> **Chapter:** Nested JWTs  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. Applicable to systems using JWT/JOSE in general, independent of programming language and framework.

## 1. Why Do Nested JWTs Need Limits?

Nested JWT allows placing a JWT inside the payload of a JWS or the plaintext of a JWE. This structure is useful when signing and encryption must be combined, yet each added layer increases data volume and processing work.

A single token may require the system to:

- Parse additional JOSE Headers and serialization structures.
- Perform additional key lookups and algorithm checks.
- Execute additional sign/verify or decrypt/authenticate operations.
- Allocate additional memory for payloads, plaintexts, and intermediate data.
- Continue processing inner JWT layers until reaching the final Claims Set.

Without limits on depth, size, and resources, a large input or deeply nested token can cause a parser, cryptographic library, gateway, or verification service to consume excessive CPU, memory, and time. An attacker can send many such tokens to cause service degradation.

Two limits must be designed together:

1. **Maximum nesting depth:** the maximum number of JWS/JWE layers the endpoint permits processing.
2. **Maximum token size:** the maximum byte length of the token, along with size limits for headers, payload/plaintext, and decompressed data if applicable.

Limits are not merely convenience settings. They are part of the input contract and resource exhaustion protection policy.

## 2. Do RFCs Specify a Universal Limit?

**RFC 7519 does not prescribe a single maximum byte count or nesting depth applicable to every Nested JWT.** RFC 7519 defines nested JWTs and how to create/verify them; RFC 8725 requires verifying every cryptographic operation of a JWT, including both outer and inner layers. Setting specific limits depends on the profile and deployment environment.

Therefore:

- Do not claim that every JWT may only be nested up to one, two, or three layers as a universal standard rule.
- Do not pick an arbitrary size number and treat it as an RFC-mandated limit.
- Each endpoint must explicitly define which structures are accepted and set limits small enough to fit its infrastructure and processing budget.
- If a specialized protocol or profile mandates stricter thresholds, those thresholds must be followed.

For an application needing only one signature and one encryption layer, the contract typically requires only **two JOSE layers**. This is an application-profile decision, not a universal JWT limit.

## 3. Defining How Depth Is Counted

To avoid off-by-one mistakes, agree on how depth is counted before configuring limits.

In this guide, **one JOSE layer** is one complete JWS or JWE object representing a JWT.

- **Depth = 1:** a single JWT, e.g., `JWS(claims)` or `JWE(claims)`.
- **Depth = 2:** one JWT wrapped inside another JWT, e.g., `JWE(JWS(claims))` or `JWS(JWE(claims))`.
- **Depth = 3:** three nested JWS/JWE objects, e.g., `JWE(JWS(JWE(claims)))`.

Depth is counted from the outermost layer inward. The number of transitions from one layer to an inner JWT equals the number of layers minus one.

| Structure | Number of JOSE Layers | Depth by Convention |
|---|---:|---:|
| `JWS(claims)` | 1 | 1 |
| `JWE(claims)` | 1 | 1 |
| `JWE(JWS(claims))` | 2 | 2 |
| `JWS(JWE(claims))` | 2 | 2 |
| `JWE(JWS(JWE(claims)))` | 3 | 3 |
| `JWS(JWE(JWS(JWE(claims))))` | 4 | 4 |

### 3.1. Relying on cty to Identify the Next Layer

When one JWT wraps another JWT, the wrapping layer's JOSE Header must have `cty: "JWT"`. After verifying the JWS signature or decrypting and authenticating the JWE of the current layer, the recipient inspects the resulting content:

- If `cty = "JWT"`, the content is another JWT and requires processing one more layer.
- If `cty: "JWT"` is absent, the content is the final data per profile, typically a JSON Claims Set.
- If the header declares an unsupported `cty` value or the structure violates the contract, reject the token.

Do not trust `cty` before the current layer is authenticated. The header may be read early to check formatting and choose configuration from an allowlist, yet it remains untrusted input.

### 3.2. Do Not Count Depth by Counting Dots

JWT Compact Serialization uses dots to separate the parts of a JWS/JWE. However, a JWS payload is base64url-encoded, and a JWE plaintext is encrypted into ciphertext. The inner JWT does not necessarily appear as readable text in the outer token.

Consequently, you cannot count dots in the token string to infer the nesting depth. You must verify and process each layer according to the structure declared in the contract.

## 4. How Does Token Size Grow?

Nested JWTs can grow significantly larger than the original Claims Set data because each layer adds a header, signature, key management data, IV, authentication tag, or serialization overhead.

### 4.1. Base64url Increases Size

For an input byte string of \(n\) bytes, the unpadded Base64url length is approximately:

\[
L_{\text{b64url}}(n) = \left\lceil \frac{4n}{3} \right\rceil
\]

This means Base64url-encoded data is typically about one-third larger than the raw bytes, before accounting for other added components.

JWS Compact has the form:

```text
BASE64URL(protected_header).BASE64URL(payload).BASE64URL(signature)
```

If the payload is an inner JWT, that entire JWT string is Base64url-encoded again as the payload of the outer JWS.

JWE Compact has the form:

```text
BASE64URL(protected_header).BASE64URL(encrypted_key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication_tag)
```

Ciphertext holds the encrypted content. For some AEAD algorithms like GCM, ciphertext has the same length as plaintext while the authentication tag sits in a separate part; other algorithms may introduce different overhead or padding.

### 4.2. Comparing Growth Across Structures

**Sign-then-encrypt — `JWE(JWS(claims))`:**

1. The Claims Set is serialized as UTF-8 JSON.
2. JWS adds a header and signature, and Base64url-encodes the payload.
3. The entire JWS string becomes the JWE plaintext.
4. JWE adds a header, encrypted key, IV, and authentication tag; the ciphertext is Base64url-encoded as well.

**Encrypt-then-sign — `JWS(JWE(claims))`:**

1. The Claims Set is encrypted into a JWE.
2. JWE adds a header, encrypted key, IV, ciphertext, and authentication tag.
3. The entire JWE string becomes the JWS payload.
4. JWS adds a header and signature; the JWE payload is Base64url-encoded.

Thus, every new layer adds overhead. With multiple layers, the serialized data from the inner layer becomes the payload or plaintext of the outer layer.

### 4.3. Estimating Size Before Choosing Limits

When calculating the budget, account for:

- Claims Set size after UTF-8 serialization.
- JWS/JWE header of each layer.
- Signature or MAC size.
- Encrypted key/CEK size per the key management algorithm.
- JWE IV and authentication tag.
- Base64url expansion of each part.
- Transport overhead such as header names, `Bearer ` prefix, cookies, or protocol envelopes.
- Overhead of intermediaries such as API gateways, reverse proxies, WAFs, message brokers, and storage.

Do not use the Claims Set size as a proxy for the final Nested JWT size. Measure the token after building all layers with the exact algorithms and configuration used in production.

## 5. Types of Limits to Enforce

A total limit on the token string is necessary, yet not sufficient. Budgets should be broken down across processing stages.

| Limit | Unit | Purpose |
|---|---|---|
| **Raw token size** | Bytes | Block oversized input immediately upon receipt, before Base64url decoding or running cryptography. |
| **JOSE Header size** | Decoded bytes | Bound header data and the number of parameters to parse. |
| **Encoded part size** | Bytes/characters | Prevent a single individual part from being oversized even if the total token is within bounds. |
| **Decoded payload/plaintext size** | Bytes | Bound memory for content obtained after JWS/JWE processing. |
| **Maximum JOSE layers** | Layer count | Prevent overly deep nesting and bound the number of cryptographic operations. |
| **Final Claims Set size** | Bytes | Prevent oversized JSON claims after processing the final layer. |
| **Decompressed output size** | Bytes | Bound decompressed data if the profile permits compression. |
| **Processing time** | Milliseconds/seconds | Bound time spent parsing, looking up keys, and performing cryptography. |
| **Key lookup count** | Count | Curb repeated key lookups or excessive network calls. |
| **Concurrent validations** | Task count | Bound concurrent verification work. |

These limits can differ per endpoint. For example, an endpoint accepting a simple access token can have a smaller budget than an endpoint accepting a Nested JWT designed for exchanging business data.

## 6. Choosing Limits Across the Entire Delivery Path

A token may traverse multiple components before reaching the validator. Each component has its own limits.

```mermaid
flowchart LR
    A["Client creates token"] --> B["CDN / WAF"]
    B --> C["Reverse proxy"]
    C --> D["API gateway"]
    D --> E["Application server"]
    E --> F["JWT validator"]
    F --> G["KMS / HSM if needed"]
```

The practical maximum size must be compatible with **the smallest limit along the path**.

For instance, if an API gateway allows a smaller request header than the application server's limit, a token placed in the `Authorization` header will be rejected at the gateway before the application ever has a chance to validate it. Conversely, if the application allows huge tokens while a proxy does not, the application setting has no effect for real requests.

### 6.1. Checking Every Transport Location

Identify where the token is transmitted:

- **HTTP Authorization header:** header size limits of CDN, proxy, gateway, and server.
- **Cookie:** cookie limits of client, browser, proxy, and server; also account for total Cookie header size.
- **HTTP request body:** body limits of gateway and application server.
- **Message broker or queue:** message, envelope, and total batch size limits.
- **Database or cache:** field size, record limits, and storage/replication cost.
- **URL or query string:** subject to URL limits and risks of tokens appearing in logs, history, analytics, or referrers; avoid placing bearer tokens in URLs absent a special protocol reason.

No single HTTP limit applies universally across every proxy, server, or client. Actual configurations of components in the system must be checked.

### 6.2. Setting the Overall Threshold

A practical approach:

1. Identify all points that transmit, store, and process the token.
2. Collect the actual limits of each point.
3. Choose a token limit less than or equal to the smallest limit, accounting for headers/envelopes.
4. Enforce the raw token limit at ingress and re-enforce it in the application.
5. Leave headroom for future changes to headers, signatures, keys, and metadata.
6. Test with near-threshold tokens across the entire path.

Do not base thresholds solely on what a JWT library can handle. The system must handle the token from receipt through the end of verification.

## 7. Layer-by-Layer Resource Limits

### 7.1. Checking the Raw Token Before Decoding

Before Base64url-decoding, parsing JSON, or invoking cryptographic libraries:

- Measure token size in bytes.
- Reject if it exceeds the overall limit.
- Verify characters belong to the Base64url alphabet and separators match the accepted format.
- Limit the size of each encoded part.
- Avoid creating unnecessary string copies or large buffers.

This step is far cheaper than decryption, signature verification, or key agreement.

### 7.2. Limiting Headers and Data Parts

At each layer:

- Limit the decoded protected header length.
- Limit the number of header parameters.
- Accept only parameters and algorithms matching the profile.
- Limit the JWS payload or JWE ciphertext size.
- Limit plaintext after decryption.
- Limit the final Claims Set size.
- Reject overly complex JSON or inputs exceeding parser limits if the library supports configuration.

A small header containing many parameters, deeply nested JSON, or unusual values can still raise parsing cost. Therefore, size limits should be paired with structural limits and parameter policies.

### 7.3. Limiting Depth Before Processing the Next Layer

Using the convention where depth counts JOSE layers:

- Start at `depth = 1` for the outer layer.
- Verify or decrypt the current layer.
- If the authenticated layer declares `cty: "JWT"`, check whether `depth` has reached the maximum.
- If reached, reject instead of parsing and processing the next layer.
- If not reached, increment `depth` by 1 and process the inner JWT per the contract.
- Stop upon reaching the final Claims Set per profile.

For example, suppose an endpoint permits at most two layers. The token `JWE(JWS(claims))` has depth 2 and can proceed to the Claims Set. The token `JWE(JWS(JWE(claims)))` has depth 3 and is rejected when the second layer indicates another JWT inside.

### 7.4. Limiting Time and Cryptographic Work

Each layer can require a cryptographic operation. Key management, signature, decryption, and key-lookup algorithms have differing costs.

Consider enforcing:

- A timeout for the entire verification process of a token.
- A maximum number of JWS/JWE operations bound to depth.
- A limit on key lookups or remote key-service calls.
- Bounded caching of trusted public keys with clear expiration policies.
- Rate limits per client, tenant, or sender as appropriate.
- A limit on concurrent verification tasks.
- HSM/KMS timeouts and request limits to those services.

Never allow a token to specify an arbitrary URL for the system to fetch JWKs or certificates. Key lookups must go through configured trusted sources and allowlists.

## 8. Compression and Decompressed Output Limits

JWE can use the `zip` parameter to declare content compression. Compression can shrink a token, yet it also introduces length-leakage risks and the risk of decompressed data far exceeding the ciphertext size.

[RFC 8725 §3.6](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.6) recommends **not compressing data before encryption**, because compressed data can leak information about the plaintext.

If a specialized profile must still support compression:

1. Allow only explicitly configured compression algorithms.
2. Do not automatically accept any `zip` value in the header.
3. Successfully authenticate the JWE before decompressing the plaintext.
4. Limit the decompressed output size.
5. Limit the expansion ratio between compressed input and output.
6. Bound CPU, memory, and time spent decompressing.
7. Reject corrupted compressed data, output exceeding thresholds, or decompression failing to finish in time.

Do not check ciphertext size alone. A small input can expand into a very large plaintext after decompression.

## 9. Designing Limits for Both Nested JWT Patterns

### 9.1. JWE(JWS(claims)) — Sign-Then-Encrypt

```mermaid
flowchart TD
    A["Raw JWE token"] --> B["Check total bytes and JWE header"]
    B --> C["Decrypt + authenticate JWE within budget"]
    C --> D["Check resulting JWS size"]
    D --> E["Check depth: second layer"]
    E --> F["Verify JWS"]
    F --> G["Check Claims Set size"]
    G --> H["Validate claims and permissions"]
```

Budgets to consider:

- Outer raw JWE.
- Protected header, encrypted key, IV, ciphertext, and tag.
- JWS plaintext after authenticating JWE.
- Inner JWS and claims payload after verification.
- Total time for one decryption operation and one verification operation.

If the JWE plaintext exceeds the inner JWS size limit, reject even if the outer JWE is valid.

### 9.2. JWS(JWE(claims)) — Encrypt-Then-Sign

```mermaid
flowchart TD
    A["Raw JWS token"] --> B["Check total bytes and JWS header"]
    B --> C["Verify JWS signature within budget"]
    C --> D["Check resulting JWE size"]
    D --> E["Check depth: second layer"]
    E --> F["Decrypt + authenticate JWE"]
    F --> G["Check Claims Set size"]
    G --> H["Validate claims and permissions"]
```

Budgets to consider:

- Outer raw JWS.
- Protected header, payload, and signature.
- JWE payload after verifying signature.
- JWE protected header, encrypted key, IV, ciphertext, and tag.
- Claims plaintext after decryption.
- Total time for one verification operation and one decryption operation.

With this structure, an intermediary can verify the outer signature without decrypting. However, the final recipient must still bound the size of the inner JWE and plaintext.

## 10. Example Policy Specification

Suppose an API accepts only one Nested JWT type: `JWE(JWS(claims))`. The contract can be expressed as follows:

| Property | Illustrative Policy |
|---|---|
| Structure | Accepts only a JWE Compact containing a JWS Compact. |
| Maximum JOSE layers | 2 |
| Outer JWE | Only `alg` and `enc` algorithms in the allowlist. |
| Inner JWS | Only signing algorithms in the allowlist. |
| cty | Outer JWE must have `cty: "JWT"`; inner JWS contains the final Claims Set. |
| Raw token bytes | Threshold chosen by the API based on the smallest limit on the path. |
| JWE plaintext bytes | Must not exceed the budget allocated for the inner JWS. |
| JWS payload bytes | Must not exceed the budget allocated for the Claims Set. |
| Processing timeout | Deadline for the entire verification process. |
| Key lookup | Look up only in trusted key store; do not fetch arbitrary URLs. |
| Compression | Reject unless specifically required by the profile. |

Do not fill in a concrete byte count in a policy table without checking actual proxy, gateway, server, client, and storage limits. Policy values must be measured, tested, and documented in operational configuration.

### 10.1. When Should Limits Be Raised?

Increase limits only when there is a clear business requirement, such as adding a claim or a protocol-designed signing/encryption layer.

Before increasing limits, determine:

- Which component is rejecting the token?
- Which part of the token grew in size?
- Can claims be minimized, redundant data removed, or a reference token used?
- Is an extra nesting layer truly necessary?
- Do all intermediaries support the new size?
- How do CPU, memory, latency, and key-service costs change?

Do not increase the global limit merely to let a faulty token pass. Identify the root cause and evaluate the entire budget.

## 11. Pseudocode for Checking Depth and Size

The following pseudocode uses a loop to traverse each layer, avoiding reliance on unbounded recursion. Numbers live in `policy`, never taken from the token.

```text
function validate_nested_jwt(raw_token, policy):
    require(byte_length(raw_token) <= policy.max_raw_token_bytes)

    current_token = raw_token
    depth = 1
    total_crypto_operations = 0

    while true:
        require(depth <= policy.max_jose_layers)
        require(deadline_not_exceeded())
        require(byte_length(current_token) <= policy.max_layer_token_bytes)

        parts = split_expected_compact_serialization(current_token)
        require_each_encoded_part_within_limit(parts, policy.max_encoded_part_bytes)
        layer = decode_bounded_jose_header(parts, policy.max_header_bytes)
        require_header_parameters_match_contract(layer.header, policy.layer_at(depth))

        if layer.kind == "JWS":
            require_allowed_jws_algorithm(layer.header.alg, policy.layer_at(depth))
            key = resolve_trusted_signing_key(layer.header.kid, policy.layer_at(depth))
            message = verify_jws_and_get_payload(
                layer,
                key,
                max_payload_bytes = policy.max_message_bytes
            )

        else if layer.kind == "JWE":
            require_allowed_jwe_alg_and_enc(layer.header, policy.layer_at(depth))
            key = resolve_recipient_decryption_key(layer.header.kid, policy.layer_at(depth))
            message = decrypt_and_authenticate_jwe(
                layer,
                key,
                max_plaintext_bytes = policy.max_message_bytes
            )

        else:
            reject("Unsupported JOSE layer")

        total_crypto_operations += 1
        require(total_crypto_operations <= policy.max_crypto_operations)
        require(byte_length(message) <= policy.max_message_bytes)

        # Only use cty after the current layer has authenticated successfully.
        if layer.header.cty == "JWT":
            if depth == policy.max_jose_layers:
                reject("Maximum nesting depth exceeded")

            require(byte_length(message) <= policy.max_layer_token_bytes)
            current_token = parse_expected_inner_jwt(message)
            depth += 1
            continue

        if layer.header.cty is present:
            reject("Unexpected content type for this profile")

        require(byte_length(message) <= policy.max_claims_bytes)
        claims = parse_claims_set(message)
        require_valid_issuer_audience_and_time(claims, policy)
        require_authorized_claims(claims, policy)

        return claims
```

This is policy pseudocode, not an API for a specific library. Real implementations must validate exact serialization of each layer, fully verify signatures or authentication tags, and handle `cty` per contract.

Several limits must be checked before allocating buffers or parsing data. The parser needs to check each encoded part's length before decoding; verification/decryption operations must enforce payload or plaintext caps and not allocate beyond budget. For JWE using authenticated encryption, plaintext must never be exposed to the application before authentication tag verification succeeds. If a library lacks output caps or bounded processing, wrap it appropriately or pick a memory-bounded implementation.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not limiting nesting depth. | Many cryptographic and parsing operations can exhaust CPU, memory, or stack. | Set `max_jose_layers` per profile and reject layers beyond the threshold. |
| Counting depth by counting dots. | Fails to identify inner layers correctly because payloads can be Base64url-encoded or encrypted. | Process per contract and `cty` after authenticating each layer. |
| Limiting only the Claims Set size. | The token can already be oversized before reaching Claims Set due to headers, signatures, encrypted keys, and encoding. | Limit the raw token and each part/layer. |
| Limiting tokens only in the application. | Proxies or gateways may have already buffered or rejected requests earlier. | Synchronize limits across ingress, proxy, gateway, and application. |
| Limiting only raw token size without limiting plaintext. | Decrypted or decompressed content can exceed memory budgets. | Limit decoded payloads, plaintexts, and decompressed output. |
| Checking size after Base64url decoding. | The parser may already allocate large buffers before rejecting. | Check raw bytes and encoded-part lengths prior to decoding. |
| Using unbounded recursion. | Can cause stack exhaustion or call-depth errors. | Use an iterative loop with a depth counter and hard cap. |
| Automatically decompressing data. | Risks decompression bombs or plaintext information leaks. | Avoid compressing before encryption; if required, cap output and expansion ratio. |
| Letting tokens trigger multiple remote key lookups. | Can cause SSRF, high latency, or key-service exhaustion. | Look up only in configured trust stores/JWKS endpoints, cache, and cap lookups. |
| Setting no deadline for crypto. | A single request can tie up a worker for too long. | Deadlines, rate limits, and concurrency caps. |
| Raising max size without testing the full path. | Requests may still be blocked at proxies, cookies, or brokers. | Test end-to-end with near-threshold tokens. |
| Logging the full token when thresholds are exceeded. | Logs may store bearer tokens and sensitive data. | Log size, failing layer, and correlation ID; never log raw tokens. |

## 13. Limit Testing Matrix

| Test Case | Expected Result |
|---|---|
| Token smaller than limit and matches profile. | Continue processing. |
| Token size exactly equal to limit. | Process per published boundary rule; test consistently across all tiers. |
| Token one byte over limit. | Reject before decoding or cryptography. |
| Protected header exceeds limit. | Reject before cryptographic processing of that layer. |
| One encoded part exceeds its individual limit. | Reject. |
| Plaintext after decryption exceeds budget. | Reject; do not pass data to parser/application. |
| JWT with depth equal to max. | Accept if terminating structure is valid and all checks pass. |
| JWT with depth max + 1. | Reject before processing the layer beyond the threshold. |
| Header at max depth has `cty: "JWT"` indicating another layer. | Reject for exceeding depth; do not parse/verify the next layer. |
| Token has invalid `cty` or structure mismatched with profile. | Reject. |
| Multiple valid layers, yet total crypto time exceeds deadline. | Stop and reject per timeout policy. |
| Token triggers repeated key lookups exceeding budget. | Reject or stop per lookup limit. |
| Compressed JWE produces output exceeding decompression limit. | Reject; do not retain over-budget output. |
| Token passes through proxy with a smaller limit than the application. | Rejected at ingress; configurations must be aligned. |
| Many large tokens sent concurrently. | Rate/concurrency limits keep the service within budget. |

### 13.1. Boundary Testing for Depth

Suppose `max_jose_layers = 2`:

| Token | Actual Depth | Result |
|---|---:|---|
| `JWS(claims)` | 1 | Acceptable if the endpoint permits single JWS. |
| `JWE(claims)` | 1 | Acceptable if the endpoint permits single JWE. |
| `JWE(JWS(claims))` | 2 | Acceptable if matching profile. |
| `JWS(JWE(claims))` | 2 | Acceptable if matching profile. |
| `JWE(JWS(JWE(claims)))` | 3 | Reject. |

If the endpoint accepts only one specific structure, single JWTs are still rejected even though their depth is below max. **Max depth is an upper bound, not a list of allowed structures.**

## 14. Pre-Production Design Checklist

- [ ] Defined allowed JWS/JWE structures for each endpoint.
- [ ] Standardized depth counting by number of JOSE layers.
- [ ] Set max depth and rejected layers beyond the threshold.
- [ ] Set raw token byte limit before decoding.
- [ ] Set limits for headers, encoded parts, payload/plaintext, and Claims Set.
- [ ] Accounted for Base64url, signature, encrypted key, IV, and authentication tag overhead.
- [ ] Checked limits across CDN/WAF, proxy, gateway, server, broker, and storage.
- [ ] Bounded CPU, memory, time, key lookups, and concurrency.
- [ ] Rejected compression unless needed; if enabled, capped decompressed output.
- [ ] Verified all cryptographic operations across all layers.
- [ ] Included tests for at-threshold, over-threshold, and max depth + 1.
- [ ] Ensured logs do not store raw tokens or sensitive plaintext.

## 15. Self-Check Questions

1. Why is there no universal max nesting depth applicable to every JWT?
2. In this guide, how are `depth = 1` and `depth = 2` defined?
3. Why can Nested JWT layers not be counted by counting dots in a Compact string?
4. Roughly how much does Base64url increase the size of a data part?
5. Besides raw token size, what data must be bounded after decoding or decryption?
6. Why must size be checked before Base64url decoding and JSON parsing?
7. If the layer at maximum depth has `cty: "JWT"`, what must the validator do?
8. Why must application limits be compatible with proxies, gateways, cookies, and brokers?
9. What risks can JWE compression introduce, and why must decompressed output be limited?
10. Why is max depth only an upper bound and not a replacement for the allowed-structure contract?

## 16. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): defines Nested JWT, JWS/JWE Compact Serialization, and JWT creation/verification workflows (§2, §3, §7).
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html): Compact Serialization structure, protected header, and payload.
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): Compact Serialization structure, ciphertext, IV, encrypted key, authentication tag, and `zip` compression parameter.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): signing, key management, and content encryption algorithms.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): verifying all cryptographic operations across Nested JWT layers (§3.3), avoiding input compression before encryption (§3.6), issuer/audience checks, and preventing JWT type confusion.
