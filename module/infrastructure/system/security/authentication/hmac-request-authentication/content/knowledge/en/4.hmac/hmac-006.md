# HMAC and hashing: from integrity checks to HTTP request authentication

> **Chapter:** HMAC  
> **Topic:** HMAC and hashing  
> **Scope:** Explains the difference between hash functions like SHA-256 and HMAC-SHA256, and how **body hash**, **canonical request**, and **shared secret** work together in HTTP request authentication. Implementation examples focus on Java, replay protection with timestamps/nonces, key rotation, testing through proxies/gateways, and the boundary between authentication and authorization.

## 1. Why does HMAC request authentication need both hashing and HMAC?

Suppose a client sends a payment creation command over HTTP. The server wants to know whether the request it received was genuinely signed by a client possessing a valid credential, and whether the protected content was altered in transit.

A plain **hash**, such as SHA-256, turns an arbitrary-length byte sequence into a fixed-length *digest*. However, anyone who knows the content can recompute the hash. Therefore, **attaching the SHA-256 of the body is not enough to authenticate a client**.

**HMAC** (*Hash-based Message Authentication Code*) combines a cryptographic hash function with a **shared secret key**. Client and server use the same secret to compute/verify an authentication code over the signed byte sequence. Anyone unable to use the secret cannot feasibly forge a valid HMAC for modified content, assuming a secure algorithm and implementation.

Example:

```text
bodyBytes      = UTF8('{"amount":100000}')
bodyHash       = SHA256(bodyBytes)

canonicalReq   = canonicalize(method, URI, signedHeaders, bodyHash)
bytesToSign    = UTF8("HMAC-SHA256/v1\n" + canonicalReq)

signatureBytes = HMAC_SHA256(sharedSecretBytes, bytesToSign)
```

There are **two distinct computations** here:

1. `SHA256(bodyBytes)` produces a fixed-length fingerprint of the payload for inclusion in the canonical request per contract.
2. `HMAC_SHA256(secret, bytesToSign)` protects the entire signing string, including the payload fingerprint and selected HTTP fields.

The crucial point: **a body hash provides authentication protection only when bound by HMAC or another authentication mechanism**. An unkeyed digest standing alone can simply be replaced alongside the body.

## 2. What is a hash?

A **cryptographic hash function** takes a byte sequence and returns a fixed-length digest. With SHA-256, the digest is **256 bits = 32 bytes**, typically represented as **64 hex characters**.

```text
SHA256(messageBytes) -> 32-byte digest
```

Properties to understand:

| Property | Practical meaning |
| --- | --- |
| **Deterministic** | The same input byte sequence always yields the same digest. |
| **Fixed output** | SHA-256 returns 32 bytes whether the input is short or long. |
| **Preimage resistance** | Given a digest, finding a matching input is considered computationally hard when using a secure algorithm. |
| **Second-preimage resistance** | Given a known input, it is hard to find a different input with the same digest. |
| **Collision resistance** | It is hard to find any two distinct inputs with the same digest; this does not mean "collisions cannot exist." |
| **Avalanche effect** | A tiny change in input bytes usually alters the digest dramatically. |
| **Unkeyed** | Any party holding the body can recompute its SHA-256. |

Famous digest example for the ASCII string `abc`:

```text
SHA-256("abc")
= ba7816bf8f01cfea414140de5dae2223
  b00361a396177a9cb410ff61f20015ad
```

The two lines are simply a formatting choice for **one 64-character hex value**. Appending a single newline byte (`0A`) to `abc` yields a completely different digest.

### What does a hash *not* guarantee?

- **Does not authenticate the sender:** an attacker can modify the body and compute the SHA-256 of the new body.
- **Does not keep data confidential:** a digest is not encryption; the original payload still travels in the HTTP request unless protected by TLS.
- **Does not prevent replay:** identical inputs yield identical hashes; resending an old body yields the same digest.
- **Provides no principal identity or access rights:** a hash knows nothing about clients, tenants, or permitted endpoints.

SHA-256 is very useful for detecting byte differences and keeping signing strings compact, yet it does not by itself turn a request into a trusted request.

## 3. What is HMAC and how does it differ from a hash?

