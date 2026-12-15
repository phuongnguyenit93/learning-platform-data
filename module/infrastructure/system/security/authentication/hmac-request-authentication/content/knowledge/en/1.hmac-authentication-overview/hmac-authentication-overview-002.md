# The Request Authentication Problem

## 1. Why Does an API Need to Authenticate Each HTTP Request?

Suppose an e-commerce system allows a partner to submit a payment creation request via `POST /v1/payments`. The partner sends an order ID, amount, and currency; the system receives the request and creates a real transaction. Before processing, the server must answer these questions:

1. **Who is sending the request?** Is it genuinely the registered partner application or simply someone who knows the API address?
2. **Is the content still intact?** Are the HTTP method, path, parameters, critical headers, and body exact to what the sender signed?
3. **Is this a fresh request?** Is a copy of a previously valid request being replayed to create an extra transaction?
4. **Is the sender allowed to perform the operation?** Does an authenticated partner have permission to create a payment for this merchant?

The first question is **authentication**. The second question is **integrity verification**. The third question relates to **anti-replay**. The fourth question is **authorization**. They are related, yet distinct checks.

In module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**, we design HTTP request authentication using **HMAC with a shared secret**. Client and server share a secret key; the client produces a signature over a consistent representation of the request (*canonical request*), and the server reconstructs that representation to verify the signature. The signing contract must specify exactly which components of the HTTP request are protected, while handling timestamps, nonces, key rotation, and mutations introduced by proxies/gateways.

## 2. Context and Threat Model

### 2.1. Participating Parties

| Component | Role |
| --- | --- |
| Client or partner service | Builds the request and signature from the provisioned secret key |
| Reverse proxy / API gateway | Receives, forwards, or authenticates the request; may transform path, headers, or body representation |
| API service | Reconstructs the canonical request, verifies the signature, checks for replay, and decides business processing |
| Key store | Maps client identity and `keyId` to active secrets |
| Nonce store | Records used nonces to block replayed requests within the allowed time window |

```mermaid
sequenceDiagram
    participant C as Partner Client
    participant G as Gateway
    participant S as Verifying API
    participant N as Nonce Store
    C->>C: Generate timestamp, nonce, canonical request
    C->>C: Sign HMAC with shared secret
    C->>G: HTTP request + keyId + signature
    G->>S: Forward agreed-upon information
    S->>S: Reconstruct canonical request and verify HMAC
    S->>N: Record nonce via atomic operation
    N-->>S: Fresh / already exists
    alt Valid and fresh nonce
        S->>S: Proceed to authorization and business logic
    else Invalid signature, expired, or replay
        S-->>C: Reject request
    end
```

The diagram shows the logical flow. In practice, the API must validate format, timestamp, and signature **before accepting the nonce** to prevent unauthenticated actors from exhausting or squatting on another client's nonces.

### 2.2. What Can an Attacker Do?

Consider these realistic scenarios:

- Someone without the secret crafts `POST /v1/payments` or alters the amount in the body of an observed request.
- A valid request leaks through logs, a compromised intermediary device, or misconfiguration, and is replayed multiple times.
- An attacker changes `POST` to `DELETE`, modifies the `merchantId` query parameter, or alters a header that affects how the server processes the request.
- An intermediary normalizes the URL, reorders query parameters, decompresses the body, or modifies `Host`; client and server may compute signatures over different data.
- An old secret is leaked, or a client continues using a revoked key.

**TLS/HTTPS remains mandatory.** TLS protects the transport channel, but TLS alone does not prove a request came from a *specific partner application* when many applications can connect to a public endpoint. HMAC provides application-layer authentication based on holding a shared secret; nor does it replace TLS or secret-protection measures.

## 3. Which Part of the Problem Does HMAC Solve?

**HMAC** (*Hash-based Message Authentication Code*) is a message authentication code using a secret key and a cryptographic hash function, commonly HMAC-SHA-256. With the same key and same message, both sides compute the same value:

```text
signature = Base64(HMAC-SHA256(secret, UTF8(canonicalRequest)))
```

This is an **example signing contract**, not a rule applied to every API: signature encoding may be Base64 or hexadecimal; partner and server must agree in advance. A signature is only meaningful when both sides produce the **exact same byte sequence of the canonical request**.

The client sends the signature along with the request and `keyId` so the server can locate the appropriate key. The server recomputes the HMAC from the received request contents, then compares the two values in a way that reduces timing leaks (*constant-time comparison*). **The secret never appears in the HTTP request**; only proof derived from the secret is transmitted.

| Requirement | Does HMAC satisfy it? | Conditions / limitations |
| --- | --- | --- |
| Prove sender knows the shared secret | Yes | Secret must be kept safe and mapped accurately to the client |
| Detect data tampering | Yes | Only for parts actually included in the signed input |
| Prevent replay of valid requests | No, with signature alone | Must add timestamp, nonce, and anti-replay tracking |
| Conceal body, query, or headers | No | Use TLS to protect data in transit |
| Authorize operations by client, merchant, resource | No | API must check permissions after authentication |
| Prove non-repudiation to a third party | No | Both client and server know the secret and can produce the HMAC |
| Prevent an authorized client from intentionally sending invalid business data | No | Requires separate input validation, business rules, and risk controls |

The fundamental difference from an API key passed as a bearer token: with an HMAC design, **the secret key does not need to be sent on every request**, and the signature is bound to the chosen signed data. Even so, if the secret leaks, an attacker can still sign new requests; HMAC does not solve key management on its own.

## 4. The Core Problem: What Exactly Must Be Signed?

If a client signs only the body while the server processes based on method, path, query, and headers as well, an attacker can alter an **unsigned** component without changing the signature. For instance, two requests with the same JSON body but different `merchantId` query values may carry different business meaning.

Therefore, both sides must agree on a **canonicalization contract**: rules for constructing a unique string or byte sequence representing the critical parts of the request.

### 4.1. Components to Consider Including in the Signing Contract

| Component | Why is it important? | Rules that must be agreed upon |
| --- | --- | --- |
| HTTP method | `GET`, `POST`, `DELETE` carry different semantics | Uppercasing and which layer supplies the method |
| URI path | Identifies the endpoint/resource | Public vs. internal path, percent-encoding, trailing `/` |
| Query string | May contain IDs, filters, amounts, actions | Key–value pair ordering, duplicate keys, `+`, `%20`, Unicode characters |
| Selected headers | Some headers alter how the request is interpreted | Lowercase header names, whitespace, duplicate headers, header order |
| Body or hash of body | Protects payload contents | Sign raw bytes, or SHA-256 hash of well-defined bytes |
| Client ID and key ID | Binds signature to identity and key version | Encoding and order in the canonical request |
| Timestamp and nonce | Binds signature to a point in time and submission | Time format, unit, nonce length and charset |

It is not necessary to sign *every* HTTP header. Sign only the components the contract and threat model need to protect; headers prone to infrastructure modification must have stable rules. However, **every input that can change the executed action must be protected or otherwise bound**.

### 4.2. Illustrative Signing Contract Example

Suppose the API specifies version `HMAC-SHA256-V1` with the following rules:

1. Compute `bodyHash = hex_lowercase(SHA-256(bodyBytes))`, where `bodyBytes` are the HTTP payload bytes at the agreed ingestion point, after decoding *transfer coding* if any, but **before** any JSON parse/serialize operation.
2. Method is uppercase; path uses the public path normalized per contract; query is encoded under a single ruleset and sorted by the algorithm defined in the contract.
3. `Content-Type` is normalized per published rules; `clientId`, `keyId`, Unix timestamp **in seconds**, and nonce use format-validated values directly.
4. Join the ten lines in the exact order below with newline `\n` (LF), using UTF-8, **without a trailing LF**.

An illustrative HTTP request:

```http
POST /v1/payments?orderId=O-42&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-01
X-Timestamp: 1795856400
X-Nonce: n-91fa7c
X-Content-SHA256: <lowercase-hex-sha256-of-body>
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The corresponding canonical request is:

```text
HMAC-SHA256-V1
POST
/v1/payments
currency=VND&orderId=O-42
client-42
key-2026-01
application/json
1795856400
n-91fa7c
<lowercase-hex-sha256-of-body>
```

**Note:** The canonical request has **ten lines** (version, method, path, query, client ID, key ID, content type, timestamp, nonce, body hash). Strings inside `<...>` are placeholders, not real signatures/hashes. The timestamp value is purely illustrative, not an active valid request. Before implementation, path/query encoding and header normalization must be fully defined; the word "normalize" alone is insufficient for two implementations to be compatible.

In this example, the client computes HMAC over the canonical request with its provisioned secret and sends the signature in `X-Signature`. The server does not blindly trust the client-declared `X-Content-SHA256`: the server **independently computes** the hash from the actually received body, compares it against the header value, and uses the self-computed hash to verify the signature. Including `clientId` and `keyId` in the canonical request also binds the identity and key version to the signed data.

### 4.3. Why Can You Not Sign a JSON Object and Serialize It Arbitrarily?

The two JSON snippets below are typically parsed into the same object, yet their raw bytes differ:

```json
{"amount":250000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amount": 250000
}
```

If the client signs the bytes of the first version, but the gateway or server re-serializes it into the second version before verifying, the HMAC will differ. Small differences can also cause mismatches: header name casing, Unicode normalization of `é`, `%2F` vs. `/`, duplicate query keys, floating-point `1.0` vs. `1`, or newline characters.

The most controllable approach is to **preserve the body bytes at the verification boundary** and sign the hash of those exact bytes. If the problem forces signing semantic content (e.g., multiple systems with different serializers), you must select and specify an **explicit canonical JSON standard** implemented uniformly on both client and server; never assume serializers emit identical bytes on their own.

## 5. The Replay Problem: A Valid Signature Can Still Be a Dangerous Request

Suppose a partner sends a valid payment request at 10:00. If an attacker copies the entire request, including the signature, and replays it at 10:01, the server will still compute a matching HMAC. The signature proves that *the request was once signed with the secret*, not that the request has never been processed.

Two common countermeasures must be used **together**:

**Timestamp** creates a time window. For example, the server only accepts requests if `abs(serverNow - requestTimestamp) <= 300 seconds`. The rule must use UTC time and consistent units, checking both too old **and too far in the future**; clock synchronization across machines must be maintained.

**Nonce** is an unpredictable value with extremely low collision probability, generated freshly for **each request signing**. The server stores used nonces scoped by client (and key scope if required by the contract) in a shared store with a TTL long enough to cover the entire acceptance window, clock skew, and processing latency. Checking and recording the nonce must be **atomic** (e.g., a `SET ... NX` operation with TTL); otherwise, two concurrent requests could both slip through.

A safe verification flow is typically:

1. Limit request size, check header presence/format, and identify the provisioned client and `keyId`.
2. Check that the timestamp is within the configured window; validate nonce length and format.
3. Build the canonical request from received data, independently compute the body hash and HMAC with the corresponding secret.
4. Compare the signature securely; if invalid, reject without consuming the nonce in the store.
5. If the signature is valid, **record the nonce using insert-if-absent**; if the nonce already exists, reject the replay.
6. Once the request passes authentication and anti-replay, proceed to authorization, input validation, and business processing.

**Nonce is not synonymous with idempotency key.** A nonce only detects replay of an already signed request. For a payment API, retrying after a timeout may require creating a **new request with a new nonce** while keeping the **business idempotency key** to avoid creating two transactions for the same payment intent. A proper design must have both anti-replay and appropriate idempotency mechanisms.

If the nonce store fails, the system needs a fail-safe policy for sensitive operations; it must not automatically skip replay checks just to let requests succeed.

## 6. Secret Key, Identity, and Key Lifecycle

The shared secret determines the trust level of the mechanism. Even if the HMAC algorithm is sound, anyone obtaining the secret can sign forged requests. Therefore, you must:

- Provision **secrets with sufficient entropy**, separate per client or trust boundary; avoid short passwords as keys.
- Transmit secrets over a secure administrative channel, store them in a secret manager/KMS or equivalent protection; do not hard-code in source code, images, public configs, or logs.
- Use `clientId` to identify the application and `keyId` to indicate the **secret version** used for signing. Only accept `keyId`s belonging to that client and currently active.
- Define activation time, dual-key overlap phase, revocation time, and key-compromise incident procedures.

Example when rotating from `key-v1` to `key-v2`:

```text
Time A: Client signs with key-v1; server accepts key-v1.
Time B: Server issues key-v2; temporarily accepts both key-v1 and key-v2.
Time C: Client switches to signing with key-v2.
Time D: After transition deadline, server revokes key-v1.
```

Supporting two keys simultaneously **does not mean** the server blindly tries every secret until one matches. The server should select the exact key by client identity, `keyId`, and validity policy; reject nonexistent or revoked keys. When emergency revocation is needed due to secret leak, it may have to be invalidated immediately even if it disrupts un-updated clients.

## 7. When Requests Traverse Proxies and API Gateways

Verifying a signature over data different from what was signed can cause two kinds of failures: valid requests get rejected or, more dangerously, business-meaningful fields are not properly protected.

Example:

```text
Client signs:   POST /api/v1/payments?x=1&y=2
Gateway routes: POST /internal/payments?y=2&x=1
Service sees:   POST /internal/payments?y=2&x=1
```

If the service uses the internal path to build the canonical request while the client signed the public path, HMAC verification will fail. If the gateway modifies request content after authentication, downstream services must ensure the authenticated request is not altered outside the contract.

Two common deployment approaches:

1. **Authenticate at the gateway:** the gateway still sees the request representation consistent with the client; after verification, the gateway passes the authenticated identity to the service over a trusted internal channel, never trusting a header received directly from the Internet.
2. **Authenticate at the service:** the gateway preserves signature-relevant bytes and components or relays the public-original data via a trusted mechanism. Services only trust metadata authenticated by the gateway and protected from spoofing.

Explicitly test these cases: path rewrites, `%2F`/`/` normalization, trailing `/`, sorted or repeated query parameters, header name transformation, `Content-Type` with `charset`, body compression/decompression, character encoding conversion, JSON parsing, chunked transfer, and chained gateways. Defining a consistent **body byte observation point** avoids having the client sign uncompressed data while the server checks compressed bytes—or vice versa—without agreement.

## 8. A Minimal Java Example

The cryptographic core on both client and server can use `javax.crypto.Mac`. The following example only illustrates the HMAC calculation step after both sides have produced the same canonical request; it **does not include** HTTP parsing, canonicalization, key management, timestamps, or nonces.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestSigner {
    private HmacRequestSigner() {}

    public static byte[] mac(byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(canonicalRequest.getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(mac(secret, canonicalRequest));
    }

    public static boolean verify(byte[] secret, String canonicalRequest,
                                 String receivedSignature)
            throws GeneralSecurityException {
        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(receivedSignature);
        } catch (IllegalArgumentException e) {
            return false;
        }
        byte[] expected = mac(secret, canonicalRequest);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

In a real application, `secret` should be bytes decoded from a secret manager (not an arbitrary password string). Before calling `verify`, bound the signature string size and validate all inputs. **Never use `String.equals` to compare cryptographic signatures** when a byte-comparison API avoiding data-dependent timing leaks is available.

This example does not accept a client-supplied algorithm name. The server should fix the list of supported algorithms per signing contract version to prevent algorithm downgrade or signature-bypass vulnerabilities.

## 9. Separating Authentication, Anti-Replay, and Authorization

Consider a payment creation request with a valid signature from `partner-A`. The system knows `partner-A` owns a valid secret, the signed parts of the request were not altered, and the nonce has not been used. Yet `partner-A` could still attempt to create a payment on behalf of `merchant-B`, where only `partner-B` is authorized to act.

```text
HTTP request
    |
    v
