# What is a Signature in HMAC Request Authentication?

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **request signature** is, what it is computed from, where it is placed in an HTTP request, and what it is used to verify.
- Distinguish an HMAC signature from an unkeyed SHA-256 hash, an asymmetric digital signature, data encryption, and a login token.
- Describe the relationship between **shared secret**, **canonical request**, **HMAC-SHA256**, **key ID**, and the signature representation sent over the network.
- Identify precisely **which HTTP fields are protected** by the signature and why a unified canonicalization contract is required.
- Explain the client-side signing workflow, server-side verification workflow, replay prevention with timestamp/nonce, and key rotation handling.
- Distinguish **request authentication** from **action authorization**, especially with an API gateway, multiple tenants, and multiple verifier replicas.

> **Lesson context:** This topic belongs to the **Request signature** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using HMAC with a shared secret key, based on a canonical request including method, URI, headers, or body according to the signing contract. In this lesson, the term *signature* typically refers to the **HMAC tag** transmitted with the request; this is a common naming convention in APIs, though it must be distinguished from a digital signature using an asymmetric key pair.

## 1. What is a Signature?

A **request signature** is a cryptographic verification value computed over **agreed-upon parts of an HTTP request** using an appropriate cryptographic mechanism and key. In an HMAC-based model:

```text
signatureBytes = HMAC-SHA256(secretKeyBytes, canonicalRequestBytes)
signatureText  = Base64URL_NoPadding(signatureBytes)
```

- `secretKeyBytes`: the bytes of the **shared secret** provisioned to the client and verifier. This secret **does not appear** in the request.
- `canonicalRequestBytes`: a deterministic byte sequence representing the method, URI, headers/body, and metadata being signed according to the **API's specific contract**.
- `signatureBytes`: the 32-byte HMAC tag for full HMAC-SHA256.
- `signatureText`: the string representation of the tag for transmission, for example in an `X-Signature` header. For a 32-byte tag, unpadded Base64URL is **43 characters** long.

The first thing to understand: a signature **does not contain the original message**, does not contain the secret, and is not a ciphertext that can be "decrypted" to recover the body. The client **computes** the tag; the verifier **recomputes** the tag from the received request and the proper key, and then **compares** them.

If someone modifies `POST` to `PUT`, changes the URI, alters the amount in the body, or edits a header **included in the signed data**, the HMAC result recomputed by the server will not match the old signature. This helps detect modifications to the signed parts, assuming the attacker does not know the secret.

### A real-world example

A partner `merchant-17` sends an order creation request worth 120,000 VND. The server needs to know whether the request was actually signed using a key belonging to that partner and whether critical fields were altered. The client computes a signature over a canonical request containing `POST`, `/v1/orders`, `merchant-17`, timestamp, nonce, and a body digest. The server uses the key registered for `merchant-17` to recompute it.

If the signature is valid, the server can conclude that the request **was signed by a party capable of using the appropriate key**. The server **cannot yet conclude** that the partner is authorized to create orders for every tenant; that belongs to the authorization step after authentication.

## 2. What Concepts Are Not Synonymous with a Signature?

| Mechanism | Has a secret key? | Primary guarantee | Does it replace an HMAC request signature? |
|---|---|---|---|
| `SHA-256(body)` | No | Produces a digest of the body bytes | No. An attacker can modify the body and compute a new digest themselves |
| **`HMAC-SHA256(K, canonicalRequest)`** | Yes, **the same secret** on signing and verifying sides | Authenticates ability to use the key; protects signed parts of the request | This is the mechanism being studied |
| Asymmetric digital signature (RSA, ECDSA, EdDSA) | Private key to sign, public key to verify | Verification with a public key; different proof model from HMAC | Can be used for other protocols, not the same key model |
| `AES-GCM` | Has a symmetric key | Authenticated encryption, protecting confidentiality and integrity when used properly | Does not by itself replace an HTTP signing contract |
| HTTPS/TLS | Uses TLS key mechanisms | Protects the connection between TLS endpoints | Still required when using application-layer HMAC |
| Bearer token | Typically a credential/token | The bearer of the token can call the API per the token's contract | Authenticates under a different model; does not inherently bind each request to its method/body |

The name "`X-Signature`" is merely a header name in an example protocol. It **does not prove** that the API is using asymmetric digital signatures. You must check the algorithm: `HmacSHA256` is a MAC with a shared key, whereas `SHA256withRSA` or `Ed25519` are asymmetric signature schemes.

