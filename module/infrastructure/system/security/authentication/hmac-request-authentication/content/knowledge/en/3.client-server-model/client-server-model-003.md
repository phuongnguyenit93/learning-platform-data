# Credential Pairs in the Client–Server HMAC Authentication Model

In a client–server model using HMAC (*Hash-based Message Authentication Code*), each client application is provisioned with a **credential pair**: a **key identifier** (*key ID*, often called access key ID) and a **shared secret** (sometimes called secret access key). These two values serve distinct roles: the key ID helps the server locate the right key and application identity; the shared secret lets the client create a signature that only parties knowing the secret can compute.

This lesson belongs to the **Client–Server Model** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. We cover provisioning the credential pair, how the client signs HTTP requests using a canonical request containing method, URI, headers, or body per the signing contract, and how the server verifies signatures, prevents replay with timestamps/nonces, rotates keys, and handles requests traversing proxies/gateways.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish `clientId`, `keyId`, and `shared secret`; explain why knowing only the key ID does not prove client identity.
2. Describe how to provision, deliver, store, and revoke credential pairs per client and per environment.
3. Explain how the client uses the shared secret to generate an HMAC over a canonical request and how the server uses the key ID to retrieve the secret and re-verify the signature.
4. Design a key rotation workflow so that old and new keys can coexist during a transition window while remaining unambiguously searchable.
5. Analyze limitations of credential pairs: secret compromise, replay, gateway request modification, and authentication versus authorization.

## 2. What Is a Credential Pair?

Suppose Enterprise A integrates with an order creation API. The API server registers a client application `partner-a-orders` and issues:

| Component | Illustrative Example | Role | Transmitted on Every Request? |
| --- | --- | --- | --- |
| `clientId` | `partner-a-orders` | Stable logical identity of the application/partner; confirmed **after** signature verification. | Not mandatory; often derived by the server from the verified key ID. |
| `keyId` | `key_partner_a_202611` | Unique identifier for **one key version**; used to look up the right secret and associated policies. | Yes, in the specified header. |
| `shared secret` | A random 32-byte value, kept secret | Symmetric key used as input to HMAC; known to both client and server-side verifier. | **Never sent directly** in business requests. |

An application may have multiple active `keyId` values during a key transition period; each `keyId` references a **different secret** while mapping to the same `clientId`. Therefore, do not use key ID as a long-term business identity: it can change during rotation, whereas client ID typically remains stable.

### What “Pair” Does Not Mean

- **Not a public key/private key pair.** HMAC uses a **symmetric** key: both the client and the server verifier need the same secret. Key ID is a lookup identifier, **not a cryptographic public key**.
- **Not an end-user username/password.** Credential pairs are typically issued to applications or integrating systems; what an employee or user is allowed to do requires a separate mechanism.
- **Does not prove the signer is the legitimate client if the secret has leaked.** Any party obtaining the secret can sign as that client until the key is revoked.
- **Does not encrypt the payload.** HMAC protects the integrity of signed components and authenticates key possession; TLS/HTTPS is still required to protect content in transit and authenticate the server.

## 3. Where Are Credential Pairs Created and Managed?

In practice, a client management system (onboarding/provisioning) creates credential pairs, while the API gateway or authentication middleware uses the credential store to verify requests.

```mermaid
flowchart LR
    A["Admin / Provisioning"] -->|"Generate random secret, assign keyId"| R[("Credential Registry")]
    A -->|"One-time delivery over secure channel"| C["Client Application"]
    C -->|"HTTPS request: keyId + timestamp + nonce + signature"| G["Gateway / HMAC Verifier"]
    G -->|"Lookup keyId, status, secret"| R
    G -->|"authenticated clientId principal"| B["Backend + Authorization"]
```

The registry typically needs these attributes:

| Attribute | Meaning |
| --- | --- |
| `keyId` | Unique ID for exact lookup of one credential record. |
| `clientId` | Application to which the credential is issued. |
| `secret` or secret reference | Key for recomputing HMAC; must be protected via secret manager/KMS, encrypted at rest, and access-controlled. |
| `algorithm` / `signatureVersion` | E.g., `HmacSHA256` / `v1`; allows rejecting out-of-contract algorithms. |
| `audience` / `environment` | Permitted API and environment, e.g., `orders-api-prod`. |
| `status`, `notBefore`, `expiresAt` | Operational status and validity period of the key. |
| `permissions` or policy link | API scopes the client **may be authorized for**, used in the post-authentication authorization step. |

`keyId` may appear in headers and controlled logs; it is **not treated as secret**. Conversely, the secret must have sufficient entropy to be unguessable—for instance, generated from **256 bits (32 bytes)** using a cryptographic random number generator. Never choose secrets using birthdates, partner names, weak UUIDs, short passwords, or Base64 encodings of predictable values: Base64 is merely a representation and adds no randomness.

### Recommended Provisioning Workflow

1. Verify the registering organization/application, create `clientId`, and attach environment, audience, and least-privilege scope policies.
2. Generate a unique `keyId` and a **dedicated secret** via a cryptographic random generator; store the secret in a protected secret store and link the registry record to the client.
3. Deliver `keyId` and secret to the client administrator **once** via a secure interface/channel; the client then places the secret into a secret manager or secure storage.
4. The client signs a test request in the provisioned environment; the server verifies it and marks it active according to the release workflow.
5. When needed, rotate, expire, or revoke credentials without having to change the logical identity `clientId`.

Example registry record **illustrating structure**—never store real secrets in Git:

```yaml
keyId: key_partner_a_202611
clientId: partner-a-orders
secretRef: secret-manager://prod/hmac/partner-a/key_partner_a_202611
algorithm: HmacSHA256
signatureVersion: v1
audience: orders-api-prod
environment: production
status: ACTIVE
notBefore: "2026-11-01T00:00:00Z"
expiresAt: "2027-02-01T00:00:00Z"
```

Because the server must **recompute the HMAC using the exact shared secret**, storing only a one-way hash of the secret as in password storage is **insufficient** to verify this protocol. The secret must be retrievable under strict access control, or an equivalent key-verification architecture must be designed (such as a KMS-backed HMAC service), rather than exposing or widely distributing plaintext secrets.

## 4. How Is a Credential Pair Used in HTTP Requests?

With the HMAC protocol, the client never sends the secret to the API. The client sends the **key ID and signature**, and the server looks up the secret to verify. Standard sequence:

1. The client prepares the request: HTTP method, URI, headers, body.
2. The client generates a fresh timestamp and nonce for the request, then builds a **canonical request** string per the agreed contract.
3. The client computes `HMAC-SHA256(sharedSecret, UTF8(canonicalRequest))`, encodes the signature (e.g., Base64), and attaches the `X-Signature` header.
4. The server receives `X-Key-Id`, finds an active/valid credential, and reconstructs the **exact bytes** of the canonical request from received data.
5. The server recomputes the HMAC using the corresponding secret and compares signatures safely; if valid, it proceeds to check timestamp/nonce and attach the authenticated `clientId`.
6. The business service checks the client's **permissions** before executing the operation.

```mermaid
sequenceDiagram
    participant C as Client
    participant V as HMAC Verifier
    participant R as Credential Registry
    participant N as Nonce Store
    participant S as Business Service
    C->>C: Canonical request + HMAC using shared secret
    C->>V: keyId, timestamp, nonce, signature, HTTP request
    V->>R: findActive(keyId, audience)
    R-->>V: secret + clientId + key policy
    V->>V: Rebuild canonical + HMAC + compare
    V->>N: Claim nonce atomically
    N-->>V: Accepted / Replay
    alt Valid signature and fresh nonce
        V->>S: Request + authenticated clientId
        S->>S: Authorization + business rules
    else Invalid signature, key, or replay
        V-->>C: Reject
    end
```

### Example V1 Signing Contract