**HMAC** is a message authentication code built on a cryptographic hash function and a symmetric key. With `HMAC-SHA256`, SHA-256 is the underlying hash function, yet the computation is **not equivalent** to `SHA256(secret + message)` or `SHA256(message + secret)`.

Conceptually, HMAC is defined as:

```text
HMAC(K, m) =
    H((K' XOR opad) || H((K' XOR ipad) || m))
```

Where:

- `H` is the underlying hash function, e.g., SHA-256.
- `K` is the shared secret in bytes; `K'` is the key normalized to the hash function's block length per HMAC rules.
- `ipad` and `opad` are two fixed padding layers; `||` denotes byte concatenation.
- `m` is the message to authenticate, i.e., the **signing input** in HMAC request authentication.

For SHA-256, the hash **block** size is 64 bytes; the **digest/tag** size is 32 bytes. Never manually code the `ipad`/`opad` XOR steps when standard cryptographic libraries already provide `HmacSHA256`.

| Characteristic | `SHA-256(message)` | `HMAC-SHA256(secret, message)` |
| --- | --- | --- |
| Algorithm type | **Unkeyed** cryptographic hash | **Symmetric keyed** MAC |
| Inputs | Message bytes | Key bytes + message bytes |
| Output | 32-byte digest | 32-byte authentication tag |
| Who can compute it? | Anyone holding the message | Any party able to use the shared secret |
| Detects tampering? | Yes, when the reference digest is protected by a trusted mechanism | Yes, for the actually signed bytes while the key stays uncompromised |
| Proves credential possession? | No | Can authenticate **possession/use of the secret** tied to a credential |
| Encrypts and keeps content confidential? | No | No |
| Automatic replay protection? | No | No |
| Role in HTTP request auth | Typically hashes raw body for inclusion in the canonical request | Signs the canonical request/string-to-sign with the shared secret |

**Terminology note:** in HTTP protocols, the HMAC value is commonly named `signature`. However, HMAC **differs from public-key digital signatures**. Because both client and server can generate the tag using the same shared secret, HMAC does not provide cryptographic *non-repudiation* in the manner of a suitable asymmetric signature scheme.

## 4. When to hash the body? When to use HMAC?

An HTTP request can carry a method, path, query, headers, and body. There are two common ways to include the body in a signing contract:

1. **Sign raw body bytes directly:** the signing input includes the body verbatim. Reasonable when the protocol requires it and byte concatenation is unambiguously specified.
2. **Sign a digest of raw body bytes:** the signing input includes SHA-256 of the body instead of embedding the full body in the signing string. Useful because even a large body is represented by a fixed-size digest.

Both approaches can be secure if the signing contract is complete and input bytes are consistent. Never treat a body hash as a standalone "signature."

### Example when the body is altered

Client sends:

```http
POST /v1/payments HTTP/1.1
Content-Type: application/json

{"amount":100000}
```

Under a body-digest signing contract:

```text
payloadHash = HEX_LOWERCASE(SHA256(rawBodyBytes))
canonicalRequest = ... + payloadHash
signature = Base64URL(HMAC_SHA256(secret, bytesToSign))
```

If an attacker modifies the body to `{"amount":900000}`:

- The new body hash **differs** from the old body hash.
- Because the body hash is inside the canonical request, the new signing input also differs.
- The server computes HMAC over the new signing input; the old tag **does not match**.
- Lacking the secret, the attacker cannot feasibly create a valid tag for the new body.

Conversely, if the contract **does not sign the body or body digest**, the server may still accept the old tag after the body has been altered. That is a signing contract design flaw, not a flaw in SHA-256 or HMAC.

### What gets hashed are **bytes**, not "logical JSON"

Two JSON strings can represent the same object while having different bytes:

```json
{"a":1,"b":2}
```

```json
{"b":2,"a":1}
```

Likewise, adding whitespace or a trailing newline alters raw bytes. When specifying `SHA256(rawBodyBytes)`, **do not parse and re-serialize JSON** before hashing unless both sides have agreed on a complete canonical JSON specification.

If a proxy/gateway decompresses the body, alters encoding, or changes request representation, you must explicitly specify the verification point and **which exact bytes** are signed. Never assume the body seen by the client matches the body seen by the target service.