**HMAC does not provide non-repudiation between parties holding the same key.** Both client and verifier know `K`, so cryptographically either side can produce the exact same tag. HMAC does not uniquely prove which party generated the signature if multiple parties are permitted to use the secret.

## 3. What Is Actually Signed: The Canonical Request Contract

### 3.1. An HTTP request has multiple valid representations

Two requests can carry the same business meaning yet differ in bytes:

- `/v1/orders?a=1&b=2` versus `/v1/orders?b=2&a=1`;
- header `Content-Type` versus `content-type`;
- JSON `{"id":"A1","amount":1000}` versus `{ "amount": 1000, "id": "A1" }`;
- a path containing `%2F` versus a decoded path;
- a request before and after a gateway rewrites the path, host, or headers.

If the client signs one representation while the verifier recomputes over another, **the signature will not match even with the same secret**. Therefore, a **signing contract** is required: a set of rules defining the exact byte sequence fed into HMAC and how to derive that sequence from an HTTP request.

### 3.2. Components commonly included in the signature

| Component | Example | Why is it worth signing? |
|---|---|---|
| HTTP method | `POST` | Protects the action; prevents switching to `DELETE` and reusing the tag |
| Request target | `/v1/orders?currency=VND` | Binds the API, resource, and meaningful query parameters |
| Host/authority | `api.example.test` | Binds the target if it affects routing, especially through proxies |
| Content type | `application/json` | Protects how the body is interpreted |
| Client ID | `merchant-17` | Binds the claimed identity to the verification key |
| Key ID | `k2` | Binds the selected key version |
| Timestamp | Unix seconds, e.g. `<timestamp>` | Limits the time window during which the request is accepted |
| Nonce | Random string, e.g. 128 bits | Detects reuse of a request within the window |
| Body hash | SHA-256 of **raw body bytes** | Protects body content without embedding raw body bytes in the canonical string |
| Critical business headers | `Idempotency-Key`, `X-Tenant-Id` if present | Prevents tampering with retry/processing semantics or tenant after signing |

**There is no universal set of signed fields for every API.** The contract must explicitly specify required fields, order, encoding, duplicate header handling, URI and body rules, as well as proxy/gateway effects. If the backend makes a decision based on a client-modifiable field that the contract neither signs nor verifies via a trusted context, the signature does not protect that decision.

### 3.3. An illustrative `hmac-v1` contract

To compute and verify a signature yourself, suppose an API defines:

1. Fixed algorithm: **HMAC-SHA256**; encode the result using **unpadded** Base64URL.
2. Canonical string consists of one line per item in order: method, request-target, `host`, `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`, `body-sha256`.
3. Join lines with LF (byte `0x0a`), with no trailing LF; encode the entire string using **UTF-8**.
4. Method is uppercase, host and content type are normalized to lowercase per this contract's rules, and remaining header values are trimmed of leading/trailing whitespace.
5. URI is path + query in a form **agreed upon by both client and verifier**, without arbitrary re-sorting or decoding. For ambiguous/unsupported cases, reject rather than guess.
6. Body digest is `Base64URL_NoPadding(SHA256(rawBodyBytes))`. An empty body still has the digest of an empty byte array.
7. Required headers must appear exactly once. Reject duplicate headers, abnormal CR/LF, or invalidly formatted values.
8. The signature is sent in `X-Signature`, but **do not include `X-Signature` itself in the string to be signed**.

This is a convention for an educational example, **not a universal HMAC standard**. For production systems, the contract must further specify handling of duplicate query parameters, percent-encoding, Unicode, content encodings, size limits, slashes, and other security headers.

## 4. Where Does the Signature Appear in an HTTP Request?

A common contract style sends the signature and metadata in HTTP headers. Illustrative example:

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <128-bit-nonce>
X-Signature: <base64url-hmac-sha256>

{"orderId":"O-42","amount":120000}
```

Values inside `<...>` are **placeholders**, not a request that can be sent directly as-is. With body bytes equal to the exact UTF-8 encoding of `{"orderId":"O-42","amount":120000}` and **no trailing newline**, the corresponding canonical string is:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:merchant-17
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<128-bit-nonce>
body-sha256:<base64url-sha256-of-exact-body-bytes>
```