Suppose `orders-api-prod` specifies the following lines, in exact order, joined by LF (`\n`), UTF-8 encoded, with **no** trailing LF:

```text
HMAC-SHA256-V1
orders-api-prod
<UPPERCASE_HTTP_METHOD>
<RAW_PATH_AND_QUERY>
content-type:<EXACT_CONTENT_TYPE>
x-key-id:<KEY_ID>
x-timestamp:<UTC_ISO_8601_TIMESTAMP>
x-nonce:<RANDOM_NONCE>
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY_BYTES>
```

This is an **illustrative contract**, not a universal standard format across all providers. Client and server must agree on algorithm version, normalization of method, URI, headers, and body, eliminating any ambiguity introduced by frameworks, HTTP adapters, or proxies.

Client `partner-a-orders` prepares:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: key_partner_a_202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: eU4azPc3tUaqNFjYHk2G3Q
X-Signature: v1:<BASE64_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

The client takes the **actual body bytes** (without adding newlines), computes SHA-256, and fills the hex digest into the `sha256:...` line. The HMAC signature is computed over the entire canonical request including `POST`, `/v1/orders?channel=partner`, the selected headers, and the body digest. Values in `<...>` are placeholders only, not valid signatures or digests.

In this contract, the key ID is also signed so it cannot be altered while keeping the same signature if key lookup, signed data, and secret are properly bound. Timestamp and nonce are likewise signed so an attacker cannot alter them and retain the old signature.

**Key takeaway:** the secret never appears in the request, yet the server can compute the signature itself to test whether the sender knows the secret. Any arbitrary `X-Key-Id` claimed by the client **does not** prove identity until the HMAC is valid.

### Why Must Canonicalization Be Strict?

HMAC operates on **bytes**, not on the “semantic equivalence” of two requests:

- `/v1/orders?a=1&b=2` and `/v1/orders?b=2&a=1` differ at the byte level if the contract preserves raw query ordering. Do not sort parameters on the server when the client signs the raw query.
- `%2F`, `%2f`, and `/` may be decoded or normalized differently by proxies/frameworks. Specify clearly where the raw URI is obtained and reject unsuitable representations.
- JSON bodies `{"a":1,"b":2}` and `{"b":2,"a":1}` may share the same business meaning but produce different digests when hashing raw bytes.
- Duplicate headers, differing whitespace, or transformed headers can produce different signed strings. If an unambiguous normalization rule does not exist, reject requests with duplicate or malformed signed headers.
- Do not arbitrarily add the URL host, proxy headers, or random headers into the canonical string unless specified by the contract. Information affecting routing/tenant/audience must be bound via signed values or checked against trusted sources.

For requests traversing CDNs, reverse proxies, or API gateways, decide **where verification occurs**. Verifying at the gateway before rewrites usually preserves signed data more easily. If the backend verifies after rewrites, the protocol must securely specify how original raw URI/headers/body are passed; never trust `X-Original-URI` or `X-Forwarded-*` headers set by external clients.

## 5. Java 17: Generating a Shared Secret and Computing an HMAC Signature

