# Shared Secrets in the Client–Server HMAC Authentication Model

> **Chapter:** Client–Server Model  
> **Lesson:** Shared Secret  
> **Scope:** Designing HMAC-based HTTP request authentication in a client–server system. Both sides use a shared secret key to generate and verify signatures over a canonical request, while handling key provisioning, storage, identity separation, replay protection, key rotation, and authorization.

## 1. What Is a Shared Secret?

A **shared secret** is a secret **byte sequence** that **both the client and the verifying server are able to use**. In HMAC-based HTTP request authentication, the client uses the shared secret and request contents according to a **signing contract** to compute a *Message Authentication Code* (MAC). The server uses the **same secret** to recompute the MAC and verify the result.

HMAC is a symmetric-key authentication algorithm. For example, with HMAC-SHA256:

```text
signatureBytes = HMAC-SHA256(sharedSecretBytes, bytesToSign)
```

- **sharedSecretBytes:** the bytes of the secret provisioned for the credential.
- **bytesToSign:** the byte sequence agreed upon by both sides, such as method, URI, signed headers, timestamp, nonce, and SHA-256 of the raw body.
- **signatureBytes:** the 32-byte HMAC-SHA256 output; typically encoded as Base64URL or hex when transmitted over HTTP.

**The secret is never sent with each request.** Typically, the client sends a **key ID** so the server can locate the secret, and a **signature** so the server can verify. The server knows the request is valid only after computing and comparing the signature using the corresponding secret; receiving a key ID alone does not prove client identity.

### Short Example

Suppose partner `merchant-42` is provisioned with a credential:

| Attribute | Illustrative Value | Secret? |
| --- | --- | --- |
| Client/principal | `merchant-42` | Not necessarily |
| Key ID | `merchant-42-k2` | **No**, used only to look up the credential |
| Shared secret | 32 random bytes, delivered to client over a secure channel | **Yes** |
| Algorithm | `HMAC-SHA256` | No |
| Key status | `ACTIVE` | Server-managed metadata |

The client sends `X-Key-Id: merchant-42-k2` and `X-Signature`; the server locates credential `merchant-42-k2`, retrieves the secret from a trusted store, and verifies the HMAC. Only when all authentication, freshness, and replay checks pass does the server assign the principal `merchant-42` to the request.

**Core nature:** HMAC verifies that the tag creator **has the ability to use the shared secret**; it does not independently confirm which software, device, or human created the request. If the secret leaks, another party can create valid signatures.

## 2. Where Does the Shared Secret Live in the Client–Server Model?

```mermaid
flowchart LR
    subgraph CLIENT["Client provisioned with credential"]
      CK["Shared secret: key K"]
      REQ["Build canonical request"]
      SIGN["Compute HMAC(K, bytesToSign)"]
      CK --> SIGN
      REQ --> SIGN
    end
    SIGN -->|"HTTPS: keyId, timestamp, nonce, signature, HTTP request"| G["Gateway / proxy"]
    G --> V["Server-side HMAC verifier"]
    REG["Credential registry: keyId → principal, secret reference, status"] --> V
    KMS["Secret store / KMS"] -->|"Provides ability to use K"| V
    V --> F["Check freshness & nonce"]
    F --> AUTHZ["Authorization"]
    AUTHZ --> BIZ["Business logic"]
```

Sender and verifier trust each other at **one specific cryptographic point**: both know or can use key K. However, requests from the internet remain **untrusted** data until verification steps complete.

In real systems, multiple places may hold or use the secret:

1. **API-calling client:** holds the secret to compute the HMAC for each request.
2. **Verifying server:** holds the protected secret, or uses a service/KMS capable of performing MAC operations without letting the application read the raw secret (if technology and design support it).
3. **Credential provisioning system:** generates and delivers the secret; access must be restricted because it can grant the ability to impersonate clients.
4. **Gateway:** if verifying directly, the gateway needs the ability to use the secret; downstream receives the principal across a protected trust boundary.
5. **Target service:** if verifying behind the gateway, the service must receive the request components exactly as specified by the signing contract; the gateway must not alter the meaning of signed data.

**Not every service should have a copy of the shared secret.** The more components capable of generating valid MACs, the larger the blast radius if one component is compromised.

## 3. Commonly Confused Concepts

