# POST Requests in HMAC Authentication: Signing the Right Method and Write Payload

> **Chapter:** HTTP method  
> **Lesson:** POST request  
> **Context:** Building HTTP request authentication using HMAC with a shared secret. The client signs a **canonical request** consisting of the method, URI, headers, and/or body per contract; the server verifies the signature, timestamp/nonce, key state, and authorization before performing any business effect. This lesson focuses on **POST**, a method commonly used to send data to create or trigger an operation with side effects.

## 1. What is POST and why does it matter when signing with HMAC?

By HTTP semantics, **POST** asks the target resource to **process the enclosed content according to the resource's own specific semantics**. A POST may create an order, issue a transaction, submit a form, execute a job, or enqueue a request. **POST does not always mean "create"**; the outcome depends on the API contract.

Business example:

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"ORD-42","amount":100000}
```

If the receiver only checks that the URL matches and the body is valid JSON, it **has not proven that the sender is an authorized client**. In the HMAC model, the client must possess the provisioned secret and sign the **contract-defined bytes**. Upon receiving the request, the server reconstructs the canonical request, computes the HMAC with the corresponding secret from the credential registry, and compares the tag.

**Why does POST carry high risk?**

- POST typically mutates state: creating payments, issuing refunds, writing data, activating services.
- POST is **not idempotent by default** in HTTP; two identical requests can produce **two business effects**.
- The body often contains parameters governing amounts, recipients, orders, permissions, or stored content.
- A **validly signed** POST can be replayed verbatim without timestamps/nonces and an idempotency policy.
- Proxies, gateways, or frameworks can alter how the URI, headers, and body are represented before verification.

First conclusion: **include the `POST` method in the signing input and protect all data that determines the business effect**. A valid HMAC over bytes that omit the method or body is insufficient to protect a POST request.

## 2. How does POST differ from GET, PUT, PATCH, and DELETE?

| Method | Common semantics | Safe in HTTP? | Idempotent in HTTP? | HMAC signing notes |
| --- | --- | --- | --- | --- |
| **GET** | Retrieve a representation of a resource. | Yes | Yes | Sign method, URI/query, metadata; never allow GET to be easily turned into POST. |
| **HEAD** | Same as GET, but returns only response metadata without response content. | Yes | Yes | Sign `HEAD` explicitly; do not treat it as `GET` merely because they share a path. |
| **POST** | Request the resource to process content per its own rules. | No | **Not by default** | Sign exact `POST`, routing fields, impactful headers, and body. |
| **PUT** | Create/replace the state of the target resource with the enclosed representation. | No | Yes | Still requires HMAC and replay protection per security model; idempotency does not remove the need for authentication. |
| **DELETE** | Request removal of the association/accessibility of the target resource. | No | Yes | Sensitive effect; the method must be covered by the signature. |
| **PATCH** | Apply a set of changes to a resource. | No | Not by default | May or may not be idempotent depending on the patch type and implementation. |

**Safe** and **idempotent** are HTTP semantic properties, not security guarantees or assurances that every business implementation complies perfectly. For POST, an API may **explicitly provide idempotency** via `Idempotency-Key`, but that is an **additional contract** and does not alter the method's default nature.

### Example: changing the method can change the meaning

```text
GET  /v1/payments/42    -> read transaction details
POST /v1/payments/42    -> may trigger processing, depending on the API
```

If only path/query/body are signed **without signing the method**, the same tag could be tried under another method. Whether the actual router accepts it depends on the API, but **the signing contract must not rely on that luck**.

**HTTP specification note:** method names are **case-sensitive**. Standard methods such as `POST` and `GET` are uppercase by definition. The verifier should **accept only tokens matching an explicit allowlist**, rather than blindly calling `toUpperCase()` on every method and accidentally treating a differently cased extension method as equivalent.

## 3. Which components of POST need protection?

An illustrative POST request:

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-ord-42-001
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: a31b470524474995acd30a021fd2f84e
X-Signature: v1=<BASE64URL_HMAC_SHA256_TAG>

{"amount":100000}
```