**Separate three things:** `X-Client-Id` states who the client *claims* to be; `X-Key-Id` selects the candidate key version; `X-Signature` is the HMAC result that the server must recompute. None of these three fields, standing alone, is sufficient to authenticate the client.

An API can also package metadata inside an `Authorization` header under a custom scheme. Header placement does not change the principle: both sides must still clearly understand **which bytes were signed**, **which key to look up**, and **what rules to use for decoding/comparing the tag**.

## 5. How the Client Generates a Signature

```mermaid
flowchart TD
    A["Finalize method, URI, signed headers, and raw body bytes"] --> B["Add clientId, keyId, timestamp, and fresh nonce"]
    B --> C["Compute body digest; build canonical request per contract"]
    C --> D["Retrieve secret provisioned for clientId/keyId"]
    D --> E["HMAC-SHA256(secret, UTF-8 canonical request)"]
    E --> F["Encode as unpadded Base64URL"]
    F --> G["Attach X-Signature; send exact signed request over HTTPS"]
```

Specific sequence:

1. **Finalize the business request**: method, URI, query, signed headers, and raw body bytes. If the HTTP client has interceptors that modify the body/headers afterward, ensure those changes do not violate the signing contract.
2. **Select identity and key version**: registered `clientId` and `keyId`. The secret must only be read or used through an appropriate key management mechanism; never place the raw secret in headers/URLs.
3. **Generate anti-replay metadata**: timestamp per convention (e.g., Unix seconds) and an unpredictable random nonce; use a fresh nonce for each new signing operation.
4. **Canonicalize**: extract exact bytes from the signed parts of the request, compute the body SHA-256 if required by the contract, and join with the exact delimiter and encoding.
5. **Compute signature**: invoke HMAC-SHA256 over the canonical bytes using the shared secret, then Base64URL-encode the tag.
6. **Send the exact signed request** over HTTPS; the server will independently reconstruct the canonical bytes from the received request.

Step (4) is just as critical as the cryptographic calculation: HMAC executed correctly on the **wrong message** still produces a mathematically valid tag, yet fails to protect the request that the backend actually processes.

### Why not sign only the body?

If a system signs only `HMAC(K, rawBody)`, someone who can modify the request can keep the body and signature unchanged while altering the method or URI. The signature still matches the body, even though the business action has changed. When an API needs to protect the method, path, query, or authorization-relevant headers, those components must be **included in the signed data** or bound by an equivalently trusted mechanism.

## 6. How the Server Verifies a Signature

The verifier does not "decrypt the signature" to recover the original request. It uses the public fields to **look up the properly scoped key**, rebuilds the canonical request, computes a new HMAC, and compares the two tags.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Ingress
    participant V as HMAC verifier
    participant K as Key store
    participant N as Shared nonce store
    participant A as Backend
    C->>C: Build canonical bytes and HMAC
    C->>G: HTTPS request + signature/metadata
    G->>V: Request over trusted hop
    V->>V: Check syntax, size, timestamp window
    V->>K: Look up (clientId, keyId, environment)
    K-->>V: Key permitted for verify + owner
    V->>V: Rebuild canonical bytes + compute HMAC
    alt Key or signature invalid
        V-->>G: Reject authentication
        G-->>C: Error per API contract
    else Signature valid
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Stale nonce or store error
            N-->>V: Duplicate / unavailable
            V-->>G: Reject replay or fail closed
        else Fresh nonce
            N-->>V: Inserted
            V->>A: Authenticated principal + request
            A->>A: Check authorization and idempotency
            A-->>G: Business response
            G-->>C: HTTPS response
        end
    end
