# Core Terminology in HMAC HTTP Request Authentication

> **Scope:** This lesson belongs to the *HMAC Request Auth Overview* chapter and introduces terminology used when designing HTTP request authentication with HMAC and a **shared secret**. Focus is placed on the signing contract (method, URI, headers, body), signature verification, anti-replay via timestamps/nonces, key rotation, and trust boundaries through proxies/gateways.

## 1. What Is HMAC Request Authentication?

**HMAC request authentication** is a mechanism allowing a receiver to verify whether an HTTP request was created by a party holding a **shared secret key** and whether the **signed components** were modified in transit. The sender computes an HMAC value over a message per an agreed contract; the receiver uses the same key to recompute and compare.

Example: a partner calls `POST /v1/payments` on your API. Instead of sending the shared secret on every request, they send a **key ID**, **timestamp**, **nonce**, and **signature**. The server locates the corresponding key, reconstructs the signed content, and verifies the signature before running business logic.

HMAC does not automatically encrypt content, prevent eavesdropping, or prove the identity of a specific end user. This mechanism normally uses **HTTPS/TLS** to protect the transport channel, and still requires an **authorization** step after authentication.

## 2. Cryptographic and Identity Terminology

| Term | Meaning in HMAC request auth | Key point to remember |
| --- | --- | --- |
| **HTTP request** | Request consisting of method, request target (path/query), headers, and optionally a body. | Only components included in the signing contract are protected by HMAC. |
| **Client / Caller** | Service, application, or partner sending the request. | Know which client owns the key; do not automatically equate the client with an end user. |
| **Principal** | Authenticated identity bound to the request by the server, such as `partner:merchant_42`. | The principal is the input for permission checks. |
| **Shared secret** | **Secret byte sequence** held by both sender and receiver to compute HMAC. | Never place the secret in HTTP requests, URLs, logs, or source code; store it in an appropriate secret vault. |
| **Key ID / Credential ID** | Public identifier to look up the matching key, e.g., `merchant_42_k2`. | Key ID is **not a secret**, and is meaningful only when mapped to a client/principal on the server. |
| **Hash / Digest** | One-way hash value of data, e.g., `SHA-256(bodyBytes)`. | Plain hashes use no key; knowing a digest does not prove who sent the data. |
| **HMAC** | *Hash-based Message Authentication Code*: a message authentication code using a key and hash function, e.g., `HMAC-SHA256`. | Requires both **key** and **message bytes**; not "SHA-256 concatenated with secret." |
| **MAC / Authentication tag** | Raw byte output produced by the HMAC algorithm. | With HMAC-SHA256, the tag is **32 bytes** long. |
| **Signature (request signature)** | Common HTTP term for the encoded HMAC tag sent in a header. | This is a **symmetric signature** in API parlance, distinct from asymmetric digital signatures. |
| **Algorithm** | Verification algorithm and parameters; e.g., `HMAC-SHA256`. | Client and server must use the exact same algorithm, encoding, and contract version. |
| **Encoding** | Text representation of bytes, typically hex, Base64, or Base64URL. | HMAC outputs bytes; Base64URL only **encodes the representation**, not secret encryption. |
| **Constant-time comparison** | Comparing tags in a way that minimizes timing-based information leakage. | Never use ordinary string comparison as the final security check. |

### Distinguishing Hash, HMAC, and Digital Signatures

| Mechanism | Requires key? | What is it for? | Who can verify? |
| --- | --- | --- | --- |
| `SHA-256(message)` | No | Detects data changes when a trusted digest is available. | Anyone with the message. |
| `HMAC-SHA256(secret, message)` | Yes, **symmetric key** | Verifies integrity and that the tag creator knows the shared secret. | Any party knowing the same shared secret. |
| Digital signature, e.g., Ed25519 | Requires **private key** to sign | Verifies signature using a public key. | Any holder of the public key, without knowing the private key. |

Because both sides hold the shared secret, **HMAC does not provide non-repudiation** like an asymmetric signature model with proper key governance: the verifier can also generate a valid tag.

## 3. Signing Contract and Canonicalization Terminology