## 5. Complete example: from HTTP request to HMAC signature

A signing contract defines the **exact order** of components; there is no single canonical request format for all APIs. The example below is an **illustrative `HMAC-SHA256/v1` protocol**, where both sides agree:

1. Method is ASCII uppercase.
2. Canonical URI includes path and query normalized per defined URI rules, covering percent-encoding, parameter ordering, empty value handling, and rejection of unsupported duplicate keys.
3. Four required headers `content-type`, `x-key-id`, `x-timestamp`, `x-nonce` are signed. Names are lowercase, order is fixed, and whitespace in values is normalized per contract. Reject duplicate/ambiguous headers.
4. The final line is the lowercase hex of `SHA256(rawBodyBytes)`, including when the body is empty.
5. Lines are joined by LF (`\n`), UTF-8 encoded, with no unintended trailing LF.
6. The signing string has version prefix `HMAC-SHA256/v1`. The HMAC-SHA256 tag is sent as unpadded Base64URL.
7. If host/authority determines routing or tenant, authority must be signed under a rule consistent across the gateway. The example below uses a single fixed host and assumes authority is fixed by server configuration; real deployments must evaluate their threat model before deciding.

**Sample request** (timestamp and nonce are examples only; never reuse in real requests):

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: b20968fbad9a4f5a91af45e624c58716
X-Signature: v1=<BASE64URL_TAG>

{"amount":100000}
```

First, the client hashes the **exact 17 ASCII bytes** of body `{"amount":100000}`, with no newline. Then it assembles the canonical request:

```text
POST
/v1/payments
currency=VND&orderId=42
content-type:application/json
x-key-id:merchant-42-k2
x-nonce:b20968fbad9a4f5a91af45e624c58716
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_BODY>
```

`<SHA256_HEX_OF_BODY>` is a **placeholder showing the digest's position**, not a literal value to sign. In real execution, compute the full **64 hex characters** from the exact body bytes.

Next:

```text
stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest
signatureBytes = HMAC_SHA256(secretBytes, UTF8(stringToSign))
X-Signature = "v1=" + BASE64URL_WITHOUT_PADDING(signatureBytes)
```

Key ID must not be used as a secret. Key ID only helps the server pick the right secret. Algorithm and version must be **permitted by the server's credential policy**, rather than trusting client-declared choices unconditionally.

### Signing and verification flow

```mermaid
sequenceDiagram
    participant C as Client holding shared secret
    participant G as Gateway / proxy
    participant S as Server verifier
    participant R as Credential registry
    participant N as Nonce store
    C->>C: SHA-256(raw body bytes)
    C->>C: Canonical request -> bytesToSign
    C->>C: HMAC-SHA256(secret, bytesToSign)
    C->>G: HTTP request + keyId + timestamp + nonce + signature
    G->>S: Forward request per trust contract
    S->>R: Look up keyId -> secret, principal, status
    R-->>S: Active credential
    S->>S: Rebuild canonical request from received request
    S->>S: Compute HMAC -> constant-time compare tag
    S->>N: Atomic claim (keyId, nonce), if tag valid
    N-->>S: Accept once
    S->>S: Check authorization for principal
    S-->>C: Business result if permitted