```

**Steps at the verifier:**

1. Enforce size limits, parse required headers and signature format; reject duplicate/ambiguous headers; determine the signing contract version.
2. Read `timestamp` and reject requests that are too old or too far in the future per the server's time window. This is an early filter; only after a valid HMAC is it known that the timestamp was actually signed by a key holder.
3. Look up the **exact** secret from `(clientId, keyId, environment)` and check whether the key's status permits verification. Never try other clients' keys when a signature fails.
4. Build canonical bytes from the request **actually received at the verification point**, following the exact rules used by the client.
5. Compute HMAC-SHA256, decode the signature from Base64URL, and compare the tags **as bytes** using a function suitable for sensitive data, such as `MessageDigest.isEqual`; validate input length and representation.
6. Only **after** the signature is accepted, record the nonce in a shared store using an atomic insert-if-absent operation; duplicate nonces or an unavailable store must enforce a safe rejection policy.
7. Map the verified key record to an **authenticated principal**. Forward this context to the backend over a trusted channel; the backend performs its own authorization checks.

**Note:** requiring a valid signature **does not mean the request is permitted to execute**. The signature authenticates a party capable of using the key for the signed data; authorization decides whether the principal has permission for the **specific method, resource, tenant, and action**.

## 7. Java Example: Generating and Verifying a Signature with `javax.crypto.Mac`

The following class encapsulates **computing the signature over prepared canonical bytes**. Java/JCA provides `javax.crypto.Mac` out of the box; there is no need to implement HMAC manually.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestSignature {
    private static final String ALGORITHM = "HmacSHA256";
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private HmacRequestSignature() {}

    private static byte[] tag(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    public static String sign(byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        byte[] message = canonicalRequest.getBytes(StandardCharsets.UTF_8);
        return ENCODER.encodeToString(tag(secret, message));
    }

    public static boolean verify(
            byte[] secret, String canonicalRequest, String signature)
            throws GeneralSecurityException {
        // HMAC-SHA256: 32 bytes -> 43 unpadded Base64URL characters.
        if (signature == null || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }
        if (supplied.length != 32) {
            return false;
        }

        // Reject noncanonical variants in the Base64URL representation.
        if (!ENCODER.encodeToString(supplied).equals(signature)) {
            return false;
        }

        byte[] message = canonicalRequest.getBytes(StandardCharsets.UTF_8);
        byte[] expected = tag(secret, message);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

Usage example: after **properly building** the canonical string according to the contract, the client calls `sign(secret, canonicalRequest)`. The server looks up the right secret, reconstructs the canonical string from the received request, and calls `verify(secret, canonicalRequest, suppliedSignature)`. If the method or body hash differs by even one byte, the old signature value will not match.

**Class limitations:** `sign` and `verify` are cryptographic operations, **not HTTP authentication middleware**. The code does not parse HTTP, extract raw body/URI, handle duplicate headers, look up keys, validate timestamp/nonce, propagate principals, or enforce authorization. Those responsibilities must reside in an outer pipeline; never trust a canonical string supplied directly by the client.

### Illustrating the difference between tag and secret

```text
Client has K and M     -> computes T = HMAC(K, M)
HTTP sends M and T     -> K never appears on the network
Verifier has K and M'  -> computes T' = HMAC(K, M')
                          compares T' with T
If equal               -> fields in M' match the signed message
```

A public signature can be re-sent, so a tag is not a "one-time password." Timestamp/nonce are needed to limit replay, and HTTPS/TLS is needed to protect content and metadata in transit.

## 8. What Does a Signature Guarantee and What Are Its Limits?

### 8.1. Properties expected when implemented correctly

- **Message integrity:** if the signed bytes change and an attacker lacks the key, forging a new valid signature is cryptographically hard.
- **Authentication of key possession:** a valid tag indicates the signer has the ability to use the corresponding key. Identity scope depends on how the system provisions and protects keys.
- **Request binding:** the contract can bind method, URI, headers, body, and metadata into **one specific request**.
- **Domain separation:** when the same key material must be used across multiple message types, the protocol can include a signed version/context or segregate keys by purpose to avoid reinterpreting a tag in a different context.

### 8.2. What a signature **does not provide by itself**

- **Does not encrypt content:** an attacker able to read unprotected traffic can read the body. HTTPS/TLS is required.
- **Does not prevent replay:** the request and signature can still be replayed identically within the acceptance window.
- **Does not protect fields outside the signing contract:** modifying an unsigned header may not change the tag.
- **Does not guarantee identity exclusivity:** any party knowing `K` can generate a signature. A leaked secret allows forging new signatures.
- **Does not grant authorization:** a signature from client A may be valid on a request targeting tenant B; the backend must still deny it if A lacks permission.
- **Does not ensure the backend executes the exact verified data:** if the proxy and backend interpret the request differently, the signature may protect one representation while the handler consumes another.

**Example:** `merchant-A` validly signs a request to create an order for `tenant=merchant-B`. HMAC can succeed because A possesses a valid key. This is **successful authentication**, yet **authorization must fail** if A has no rights over B.

## 9. Signature, Timestamp/Nonce, and Replay Protection

An attacker can record a complete valid `POST /v1/payments` request and resend it with **the exact same old signature**. If the verifier only checks HMAC, both attempts pass because the bytes have not changed.

A practical mechanism requires:

1. **Signed timestamp** in the canonical request, in a fixed representation (e.g., Unix seconds). The verifier only accepts a finite window, e.g., ±300 seconds with synchronized clocks.
2. **Signed nonce** that is sufficiently random/unique, e.g., 128-bit CSPRNG per new signature generation.
3. **Shared nonce store** across all verifiers. Only after HMAC succeeds, record a key such as `(clientId, nonce)` using an atomic *insert-if-absent* operation.
4. **Appropriate TTL**: retain the nonce until the request's timestamp can no longer be accepted, even for a request arriving at the earliest edge of the window. With a ±Δ window, state retention from the earliest acceptance time can span nearly `2Δ` plus margin.
5. **Store failure policy**: for sensitive operations, the safe choice is **fail closed**, refusing to run the handler when the nonce cannot be verified.

If the server runs multiple replicas and each replica keeps nonces in its own local RAM, a request replayed through another replica can still pass. Likewise, code that checks "does nonce exist?" and then writes in two non-atomic commands is vulnerable to race conditions.

### Replay is not the same as business retry

A client may time out after the server has already created a payment. If the client resends the **exact same signature + nonce**, replay protection rejects it. If the client re-signs with a **new nonce**, the verifier treats it as a new request and may pass it down to the backend again.

Therefore, order/payment creation APIs require independent **idempotency**: the same `Idempotency-Key` with the same business intent must not produce unintended duplicate effects. If the idempotency key is a client-sent header, it should be included in the signed data or bound under a trusted policy.

## 10. Signature and Key Lifecycle: Key Rotation

Each client should have its own key, isolated by tenant, environment, and purpose. The verifier looks up the key by `(clientId, keyId, environment)`; `keyId` is included in the signed data to prevent version confusion.

A straightforward rotation lifecycle:

```text
T1: key k1 ACTIVE; client signs with k1, verifier accepts k1
T2: provision k2; verifier temporarily accepts k1 + k2
T3: client switches to signing with k2, sending X-Key-Id: k2
T4: disable k1, only k2 remains allowed for verification
```

The server does not try every key of every client to find a matching signature. Revoked old keys must be rejected immediately once the revocation policy takes effect, even when caching is used. Never expose secrets in logs, source code, HTTP errors, or request debug dumps.

**If a secret is leaked**, an attacker can generate new signatures with fresh timestamps/nonces. Replay protection cannot stop this attack. You must revoke the secret, issue a new key, update verifiers, and audit activity; the blast radius depends on how widely the key was shared.

## 11. Signature Passing Through Reverse Proxies and API Gateways

An HTTP request may traverse multiple hops before reaching the verifier:

```mermaid
flowchart LR
    C["Client signs original request"] --> G["CDN / Gateway<br/>Host, path, headers may be rewritten"]
    G --> V["Verifier builds canonical request"]
    V --> A["Backend executes business logic"]
```

Two questions must be answered:

**Which representation does the verifier verify?** If the client signs `/api/v1/orders` and the gateway strips `/api` before the verifier sees the request, the canonical target may become `/v1/orders`. If the client signs the public `Host` and the gateway changes it to an internal host, the signature may also fail. You must specify verification **before rewrites**, or reliably pass the original/canonical representation to the verifier under a controlled contract.

**Does the backend execute the exact data the verifier checked?** If the verifier takes the first header while the backend takes the last header in a request with duplicate headers, an attacker can exploit the parser differential. If the verifier signs only a decoded URI while the backend routes on the raw URI, a signed path may be interpreted differently. Therefore, reject ambiguous values, define uniform normalization, and test with real proxies.

Headers such as `Forwarded`, `X-Forwarded-Host`, or `X-Original-URI` are **not inherently trustworthy** because clients can forge them. Only use them when generated or overwritten by an authorized proxy over a protected internal link. The gateway must also strip client-injected internal identity headers before forwarding the authenticated principal to the backend.

## 12. Common Pitfalls

| Situation | Common false conclusion | Correct understanding / design |
|---|---|---|
| `X-Signature` header is present | "The request is authenticated" | Header is client-supplied; must recompute and compare using the properly scoped secret |
| Using SHA-256 of the body | "Tamper-proof signature exists" | An unkeyed digest has no secret; HMAC over a signing contract is needed |
| Signing the body without method/URI | "The whole action is protected" | Only signed parts are protected |
| Both client/server use HMAC-SHA256 yet tags differ | "Wrong algorithm" | Usually caused by differing key bytes, encoding, or canonical bytes |
| Trying to decrypt the signature to extract payload | "Signature contains the request data" | HMAC is a one-way tag; must reconstruct message and recompute |
| Client sends `clientId=admin` | "Client is already admin" | ID is an untrusted lookup hint; must verify key and authorize separately |
| Valid timestamp | "Replay is impossible" | Requires an atomic nonce store and proper TTL |
| Valid signature on tenant B's request | "Client has permission for tenant B" | Authentication and authorization are two distinct steps |
| HMAC valid before gateway rewrite | "Handler surely receives the exact signed data" | Transformations/interpretations across every hop must be controlled |
| Secret leaked | "Nonce still blocks forgers" | Anyone knowing the secret can sign new requests; must revoke/rotate |

## 13. Required Test Suite

| Test | How to execute | Expected result |
|---|---|---|
| Valid request | Correct key, canonical bytes, fresh timestamp and nonce | Valid signature; correct principal attached |
| Modify one body byte after signing | Change `amount` in JSON | Signature rejected if body hash is signed |
| Modify signed method/URI/header | Change `POST` to `PUT` or alter query/host | Signature rejected per contract |
| Swap `clientId` or `keyId` | Switch ID while keeping old secret | Does not authenticate as another client |
| Missing/duplicate header | Send two `X-Timestamp` or `X-Client-Id` headers | Rejected before verification |
| Malformed Base64URL string | Wrong alphabet/length/noncanonical | Signature format rejected |
| Old request replayed | Reuse exact timestamp/nonce/signature | Previously accepted request is not reprocessed |
| Concurrent replay across replicas | Two requests with same nonce hit two verifiers | At most one request proceeds |
| Rotation | Sign with `k1` during transition, then after disabling | Only keys permitted for verify pass |
| Proxy rewrite | Alter path prefix, `Host`, query encoding, or body | Contract handles properly or clearly rejects |
| Valid signature, wrong tenant resource | Key A signs action on tenant B | Authentication may pass, authorization must deny |
| Retry with fresh nonce | Repeat operation with same idempotency key | Does not create two orders/payments |

In real deployments, run end-to-end tests from **HTTP client → ingress/gateway → verifier → backend**, alongside unit tests for `HMAC-SHA256`. Passing HMAC unit tests alone does not prove proxy behavior, nonce handling, and business permissions are correct.

## 14. Self-Check Exercise

A partner `inventory-client` sends `POST /v1/reservations?tenant=alpha` to an API through a reverse proxy. The body is JSON containing `sku`, `quantity`, and `warehouseId`. The system uses shared-secret HMAC-SHA256, has two key versions `k1/k2`, and runs two verifier replicas.

Complete the following:

1. Explain in your own words **what a signature is**, why it does not contain the secret, and why you cannot "decrypt the signature to find the body."
2. Propose which HTTP parts to sign, including method, request-target, key headers, body hash, timestamp, nonce, and key ID; specify the UTF-8/LF contract.
3. Describe the flow from when the client computes HMAC until the verifier looks up the right key, recomputes the tag, and passes the principal to the backend.
4. Explain three scenarios: modifying `quantity` after signing; replaying the exact request through another replica; keeping a valid signature while switching to an unauthorized tenant.
5. Propose how to sign requests after switching from `k1` to `k2` and how to reject `k1` once revoked.
6. Specify which tests must run through the proxy rather than only calling the Java sign/verify functions directly.

**Success criteria:** You can clearly answer "**which exact data does the signature protect?**", "**who can produce a valid signature?**", "**how does the server verify it?**", and "**what controls are still required after the signature passes?**".

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, a **request signature** is an **HMAC tag over canonical request bytes**. It binds signed fields to a shared secret, enabling the verifier to detect tampering and authenticate key possession. To protect an HTTP request end to end, combine a **canonical request contract**, **HTTPS**, **timestamp/nonce replay protection**, **key rotation**, **proxy/gateway testing**, and **separate backend authorization**.