The Java snippet below illustrates the two core cryptographic operations: generating a strong secret and signing/verifying a signature. Looking up the credential by key ID and building the canonical request **must be performed separately from the actual request** at the adapter/server.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacCredentialCrypto {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String ALGORITHM = "HmacSHA256";

    private HmacCredentialCrypto() {}

    // Used during provisioning: each keyId receives a dedicated random secret.
    public static byte[] generateSecret() {
        byte[] secret = new byte[32]; // 256 bits
        RANDOM.nextBytes(secret);
        return secret;
    }

    // Client signs using the provisioned secret.
    public static String sign(byte[] secret, String canonicalRequest)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        byte[] signature = mac.doFinal(
                canonicalRequest.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(signature);
    }

    // Server must construct canonicalRequest itself from the received request.
    public static boolean verify(
            byte[] serverSecret,
            String canonicalRequest,
            String suppliedBase64Signature)
            throws GeneralSecurityException {
        if (serverSecret == null || serverSecret.length < 32
                || canonicalRequest == null
                || suppliedBase64Signature == null) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(suppliedBase64Signature);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        // HMAC-SHA256 produces exactly 32 bytes and requires canonical Base64.
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(suppliedBase64Signature)) {
            return false;
        }

        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(serverSecret, ALGORITHM));
        byte[] expected = mac.doFinal(
                canonicalRequest.getBytes(StandardCharsets.UTF_8));

        return MessageDigest.isEqual(expected, supplied);
    }
}
```

**Why use `MessageDigest.isEqual`?** Comparing two signature strings with `String.equals` or manual byte comparison can leak timing information upon encountering the first mismatched byte. `MessageDigest.isEqual` is the preferred Java API for comparing authentication tags. Even so, you must still rate-limit attempts, return generic errors, and avoid logging secret values.

Note that `sign` accepts a canonical string already constructed according to the contract; a production program needs a consistent canonicalizer that preserves raw body bytes and validates headers/URIs before calling this method. Never let the client send a prebuilt “canonical request” and trust it on the server: the server must **build it itself** from the received request.

During provisioning, the secret may be Base64URL-encoded for one-time delivery over a secure channel, then decoded by the client into bytes. Base64URL **is not security encryption**. Never print secrets or Base64-encoded secrets into logs, repos, public config files, or URLs.

## 6. Key ID Lookup and Establishing Server-Side Identity

The credential registry may hold multiple records:

| keyId | clientId | Status | Audience | Meaning |
| --- | --- | --- | --- | --- |
| `key_partner_a_202611` | `partner-a-orders` | ACTIVE | `orders-api-prod` | Old key during transition window. |
| `key_partner_a_202702` | `partner-a-orders` | ACTIVE | `orders-api-prod` | New key being rolled out. |
| `key_partner_b_202611` | `partner-b-sync` | REVOKED | `orders-api-prod` | Must not be accepted. |
| `key_partner_a_test` | `partner-a-orders` | ACTIVE | `orders-api-test` | For test environment only. |

Upon receiving `X-Key-Id: key_partner_a_202702`, the server must look up **exactly one** record, check status, validity window, audience, and environment, and retrieve the corresponding secret. The server must **not** try every secret of every client until a signature matches: doing so blurs identity, increases load, and complicates revocation, auditing, and per-key policy enforcement.

The authentication pipeline should be separated into clear steps:

```text
Receive HTTP request
  -> validate structure/headers, size limits, and format
  -> read untrusted keyId, look up credential for the right audience
  -> verify key is active and within validity period
  -> build canonical request from method, raw URI, headers, body
  -> compute HMAC using corresponding secret, compare safely
  -> validate timestamp and atomically claim nonce
  -> create AuthenticatedClient(clientId, keyId)
  -> check authorization by clientId, scope, tenant, resource
  -> execute business logic