```

The diagram omits syntax validation, timestamp checks, algorithm checks, and error responses. Timestamp must be inside the **freshness window** before acceptance; nonces must be recorded only after signature validation and claimed atomically.

## 6. Java: computing SHA-256 and HMAC-SHA256 properly

Java provides `MessageDigest` for hashing and `javax.crypto.Mac` for HMAC. Do not concatenate `secret + message` or implement `ipad`/`opad` yourself.

The code below uses **Java 17+**, accepting **raw body bytes**, a `stringToSign` built per the signing contract, and a **shared secret as bytes**. The code demonstrates only hashing/signing/verifying; it does **not** yet include HTTP parsing, canonicalization, credential lookup, freshness checks, a nonce store, or authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HashAndHmac {
    private HashAndHmac() {}

    // Unkeyed hash: sufficient to represent raw body in the canonical request.
    public static String sha256Hex(byte[] rawBody) {
        Objects.requireNonNull(rawBody);
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(rawBody);
            return HexFormat.of().formatHex(digest); // lowercase hex
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    // Keyed HMAC: returns a 32-byte tag with HmacSHA256.
    public static byte[] hmacSha256(byte[] secret, byte[] bytesToSign)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret);
        Objects.requireNonNull(bytesToSign);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(bytesToSign);
    }

    public static String signHeader(byte[] secret, String stringToSign)
            throws GeneralSecurityException {
        byte[] tag = hmacSha256(
                secret,
                stringToSign.getBytes(StandardCharsets.UTF_8)
        );
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
    }

    public static boolean verifyHeader(byte[] secret, String stringToSign,
                                       String header)
            throws GeneralSecurityException {
        if (header == null || !header.startsWith("v1=")) {
            return false;
        }

        String encoded = header.substring(3);
        // 32-byte HMAC-SHA256 = 43 unpadded Base64URL chars.
        if (!encoded.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
        if (supplied.length != 32) {
            return false;
        }

        // Re-encode to accept only a single canonical Base64URL representation.
        if (!Base64.getUrlEncoder().withoutPadding()
                .encodeToString(supplied).equals(encoded)) {
            return false;
        }

        byte[] expected = hmacSha256(
                secret,
                stringToSign.getBytes(StandardCharsets.UTF_8)
        );
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

**Client usage:** compute body hash via `sha256Hex(rawBody)`, build `stringToSign` per signing contract, call `signHeader(secret, stringToSign)`, and send the request. **Server usage:** use key ID to fetch the right secret from a trusted store, rebuild `stringToSign` from the request at the verification point, call `verifyHeader(...)`, and only then update the nonce store and attach the authenticated principal.

Do not use `String.equals` for tag comparison in the authentication layer; `MessageDigest.isEqual` compares byte arrays using a timing-leak-resistant approach. Pre-checks on length and format may leak public metadata like tag length, never the secret.

### 6.1. Two correctness check examples

**SHA-256 hash:** for ASCII bytes `abc`, `sha256Hex(...)` must return:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

**HMAC-SHA256:** the HMAC-SHA256 test vector in RFC 4231 (test case 1) uses a secret of **20 bytes equal to 0x0b**, ASCII message `Hi There`, and yields tag:

```text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This is a **public** test vector; use it only to test the algorithm, never as a real credential secret.

You can check directly in Java:

```java
byte[] key = new byte[20];
java.util.Arrays.fill(key, (byte) 0x0b);
byte[] message = "Hi There".getBytes(java.nio.charset.StandardCharsets.US_ASCII);

String actual = java.util.HexFormat.of().formatHex(
        HashAndHmac.hmacSha256(key, message)
);
String expected =
        "b0344c61d8db38535ca8afceaf0bf12b" +
        "881dc200c9833da726e9376c2e32cff7";

if (!expected.equals(actual)) {
    throw new AssertionError("HMAC-SHA256 test vector mismatch");
}
```

Using `String.equals` on a **public test vector** is fine; when verifying real HTTP signatures, use an appropriate byte comparison as in `verifyHeader`.

## 7. Common mistakes when combining hashing and HMAC