Structural checks, input limits
    |
    v
HMAC + timestamp + nonce authentication
    |
    v
Identify principal (authenticated client)
    |
    v
Authorize by scope / merchant / resource
    |
    v
Business validation and idempotency
    |
    v
Execute action
```

Valid HMAC authentication **must not automatically imply access permission**. Scopes, roles, client–merchant mappings, and quotas still need verification. Return `401 Unauthorized` when credentials are missing or invalid, and `403 Forbidden` when the client is authenticated but lacks permission; error responses should not reveal secrets, sensitive canonical strings, or details aiding key probing. Combine this with TLS, rate limiting, anomaly monitoring, body validation, and logs with sensitive data masked.

## 10. Scenarios That Must Be Tested

One sample request succeeding does not prove the signing contract is sound. You must test tampering cases and how the gateway transforms requests.

| Scenario | Expected result |
| --- | --- |
| Valid request, timestamp within window, fresh nonce, active key | Authentication succeeds; proceed to authorization |
| Change `POST` method to `DELETE` after signing | Signature mismatch; reject |
| Alter signed path, query, or header affecting business logic | Signature mismatch; reject |
| Alter a single byte in the body after signing | Body hash/HMAC differs; reject |
| Replay the exact valid request twice | Second attempt blocked by nonce |
| Send two simultaneous copies to two API instances | Only one succeeds thanks to shared nonce store and atomic operation |
| Timestamp too old or too far in the future | Reject before executing business logic |
| `keyId` does not belong to client, is expired, or revoked | Reject |
| Key rotation during permitted transition period | Old/new keys accepted strictly within validity window |
| Proxy rewrites path or normalizes query/headers | Identical outcome on both sides per contract; if incompatible, detect and fix configuration |
| Semantically identical JSON body with different bytes | Signature reflects actual bytes if contract signs raw body |
| Valid signature but client lacks permission for merchant | Authentication passes; authorization rejects |
| Nonce store disconnected for sensitive operations | Do not skip anti-replay; return safe error per policy |

Add adversarial tests for duplicate query values, unusual URI encoding, duplicate headers, Unicode, empty bodies, malformed signatures, oversized requests, and testing across client/server versions. A **test vector** suite containing raw request, canonical request, hash, test key, and expected signature helps ensure cross-language compatibility; never put real secrets into test vectors.

## 11. When to Use HMAC Request Authentication?

HMAC suits **server-to-server** integrations, webhooks, or partner APIs where both parties can manage shared secrets and want to bind signatures to individual HTTP requests. This approach is relatively lightweight, supports application-layer integrity verification, and avoids sending the secret on every request.

However, it demands a strict canonicalization contract, secure key protection and rotation, nonce storage for anti-replay, and close coordination with gateways. For systems needing delegated authorization on behalf of users or standardized scope-based grants, **OAuth 2.0** typically addresses a different set of requirements. For mutual identity authentication directly at the TLS layer, **mTLS** may be suitable. These mechanisms can be combined depending on architecture; selection depends on threat model, trust boundaries, and operational practices.

### Self-Check Questions

1. Why can a request with a valid HMAC still be replayed and cause duplicate transactions?
2. If `merchantId` is in the query string but not signed, what can happen?
3. Client signs `/api/v1/payments`, while the service sees `/internal/payments`: where should both sides align and verify?
4. When receiving a request from an authenticated client, why does the API still need to check permissions per merchant?
5. During a key rotation, what roles do `keyId`, validity periods, and the nonce store play?

**Key takeaway:** HMAC is proof of **holding a shared secret** and of the **integrity of the exact bytes signed**. A complete HTTP request authentication mechanism also requires clear canonical request rules, timestamp/nonce anti-replay, key operations, proxy/gateway testing, and an independent authorization layer.