| Concept | Role | Sent on Every Request? |
| --- | --- | --- |
| **Shared secret** | Symmetric key used to create/verify HMAC. | **No**. |
| **Key ID / Credential ID** | Non-secret identifier for the server to choose the right secret and principal. | Usually **yes**. |
| **HMAC signature / tag** | Cryptographic output proving the tag creator could use the key on the exact signing input. | **Yes**. |
| **Canonical request** | Normalized representation of HTTP fields per the signing contract. | Built independently on both sides; not necessarily sent as a separate field. |
| **Body digest** | Hash of raw body bytes to include body content in the signed input. | May not need to be sent, as the server recomputes it. |
| **Timestamp** | Binds request creation time; must be signed. | Usually **yes**. |
| **Nonce** | Single-use value to block replay; must be signed. | Usually **yes**. |
| **Principal** | Identity inferred by the server after authenticating the credential. | May be passed internally after verification; never trust a self-declared principal from the internet. |
| **Authorization** | Deciding what a principal may do to which resources. | Server-side decision after authentication. |

### Comparison with Bearer API Keys

- **Bearer API key:** the client sends the secret token itself. Anyone holding the token can usually use it to send requests; the server compares or looks up the token.
- **HMAC with shared secret:** the client keeps the secret, sending a signature over the signing input; an observer sees only the key ID and tag. HMAC can bind the **integrity of signed fields**.
- **Shared trait:** if the secret material is stolen, an attacker can impersonate the credential. Both require TLS, permission scoping, storage controls, and revocation procedures.
- **HMAC cannot replace HTTPS:** signatures do not encrypt bodies, URLs, or metadata, nor prevent eavesdropping. Signed requests can also be replayed without freshness and nonce controls.

## 4. A Shared Secret Belongs to a Credential, Not the Whole System

Suppose there are three partners A, B, and C. An initial design might use **one shared secret for all partners**, but if that secret leaks, the system can hardly identify who signed a request and must revoke keys for **every partner**.

A better design issues **dedicated credentials** per client and can issue multiple credentials per client for rotation.

| keyId | Principal | Secret reference | Environment | Status | Meaning |
| --- | --- | --- | --- | --- | --- |
| `merchant-A-k1` | `merchant-A` | `secret-ref-A1` | production | VERIFY_ONLY | Old key during transition |
| `merchant-A-k2` | `merchant-A` | `secret-ref-A2` | production | ACTIVE | Current key used for signing |
| `merchant-B-k1` | `merchant-B` | `secret-ref-B1` | production | ACTIVE | B's dedicated key |
| `merchant-A-test-k1` | `merchant-A` | `secret-ref-A-test` | test | ACTIVE | Never verified in production |

The table above is illustrative. Real records should include `notBefore`, `notAfter`, signing contract version, algorithm, and appropriate permission scopes. `keyId` must map unambiguously to the right credential in the verified system.

**Principle:** the server looks up the key via `keyId` and derives identity from the **trusted record**; never take authenticated identity from query parameters, body, or a client-asserted `X-Client-Id` header. When a request specifies a target tenant, the system must still verify the principal's permission for that tenant.

## 5. Provisioning Shared Secrets Safely

### 5.1. Entropy and Length

A shared secret is a **cryptographic key**, so it must be generated with a cryptographically secure pseudorandom number generator (**CSPRNG**). For HMAC-SHA256, using **32 random bytes (256 bits)** is a standard practical choice providing ample entropy for API authentication. Never use short UUIDs, timestamps, human-chosen passwords, patterned strings, `Random`, or `Math.random()` to generate keys.