| Mistake | Why is it dangerous? | Right approach |
| --- | --- | --- |
| Sending `SHA256(body)` and treating it as client authentication | Anyone can modify the body and recompute the digest. | Compute HMAC over a signing input containing the body digest and protected HTTP fields. |
| Computing `SHA256(secret || message)` manually | Not HMAC; prone to protocol bugs and hash-structure attacks such as length extension on some constructions. | Use `Mac.getInstance("HmacSHA256")`. |
| Hashing a Java String or JSON object without specifying encoding | Client/server may turn the same logical data into different bytes. | Hash **raw body bytes** and explicitly fix UTF-8 for the signing string. |
| Signing only the body, skipping method/path/query | The tag can be reused for another action or target if those fields are unbound. | Include all security- and business-relevant fields in the canonical request. |
| Computing `HMAC(hash(body))` without signing timestamp/nonce/key ID | Protects the body but fails to bind freshness or credential metadata; remains vulnerable to replay/context confusion. | Full signing contract with essential metadata. |
| Confusing a Base64-encoded secret with raw secret bytes | Both sides may compute HMAC from different bytes. | Agree on storing secrets as bytes and **decode** before use when provisioned as Base64. |
| Confusing tag bytes with hex/Base64 strings | Format mismatch or double-encoding causes verification failure. | Decode the representation, check length, and compare **tag bytes**. |
| Reusing an old tag after altering payload | Tag no longer matches if payload is signed. | Recompute the signature whenever any signed field changes. |
| Computing HMAC with a key supplied by the client in the request | Attackers choose their own key and self-verify. | Server retrieves keys from a trusted credential registry by key ID. |
| Sharing a single secret across all clients | One leaked key compromises the entire system and cannot distinguish clients. | Separate credentials, isolated by environment and scope. |
| Assuming HMAC keeps content confidential | Body and URI remain readable on the wire without TLS. | Use HTTPS/TLS; limit sensitive data in URLs/logs. |
| Allowing `none` or arbitrary algorithm/version | Opens bypass or downgrade paths. | Support only algorithms/versions permitted by server and credential policy. |

### Why not "hash the secret and store it" like passwords?

For password authentication, the server can store a *password hash* to verify with a dedicated password-hashing mechanism without retaining plaintext passwords. For HMAC request authentication, the server must **recompute the HMAC using the exact key**, or delegate to a trusted component able to use that key. Storing `SHA256(sharedSecret)` in the database **cannot replace the shared secret** unless you design a different protocol intentionally using that digest as the new key—in which case that digest itself becomes a **secret requiring protection**.

Do not equate HMAC-SHA256 with password hashing like Argon2id, bcrypt, or PBKDF2: their goals, threat models, and secret management differ.

## 8. Hashing and HMAC do not automatically prevent replay

HMAC on a request answers: "Did someone able to use the shared secret generate the tag for this **signed data**?" It does **not** answer: "Has this request already been executed?"

An attacker can copy an **entire** valid request, along with its valid tag, and replay it. Neither the hash nor the HMAC changes because the input did not change.

To mitigate replay:

1. Client generates a **timestamp** (in a defined unit, e.g., epoch seconds) and a sufficiently random **nonce**, such as 128 bits from a CSPRNG.
2. Both fields are included in **signed headers** or string-to-sign so they cannot be modified while keeping the HMAC valid.
3. Server checks timestamp within an acceptance window, e.g., `|serverNow - timestamp| <= 300` seconds.
4. After the tag validates, server **atomically claims** `(keyId, nonce)` in a shared store; requests with already-used nonces are rejected.
5. Nonces are retained long enough that the request can no longer be valid. With a symmetric ±300-second window, a 300-second TTL from first receipt **can be too short**, since a request carrying a future timestamp can remain valid for nearly 600 seconds.

In multi-instance deployments, never split "SELECT if nonce exists" and "INSERT nonce" into two non-atomic operations. Use an atomic primitive such as Redis `SET key value NX EX ttl`. For sensitive APIs, specify **fail closed** if the nonce store is unavailable.

**Idempotency** handles retries that could execute a transaction twice; it **does not replace anti-replay nonces**. A legitimate retry can use a new nonce while keeping the same idempotency key signed per contract so the business layer returns the already-computed result.

## 9. Shared secret management and key rotation

HMAC's security relies heavily on the **key**. For HMAC-SHA256, a **32-byte random** secret from a CSPRNG is good practice. Never use guessable passwords, `Random`, timestamps, or predictable UUIDs to create credentials.

### Key lifecycle

| State | Meaning and action |
| --- | --- |
| **CREATED / PENDING** | Key created/provisioned over a secure channel, not yet accepted for verification. |
| **ACTIVE** | Client uses to sign new requests; server checks and can verify matching tags. |
| **VERIFY_ONLY / OVERLAP** | Old key temporarily accepted during transition to a new key. |
| **REVOKED** | Immediately invalidated; even mathematically valid tags are rejected. |
| **EXPIRED** | Past validity period; disallowed for new requests. |

**Rotation from k1 to k2:**