**This is a custom learning format, not a universal signature standard.** The headers carrying the illustrative tag and timestamp/nonce must not be used directly for real transactions. With HMAC-SHA256, the raw tag is **32 bytes**, which encodes to **43 ASCII characters** in unpadded Base64URL.

| Component | Sign in HMAC? | Why? |
| --- | --- | --- |
| `POST` | **Yes** | Binds method semantics; prevents swapping with GET/PUT/DELETE. |
| Authority/host | **Yes**, in the example contract | May determine the virtual host, service, or tenant. |
| Path `/v1/payments` | **Yes** | Binds the target processing endpoint. |
| Query `currency=VND&orderId=42` | **Yes** | Binds order, currency, and business parameters. |
| `Content-Type` | **Yes** | A JSON parser vs. another parser can interpret the body differently. |
| `Idempotency-Key` | **Yes** | Prevents altering the operation key or retries without changing the tag. |
| `X-Key-Id` | **Yes** | Binds credential metadata to the signed content; the server must still look it up in the registry. |
| `X-Timestamp` | **Yes** | Bounds validity window, preventing an attacker from changing the timestamp while keeping the tag. |
| `X-Nonce` | **Yes** | Binds the single-use value to prevent replay. |
| SHA-256 of **raw body bytes** | **Yes** | Detects tampering with `amount` and other payload data. |
| `X-Signature` | **No**, in the example contract | This is the HMAC **output**; signing it would create a circular dependency. |

**There is no single "headers to sign" set right for every API.** If `Content-Encoding`, `Accept`, `Prefer`, or another business header alters how the backend processes the request, it must be analyzed and bound by contract. Avoid signing hop-by-hop headers that proxies may transform without clear rules.

### A body hash does not replace HMAC

```text
bodyHash       = SHA256(rawBodyBytes)          // Unkeyed
stringToSign   = VERSION || canonicalRequest  // Exact agreed bytes
signatureBytes = HMAC_SHA256(secret, stringToSign)
```

An attacker can replace `{"amount":100000}` with `{"amount":900000}` and compute a new SHA-256 hash. However, when the **body hash is inside the HMAC-protected signing input**, the old tag is no longer valid. If the body is unsigned, the HMAC over method/path/headers can remain valid while the amount is altered.

## 4. A canonical request contract for POST

For illustration, name the internal protocol `HMAC-SHA256/v1` and agree upon it **in advance** between client and server:

1. Only standard HTTP methods in the allowlist are accepted; in this case sign the exact token `POST`, **without changing case**.
2. The canonical authority is configured as `api.example.test`; host/port rules must be defined if the real environment permits multiple authorities.
3. The canonical path is `/v1/payments`; all percent-encoding, `/` slashes, and dot segments must conform to the contract or be rejected.
4. The query in the example is sorted by name and then encoded value into `currency=VND&orderId=42`; **reject duplicate parameters** if the backend does not consume them consistently.
5. Required signed headers are `content-type`, `idempotency-key`, `x-key-id`, `x-nonce`, and `x-timestamp` in fixed order. Header names are lowercase; check/reject duplicate headers, CR/LF, and ambiguous values.
6. The body digest is computed with `SHA-256` over the **exact raw body bytes** the verifier is permitted to observe at the defined boundary, represented as **64 lowercase hex characters**.
7. Parts are joined with **LF (`\n`)**, never CRLF, and with **no trailing LF** on the canonical request.
8. `stringToSign` has the prefix `HMAC-SHA256/v1\n` for version/domain binding.
9. The tag is `HMAC-SHA256(secretBytes, UTF8(stringToSign))`, sent as `X-Signature: v1=<unpadded-Base64URL-tag>`.
10. The server permits only versions/algorithms bound to the credential and system policy; never switch algorithms merely because the request claims one.

For the sample request, the **canonical request** structure is:

```text
POST
api.example.test
/v1/payments
currency=VND&orderId=42
content-type:application/json
idempotency-key:pay-ord-42-001
x-key-id:merchant-42-k2
x-nonce:a31b470524474995acd30a021fd2f84e
x-timestamp:1795800000
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_RAW_BODY_BYTES>
```

`<SHA256_HEX_RAW_BODY_BYTES>` is **just a placeholder**; it must be replaced with the SHA-256 of the exact bytes `{"amount":100000}`, with no trailing newline. The query in the input request is in a different order than the canonical order; sorting is valid only when both the verifier and business logic assign the same meaning.

Once the canonical request is built:

```text
bytesToSign = UTF8("HMAC-SHA256/v1\n" + canonicalRequest)
tagBytes    = HMAC_SHA256(sharedSecretBytes, bytesToSign)
header      = "v1=" + Base64URLWithoutPadding(tagBytes)
```

**Do not blindly use this contract for every production API.** Exact byte-level specifications are needed for URIs, header values, delimiters, content encoding, empty bodies, and malformed HTTP cases. The following example uses **already syntax-validated/canonicalized input fields** rather than implementing a general-purpose HTTP canonicalizer.

## 5. Client–server flow for authenticating POST

```mermaid
sequenceDiagram
    participant C as Client with shared secret
    participant G as Proxy / gateway
    participant V as HMAC verifier
    participant R as Credential registry
    participant N as Nonce store
    participant B as Business service
    C->>C: Create POST, timestamp, nonce, idempotency key
    C->>C: SHA-256(raw body bytes)
    C->>C: Canonical POST -> bytesToSign -> HMAC
    C->>G: POST + keyId + timestamp + nonce + tag
    G->>V: Forward request over trusted channel
    V->>R: keyId -> secret, principal, status
    R-->>V: Credential eligible for verification
    V->>V: Check timestamp, rebuild canonical POST
    V->>V: Compute HMAC and compare tag
    V->>N: Atomic claim (keyId, nonce)
    N-->>V: Unused
    V->>V: Check authorization for principal + resource
    V->>B: Authenticated, authorized POST
    B->>B: Apply idempotency policy, execute business logic
    B-->>C: 201 / 200 / 202 ... per API contract
```

**Separation of responsibilities:**

- **Client** must compute the signature accurately over the POST and the exact body actually transmitted; never modify signed headers or body after computing the tag.
- **Proxy/gateway** must forward the exact signed data to the verifier, or verify itself at a point where trusted original data is still available.
- **Verifier** checks the key, HMAC, freshness, and nonce; assigns the **principal from the verified credential**, never from self-asserted body/query fields.
- **Authorization** determines whether the principal has permission to perform the action on the target resource/tenant.
- **Business service** enforces idempotency and transaction semantics; HMAC does not automatically make POST idempotent.

An endpoint may return **201 Created** when creating a resource, **200 OK** when returning a result, **202 Accepted** when accepting asynchronous processing, or another code per contract. **The HTTP status code does not prove HMAC validity**; authentication occurs before business processing.

## 6. Java 17+: signing and verifying a canonicalized POST