Over HTTP, the same business meaning can be serialized into many different byte sequences: query parameter ordering, header name casing, spaces, URI encoding, or JSON serialization. HMAC operates on **concrete bytes**, so both sides need shared rules to select and normalize data.

| Term | Practical definition |
| --- | --- |
| **Signing contract** | Exact agreement on which fields to sign, concatenation order, delimiters, character encoding, normalization rules, algorithm, version, and signature format. |
| **Canonicalization** | Converting selected components into a single representation per contract, e.g., sorting queries and lowercasing header names. |
| **Canonical request** | Normalized representation of the request used as input to construct the signing data. It may contain method, path, query, signed headers, and body digest. |
| **String to sign / Signing input** | The **final byte sequence** fed into HMAC. Depending on the protocol, this may be the canonical request itself or also include version, timestamp, algorithm, and scope. |
| **Request target / URI** | Path and query of the request; not necessarily the full URL with scheme/host. |
| **Canonical query** | Query normalized in character encoding, key/value pair ordering, and duplicate parameter policy. |
| **Signed headers** | Headers mandated by the contract to appear in the canonical request; typically lowercased names in a deterministic order. |
| **Payload / Body** | Raw data of the HTTP request body. Body may be empty. |
| **Payload hash / Body digest** | Hash value from **actual body bytes**, placed in the canonical request to bind content without embedding the whole body in the signing string. |
| **Signature header** | Header carrying the version and text-encoded tag, e.g., `X-Signature: v1=...`. This header itself is typically **not inside the signed input**. |
| **Canonicalization mismatch** | Sender and receiver build different signing strings from the same logical request, causing verification failures or, worse, differing interpretations of authenticated content. |

**Illustrative distinction:** `POST /v1/items?a=1&b=2` and `POST /v1/items?b=2&a=1` may be equivalent to an application, yet do not share the same bytes. If the contract canonicalizes queries by sorting, they can share the same canonical query. If the contract signs the raw query, they produce different tags. No rule is "universally right" for all APIs: **both sides must agree on the contract**.

Details especially prone to mismatches include:

- **URI:** percent-encoding (`%2F`, `%20`), `+` signs, Unicode, case sensitivity, trailing `/`, paths with `.`/`..`, empty queries, and queries with duplicate keys.
- **Headers:** header names are case-insensitive in HTTP, yet values can be whitespace-sensitive; define OWS (optional whitespace) handling, duplicate header names, and hop-by-hop headers.
- **Body:** `{"a":1,"b":2}` and `{"b":2,"a":1}` can represent the same JSON object yet **differ in bytes**. Use raw body bytes, or use an explicitly defined canonical JSON protocol; never parse and re-serialize before hashing.
- **Charset and newlines:** specify UTF-8, LF (`\n`), empty fields, and presence/absence of trailing LF. `UTF-8` applies only to the signing string; body digest is computed over raw body bytes.

If requests use host/authority to resolve tenant or route, consider **signing host/authority as well** under a contract aligned with the gateway. A field critical to business logic yet outside the signing contract can be altered without HMAC detecting it.

## 4. Example of a `v1` Signing Contract

This is an **illustrative contract**, not a general-purpose HMAC format applied across all APIs. Suppose a payment request is sent as follows (body has no trailing LF):

```http
POST /v1/payments?orderId=42&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant_42_k2
X-Timestamp: 1795800000
X-Nonce: 4f0b1c2d3e4f5061728394a5b6c7d8e9
X-Signature: v1=<BASE64URL_TAG>

{"amount":100000}
```

In this example, the contract specifies:

1. Method uppercased; canonical path is `/v1/payments`. For this illustrative version, accept only paths encoded per agreed URI rules without auto-decoding reserved characters.
2. Query parameters are RFC 3986 encoded and sorted by **key then value**; reject duplicate parameter names if the protocol does not define handling for them. Query without parameters is represented as an empty line.
3. Sign only four required headers: `content-type`, `x-key-id`, `x-nonce`, `x-timestamp`. Header names lowercased, sorted alphabetically, leading/trailing whitespace trimmed from values; reject duplicate names and line breaks inside values. `X-Signature` is omitted from signed data.
4. Each line is joined by **LF (U+000A)**, with no LF after the last line; use UTF-8 for the signing string. The final line is **lowercase hex SHA-256** of raw body bytes.
5. `stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest`. Tag is computed as `HMAC-SHA256(secretBytes, UTF8(stringToSign))` and encoded in **unpadded Base64URL** as `X-Signature: v1=<tag>`.