- Generate a new secret and **new key ID**, provision it to the right client over a secure channel.
- Keep both k1 and k2 verifiable during a bounded transition window if this is routine key rotation.
- Client starts signing new requests with k2; server selects the secret based on the key ID **bound to a valid credential**.
- Once the transition window closes, revoke/expire k1; ensure credential caches across instances update promptly.
- When secret compromise is suspected, **revoke immediately** rather than maintaining a default overlap window.

HMAC does not prevent an attacker **holding a stolen secret** from creating new signatures with valid timestamps and nonces. Therefore, store keys in a secret manager/vault, isolate per client and environment, restrict access permissions, avoid writing secrets into logs, source code, or CI output, and establish detection/revocation procedures.

**Note:** Because the client must also be able to sign, **a long-lived shared secret cannot be considered safe when embedded in browser JavaScript or user-controlled mobile apps**. For such models, consider another architecture to protect secrets.

## 10. Proxies/gateways: which data gets hashed and signed?

A reverse proxy or gateway can alter `Host`, add path prefixes, normalize URIs, sort queries, strip/add headers, or transform body representations. This directly affects `bytesToSign`.

**Common failure cases:**

- Client signs `POST /public/v1/payments`, while the target service sees `POST /v1/payments` after rewriting.
- Client hashes a raw compressed payload, while the gateway decompresses the body before the server hashes it.
- Client signs the raw query, while the gateway decodes `%2F` or normalizes `+`/`%20` differently.
- Verifier inspects only the first value of `role=user&role=admin`, while the backend acts on the last value.

Such discrepancies can cause **signature errors** or worse, cause the verifier and business logic to **disagree on what data was actually authenticated**.

### Two verification-point models

| Model | Who holds secret-usage capability? | Boundaries to control |
| --- | --- | --- |
| **Gateway verifies HMAC** | Gateway or a key service trusted by the gateway. | Gateway must strip client-asserted principal headers, set identity after verification, and forward over a protected internal channel; backend must not be bypassable. |
| **Target service verifies HMAC** | Target service or a key service used by that service. | Proxy must preserve signable data, or forward original data through a trusted mechanism clearly defined in the contract. |

Headers like `X-Forwarded-Host`, `X-Forwarded-Proto`, and similar are **not inherently trustworthy**. When needed, trust them only when the gateway authenticates the ingress, strips client-sent values, and sets them per policy. Never use attacker-supplied data to "patch" a signature mismatch.

## 11. Authentication is not authorization

After the server verifies HMAC, timestamp, and nonce, it can determine the **principal** from the credential record tied to `keyId`. For example:

```text
X-Key-Id: merchant-42-k2
      |
      v
Credential registry: keyId -> secretRef, principal=merchant-42
      |
      v
HMAC, freshness, nonce valid
      |
      v
Authenticated principal: merchant-42
      |
      v
Authorization: permitted to act on orderId=42?
```

A request with a valid HMAC signed by `merchant-42` **must still be rejected** if it accesses an order belonging solely to `merchant-99`. HMAC authenticates credential usage; **authorization** evaluates permissions over the actual resource, action, and tenant.

Never use `X-Key-Id` or a self-asserted `merchantId` in the body as proof of authorization before the credential is authenticated and bound to a trusted principal. HTTP 401 is typically used for authentication failures; HTTP 403 is typically used when authenticated but lacking permission.

## 12. Hands-on testing of HMAC and hashing

Test in an authorized environment with two clients A/B holding distinct secrets, a verifier, and a path through a proxy/gateway. Use one valid request as a baseline control.