The illustrative code below builds a test request from known data, generates a secret/nonce with `SecureRandom`, constructs the canonical string, and demonstrates that **changing the method or body causes an HMAC mismatch**. It is framework-independent and **must not be used verbatim as production middleware**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedPostDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final HexFormat HEX = HexFormat.of();

    private SignedPostDemo() {}

    private static byte[] utf8(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static String sha256Hex(byte[] rawBody)
            throws GeneralSecurityException {
        return HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));
    }

    // Demo: caller must supply already normalized and validated values.
    private static String canonicalPost(
            String method,
            String authority,
            String canonicalPath,
            String canonicalQuery,
            String keyId,
            String timestamp,
            String nonce,
            String idempotencyKey,
            byte[] rawBody) throws GeneralSecurityException {

        // Example uses an exact allowlist, no arbitrary toUpperCase().
        if (!"POST".equals(method)) {
            throw new IllegalArgumentException("Only POST is supported");
        }

        // Production must validate every field, reject CR/LF,
        // duplicate URI/headers, and ambiguous inputs at the HTTP layer.
        return String.join("\n",
                method,
                authority,
                canonicalPath,
                canonicalQuery,
                "content-type:application/json",
                "idempotency-key:" + idempotencyKey,
                "x-key-id:" + keyId,
                "x-nonce:" + nonce,
                "x-timestamp:" + timestamp,
                "content-type;idempotency-key;x-key-id;x-nonce;x-timestamp",
                sha256Hex(rawBody));
    }

    private static byte[] tag(
            byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        String stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest;
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(utf8(stringToSign));
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32]; // Random key solely for test.
        RANDOM.nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);

        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = HEX.formatHex(nonceBytes);
        String method = "POST";
        String authority = "api.example.test";
        String path = "/v1/payments";
        String query = "currency=VND&orderId=42";
        String keyId = "merchant-42-k2";
        String idempotencyKey = "pay-ord-42-001";
        byte[] body = utf8("{\"amount\":100000}");

        String canonical = canonicalPost(method, authority, path, query,
                keyId, timestamp, nonce, idempotencyKey, body);
        byte[] clientTag = tag(secret, canonical);

        // DEMO server is given the same secret (in practice it must
        // look up the secret by keyId in a trusted registry).
        String serverCanonical = canonicalPost(method, authority, path,
                query, keyId, timestamp, nonce, idempotencyKey, body);
        byte[] expected = tag(secret, serverCanonical);
        if (!MessageDigest.isEqual(clientTag, expected)) {
            throw new AssertionError("Valid POST signature must match");
        }

        // If the body changes while keeping the old signature, the server must reject.
        String tampered = canonicalPost(method, authority, path, query,
                keyId, timestamp, nonce, idempotencyKey,
                utf8("{\"amount\":900000}"));
        if (MessageDigest.isEqual(clientTag, tag(secret, tampered))) {
            throw new AssertionError("Modified POST body must not match");
        }

        // Methods other than POST must not be mapped into this signing contract.
        try {
            canonicalPost("GET", authority, path, query, keyId,
                    timestamp, nonce, idempotencyKey, body);
            throw new AssertionError("GET must not pass POST contract");
        } catch (IllegalArgumentException expectedError) {
            // Expected: reject wrong method.
        }

        String wireTag = "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(clientTag);
        System.out.println("POST HMAC demo: PASS");
        System.out.println("Signature encoded length: " + wireTag.length());
    }
}
```

**Key points to understand in the code:**

1. `canonicalPost(...)` signs the **exact `POST` method** along with authority, path, query, signed headers, and body digest.
2. `SHA-256` is computed over the **body bytes**, not over a Java object or re-serialized parsed JSON.
3. `Mac.getInstance("HmacSHA256")` and `SecretKeySpec` use the same shared secret when signing and verifying.
4. `MessageDigest.isEqual(...)` compares the tag bytes; in real HTTP you must **strictly decode Base64URL** and verify the tag length and version from the header first.
5. The demo generates a random secret to avoid teaching hard-coded secret habits; **a real server must never generate a new key during verification**, and must fetch the right credential by key ID.
6. The demo **does not implement** metadata validation, nonce claiming, an idempotency store, permission checks, or complex URI/query canonicalization rules. Those layers must be built separately before production use.

The length of `wireTag` in the demo is **46 characters** (`v1=` is 3 characters and unpadded Base64URL of a 32-byte tag is 43 characters).

## 7. POST body: which bytes to sign for JSON, forms, and file uploads?

In HTTP, a POST body may be JSON, form data, multipart, or binary. For HMAC to verify content accurately, distinguish the **application body** from framing/transport bytes.

| POST type | Example `Content-Type` | Bytes to watch out for |
| --- | --- | --- |
| JSON | `application/json` | Whitespace, field order, numbers, Unicode escapes, trailing newline can change raw bytes. |
| Form-urlencoded | `application/x-www-form-urlencoded` | `+`, `%20`, ordering, duplicate keys, and percent-encoding affect parsing. |
| Multipart | `multipart/form-data; boundary=...` | Boundary, per-part headers, CRLF, file bytes; each multipart creation may use a different boundary. |
| Text | `text/plain; charset=UTF-8` | Charset and newlines (`\n` / `\r\n`) affect bytes. |
| Binary | `application/octet-stream` | Must read the exact byte stream; never coerce to String and re-encode. |
| Empty body | Endpoint-dependent | `SHA256(empty byte array)` differs from omitting the digest line from the canonical request. |

**JSON example:**

```json
{"amount":100000,"currency":"VND"}
```

and:

```json
{"currency":"VND","amount":100000}
```

Both payloads can represent the same business meaning yet have **different bytes**, yielding different SHA-256 digests. If the contract requires hashing `rawBodyBytes`, the verifier must not parse and pretty-print/re-serialize the JSON before hashing.

### Transfer-Encoding and Content-Encoding

- `Transfer-Encoding: chunked` in HTTP/1.1 is a chunked framing mechanism; chunk delimiters **must not leak into the body bytes hashed** when the contract specifies signing the HTTP content.
- `Content-Encoding: gzip` is an encoded/compressed representation of content: you must specify whether to hash **payload bytes before or after decompression** and align both sides. If the `Content-Encoding` value alters interpretation, include that header in the protected fields.
- A reverse proxy/load balancer may translate HTTP/1.1 to HTTP/2, changing transfer framing while preserving **logical content**. Sign according to the representation agreed at the verification point, not arbitrary raw network frames.
- Multipart payloads may be parsed into objects by a proxy/framework, losing boundaries and part ordering; if signing raw bytes, you need a way to retrieve the **exact bytes** before parsing while enforcing resource limits.

**Operational consequence:** the verifier needs body size limits, quotas, timeouts, and a read/replay buffer strategy when the framework permits reading the stream only once. Never skip body digest verification just because a body is large or the stream is awkward to read.

## 8. POST, retry, idempotency, and replay are three distinct problems

A valid HMAC POST request can still be **resent verbatim**. Hashing and HMAC are deterministic: the same key and same signing bytes always produce the same tag.

Distinguish them:

| Mechanism | Solves | Does not solve by itself |
| --- | --- | --- |
| **HMAC** | Authenticates possession of the secret for the signing input. | Whether an old request has already been used. |
| **Signed timestamp** | Ensures the request is within the defined time window. | Multiple submissions within the same window. |
| **Signed nonce + replay store** | Blocks re-accepting a request with an already used nonce. | A client holding the secret intentionally sending a **new request** with a new nonce. |
| **Idempotency-Key + server policy** | Prevents duplicating business effects on client retry. | Client impersonation, request integrity, or permission checks. |
| **Authorization** | Whether the principal is allowed to POST to the requested resource. | Whether the signature is valid. |

### Scenario: timeout right after creating a payment

The client sends a POST with:

```text
Idempotency-Key: pay-ord-42-001
X-Nonce: nonce-A
X-Timestamp: t1
X-Signature: sig-A
```

The server executes the payment successfully, but the connection drops before the client receives the response. The client wants to retry:

- **Do not replay `nonce-A` verbatim**: the server has already claimed the old nonce; the replay store must reject it.
- The client can generate a **new timestamp, `nonce-B`, and `signature-B`** to resend the **same business operation**.
- **Keep the same signed `Idempotency-Key`** and a body/target compatible with the initial request.
- The business service checks the idempotency key within a trusted scope such as `(principal, endpoint/operation, idempotencyKey)`, compares a fingerprint of **meaningful business fields**, and returns the stored result or handles the `in-progress` state per contract.
- If the same idempotency key is sent with a different amount, the server **must not treat it as the same valid operation**. It must reject or return a conflict per policy.

**Atomicity matters:** two retry requests with different nonces but the same idempotency key can arrive concurrently. If the idempotency store uses a non-atomic "check then insert", the system can still create two payments even though both requests have valid HMACs and nonces.

### Nonce TTL duration

With the policy:

```text
abs(serverNowSeconds - signedTimestampSeconds) <= 300
```

a request with a future timestamp at the allowed boundary can remain valid for **nearly 600 seconds** from the earliest possible receipt time. A nonce TTL of only 300 seconds from first claim can **expire before the request stops being valid**; the TTL must be designed to cover the entire acceptance span plus a safety margin. All instances must share a common replay store with atomic claim operations. For sensitive POST endpoints, replay store errors should **fail closed** per policy.

## 9. POST and method-substitution bugs across proxies/gateways

In real systems, a request may traverse one or more hops:

```mermaid
flowchart LR
    C["Client: POST + HMAC"] --> G["API gateway"]
    G --> P["Proxy / load balancer"]
    P --> V["Verifier"]
    V --> A["Authorization"]
    A --> B["Business handler"]
    R["Credential registry"] --> V
    N["Replay/nonce store"] --> V