Java 17+ example to **generate a new key**:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SecretProvisioning {
    private static final SecureRandom CSPRNG = new SecureRandom();

    // Call only during credential provisioning, never per request.
    public static byte[] generateHmacKey() {
        byte[] secret = new byte[32]; // 256 bits
        CSPRNG.nextBytes(secret);
        return secret;
    }

    // Representation for delivery over a secure channel; Base64URL is not encryption.
    public static String encodeForProvisioning(byte[] secret) {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);
    }

    public static byte[] decodeProvisionedKey(String encoded) {
        byte[] secret = Base64.getUrlDecoder().decode(encoded);
        if (secret.length != 32) {
            throw new IllegalArgumentException("Invalid HMAC key length");
        }
        return secret;
    }
}
```

**Never print newly generated key values to console, logs, documentation examples, or error-tracking systems.** The snippet only shows how to generate and decode; real workflows must move keys into secure storage and deliver them safely to the right client.

### 5.2. Provisioning and Onboarding

A credential provisioning workflow can proceed as follows:

1. **Verify the requesting subject:** who is creating a credential for which client, in which environment, with what API scope?
2. **Generate a unique key ID** and a random secret via CSPRNG.
3. **Store credential metadata** (`keyId`, principal, status, environment, signing version, usage rights, and expiration) in the server-managed registry.
4. **Protect the secret on the verification side** using a secret manager, KMS, or equivalent security mechanism. Only authorized components may use it.
5. **Deliver the secret to the rightful owner** over an authenticated, encrypted channel; restrict view count, read permissions, and copy lifetime.
6. **Client stores the key** in secret storage appropriate to its runtime environment, configured with least-privilege access.
7. **First verification** via a test request with valid key ID, valid signature, current timestamp, and fresh nonce.
8. **Audit log** creation, issuance, activation, rotation, and revocation events without writing the secret into audit logs.

**Distinguish length from representation:** a 32-byte secret encoded as unpadded Base64URL is typically 43 ASCII characters long; character count is not entropy. Do not use the Base64URL string directly as **signing bytes** if both parties agreed that the key is the bytes **decoded** from Base64URL.

## 6. Keeping Secrets Safe on Both Client and Server

### Client Side

- For backends or service-to-service workloads, prefer a secret manager, vault, environment configuration populated from a secret store, or equivalent runtime mechanism. Restrict process and service account permissions.
- Never commit secrets into Git, public `application.yml` files, Docker images, guides, tickets, or CI/CD output.
- Never embed long-lived shared secrets in browser JavaScript or end-user-distributed mobile apps if the design requires **the secret cannot be extracted by users**. Those environments are not trustworthy stores for shared secrets.
- Never copy secrets into URLs, query strings, arbitrary headers, or per-request bodies. Headers carry the **key ID** and **signature**, not the key.
- Maintain procedures for key rotation, authentication error alerting, and handling revoked credentials.

### Server Side

- Store credential metadata separately from where **secret material** or **key-usage capability** is protected. A record may store only a `secretReference`.
- If the application must receive raw keys to compute HMAC, restrict read permissions and in-memory lifetime, avoiding unbounded caching or memory dumps. If computing HMAC directly inside KMS/HSM is supported, consider it based on performance and operational requirements.
- **You cannot replace the secret with a regular one-way hash and still verify HMAC the standard way**: the verifier needs the actual key or a component capable of executing the HMAC operation with the key. Password hashing and HMAC request authentication solve different problems.
- Never log secrets in application logs, access logs, tracing, exceptions, or metric labels. Never log full HMAC tags or sensitive raw bodies without clear necessity and protection policies.
- Isolate **development, test, staging, and production** environments. A test secret must never be accepted in production.
- Separate permissions for issuing keys, reading/using keys, editing principals, and revoking; monitor all credential administration actions.

### Why Is “Only the Server Knows the Secret” Inaccurate?

With an **HMAC shared secret**, the client also has the ability to use the secret to compute tags. If only the server knew the key and the client could not sign, that would **not be the same model**. In some deployments, the client may use a security module to sign without reading raw key bytes; the core condition remains that the client **is able to use the key** to produce MACs.

This leads to an important property: **both parties holding the same secret can produce valid tags**. HMAC does not provide the *non-repudiation* of asymmetric digital signatures; it fits scenarios where both sides already have an operational trust relationship and a clear contract.

## 7. How Is a Shared Secret Used in HTTP Requests?

### 7.1. A Signing Contract Is a Mandatory Part of the Model

Knowing the same secret **is not enough**. Client and server must also agree on the **exact** byte sequence fed into HMAC.

Illustrative `HMAC-SHA256/v1` signing contract:

| Component | Illustrative Rule |
| --- | --- |
| Method | Uppercase (`POST`, `GET`). |
| Authority | Normalized host/authority as agreed, e.g., `api.example.test`; sign if it affects routing/tenant. |
| Request target | Path and canonical query with clearly defined percent-encoding, query ordering, and duplicate-key handling. |
| Signed headers | `content-type`, `x-key-id`, `x-timestamp`, `x-nonce`; lowercase names, values normalized per specification. |
| Body | Compute SHA-256 from **raw body bytes** exactly as processed under the contract. |
| String-to-sign | Version prefix, the fields above in fixed order, joined by LF (`\n`), UTF-8, no trailing LF. |
| Algorithm/tag | `HMAC-SHA256(secretBytes, UTF8(stringToSign))`, unpadded Base64URL. |

Suppose a completely fresh request is built:

```http
POST /v1/orders?region=vn HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: 35a495df7fbd4913e97ce0d4e2143a10
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"sku":"BOOK","quantity":2}
```

`<BASE64URL_HMAC_TAG>` is only a **placeholder**, not a computed signature; timestamp and nonce are illustrative only and must not be reused in real transactions.

A signing input defined for this example could look like:

```text
HMAC-SHA256/v1
POST
api.example.test
/v1/orders?region=vn
content-type:application/json
x-key-id:merchant-42-k2
x-nonce:35a495df7fbd4913e97ce0d4e2143a10
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_RAW_BODY_BYTES>
```

The `<SHA256_HEX_OF_RAW_BODY_BYTES>` line must be replaced with the **actual hex digest** (64 characters) before signing. This is **an illustrative contract**, not a canonicalization standard suitable as-is for every URI/query. Both sides must fully specify encoding and normalization for request targets, duplicate headers, whitespace, body encoding, and empty fields before production rollout.

If client and server use the same secret but build different signing inputs, signatures will fail. If they build the same signing input but **omit an important field from the signing contract**, an attacker can modify that field while the tag still validates.

### 7.2. Signing and Verifying HMAC in Java

The functions below illustrate the **cryptographic step** once `stringToSign` has been properly constructed from the signing contract. They **do not** perform canonicalization, credential management, timestamp/nonce checks, proxy handling, or authorization.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignatures {
    public static byte[] signBytes(byte[] sharedSecret, String stringToSign)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(sharedSecret, "HmacSHA256"));
        return mac.doFinal(stringToSign.getBytes(StandardCharsets.UTF_8));
    }

    // Client side: encode tag for X-Signature header.
    public static String signForHeader(byte[] sharedSecret, String stringToSign)
            throws GeneralSecurityException {
        byte[] tag = signBytes(sharedSecret, stringToSign);
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
    }

    // Server side: invoke after selecting the right credential and building stringToSign.
    public static boolean verify(byte[] sharedSecret,
                                 String stringToSign,
                                 String signatureHeader)
            throws GeneralSecurityException {
        if (signatureHeader == null || !signatureHeader.startsWith("v1=")) {
            return false;
        }

        // Example rejects padding; stricter encoding checks can be added
        // in the header parsing layer per the contract.
        String encodedTag = signatureHeader.substring(3);
        if (!encodedTag.matches("[A-Za-z0-9_-]{43}")) {
            return false; // HMAC-SHA256 = 32 bytes = 43 unpadded Base64URL chars
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encodedTag);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
        if (supplied.length != 32) {
            return false;
        }

        byte[] expected = signBytes(sharedSecret, stringToSign);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

Verification uses `MessageDigest.isEqual` to reduce timing leaks when comparing equal-length tag bytes. Rejecting malformed signature encodings, invalid key IDs, and unsupported versions must still be handled at the protocol layer. Request/header size limits are required; the demo code above is not complete authentication middleware.

### 7.3. How Does the Server Look Up the Secret?

An API server must never accept a secret from the request itself to “self-verify the signature.” Correct flow:

1. Read `keyId` from the untrusted header, validating syntax and permitted length.
2. Query the server-side registry to locate the single credential matching `keyId`, checking environment, status, validity period, and supported signing version.
3. Obtain the **capability to use the secret** from the secret store for that credential; never look up secrets by self-asserted tenant.
4. From the request received at the verification point, construct the canonical request and signing input per contract.
5. Compute the HMAC and compare tags byte-for-byte; reject on mismatch.
6. Verify timestamp and atomically claim the nonce to ensure freshness and prevent replay.
7. From the verified credential, assign the principal to the security context; then execute **authorization** against actual resources and actions.

Regarding ordering, syntax and timestamp may be checked before HMAC to save cost, but **never update the nonce store or assign an authenticated principal before the HMAC is valid**.

## 8. Why Doesn't a Shared Secret Alone Solve Replay?

A validly signed request can be copied verbatim. An attacker does not need the secret to **replay** a valid tag and signed payload if the server lacks replay protection.

| Mechanism | Role | Conditions |
| --- | --- | --- |
| **Signed timestamp** | Bounds how long a request may live. | Timestamp must be in the signing input; server enforces units and clock-skew window. |
| **Signed nonce** | Distinguishes each submission within the validity period. | Nonce must be signed, sufficiently unpredictable, and single-use. |
| **Nonce store** | Records nonces already seen for a credential. | Use keys such as `(keyId, nonce)`; atomic claim, shared across all instances. |
| **Nonce TTL** | Retains history until the request is no longer valid. | TTL covers the **entire** span during which a timestamp could be accepted. |
| **Idempotency key** | Prevents duplicate business effects on valid retries. | Does not replace nonce; should be signed if it affects processing. |

Suppose the server permits `|serverNow - signedTimestamp| ≤ 300` seconds. A request with a timestamp 300 seconds in the future can remain valid for nearly **600 seconds** total. Thus, a nonce TTL of only 300 seconds from first receipt could **expire too early**. Size the TTL according to the freshness window boundaries, clock skew, and actual processing time.

If two instances receive the same request for the first time simultaneously, separate read-then-write nonce checks could allow both through. Use an atomic operation, such as Redis `SET key value NX EX ttl` in an appropriate setup. If the nonce store becomes unavailable, sensitive APIs need a clear **fail-closed** policy.

## 9. Shared Secret Lifecycle and Key Rotation

A shared secret must never be treated as everlasting. The client–server model must specify exactly when a key is valid and who is responsible for replacing it.

| Conceptual State | Behavior |
| --- | --- |
| **CREATED / PENDING** | Newly generated key not yet authorized for use, awaiting delivery/activation. |
| **ACTIVE** | Client may choose this key to sign; server accepts verification if all other checks pass. |
| **VERIFY_ONLY / OVERLAP** | Server still accepts signatures made with the old key during a transition window; client should sign new requests with the replacement key. |
| **REVOKED** | Server rejects immediately even if the HMAC tag computed with the old key still matches. |
| **EXPIRED** | Past its metadata expiration; no longer verified. |

### Example Rotation from k1 to k2

```mermaid
sequenceDiagram
    participant Admin as Credential manager
    participant Client as Client merchant-42
    participant Server as HMAC verifier
    Admin->>Server: Register merchant-42-k2, keep k1 temporarily
    Admin->>Client: Deliver k2 over secure channel
    Client->>Server: Request signed with k2 + keyId k2
    Server-->>Client: Valid HMAC; proceed to authorization
    Note over Client,Server: Transition phase: both k1 and k2 can verify
    Admin->>Server: Revoke k1 when overlap ends
    Client->>Server: Stale request signed with k1
    Server-->>Client: Reject as credential revoked/expired