Under this contract, `canonicalRequest` is:

```text
POST
/v1/payments
currency=VND&orderId=42
content-type:application/json
x-key-id:merchant_42_k2
x-nonce:4f0b1c2d3e4f5061728394a5b6c7d8e9
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_17_BYTE_BODY>
```

The line `<SHA256_HEX_OF_17_BYTE_BODY>` is a **placeholder** for explaining structure, not an actual digest and not used as signing input. In implementation, that line must be replaced with the **64 hex characters** of SHA-256 of the exact byte sequence `{"amount":100000}`. `<BASE64URL_TAG>` is also a placeholder, not a valid signature. Timestamp and nonce in the sample are illustrative only and not reusable for live requests.

To visualize the data flow:

```mermaid
flowchart LR
    A["HTTP request"] --> B["Normalize method, URI, signed headers"]
    A --> C["Hash raw body bytes"]
    B --> D["Canonical request"]
    C --> D
    D --> E["String to sign + version v1"]
    K["Shared secret bytes"] --> F["HMAC-SHA256"]
    E --> F
    F --> G["32-byte tag"]
    G --> H["Base64URL in X-Signature"]
```

The Java snippet below illustrates only **HMAC computation and comparison** once the canonical request is built and the `v1` signature extracted. It does not yet implement canonicalization, time checking, nonces, or authorization:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

static byte[] hmacSha256(byte[] secretBytes, byte[] messageBytes)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
    return mac.doFinal(messageBytes);
}