```

**Discrepancies to check:**

1. **Method override:** custom mechanisms like `X-HTTP-Method-Override` or `_method` can make a framework execute an action different from the wire method. If a request is signed as `POST` but the backend executes `DELETE` or `PATCH` via an **unsigned/unchecked** override, that is a trust-boundary bug. Best practice is to disable method override on HMAC APIs or bind/control it with an exact contract.
2. **307/308 redirects:** some clients resend the method and body to the new URL; **do not automatically forward signatures/credentials to another host** without a valid trust design. Any change to the signed authority/path must require re-signing per policy.
3. **Path/host rewrites:** the client signs `POST /public/v1/payments`, while the backend sees `POST /v1/payments`. Even though the method stays right, HMAC fails because the URI/host changed. Define the verification point and trusted source of original data.
4. **HTTP/1.1 to HTTP/2 translation:** the method resides in `:method` instead of the HTTP/1.1 request line; the verifier must extract the canonicalized semantic method rather than taking a client-supplied value from another header.
5. **Body transformations:** decompression, encoding normalization, JSON parse-and-reserialize, stripping `Content-Type`, or altering queries changes the canonical request.
6. **Header injection/duplication:** multiple `X-Key-Id`, `Content-Type`, or internal headers can cause the verifier and business layer to read different values. Reject ambiguity before verification.

### Where to place the verifier?

| Approach | Requirements to guarantee |
| --- | --- |
| **Gateway verifies HMAC before rewrite** | Gateway has the signed data and secret/key access; strips client-supplied principal headers; forwards the authenticated identity over a protected internal channel; blocks backend bypass. |
| **Target service verifies after gateway** | Method, URI, signed headers, and body bytes are preserved per contract or original data is passed over a trusted channel; never trust client-injected `X-Forwarded-*`. |

Even if the gateway has authenticated the POST, the backend must still **check authorization** and must not trust headers like `X-Authenticated-Client` coming straight from the Internet. The HMAC protocol protects only the signed data at the defined point.

## 10. Shared secrets, key rotation, and permissions for POST

A request carrying:

```http
X-Key-Id: merchant-42-k2
X-Signature: v1=<tag>
```

does not by itself prove the caller is `merchant-42`. The server must:

1. Look up `keyId` in the server-side registry to select a **unique credential**, including secret reference, principal, status, validity period, environment, and version.
2. Verify the credential is still permitted for verification; revoked/expired keys must not be used even if the tag matches mathematically.
3. Reconstruct the canonical POST from the request at the verification point and compute the HMAC with the **right secret**.
4. Check freshness and atomic nonce; claim the nonce only after the HMAC is valid.
5. Assign the principal from the trusted registry and evaluate permissions to create payments/write resources by tenant, endpoint, amount limits, and active policies.
6. Execute business logic through appropriate idempotency and transaction layers.

**Rotation:** issue a new key ID `merchant-42-k3` and a new secret, allow a bounded overlap when needed, switch the client to sign with `k3`, and then revoke `k2`. Throughout this process, POST `v1` can keep the same canonical/signature format if the signing contract does not change. **Do not confuse credential version with signing-contract version**.

**Changing keys is not `Mac.reset()`:** Java's `Mac.reset()` only resets the MAC state back to the most recent `init`; to use a new secret you must call `init(newKey)` or create a separate `Mac` instance for that credential.

### Authentication does not replace authorization

Client `merchant-42` could validly sign:

```http
POST /v1/merchants/merchant-99/payments HTTP/1.1
X-Key-Id: merchant-42-k2
...
```

A valid HMAC shows the request was signed with `merchant-42`'s credential, **not** that it is allowed to post payments for `merchant-99`. Authorization must check the authenticated principal against the target tenant/resource and action. If unauthorized, reject (commonly 403); if unauthenticated, reject (commonly 401). Exact status codes depend on the API contract and information-disclosure policy.

## 11. Core test suite for HMAC-authenticated POST

Prepare two clients A/B with distinct secrets, a valid payment-creation POST, a shared nonce store across multiple instances, an idempotency store, and the real path through the gateway. Test only in authorized environments.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | POST with valid method, URI, signed headers, body, timestamp, nonce, and tag. | Authentication succeeds; proceeds to authorization and idempotency. |
| 2 | Keep POST's tag but change method to GET. | Rejected: method does not match signing contract. |
| 3 | Change POST to PUT/DELETE or lowercase method `post`. | Not accepted as signed POST; reject method outside allowlist. |
| 4 | Change path `/v1/payments` to another endpoint. | HMAC mismatch. |
| 5 | Change `orderId` or `currency` in query while keeping signature. | HMAC mismatch if query is part of signed data. |
| 6 | Change one byte of `amount` in the raw JSON body. | Body SHA-256 changes; old tag fails to match. |
| 7 | Change `Content-Type` from JSON to form while keeping signature. | HMAC mismatch if the header is signed. |
| 8 | Two semantically identical JSON bodies with different whitespace/field order. | Body digest differs under raw-bytes signing contract. |
| 9 | Add duplicate query key or duplicate auth header. | Reject ambiguous request per contract. |
| 10 | Change `X-Timestamp` or `X-Nonce` while keeping signature. | HMAC mismatch. |
| 11 | Expired timestamp, even with valid tag. | Freshness check rejects. |
| 12 | Replay exact POST with an already processed nonce. | Replay check rejects. |
| 13 | Two concurrent POSTs using the same nonce across two instances. | Only one request claims the nonce successfully. |
| 14 | Retry POST with **new nonce**, same idempotency key, and same payload. | Does not execute business effect a second time; returns stored result or status per contract. |
| 15 | Two concurrent POSTs with different nonces but same idempotency key. | Atomic idempotency guard; does not create two payments. |
| 16 | Same idempotency key with modified `amount`. | Fingerprint mismatch detected; refuses to reuse wrong result. |
| 17 | A's key ID with HMAC computed using B's secret. | Authentication rejected; principal A is not assigned. |
| 18 | Signed with revoked key or test key used in production. | Invalid credential rejected. |
| 19 | Proxy rewrites path, host, query, or body. | Verify agreed bytes; discrepancies must fail closed. |
| 20 | Send `X-HTTP-Method-Override: DELETE` with signed POST. | Does not alter the signed action; override disabled or safely controlled. |
| 21 | Client injects `X-Authenticated-Client: merchant-A`. | Gateway strips forged header; backend trusts only verified internal source. |
| 22 | Bypass gateway and hit backend directly. | Blocked by network controls or service-to-service authentication. |
| 23 | Valid HMAC from A, but POST targets B's resource. | Authorization rejects, even though authentication may succeed. |
| 24 | Nonce store fails on sensitive POST. | Fail closed per policy; do not bypass replay control. |
| 25 | Multipart body boundary/bytes modified while keeping signature. | Digest/signature mismatch when signing raw bytes. |
| 26 | Request carries `Content-Encoding: gzip` and proxy decompresses it. | Contract and verification point are explicit; never silently accept body bytes differing from what was signed. |

### When POST fails with "invalid signature"

Prefer comparing against a **fixture without production secrets**:

```text
1. Actual method on the wire vs. method executed by backend
2. Signing contract version
3. keyId -> selected secret bytes / key reference
4. Authority and host (before/after proxy)
5. Raw path, canonical path, query params, and duplicate semantics
6. Signed header names/values, especially Content-Type and Idempotency-Key
7. Raw body bytes, content encoding, and SHA-256 digest
8. Canonical request + string-to-sign bytes (UTF-8, LF, trailing LF)
9. HMAC-SHA256 tag bytes
10. Encoding/transport: X-Signature v1 + Base64URL
```

**Do not disable body or method signing to "fix" a mismatch.** If the tag is valid yet the POST is processed twice, check **replay/idempotency/transactions**; if the POST hits the wrong tenant, review **authorization** and principal mapping. Avoid logging raw secrets, full signatures, and sensitive payment payloads.

## 12. Self-check questions

**Q1.** Why does POST need the method in the canonical request?

*Answer:* Because the method defines the operation's semantics. Signing the method binds the signature to `POST` specifically; a tag for another method must not be accepted.

**Q2.** Is POST automatically idempotent just because the client uses HMAC?

*Answer:* No. HMAC authenticates the signing input; POST in HTTP is not idempotent by default. A business idempotency policy is required if retries must not cause duplicate effects.

**Q3.** If you sign `SHA256(rawBody)` without signing `Content-Type`, what is the risk?

*Answer:* How the backend parses the body could be changed while keeping the same digest/tag, depending on the API. If `Content-Type` affects processing, it must be included in the signing contract.

**Q4.** Will a signed POST replayed verbatim be rejected by HMAC?

*Answer:* The HMAC itself still passes. Replay defense requires a signed timestamp, nonce, an atomic replay store, and a sufficiently long TTL.

**Q5.** When a client retries a payment after a timeout, should it resend the exact same old nonce to receive the same result?

*Answer:* No. The old nonce must be blocked. The client should use a new nonce/timestamp/signature while **keeping the signed idempotency key** so the business service prevents duplicate effects.

**Q6.** Must two JSON bodies with different field order but identical meaning produce the same HMAC?

*Answer:* No, if the contract hashes raw body bytes. Different byte serializations yield different body digests and HMACs.

**Q7.** The client signs POST, but the framework executes DELETE based on an unsigned method-override header. Where is the bug?

*Answer:* The verifier and the executing backend **do not agree on the protected method**. Disable method override or bind and enforce it within the contract/trust layer.

**Q8.** The server verified merchant A's HMAC; can A create a payment for merchant B?

*Answer:* Not by default. The server must also verify A's authorization for the specific tenant, resource, and action.

**Q9.** Does rotating keys from `k2` to `k3` require changing the `v1` method/canonical contract?

*Answer:* No. Key version and signing-contract version are separate. The server must look up the active credential and call `Mac.init` with the corresponding secret.

**Q10.** If the system returns HTTP 201 when processing a POST, does that prove the HMAC signature was valid?

*Answer:* No. Status codes reflect HTTP/business outcomes. Authentication is guaranteed by checking HMAC, freshness, nonce, and credential status per contract before business processing.

---

## References

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): POST, safe/idempotent properties, and HTTP method semantics.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, message framing, and transfer encoding.
- [RFC 3986 – URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI, percent-encoding, and query.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard signing of HTTP components.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): representation digests such as `Content-Digest`.
- [Oracle Java SE 17 – `Mac` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC-SHA256 via JCA/JCE.

**Takeaway:** For **POST requests**, you must sign the **exact `POST` method** and all data capable of altering business effects: authority/routing, path, query, signed headers, and body digest per the canonical request contract. HMAC proves possession of the shared secret over the signed bytes; **timestamps and nonces** mitigate replay, **idempotency keys** enable retries without duplicating effects, **key rotation** manages credentials, gateways must preserve trust boundaries, and **authorization** still governs which resources a client may POST to.