```

`AuthenticatedClient` is created **only after** the signature and request-protection checks pass. Never set the principal based on `X-Key-Id` or `X-Client-Id` prior to verification; these headers are client-controlled and can be spoofed.

The backend may need both `clientId` (for authorization) and `keyId` (for auditing, investigation, or targeted revocation). However, the backend must trust only identity data produced by the verifier over a trusted internal channel. An API gateway must strip client-asserted principal headers before attaching the verified principal.

## 7. Why Are Timestamps and Nonces Still Needed with a Credential Pair?

An attacker without the secret cannot forge a **new signature**, but can still replay the exact captured request and signature if obtained from an exposure point. With the same secret and canonical request, the HMAC produces the exact same output. Therefore, credential-pair authentication must be augmented with replay protection:

| Mechanism | Effect | Limitation |
| --- | --- | --- |
| Signed timestamp | Bounds request age and blocks stale signatures outside the window, e.g., max skew ±5 minutes. | Timestamp alone does not prevent replay **within** the window. |
| Signed random nonce | Each request uses a fresh value; the server rejects an already-seen `(keyId, nonce)`. | Requires a shared store across instances and atomic claim operations. |
| Business idempotency key | Prevents creating duplicate transactions when a client retries a valid request with a new nonce. | Solves business deduplication, does not replace HMAC authentication. |

A common validation design: if the timestamp is within ±300 seconds, after **successful signature verification** the server records the nonce via an atomic insert-if-absent operation (such as Redis `SET ... NX EX`) before causing side effects. The nonce key should include `keyId` or an appropriate key-scope identifier.

Pay attention to time boundaries: a timestamp **300 seconds ahead of server time** is accepted immediately and can remain valid in the window for nearly 600 seconds. Therefore, do not use a default nonce TTL of only 300 seconds from first receipt; retain it until `timestamp + window` has elapsed plus a safety margin, or use a TTL ≥2× the window from claim time.

If the nonce store fails, servers requiring replay protection must **fail closed** rather than letting requests bypass checks. Clients need synchronized clocks; retries must generate a fresh timestamp/nonce and new signature, alongside idempotency mechanisms if business operations have repeatable side effects.

## 8. Credential Pair Lifecycle and Key Rotation

Credential pairs must be designed as lifecycle-managed, revocable resources—not permanent static secret strings.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Provision
    PENDING --> ACTIVE: Activate
    ACTIVE --> RETIRING: Start transition
    RETIRING --> REVOKED: End overlap / Revoke
    ACTIVE --> REVOKED: Suspected key compromise
    REVOKED --> [*]
```

These states are policy examples; not every system must use these exact four names. Some systems use `EXPIRED` instead of `REVOKED` upon natural expiration; the important point is that the verifier clearly understands statuses and validity periods.

### Example Transition from Old Key to New Key

1. Initially `partner-a-orders` uses `key_partner_a_202611` with secret A.
2. The server issues `key_partner_a_202702` with secret B **different from A**, both pointing to `clientId=partner-a-orders`. During the overlap period, both key IDs can operate.
3. The client deploys the new configuration, signs requests with secret B, and declares `X-Key-Id: key_partner_a_202702`. The server fetches only secret B to verify this request.
4. After confirming all applications have switched and any old in-flight window has passed, the server stops accepting the old key. Revocation must propagate promptly to caches across all nodes.
5. If secret A is suspected of compromise, the server **immediately revokes** the old key, accepting controlled disruption rather than extending overlap.

During overlap, both old and new keys can prove the same `clientId`, yet auditing must log the specific `keyId`. Each key needs clear expiration, permissions, and audience scope; never automatically grant broader permissions simply because it belongs to the same client.

Never reuse a secret across dev/test/prod environments, multiple customers, or APIs with different security policies. Use a signed audience or equivalent binding to prevent signatures for one service from being used on another. When a key is compromised, audit related requests and rotate/investigate; merely renaming the key ID while keeping the same secret **does not** resolve the incident.

## 9. Authentication, Authorization, and Cross-Layer Trust

Suppose a request carries a valid signature under `partner-a-orders`'s credentials:

- **Authentication:** the system confirms the request was created by a party holding the secret of an active credential of `partner-a-orders` (assuming the secret has not leaked).
- **Authorization:** the system checks whether that client has `orders:create`, belongs to the declared tenant, and is permitted to act on the target resource.
- **Business validation:** the system also checks whether SKU, inventory, quota, or order state satisfies business rules.

For instance, `partner-a-orders` has `orders:create` but not `orders:cancel`. An HMAC signature for `DELETE /v1/orders/42` may be cryptographically valid, yet the system **must still reject it for lack of permissions**. When credentials are missing or invalid, APIs usually return `401` authentication error; when authenticated but lacking permission, they usually return `403`. Avoid externally distinguishing “key exists but secret is wrong” from “key does not exist”, as this aids credential enumeration.

A credential pair does not by itself identify an end user. If a client acts on behalf of a user, the system needs a separate mechanism to prove the user and delegation scope, rather than trusting a `userId` written in the body by the client solely because the HMAC is valid.