static boolean verifyTag(byte[] secretBytes,
                         String canonicalRequest,
                         String signatureBase64Url)
        throws GeneralSecurityException {
    byte[] suppliedTag;
    try {
        suppliedTag = Base64.getUrlDecoder().decode(signatureBase64Url);
    } catch (IllegalArgumentException invalidBase64) {
        return false;
    }
    if (suppliedTag.length != 32) {
        return false;
    }

    String stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest;
    byte[] expectedTag = hmacSha256(
        secretBytes,
        stringToSign.getBytes(StandardCharsets.UTF_8)
    );
    return MessageDigest.isEqual(expectedTag, suppliedTag);
}
```

In a real application, code outside this function must also: select the key via a trusted key ID, enforce input format/length limits, strictly verify the version prefix, enforce the chosen Base64URL format, prevent replay, and handle errors uniformly. The secret is **key bytes**, never defaulting to a character string or the key ID value itself.

## 5. Timestamp, Nonce, and Anti-Replay

**An HMAC-valid request can still be an old replayed request.** Someone eavesdropping or obtaining a signed request can replay it verbatim if the server only checks HMAC. Thus *freshness* and *replay prevention* are separate concepts from integrity.

| Term | Meaning | Practical rule |
| --- | --- | --- |
| **Replay attack** | Resending a previously valid request without knowing the secret. | HMAC alone does not prevent replay. |
| **Timestamp** | Time of request creation, typically Unix epoch seconds. | Timestamp must be in the **signed input**; otherwise an attacker can alter it. |
| **Clock skew** | Clock difference between client and server. | Allow bounded tolerance, e.g., ±5 minutes; clearly define unit and time source. |
| **Freshness window** | Time interval within which a request is allowed to arrive late or early relative to the signed timestamp. | Requests outside the window are rejected even if the signature matches. |
| **Nonce** | Unpredictable single-use value, typically generated by a CSPRNG. | Nonce must be in signed data with sufficient entropy, e.g., 128 random bits. |
| **Replay cache / Nonce store** | Store tracking used nonces, e.g., Redis. | Keys typically combine `(keyId, nonce)`; requires **atomic** write and sufficiently long TTL. |
| **TTL** | Retention duration for a nonce key to prevent replay within the acceptance window. | With a ±5-minute window, a 5-minute TTL from first receipt can be too short; must cover the entire replayable span plus margin. |
| **Idempotency key** | Business key ensuring multiple valid retries yield one outcome, avoiding duplicate transaction processing. | **Does not replace nonce**; a retry can use a new nonce with the same idempotency key. |

For instance, if the server allows `abs(now - timestamp) <= 300` seconds, a request received when the server clock is 300 seconds behind the timestamp can still be replayed for 600 seconds after that receipt. The replay cache must retain the nonce long enough to cover this edge case. In multi-instance systems, checking "exists?" then writing in two separate operations leads to race conditions; use an atomic operation such as `SET key value NX EX ...` against a shared store.

**Order matters:** record a nonce as used **only after** verifying a valid HMAC tag; recording beforehand allows someone without the secret to submit another party's nonces and block legitimate requests. Also ensure only one successfully authenticated request can claim the nonce before business steps run. The system must specify behavior when the nonce store fails, especially for sensitive APIs.

## 6. Key Rotation and Proxy/Gateway Boundaries

### Key Lifecycle

| Term | Explanation |
| --- | --- |
| **Provisioning** | Issuing a high-entropy shared secret to a client via a secure channel; binding secret to key ID and usage scope. |
| **Active key** | Key used by the client to sign new requests. |
| **Rotation** | Provisioning a new key, migrating signers to the new key ID, and retiring the old key on schedule. |
| **Overlap / Grace period** | Transition interval where the server can verify with both old and new keys, **keyed by key ID**, to avoid disruption. |
| **Revocation** | Disabling a leaked, abused, or expired key; may need immediate effect without waiting for the grace period. |
| **Secret store / KMS** | Place storing/managing secrets, reducing exposure via configs, source code, and logs. |

**Rotation example:** `merchant_42_k1` is active. The server issues `merchant_42_k2`, temporarily verifies requests using either key ID, and the client switches to signing with `k2`. Once the transition ends, `k1` is rejected. Never blindly try every secret when an invalid key ID arrives; strictly enforce mapping between key ID and the proper client, status, and permissions.

### Proxies, Gateways, and Trust Boundaries

- **Reverse proxy / API gateway** may alter `Host`, path prefix, query encoding, header values, transfer encoding, or body while receiving and forwarding requests. If the client signs before the proxy while the server builds the canonical request from data *after* rewrites, signatures can fail.
- **Trusted ingress** is the component trusted by the system to establish which HTTP data is the source of truth. The contract must state at which gate signing/verification occurs and which layer supplies URI/headers/body.
- **Forwarded headers** such as `X-Forwarded-Host` and `X-Forwarded-Proto` are trustworthy only when the gateway authenticates the origin, strips client-injected values, and sets them anew. Never rely directly on client-supplied headers to "reconstruct" the URL to sign.
- **Gateway verification** is the pattern where the gateway verifies HMAC first and forwards trusted identity info into the internal network. Downstream systems must control external clients from spoofing those identity headers.
- **End-to-end verification** is the pattern where the target service directly checks HMAC over signed data. Ensure gateway transforms do not alter the signed representation or establish trusted forwarding of original data.

Test at least these cases: proxy adding/stripping route prefixes; changing `Host`/`:authority`; queries with `%2F` or spaces; duplicate or trimmed headers; HTTP/1.1 to HTTP/2 translation; compressed/decompressed or parsed-and-reserialized bodies. In each case, verify the **exact input bytes** agreed upon by both sides; never "fix" signature errors by silently dropping fields that need protection.

## 7. How Does Authentication Differ from Authorization?

- **Authentication:** the request proves the sender holds `merchant_42_k2`'s secret, and the signature is valid for the signed components. The server can assign principal `merchant_42`.
- **Authorization:** after authentication, the server checks whether `merchant_42` is permitted to create a payment for order `42`, access the corresponding tenant, and call this endpoint.
- **Integrity:** bytes inside the signing contract have not been modified, assuming the key is uncompromised and the algorithm is sound.
- **Confidentiality:** HMAC does not provide it; use TLS and appropriate data-protection mechanisms.

A request with a **valid signature** must still be rejected if the principal lacks permission on the requested resource. Nor should a client-sent `X-Key-Id` be treated as a self-asserted permission; key ID is merely key lookup data, while permissions are determined server-side.

## 8. Verification Chain and Common Errors

Reference verification flow (exact order of cheap checks may vary by threat model):

1. **Read and bound input:** validate method, required fields, version, key ID, timestamp, nonce, and signature; reject invalid formats, ambiguous headers, or oversized requests.
2. **Look up credential:** find the shared secret by key ID in a trusted store; verify the key is active and bound to which client.
3. **Check freshness:** is the timestamp within the permitted window? Do not grant access merely because the timestamp is valid.
4. **Build canonical request:** extract exact values per contract, compute body hash from raw bytes, and build the exact string to sign.
5. **Verify tag:** compute HMAC with the right secret, decode the signature, and compare bytes using an appropriate operation; return an authentication error on mismatch.
6. **Anti-replay:** for verified requests, atomically record the nonce under key ID with appropriate TTL; reject used nonces.
7. **Authorize and execute business logic:** bind principal, check permissions, and only then execute the action. Log audit records without exposing secrets, signatures, or sensitive data.

| Scenario | Expected result / lesson |
| --- | --- |
| Attacker modifies `amount` in body | **Invalid signature** because body digest changes. |
| Attacker modifies `X-Timestamp` or `X-Nonce` | **Invalid signature** if both fields are in signed headers. |
| Replay exact recently succeeded request | **Replay rejected** via nonce store, even though tag stays valid. |
| Client and server serialize JSON with different field order | **Invalid signature** if body bytes differ; avoid re-serializing. |
| Proxy rewrites path before service verifies | May cause **invalid signature**; align signing point, verification point, and original data. |
| Valid signature yet client accesses unauthorized resource | **Authorization rejects**, typically HTTP 403. |
| Invalid signature or nonexistent key ID | **Authentication rejects**, typically HTTP 401; avoid messages leaking keys or check details. |

### Misconceptions to Eliminate

1. **"Having SHA-256 means no secret is needed."** SHA-256 is an unkeyed hash anyone can recompute; HMAC uses a shared secret for authentication.
2. **"HMAC protects the entire request."** HMAC protects only the bytes placed in the string to sign; a contract omitting critical fields creates vulnerabilities.
3. **"A valid signature means the request cannot be replayed."** Signed timestamp and nonce, time window validation, and a shared nonce store are required.
4. **"Key ID is the identity and access permission."** Key ID only locates the key; principal and permissions must be established by the server.
5. **"Both sides using HMAC-SHA256 is enough for compatibility."** Canonicalization, charset, newlines, body bytes, tag encoding, version, and proxy handling must also match.
6. **"HMAC replaces HTTPS."** HMAC does not conceal HTTP contents and does not protect the channel from eavesdropping, redirection, or metadata exposure.

## 9. Self-Check on Terminology Mastery

**Question 1.** Why is the `X-Signature` header typically omitted from the signed headers list?

*Hint:* The signature is computed from the string to sign; if the signature itself were an input to generating the signature, the definition would be circular.

**Question 2.** Must two requests with identical JSON objects but different whitespace in the body produce the same signature?

*Answer:* No. Under a contract signing `SHA-256(rawBodyBytes)`, two bodies with different bytes produce different digests and signatures.

**Question 3.** Will a request outside the ±5-minute limit with a valid HMAC be processed?

*Answer:* No, under a contract with a ±5-minute freshness window. A valid signature proves integrity of signed data, not that the request is still fresh.

**Question 4.** Why does a client need both a key ID and a shared secret?

*Answer:* The key ID tells the server which credential to use and maps it to a principal; the shared secret provides the key bytes to compute/verify HMAC. Key ID can be public, while the shared secret must be protected.

**Question 5.** The API authenticates `merchant_42`, yet the request modifies an order belonging to `merchant_99`. At which layer should this be checked?

*Answer:* The authorization layer must verify ownership/permission over the order. Successful HMAC authentication does not grant permissions across all resources.

---

**Takeaway:** When reading an HMAC request auth design, identify in order **who holds the secret**, **which data is signed**, **how both sides produce identical bytes**, **whether the request is fresh and un-replayed**, **how keys rotate**, and **whether the principal is authorized for the requested action**. Answering all of these cleanly distinguishes HMAC, canonical request, signature, replay protection, authentication, and authorization.