```

**Recommended procedure:**

1. Generate a new secret and a **new key ID**, rather than overwriting the secret of the same key ID.
2. Deliver and activate in a controlled manner; test signing/verification before shifting all traffic.
3. Allow both credentials to coexist during a **bounded transition window** for routine rotation.
4. Client signs with the new key ID; server looks up **the exact secret by key ID**, never trying all secrets until a tag matches.
5. Close the transition window and mark the old key revoked/expired; ensure caches on all instances update promptly.
6. Monitor errors and verify requests using the old key are properly rejected.

**Suspected compromise:** do not follow a routine grace period. Incident response must **revoke immediately** when risk requires, issue a replacement key, and investigate requests made with the affected key ID.

### Key ID Also Participates in Rotation Safety

If two keys can be active concurrently, the request must specify which credential is being used. In an appropriate contract, **sign the key ID as well** to eliminate metadata substitution gaps. The server must enforce version/algorithm and key status from the registry, never blindly trusting algorithm choices sent by the client.

## 10. Shared Secrets and Gateways/Proxies

In multi-tier architectures, asking “where does the server hold the secret?” leads to a more critical question: **which component actually verifies the HMAC?**

| Model | Where the Secret Lives | Primary Risk | What Must Be Ensured |
| --- | --- | --- | --- |
| **Gateway verifies** | Gateway or a key service used by the gateway. | Backend trusts attacker-injected identity headers; gateway bypass paths exist. | Gateway strips client-supplied principal headers, verifies HMAC, passes identity over an authenticated internal channel. |
| **Target service verifies** | Service or a key service used by the service. | Gateway rewrites URI/query/headers/body, breaking the signing input. | Clearly define signed data pre-/post-proxy; preserve or forward original data over a trusted channel. |
| **Multiple services verify** | Multiple locations able to use the secret. | Expands secret exposure blast radius; credential/state drift across services. | Grant key usage only to necessary components; unify policy and revocation. |

Proxies may alter path prefixes, `Host`/`:authority`, normalize queries, add/remove headers, translate HTTP/1.1 to HTTP/2, or alter body representation. If the client signs `/public/v1/orders` while the backend sees only `/v1/orders`, even with the same secret and algorithm, the signature can still differ.

**Never use client-supplied `X-Forwarded-*` headers as a trusted source** for reconstructing the canonical request. Use only metadata set by trusted proxies combined with policies that strip client-injected headers. Test the real path through gateways, load balancers, and services before finalizing a signing contract.

## 11. Secret Exposure Scenarios and HMAC Limitations

| Scenario | What Can an Attacker Do? | Corresponding Mitigation |
| --- | --- | --- |
| Knows only key ID | Send requests with a legitimate client's key ID, but cannot create valid new tags. | HMAC verifier looks up exact secret and compares tags; never derive principal from unverified key ID. |
| Has a copy of a signed request | Replay the exact request without knowing the secret. | Signed timestamp/nonce; atomic nonce store with proper TTL. |
| Can read source code or logs containing the secret | Sign new requests within the leaked key's scope. | Never place secrets in source code/logs; revoke/rotate and investigate. |
| Can call an overly broad internal signer | Ask the signer to tag unauthorized requests without reading the key. | Signer must authenticate callers and restrict permitted endpoints/tenants/payloads. |
| Alters fields outside the signing input | Change query, headers, or body with business impact while the tag still matches. | Signing contract covers impactful fields; consistent canonicalization and parsing. |
| Has A's secret but wants to access B | Can sign with A's key; reaches B only if server has authorization/credential-mapping bugs. | Dedicated keys per principal; authorize every resource, tenant, and action. |
| Old key still accepted after revocation | Compute HMAC using a key that should already be invalid. | Reliable credential state, cache invalidation, and revocation tests. |

An important condition: **HMAC does not prove identity in a non-repudiable way** because both sender and verifier can use the same key. If an organization needs to cryptographically distinguish signer from verifier, evaluate appropriate asymmetric digital signature mechanisms rather than over-inferring from HMAC.

## 12. Authentication and Authorization Are Two Separate Decisions

Consider two requests:

**Request A:** `merchant-42` signs a valid HMAC with its secret to create an order for `merchant-42`. After freshness, nonce, and signature pass, the server assigns principal `merchant-42`; authorization permits order creation.

**Request B:** `merchant-42` signs a valid HMAC, but the path is `/v1/merchants/merchant-99/orders`. The server may still **successfully authenticate** identity `merchant-42`, and then **must deny authorization** upon determining this client lacks access to `merchant-99`.

| Step | Question | Trusted Data |
| --- | --- | --- |
| **Credential lookup** | Which credential does the key ID correspond to? | Server-side registry; key ID is only lookup input. |
| **Authentication** | Does the HMAC tag match the secret and right signing input? | Protected secret, signing contract, timestamp, and nonce. |
| **Principal assignment** | Under which identity is the request authenticated? | Principal linkage in the verified credential. |
| **Authorization** | Does the principal have rights to the target endpoint, tenant, and resource? | Server-side permission policies and business data. |

HTTP 401 is commonly used for **unauthenticated** failures, while HTTP 403 is commonly used when a principal is identified but **lacks permissions**; specific response policies may vary by API and non-disclosure requirements.

## 13. Hands-on Exercise: Testing a Shared Secret Design

Suppose a test environment has clients A and B with distinct keys, an API behind a gateway leading to a service, a credential registry, and a shared nonce store. Prepare a valid baseline request, then run the following tests **in an authorized environment**.

| # | Test | Required Outcome |
| --- | --- | --- |
| 1 | Client A uses key ID A, secret A, fresh timestamp, and fresh nonce. | Valid HMAC; request still goes through authorization. |
| 2 | Use key ID A but compute tag with secret B. | Authentication rejected; never infer identity from key ID alone. |
| 3 | Modify one byte of raw body while keeping old signature. | Signature mismatch if body digest is in the signing contract. |
| 4 | Change signed method or URI, keeping old signature. | Signature mismatch. |
| 5 | Change signed timestamp or nonce without re-signing. | Signature mismatch. |
| 6 | Replay identical valid HMAC request with an already-used nonce. | Replay rejected via atomic operation. |
| 7 | Send request with timestamp outside freshness window. | Rejected even if tag is cryptographically valid. |
| 8 | Send the same request concurrently across two server instances. | Only one request claims the nonce and proceeds. |
| 9 | Client A signs validly but requests a resource belonging only to B. | Authorization denied. |
| 10 | Try a revoked/expired key ID, even with valid HMAC under old key. | Authentication rejected. |
| 11 | Try a test-environment secret with a production key ID. | Cannot authenticate in production. |
| 12 | Gateway rewrites signed path, host, or query. | Verify under the exact canonical contract; never bypass checks on mismatch. |
| 13 | Gateway receives a caller-supplied `X-Authenticated-Client` header. | Strip/overwrite with verified principal; backend distrusts spoofed headers. |
| 14 | Backend is accessed directly, bypassing the gateway. | Blocked by network and internal trust controls. |
| 15 | Nonce store is temporarily unavailable. | Reject or enforce fail-closed policy for sensitive operations. |
| 16 | Client rotates from k1 to k2, then k1 is revoked. | New requests using k2 succeed; requests using k1 are rejected. |

**Result inspection:** log internal error categories at a generic level (`unknown_credential`, `bad_signature`, `timestamp_expired`, `nonce_reused`, `key_revoked`, `forbidden`), correlation ID, and sanitized key ID if needed. Never log **raw secrets**, full signatures, sensitive bodies, or data usable to reconstruct credentials.

## 14. Common Misconceptions to Avoid

1. **“The shared secret is the key ID string.”** False. Key ID is a lookup identifier; the secret is the confidential byte material used in HMAC.
2. **“The client sends the secret to the server on every request.”** False. Secret provisioning occurs over a secure channel; requests typically carry key ID, signature, and signed metadata.
3. **“A valid HMAC proves the caller is definitely the original application.”** No. It proves the ability to use the secret on the signing input; keys can be stolen or signers abused.
4. **“Hash the secret and verify HMAC like password authentication.”** Incorrect for standard HMAC. Verification requires the ability to recompute the MAC using the exact secret.
5. **“Sharing a secret and HMAC-SHA256 guarantees compatibility.”** Insufficient. Both sides must also agree on signing-input bytes, canonicalization, encoding, versioning, proxy handling, and body representation.
6. **“HMAC already prevents replay.”** No. You need signed timestamps and nonces, a freshness window, and a shared nonce store.
7. **“Rotation just means changing the secret while keeping the same key ID.”** Doing so leaves client/server unable to tell which key is in use. Issue a new key ID and support controlled transition.
8. **“A valid HMAC grants permission to call any API.”** False. Authentication must be followed by authorization for principal, tenant, and resource.

## 15. Self-Check Questions

**Question 1.** A client has someone else's key ID but not their secret. Why is the key ID alone not enough to impersonate them?

*Answer:* Because the server must recompute the HMAC using the secret mapped to the key ID in the registry and compare tags. Knowing a key ID grants no ability to produce valid MACs for new content.

**Question 2.** When issuing a new key for the same client, why should a new key ID be created?

*Answer:* So each request explicitly indicates which credential is used, the server selects the right secret during overlap, and the old key can be revoked without affecting the new credential.

**Question 3.** If an attacker obtains a copy of a signed request without knowing the shared secret, what risk remains?

*Answer:* Replay. The original request carries a valid tag and can still be replayed unless nonces/timestamps are verified.

**Question 4.** If the secret is compromised, will nonces stop an attacker from signing new requests?

*Answer:* No. The attacker can use the leaked secret with fresh timestamps/nonces to generate new signatures. Revocation/rotation and root-cause investigation are required.

**Question 5.** A client with a valid HMAC accesses another tenant. Which mechanism decides whether to allow it?

*Answer:* Authorization based on the authenticated principal and permissions over the actual tenant/resource.

**Question 6.** Why is embedding a long-lived secret into a browser-based application generally unsafe?

*Answer:* Users can inspect code and runtime data to extract the secret and compute HMACs outside the application. Keep long-lived secrets only in environments with appropriate access controls.

---

**Key Takeaway:** A shared secret is a **shared cryptographic capability** between two parties, bound to a specific credential rather than a “shared password for every request.” A reliable design must answer: **who gets keys, where keys live, how the server selects the right key, which bytes are signed, whether the request is fresh, how keys are rotated/revoked, and what the principal is authorized to do**. Answering these questions is what makes HMAC request authentication safe across multi-service, gateway-fronted client–server systems.