In a **client → gateway → backend** model, the gateway can verify the HMAC and pass the verified principal to the backend. This is safe only if the backend cannot be reached directly from the internet, the gateway–backend channel is protected/authenticated, and the gateway strips spoofable client headers. You must also test proxy modifications to method, URL prefix, query, headers, or body to avoid canonical request mismatches.

## 10. Testing Credential Pairs and the Authentication Flow

| Scenario | Expected Outcome |
| --- | --- |
| Valid key ID, valid secret, compliant canonical request, valid timestamp/nonce | Signature valid; bind correct `clientId`, then evaluate authorization. |
| Knows only key ID, not secret | Cannot produce a valid HMAC signature. |
| Modify one byte of body, method, raw URI/query, or signed header | HMAC no longer matches. |
| Send client B's key ID but compute signature with client A's secret | Server looks up by key ID B; signature must be rejected. |
| Nonexistent, revoked, expired, or wrong-audience key ID | Rejected; never trial-verify remaining keys. |
| Two ACTIVE credentials for the same client during rotation | Each key ID verifies with its own secret; principals both map to the right client. |
| Replay same nonce within time window across two nodes | Only one request successfully claims the nonce via atomic shared store. |
| Timestamp outside allowed window | Rejected even if HMAC is valid. |
| Malformed Base64 signature, duplicate signed headers, or invalid request target | Rejected per contract rules without guessing intent. |
| Client signs request before proxy, gateway rewrites URI or body | End-to-end testing catches canonical mismatch; fix verification placement/contract. |
| Gateway receives spoofed principal header from outside | Strip spoofed header; propagate only verified identity. |
| Valid HMAC but client lacks scope | Authorization rejects, typically `403`. |
| Compromised or suspected compromised secret | Revoke affected key, generate new secret, audit requests; never just rename key ID. |

Build **fixed test vectors** for clients in different languages: non-sensitive test secret, method, raw URI, headers, body bytes, canonical string, body SHA-256, and expected signature. Run shared vectors across Java, JavaScript, Go, or relevant SDKs to guarantee uniform HMAC output. Test vectors must use **dummy test secrets**, never real production credentials.

## 11. Self-Check Questions

**Scenario A:** A partner sends `X-Key-Id: key_partner_a_202611` without `X-Signature`. Does the server know which client it is yet?

**Answer:** No. The key ID is an identity claim and key used to locate a record. The server can establish the principal only after verifying the signature and other authentication conditions.

**Scenario B:** A client wants to rotate its secret while keeping the same key ID so it does not have to change headers. Should this be done?

**Answer:** Usually no. Using a new key ID for a new secret lets the server map one ID to one secret, enables controlled overlap, reduces confusion, and eases auditing/revocation. If protocol constraints force keeping the ID, an explicit key-versioning mechanism is needed, which adds complexity and must avoid probing multiple keys.

**Scenario C:** Two requests use two different nonces and both signatures are valid, yet both create the same order. Can HMAC stop this?

**Answer:** No. HMAC and nonces authenticate individual requests, whereas preventing duplicate business creation requires an idempotency key or appropriate transactional mechanisms.

**Scenario D:** A request has a valid HMAC under application A's credentials, but the URL was rewritten by a proxy after signing. What can happen?

**Answer:** If the verifier sees different request-target bytes than the client, both build different canonical requests and signature verification fails. Verification must occur before rewrites, or original data must be safely propagated and tested end-to-end across the gateway.

## 12. Key Takeaways

**Credential pair = key ID to select the right credential + shared secret to prove key possession via HMAC.** The stable client identity (`clientId`) is established by the server from the credential record **after** signature and authentication policies pass. Secrets are never sent in business requests; they must be randomly provisioned, securely stored, and rotatable/revocable.

The canonical request contract, replay protection, key management, proxy/gateway testing, and principal-based authorization are inseparable components for turning a credential pair into meaningful HTTP request authentication in production.