| # | Test scenario | Expected result |
| --- | --- | --- |
| 1 | Compute SHA-256 of ASCII `abc`. | Matches standard 64-character hex digest in Section 2. |
| 2 | Compute HMAC-SHA256 for RFC 4231 test vector. | Matches public tag in Section 6.1. |
| 3 | Alter one body byte while keeping old body hash and tag. | Recomputed body digest differs; HMAC fails. |
| 4 | Replace body hash with new body's digest while keeping old HMAC. | HMAC fails because signing input changed. |
| 5 | Use `keyId` A while signing with shared secret B. | Authentication fails; never assigns principal A. |
| 6 | Change method, path, canonical query, or signed header while keeping old signature. | HMAC fails. |
| 7 | Two JSON bodies with identical meaning but different field order/whitespace. | When signing raw bytes, digests and tags differ. |
| 8 | Send request with valid signature but expired timestamp. | Rejected on freshness. |
| 9 | Replay verbatim request already processed successfully, with same nonce. | Rejected as replay, even though HMAC still matches. |
| 10 | Two instances receive the same nonce concurrently. | Only one request wins the atomic nonce claim. |
| 11 | Sign with a revoked secret. | Authentication rejected even though HMAC produces a mathematically matching tag. |
| 12 | Use a test key in production environment. | Rejected because credential does not belong to that environment. |
| 13 | Route through gateway modifying path/host/query or body representation. | Verification follows contract consistently; mismatches are safely rejected. |
| 14 | Send forged `X-Authenticated-Client` attempting to bypass to backend. | Gateway strips forged header; backend distrusts unauthenticated sources. |
| 15 | Client A signs validly but calls B's resource. | Authentication may succeed; authorization rejects. |
| 16 | Wrong tag encoding (hex instead of Base64URL, disallowed padding, wrong length). | Verifier rejects per contract format without guessing. |

### Checklist before concluding "HMAC is right"

- **Keys:** secrets generated by CSPRNG, distinct credential per client/environment, trusted lookup by key ID, and revocation/rotation supported.
- **Hashing:** body digest genuinely computed over the exact raw bytes specified in the signing contract.
- **Canonicalization:** identical method, URI, query, headers, body digest, ordering, encoding, and line endings on both sides.
- **HMAC:** standard MAC algorithm, signs full signing input, decodes tag, and compares bytes properly.
- **Replay:** timestamp + nonce are signed; freshness checked and nonce atomically claimed with proper TTL.
- **Gateway:** clear verification point, preserved original data, and protected internal identity boundaries.
- **Authorization:** principal derived from verified credential; resource permissions checked independently.

## 13. Self-check questions

**Question 1.** Why is `SHA256(body)` insufficient to authenticate a client?

*Answer:* Because SHA-256 uses no secret; anyone altering the body can recompute a new hash. HMAC or another authentication mechanism is needed to protect the body hash and relevant request fields.

**Question 2.** In `HMAC-SHA256`, is SHA-256 the "signature"?

*Answer:* No. SHA-256 is the underlying hash function; HMAC uses it along with a key to compute an **authentication tag**. Sending a plain SHA-256 digest is not equivalent to sending an HMAC tag.

**Question 3.** Can a server verify HMAC when it knows only `SHA256(secret)` and not the actual secret?

*Answer:* Not under standard HMAC using the real secret. The verifier needs the actual key or a trusted component able to use that key. If you intentionally replace the key with a digest of the secret, that digest becomes the secret of a different protocol and requires equivalent protection.

**Question 4.** Must two equivalent JSON objects with different byte serializations yield the same body digest?

*Answer:* No. SHA-256 hashes bytes, not JSON semantics. The contract must specify signing raw bytes or a unified JSON canonicalization method.

**Question 5.** Why can a valid HMAC still be replayed?

*Answer:* An attacker can resend the exact request and tag that were previously valid. HMAC keeps no history; signed timestamps and nonces with an atomic nonce store are required.

**Question 6.** If a client signs a request properly yet the server allows accessing another tenant, where is the bug?

*Answer:* Provided client identity authenticated properly, the main bug is in **authorization** or principal/tenant mapping; an HMAC signature does not grant blanket permissions.

**Question 7.** When do the same secret and same HMAC-SHA256 produce different signatures?

*Answer:* When `bytesToSign` differs due to URI/query/header/body digest, encoding, LF characters, normalization, or gateway transformations; HMAC operates on exact byte sequences.

---

**Key takeaway:** **Hashing** represents and detects byte-level data modifications, yet does not authenticate the sender. **HMAC** adds a shared secret to produce an authentication tag over an agreed signing input. Applied to HTTP requests, security relies on a **complete signing contract**, **identical canonical bytes on client and server**, **secret protection/rotation**, **timestamp–nonce replay protection**, **gateway/proxy testing**, and **separate post-authentication authorization**.
