# Per-Client Secrets in HMAC HTTP Request Authentication

> **Chapter:** Multi-client  
> **Topic:** Per-client secret  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication using HMAC with a shared secret and a canonical request including HTTP method, URI, headers, or body per a signing contract. Learners practice signature verification, replay protection with timestamps/nonces, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. Why does a multi-client system need per-client secrets?

In an HTTP API using HMAC, each client sending a request knows a **shared secret**, and the server verifying the signature also knows that exact secret (or can compute the HMAC via a key handle). If all clients share **one common secret**, compromising just one client enables an attacker to compute HMAC tags for requests impersonating another client unless an independent binding mechanism exists. This is a **cross-client impersonation** vulnerability.

Fundamental solution: issue **separate credential material per client**, govern the identity of each key's owner, and never let the verifier pick a shared default secret when a lookup fails.

~~~text
                              Server / HMAC verifier
                                 (trusted key store)
                                     |
                           +---------+-----------+
                           |                     |
                 Client A  |                     |  Client B
            clientId=A, keyId=A-v1        clientId=B, keyId=B-v1
            secret=KA                     secret=KB
                |                            |
                | sign request with KA       | sign request with KB
                v                            v
              HMAC tag A                   HMAC tag B

Server:
  lookup (audience, client A, key A) -> KA -> verify A
  lookup (audience, client B, key B) -> KB -> verify B

Compromise KA does NOT imply possession of KB.
~~~

One system may hold **multiple keys within the same client**: a new `ACTIVE` key and an old `VERIFY_ONLY` key during rotation. That does not violate the “per-client secret” rule: all keys belonging to client A must remain **isolated** from client B.

**Critical security goal:** If client A knows `KA`, it still **cannot** sign a request impersonating client B by changing `clientId=B` or `keyId=B-v1` in the headers. The verifier must use the secret from the **exact key record owned by B**, and the canonical request must bind both client and key IDs.

### 1.1. Differences among client, principal, key ID, and secret

| Term | Role | What must not be confused |
|---|---|---|
| `clientId` | Identity of the application/partner issued a credential | Request value is only a **claim** before MAC verification |
| `keyId` | Selector pointing to **one credential version** | Not a secret; not globally unique by default |
| `sharedSecret` | Secret bytes used as the HMAC key | Must never be sent raw in HTTP requests or logs |
| `audience` | API/environment scope where the key is permitted | Should not be arbitrarily chosen from raw `Host`/untrusted headers |
| `keyVersionId` | Immutable secret version ID in Secret Manager | May differ from the `keyId` text sent over the API |
| `authenticatedClientId` | Client verified by the server after MAC/freshness/nonce | Does not automatically grant access to every resource |
| `authorization policy` | Rules defining which actions a client may invoke on which resources | Does not automatically follow from an HMAC match |

In this lesson, **client** refers to a machine-to-machine integrator/application issued a credential. Depending on the system, one enterprise customer (tenant) may own **multiple client applications**. Therefore `tenantId` must be clearly separated from `clientId`, rather than assuming one tenant has only one client.

### 1.2. Learning objectives

After this lesson, learners can:

1. Explain why a single system-wide HMAC shared secret is dangerous in a multi-client API.
2. Design records `(audience, clientId, keyId, versionId, state, secretReference)` without mixing tenants.
3. Look up secrets by full tuple and validate **key ownership**, without trying every secret or falling back to a default key.
4. Bind client ID, key ID, method, raw target, timestamp, nonce, and body digest into the canonical request.
5. Distinguish a pre-MAC **claim** from a post-MAC/freshness/nonce principal.
6. Defend against replays scoped by `(audience, authenticatedClientId, nonce)`, while allowing two different clients to happen to use the same nonce.
7. Rotate, revoke, and audit per client without taking down every other client.
8. Organize provisioning/KMS/Secret Manager, least privilege, and safe key-leak response.
9. Write an illustrative Java 17 signer/verifier with cross-client, tampering, revoked-key, replay, and concurrency tests.
10. Design proxy/gateway, idempotency, and cross-tenant authorization tests.

## 2. Threat model of secret sharing

### 2.1. One global secret destroys isolation

Broken design:

~~~java
// WRONG: Every client shares one HMAC key.
byte[] key = config.get("GLOBAL_HMAC_SECRET");
boolean verified = MessageDigest.isEqual(
        sign(key, canonical(request)), suppliedTag);
String clientId = request.getHeader("X-Client-Id");
// Next mistake: treating untrusted clientId as the authenticated principal.
~~~

If client A holds the global key, it can craft a canonical request containing `clientId=B` and compute a valid HMAC. Including `clientId` in the signed data **cannot fix the flaw** if the **same secret** is distributed to every client: A can sign any ID it chooses.

Proper design:

~~~text
request claims:
  audience = orders-api-production
  clientId = client-b
  keyId    = b-2026-11

server trusted lookup:
  keyRef(audience, client-b, b-2026-11) -> secret KB

server verifies:
  HMAC(KB, canonical(... client-b, b-2026-11 ...))
~~~

A request impersonating B signed by A with KA will **not match**. The verifier **must not** fall back to KA, a shared secret, or scan the entire key store to find “whichever key makes the MAC match”.

### 2.2. Scenarios to distinguish

| Scenario | Risk | Mitigation |
|---|---|---|
| A knows secret A, claims `clientId=B` | Tenant/client B impersonation | Look up only B's key + signed client/key IDs |
| A sends `keyId=A-v1` while claiming `clientId=B` | Wrong key A fetched because key ID is unscoped | Look up tuple `(audience,client,keyId)` and validate owner |
| Two clients both have text `keyId=primary` | Key collision in key store | Namespace per client/audience |
| Attacker guesses B's key ID | Key enumeration/DoS | High-entropy random secrets, uniform external errors, throttling |
| Secret A leaked | Forged requests for A | Revoke/rotate A; do not force all clients to rotate if isolated |
| Sender/receiver canonicalization differs | Bad MAC, false rejections | Versioned canonical contract and golden fixtures |
| Backend selects key by client-supplied `Host` | Cross-audience secret confusion | Audience from trusted routing/config |
| Internet caller sends `X-Verified-Client=B` | Auth boundary bypass | Strip and trust only verifier-created principal |
| Key A remains `VERIFY_ONLY` past deadline | Expired credential accepted | Enforce key state + server clock |
| Nonce store local to each replica | Same-client replay accepted multiple times | Shared atomic store and sufficient TTL |
| Verified client A accesses B's order | Broken object-level authorization | Resource owner/action authorization |
| Multi-client shares one global idempotency key space | A's retry blocks B's operation | Scope by authenticated client/audience |

### 2.3. Secret isolation is not network isolation

Separating KA and KB prevents **A from using its own secret to sign as B**. It does not replace:

- IAM policies: the verifier can read **only** the secrets needed for its audience/environment.
- Transport security: client and server must use TLS; HMAC does not encrypt the body.
- Key storage: KMS/Secret Manager, restricting debug/heap dumps/logs.
- Rate limiting, abuse detection, and credential revocation.
- Authorization on specific accounts, organizations, and resources.
- Multi-region key-state/nonce consistency.
- Auditing, incident response, and key rotation automation.

When the **server verifier or secret store itself** is compromised, risk can spread across many clients if the workload has permission to read bulk secrets. Separating per-client secrets **reduces blast radius when one client is compromised**, and does not by itself contain all risks from a compromised server identity.

## 3. Per-client key store data model

### 3.1. Records and identity binding

Example **server-managed** record:

~~~yaml
  # Illustrative schema only; MUST NOT contain plaintext shared secret.
audience: orders-api-production
clientId: merchant-a
keyId: ma-2026-11
immutableKeyRecordId: credential-001
secretVersionId: v7
state: ACTIVE
verifyOnlyUntilEpochSeconds: null
secretRef: secret-manager-opaque-locator
allowedPurpose: HMAC_VERIFY
ownerTenantId: merchant-a-tenant
~~~

Separate record for client B:

~~~yaml
audience: orders-api-production
clientId: merchant-b
keyId: mb-2026-11
immutableKeyRecordId: credential-002
secretVersionId: v2
state: ACTIVE
verifyOnlyUntilEpochSeconds: null
secretRef: another-opaque-locator
allowedPurpose: HMAC_VERIFY
ownerTenantId: merchant-b-tenant
~~~

`secretRef` is a trusted handle/locator; never put raw secrets in illustrative YAML. In real production systems, version metadata and key states may live in a database, KMS, or Secret Manager; client/key identities must be checked **consistently across sources**.

### 3.2. Primary key of a credential

An appropriate lookup key:

~~~text
CredentialRef = (
    serviceAudience,
    clientId,
    keyId
)
~~~

One client can rotate multiple `keyId`s, and two clients can share the same `keyId` string if namespaces are separate. Even if key IDs are globally unique by internal convention, owner/audience binding is still required instead of assuming matching key ID alone suffices.

Never build a bare `keyId` lookup without verifying record ownership:

~~~text
WRONG:
  secret = keyStore.get(keyId)
  principal = untrustedHeader("X-Client-Id")

RIGHT:
  ref = CredentialRef(trustedAudience, claimedClientId, claimedKeyId)
  record = keyStore.find(ref)
  require record.audience == trustedAudience
  require record.clientId == claimedClientId
  require record.keyId == claimedKeyId
  require state permits verification
  verify MAC with this record's secret
  principal = record.clientId, but only after authn completes
~~~

**Never** iterate through a list of secrets and take the first match to guess the client. Beyond timing/DoS issues, doing so can bypass key state, cross-tenant scopes, or corrupt audit attribution.

### 3.3. Multiple keys per client, not necessarily one key per client

At a given time:

| Audience | Client | Key ID | State | Verifiable? |
|---|---|---|---|---|
| orders-api-production | A | a-2026-10 | `VERIFY_ONLY` | Yes, **only** before deadline |
| orders-api-production | A | a-2026-11 | `ACTIVE` | Yes |
| orders-api-production | B | b-2026-11 | `ACTIVE` | Yes |
| orders-api-production | B | b-2026-09 | `REVOKED` | No |
| orders-api-staging | A | a-staging-01 | `ACTIVE` | Only within staging audience |

One client can have **multiple application credentials** if role separation requires it, provided each has an explicit owner, scope, audit, and rotation policy. Key ID is a selector; **secret bytes of a new key must be independent of the old key's secret**.

### 3.4. Should secrets be derived from client IDs?

**Never** use `SHA256(clientId)`, `MD5(clientId)`, hardcoded values, or the same password across customers. Client IDs are public/predictable values and lack sufficient entropy.

The simple, safe approach: use `SecureRandom`/CSPRNG to generate **32 independent bytes per credential**. If an architecture chooses key derivation from a root secret using HKDF, it must undergo a **reviewed design** covering salt, domain-separated info, audience/client/version context, lifecycle/revocation, and root protection. Do not invent `HMAC(master, clientId)` across all credentials without cryptographic/key-management review: exposing the master impacts all clients, defeating blast-radius isolation.

### 3.5. Isolation by tenant or by client application?

Suppose merchant A owns `checkout-web` and `warehouse-sync`. If both applications share one secret, a compromise in `warehouse-sync` lets an attacker sign requests in `checkout-web`'s scope if permissions overlap. When authorization needs differ, create **separate client IDs/credentials per application/workload** and attach policy per client. One tenant can contain multiple authenticated clients, and authorization uses a trusted mapping from client → tenant/actions/resources.

## 4. Provisioning an independent shared secret per client

### 4.1. Generating high-entropy secrets

Java 17 example:

~~~java
SecureRandom rng = new SecureRandom();
byte[] secret = new byte[32]; // 256-bit random key material.
rng.nextBytes(secret);

// Wrap/store secret via Secret Manager/KMS workflow.
// DO NOT print, serialize into YAML/git/logs.
// DO NOT treat Base64 as encryption protecting the secret.
~~~

Deliver **the exact secret** to the client over a secure channel with recipient authentication, TLS, an explicit display window, and a revocation policy. Typically the server retains an encrypted/managed copy or key handle. Avoid unencrypted email/chat/tickets, URL query strings, committed source code, or CI logs.

### 4.2. Typical provisioning sequence

~~~mermaid
sequenceDiagram
    participant O as Tenant Admin / Onboarding
    participant P as Credential Provisioning
    participant S as Secret Manager/KMS
    participant M as Key Metadata Store
    participant C as Client Application
    O->>P: Request credential for approved client
    P->>P: Authorize onboarding and audience
    P->>S: Generate/store independent secret version
    S-->>P: Secret record/version + protected delivery
    P->>M: Bind audience/client/keyId/state/owner
    P->>C: Secure one-time delivery of clientId/keyId/secret
    C->>C: Store secret in protected client environment
    C->>P: Acknowledge possession/enable rotation policy
~~~

The control plane should audit actor, target, secret record/version, issuer, tenant, approval, state transition, and timestamp. Audits **must not** contain plaintext keys.

### 4.3. Secret retrieval on the verifier side

Material access model:

1. Verifier looks up `CredentialRef` in the **trusted metadata store**.
2. Verify key state, audience, owner, and immutable version.
3. Use least-privilege workload identity to fetch the exact secret version (or HSM/MAC handle).
4. Secret Manager/KMS audits material retrieval, version/actor/outcome.
5. HMAC engine applies the secret to canonical bytes; avoid logs/heap dumps.
6. Cache TTL per policy with emergency invalidation upon revocation.
7. Never search another tenant's secret when lookup finds nothing.

**The Secret Manager caller is the verifier workload**, not the HTTP-claimed client. An attacker can claim client B and cause the verifier to attempt looking up candidate B; do not attribute the material-read event to B as the actor before the MAC is verified.

## 5. HMAC canonical requests must bind the right client

A per-client secret system can still fail if sender and receiver **sign/interpret different components**, or if key selectors are not bound to the request.

### 5.1. Educational contract `hmac-multiclient-v1`

This lesson uses a **custom** contract and makes no claim of RFC 9421 compatibility. The canonical request has **11 lines**:

| Line | Value | Rule |
|---|---|---|
| 1 | Contract version | Literal `hmac-multiclient-v1` |
| 2 | Audience | Literal `orders-api-production`, server-controlled |
| 3 | HTTP method | `POST` |
| 4 | Raw request target | `/v1/orders?mode=commit` |
| 5 | Content-Type | Canonical `application/json` |
| 6 | Client ID | Claimed ID, bound to the key record |
| 7 | Key ID | Claimed key selector, signed |
| 8 | Timestamp | Canonical Unix epoch seconds |
| 9 | Nonce | 16 random bytes / Base64URL no padding |
| 10 | Client request ID | 16 random bytes / Base64URL no padding |
| 11 | Body digest | SHA-256 of the **exact raw request body**, lowercase hex |

Join with **LF (`\n`)**, no trailing LF, UTF-8 encode, then:

\[
\text{tag}=\operatorname{HMAC\text{-}SHA256}
  (\text{secret of exact client/key},\, \text{canonicalBytes}).
\]

The full HMAC-SHA-256 tag is **32 bytes**, encoded as **43-character** unpadded Base64URL. The signature goes in the `signature` auth-param of a custom `Authorization` header; do not include the **raw `Authorization` containing the signature** in the canonical bytes to avoid self-reference. Timestamp and nonce must be inside the signed message.

### 5.2. Two clients calling the same endpoint

Client A:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Request-Id: dRGla0slwS-KGNO1VKGbyw
Authorization: HMAC-SHA256 client_id="merchant-a", key_id="a-v1", signature="<tag-A>"

{"orderId":"A-123","amount":150000}
~~~

Client B:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Request-Id: 5nlDi9JUnI0xxnGhWtM0UA
Authorization: HMAC-SHA256 client_id="merchant-b", key_id="b-v1", signature="<tag-B>"

{"orderId":"B-999","amount":150000}
~~~

**Two clients may happen to use the same nonce text** and timestamp because nonce uniqueness is **scoped per authenticated client**. Yet the HMAC tags differ because **the secrets differ, the client/key IDs differ, and the raw bodies differ**.

Canonical text for A:

~~~text
hmac-multiclient-v1
orders-api-production
POST
/v1/orders?mode=commit
application/json
merchant-a
a-v1
1795824000
b75sZVQmhTBcfnX-bNbGqw
dRGla0slwS-KGNO1VKGbyw
<sha256-lowercase-hex-of-A-body>
~~~

`<tag-A>` and the final digest are **placeholders**; at runtime, generate real byte arrays and MACs. The illustrative timestamp is not assumed to fall within the active window on the date you read this lesson.

### 5.3. Custom Authorization grammar (lesson-specific)

~~~text
Authorization: HMAC-SHA256 client_id="<id>", key_id="<id>", signature="<tag>"
~~~

v1 rules:

- **Exactly one** `Authorization` occurrence; the HTTP adapter rejects duplicates before taking a value.
- Exactly three params in order, no duplicate params, no `algorithm=none`, and no unknown params.
- Scheme and param **names** are case-insensitive; client/key ID **values** are case-sensitive.
- Client/key IDs allow only `[A-Za-z0-9_-]{1,64}`.
- Signature is **43 unpadded Base64URL characters**, decoding to **exactly 32 bytes**, with canonical round-trip.
- Nonce and request ID are **22 unpadded Base64URL characters**, decoding to **16 bytes**.
- Do not arbitrarily trim/normalize/percent-decode signed values outside the contract.
- Do not substitute `Proxy-Authorization` for `Authorization`; they are distinct HTTP fields.
- The contract **does not** allow clients to negotiate HMAC-SHA1/none/truncated tags.

In general HTTP authentication, auth-param grammar is more flexible than the v1 subset; this lesson's parser is **intentionally strict**. Applying it to a real API requires matching the published wire format. `Authorization` is only a credential-carrying field; it **does not grant business authorization on its own**.

## 6. Replay protection and idempotency per client

### 6.1. Nonce namespace must use the authenticated client

A nonce should not be checked as a single global value if each client requires **its own nonce space**. If A uses `nonce=N`, B can still validly use the same N:

~~~text
NonceScope(
  trustedAudience,
  authenticatedClientId,
  canonicalNonce
)
~~~

**Do not** take raw `X-Client-Id` from the Internet as a trusted namespace before MAC verification. Correct order:

1. Parse claimed client/key IDs.
2. Look up the key in the trusted store and check key policy.
3. Verify the HMAC tag.
4. Read the authenticated client ID from the **exact key record**.
5. Atomically reserve `(audience, authenticatedClientId, nonce)`.
6. If the nonce already exists, reject as replay; if new, pass anti-replay.

An attacker who does not know A's secret **must not be able to occupy A's nonce** with forged requests because nonce reservation occurs **only after a valid MAC**.

### 6.2. Key rotation must not reset nonce protection

Suppose client A has old key `A-old` and new key `A-new`. If the nonce scope includes the key ID, the same nonce N could be replayed under the new key and treated as unused. This lesson's contract **omits the key ID from the nonce scope** so nonce uniqueness holds per client **across key rotation**. The key ID must still remain in the HMAC canonical bytes and key lookup.

### 6.3. Timestamp window, TTL, and atomic store

Illustrative policy:

~~~text
timestamp = canonical Unix epoch seconds
freshness = now - 300 <= timestamp <= now + 300
nonce = 16 CSPRNG bytes; unpadded Base64URL, 22 chars
nonce storage scope = (audience, authenticatedClient, nonce)
nonce TTL example = 660 seconds
reservation = atomic insert-if-absent (e.g. Redis SET key 1 NX EX 660)
~~~

A ±300s window means **a signed timestamp can be valid over a 600-second span** from earliest to latest. If the TTL were only 300 seconds from an early reservation, the record could expire while the timestamp is still fresh. Using 660 seconds as an example with operational margin, or computing TTL from remaining validity, must be carefully analyzed.

Redis `EX 660` is in **seconds**; `PX 660` is in **milliseconds** and is not equivalent. If a required nonce store is unavailable, fail closed. `ConcurrentHashMap` is only atomic within a single JVM and does not solve multi-instance or failover cases.

### 6.4. Idempotency differs from nonce and must also be scoped

For a payment/order creation POST, a legitimate retry carries a **new timestamp/nonce/request ID/signature** while keeping a **stable idempotency key for the same logical operation**. Operation dedup scope is typically:

~~~text
IdempotencyScope(
  serviceAudience,
  authenticatedClientId,
  idempotencyKey
)
~~~

Clients A and B may share the same idempotency key text without blocking each other. Fingerprinting method/raw target/content-type/body rejects reusing the same key for a different intent. **Do not include nonce/timestamp/attempt request ID/key ID in the idempotency scope** under this contract: retries and rotation must preserve operation identity. Idempotency does not replace HMAC, nonces, or business authorization.

## 7. Key rotation and credential revocation per client

### 7.1. Rotating A's secret without forcing B to stop

Example transition timeline:

~~~mermaid
sequenceDiagram
    participant O as Credential Manager
    participant A as Client A
    participant B as Client B
    participant K as Trusted Key Store
    participant V as Verifier
    O->>K: Create A-new (ACTIVE) with independent secret
    O->>K: A-old -> VERIFY_ONLY until deadline D
    O->>A: Secure delivery of A-new
    A->>V: Request signed by A-old before D
    V->>K: Lookup (audience,A,A-old)
    K-->>V: VERIFY_ONLY; verify permitted
    V-->>A: Authenticated if MAC/freshness/nonce pass
    A->>V: New request with A-new
    V->>K: Lookup (audience,A,A-new)
    K-->>V: ACTIVE
    V-->>A: Authenticated if all checks pass
    B->>V: Request with B-secret (unchanged)
    V-->>B: Independent client B continues
    O->>K: A-old -> REVOKED at/after D
~~~

When rotating one client, ensure:
- The new key has **independent secret material** and a different key ID/immutable version.
- Only the server governs `ACTIVE`/`VERIFY_ONLY`/`REVOKED` transitions.
- The receiver verifies the old key within a **bounded** overlap; the client should stop signing with the old key per schedule.
- The nonce store does not reset merely because the key ID changed.
- Logs record verified client/key ID and key state to identify clients that have not yet migrated.
- Clients B or C do not need to change secrets just because A rotates (absent a shared system incident).
- If secret A is leaked, revoke A immediately per incident policy; **do not** maintain a long overlap merely for convenience.

### 7.2. Key states and policy

| State | Meaning | Receiver |
|---|---|---|
| `ACTIVE` | Key currently permitted for use | Verify HMAC for matching requests |
| `VERIFY_ONLY` | Old key used during overlap | Verify **only until deadline**; no new issuance if client follows policy |
| `REVOKED` | Credential stripped of authority | Reject even if HMAC tag is mathematically valid |
| `EXPIRED` | Deadline has passed | Reject per effective state |
| `NOT_FOUND` | No key matching the tuple | Reject; do not fall back to another secret |

A client-signed request timestamp **cannot** resurrect a revoked key: policy uses **server time and trusted key record state**. If a replica holds a stale metadata cache, bounded propagation, invalidation, and a fail-safe policy are required. Secret caches and key-state caches **do not necessarily share the same TTL**.

### 7.3. Secret leak and blast radius

Suppose only KA is exposed:

1. Identify the affected `keyId`/versions of A.
2. Revoke the leaked key; reject new MACs signed with that key.
3. Issue a new secret to A via a secure channel.
4. Inspect A's authenticated events, nonce replays, unusual authorizations, and business ledger.
5. Do not conclude B is compromised merely because A is compromised; continue monitoring impact on the server/KMS.
6. If the **root store, verifier IAM, or provisioning system** is also compromised, re-evaluate all clients because the scope may extend beyond A.

Auditing **material reads** by the verifier workload differs from auditing **HMAC authentication** of A: an attacker can send a forged MAC and cause the verifier to read the candidate secret; that does not prove A sent a valid request.

## 8. Authentication and authorization in a multi-tenant system

### 8.1. HMAC proves possession of a secret, not permission to read data

Suppose client A sends a request with a valid MAC:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Authorization: HMAC-SHA256 client_id="merchant-a", key_id="a-v1", signature="<valid-A-tag>"
X-Nonce: <fresh-nonce>
X-Timestamp: <valid-time>
Content-Type: application/json

{"orderId":"belongs-to-merchant-b","amount":150000}
~~~

A valid HMAC signature for A **only proves the request corresponds to credential A**, not that A may modify B's order. Business authorization must look up the **order's owner from the trusted database**, compare against principal/tenant mappings, and check the `orders:commit` action.

~~~text
HTTP authn:
  request MAC matched for authenticatedClientId = merchant-a
  timestamp fresh, nonce unused
  -> Authentication PASS

Resource authorization:
  order.ownerClient = merchant-b
  actor = merchant-a
  action = orders:commit
  -> Authorization DENY
~~~

If the body includes a client-supplied `tenantId=merchant-b`, the server must not trust that field as proof that A belongs to tenant B. This risk is **BOLA/IDOR** (broken object-level authorization) and is not fixed by “signing the body is enough”. Since A knows secret A, A can sign any body it chooses.

### 8.2. Tenant mapping when one tenant has multiple applications

A single tenant may own clients `tenant-A-web` and `tenant-A-batch`. Authorization should rely on a **trusted mapping** `(authenticatedClientId → tenant/principal permissions)` together with resource ownership and action policy. Two clients in the same tenant may have different permissions:

| Authenticated principal | Tenant | Scope | Action |
|---|---|---|---|
| A-web | A | `orders:read` | Read only orders belonging to A |
| A-batch | A | `orders:commit` | Allowed to commit orders belonging to A |
| B-web | B | `orders:read` | Cannot read A's orders |

**Per-client HMAC secrets** solve verifying application identity; **authorization policy** solves permissions within the tenant.

### 8.3. Response codes without leaking client existence

| Case | Illustrative public API response | Internal audit |
|---|---|---|
| Missing/ambiguous Authorization header | 400 or 401 per contract | Header format failure |
| Unknown client/key ID | Generic 401 | `KEY_NOT_FOUND` / claimed selectors unverified |
| Bad HMAC tag | Generic 401 | `MAC_MISMATCH` |
| Timestamp outside window | Generic 401 | `TIMESTAMP_OUT_OF_WINDOW` |
| Nonce replay | Generic 401 | `REPLAY_NONCE` |
| Key revoked | Generic 401 | `KEY_REVOKED` |
| Authenticated A reads B's resource | 403 | `AUTHORIZATION_DENIED` |
| Shared nonce store unavailable | 503/fail closed per API | `NONCE_STORE_UNAVAILABLE` |

Do not return public messages like “client B exists but your secret is wrong”; such error differences can become a **key/client enumeration oracle**. Internal audits may classify details, yet must restrict read access and prevent log injection.

## 9. Java 17: multi-client signer/verifier with isolated secrets

The `MultiClientHmacDemo.java` example uses pure Java 17/JCA and simulates three credentials:

- `merchant-a/shared`: old secret A, `VERIFY_ONLY` during overlap.
- `merchant-a/a-new`: new secret A, `ACTIVE`.
- `merchant-b/shared`: separate secret B, `ACTIVE`.

Both clients **intentionally share the same key ID text `shared`** to demonstrate that lookup must never use key ID alone. All secrets are **32 independent CSPRNG bytes**. The demo illustrates:

1. Strict parsing of custom `Authorization` with client/key selectors and Base64URL HMAC tag.
2. Exact lookup of `KeyRef(audience, clientId, keyId)`; key records protect secrets with defensive copies in the example.
3. **11-line** canonical request with signed client ID, key ID, nonce, timestamp, request ID, and raw-body digest.
4. Full HMAC-SHA-256 computation, comparing raw 32-byte tags via `MessageDigest.isEqual`.
5. Checking key state and deadline using `Clock.fixed`; never skipping `REVOKED`.
6. Nonce scope `(audience, authenticatedClientId, nonce)`, reserved atomically **after valid MAC**.
7. Returning `Principal` from the **trusted key record**, not raw claims directly.
8. Tests for cross-client impersonation, key selector tampering, same nonce across clients, cross-key replay, stale time, wrong body, revocation, authorization, and a 12-thread race.

**Limitations:** This is a **single-JVM** learning model. `ConcurrentHashMap` does not replace a multi-node atomic Redis/database store; `Map<KeyRef, KeyRecord>` does not replace a Secret Manager/KMS, and there is no durable audit, real HTTP adapter, or end-to-end gateway testing. Only STEP 6 or an external test harness confirms the code actually compiles and behaves as expected.

### 9.1. Source code `MultiClientHmacDemo.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiClientHmacDemo {
    private static final String VERSION = "hmac-multiclient-v1";
    private static final String AUDIENCE = "orders-api-production";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    // Custom-v1 contract: exactly one Authorization; three params,
    // exact order and quoted values, unpadded Base64URL tag.
    private static final Pattern AUTH_PATTERN = Pattern.compile(
            "(?i:HMAC-SHA256) "
            + "(?i:client_id)=\"([A-Za-z0-9_-]{1,64})\", "
            + "(?i:key_id)=\"([A-Za-z0-9_-]{1,64})\", "
            + "(?i:signature)=\"([A-Za-z0-9_-]{43})\"");

    private MultiClientHmacDemo() {}

    public record KeyRef(
            String audience, String clientId, String keyId) {}

    public enum KeyState {
        ACTIVE, VERIFY_ONLY, REVOKED
    }

    // A credential must be bound to its owner and audience.
    // Defensive copy prevents caller mutation after provisioning.
    public record KeyRecord(
            KeyRef ref,
            KeyState state,
            long verifyOnlyUntilEpochSeconds,
            byte[] secret) {
        public KeyRecord {
            if (ref == null || state == null || secret == null
                    || secret.length != 32) {
                throw new IllegalArgumentException(
                        "Demo needs valid 32-byte independent key");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String timestamp,
            String nonce,
            String requestId,
            byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body bytes");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record Credential(
            String claimedClientId,
            String claimedKeyId,
            String signature) {}

    public record Principal(
            String clientId,
            String audience,
            String verifiedKeyId) {}

    public record NonceScope(
            String audience,
            String authenticatedClientId,
            String nonce) {}

    public enum Decision {
        AUTHENTICATED,
        AUTHN_REJECTED,
        KEY_REVOKED,
        KEY_EXPIRED,
        TIMESTAMP_REJECTED,
        REPLAY_REJECTED,
        NONCE_STORE_ERROR
    }

    public record AuthResult(
            Decision decision,
            Principal principal) {}

    // DEMO ONLY: atomic within one JVM, not shared across replicas.
    public static final class NonceStore {
        private final ConcurrentHashMap<NonceScope, Long> used =
                new ConcurrentHashMap<>();

        public boolean reserve(
                NonceScope scope,
                long nowSeconds,
                long ttlSeconds) {
            AtomicBoolean first = new AtomicBoolean(false);
            used.compute(scope, (key, priorExpiry) -> {
                if (priorExpiry != null && priorExpiry > nowSeconds) {
                    return priorExpiry;
                }
                first.set(true);
                return Math.addExact(nowSeconds, ttlSeconds);
            });
            return first.get();
        }
    }

    public static String freshRandomId(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    // Nonce and requestId share encoding but serve DIFFERENT roles.
    private static String strictRandomId(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Expected 16-byte Base64URL no-pad ID");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException failure) {
            throw new IllegalArgumentException(
                    "Invalid Base64URL", failure);
        }
        if (decoded.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(decoded).equals(value)) {
            throw new IllegalArgumentException(
                    "Non-canonical signed identifier");
        }
        return value;
    }

    private static String strictSelector(String text) {
        if (text == null
                || !text.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid client/key selector");
        }
        return text;
    }

    private static String canonicalContentType(String input) {
        if (input == null || input.length() > 128
                || input.chars().anyMatch(
                    c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String type = input.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(type)) {
            throw new IllegalArgumentException(
                    "Unsupported Content-Type");
        }
        return type;
    }

    private static long parseTimestamp(String text) {
        if (text == null
                || !text.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Unix timestamp must use seconds");
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException("Timestamp overflow", overflow);
        }
    }

    private static boolean freshTimestamp(
            String timestamp, long nowSeconds) {
        try {
            long delta = Math.subtractExact(
                    parseTimestamp(timestamp), nowSeconds);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return false;
        }
    }

    public static Credential parseAuthorization(
            List<String> authorizationValues) {
        if (authorizationValues == null
                || authorizationValues.size() != 1) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization field required");
        }
        String fieldValue = authorizationValues.get(0);
        if (fieldValue == null || fieldValue.length() > 300) {
            throw new IllegalArgumentException(
                    "Authorization header too large");
        }
        Matcher match = AUTH_PATTERN.matcher(fieldValue);
        if (!match.matches()) {
            throw new IllegalArgumentException(
                    "Wrong Authorization HMAC-v1 grammar");
        }
        return new Credential(
                match.group(1), match.group(2), match.group(3));
    }

    private static byte[] decodeTagStrict(String signature) {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Expected full 32-byte HMAC tag encoding");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException failure) {
            throw new IllegalArgumentException(
                    "Malformed signature Base64URL", failure);
        }
        if (raw.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(raw).equals(signature)) {
            throw new IllegalArgumentException(
                    "Invalid/non-canonical HMAC tag");
        }
        return raw;
    }

    public static byte[] canonicalBytes(
            Request request, String clientId, String keyId)
            throws GeneralSecurityException {
        if (request == null
                || !"POST".equals(request.method())) {
            throw new IllegalArgumentException("Only POST supported");
        }
        if (request.rawTarget() == null
                || !request.rawTarget().matches(
                    "/v1/orders\\?mode=(?:commit|preview)")) {
            throw new IllegalArgumentException("Unsupported raw URI");
        }

        String type = canonicalContentType(request.contentType());
        String client = strictSelector(clientId);
        String key = strictSelector(keyId);
        String timestamp = request.timestamp();
        parseTimestamp(timestamp);
        String nonce = strictRandomId(request.nonce());
        String requestId = strictRandomId(request.requestId());

        byte[] body = request.rawBody();
        if (body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        // Exactly 11 lines, UTF-8, LF separators, NO final LF.
        String canonical = String.join("\n",
                VERSION,
                AUDIENCE,
                request.method(),
                request.rawTarget(),
                type,
                client,
                key,
                timestamp,
                nonce,
                requestId,
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeHmac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0
                || canonical == null) {
            throw new IllegalArgumentException("Invalid HMAC input");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonical);
    }

    // Test helper representing CLIENT signer; must NOT be used to
    // auto-fallback or try every secret in the server verifier.
    public static String sign(Request request, KeyRecord clientCredential)
            throws GeneralSecurityException {
        KeyRef ref = clientCredential.ref();
        if (!AUDIENCE.equals(ref.audience())) {
            throw new IllegalArgumentException("Wrong signing audience");
        }
        byte[] tag = computeHmac(
                clientCredential.secret(),
                canonicalBytes(request, ref.clientId(), ref.keyId()));
        String encoded = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
        return "HMAC-SHA256 client_id=\""
                + ref.clientId() + "\", key_id=\""
                + ref.keyId() + "\", signature=\""
                + encoded + "\"";
    }

    private static boolean keyAllowsVerification(
            KeyRecord record, long nowSeconds) {
        if (record == null || record.ref() == null
                || !AUDIENCE.equals(record.ref().audience())) {
            return false;
        }
        return record.state() == KeyState.ACTIVE
                || (record.state() == KeyState.VERIFY_ONLY
                    && nowSeconds <=
                            record.verifyOnlyUntilEpochSeconds());
    }

    // Return authenticated principal ONLY after MAC + time + nonce.
    // HTTP adapter already rejected duplicate headers, bad framing/content
    // coding, and preserved exact raw target/body per signing contract.
    public static AuthResult authenticate(
            Request request,
            List<String> authorizationValues,
            Map<KeyRef, KeyRecord> trustedKeys,
            NonceStore nonceStore,
            Clock clock) {
        if (trustedKeys == null || nonceStore == null
                || clock == null) {
            throw new IllegalArgumentException(
                    "Missing server security dependencies");
        }
        if (request == null) {
            return new AuthResult(
                    Decision.AUTHN_REJECTED, null);
        }

        final Credential claim;
        try {
            claim = parseAuthorization(authorizationValues);
        } catch (IllegalArgumentException malformed) {
            return new AuthResult(
                    Decision.AUTHN_REJECTED, null);
        }

        // The claim is NOT the authenticated identity yet.
        KeyRef lookup = new KeyRef(
                AUDIENCE, claim.claimedClientId(),
                claim.claimedKeyId());
        KeyRecord record = trustedKeys.get(lookup);
        if (record == null || !lookup.equals(record.ref())) {
            return new AuthResult(
                    Decision.AUTHN_REJECTED, null);
        }

        long now = clock.instant().getEpochSecond();
        if (record.state() == KeyState.REVOKED) {
            return new AuthResult(
                    Decision.KEY_REVOKED, null);
        }
        if (!keyAllowsVerification(record, now)) {
            return new AuthResult(
                    Decision.KEY_EXPIRED, null);
        }

        try {
            byte[] suppliedTag = decodeTagStrict(claim.signature());
            byte[] expectedTag = computeHmac(
                    record.secret(),
                    canonicalBytes(request,
                            claim.claimedClientId(),
                            claim.claimedKeyId()));
            if (!MessageDigest.isEqual(
                    expectedTag, suppliedTag)) {
                return new AuthResult(
                        Decision.AUTHN_REJECTED, null);
            }
        } catch (IllegalArgumentException
                 | GeneralSecurityException invalid) {
            return new AuthResult(
                    Decision.AUTHN_REJECTED, null);
        }

        // Do not act on client claims without a valid MAC.
        if (!freshTimestamp(request.timestamp(), now)) {
            return new AuthResult(
                    Decision.TIMESTAMP_REJECTED, null);
        }

        NonceScope scope = new NonceScope(
                record.ref().audience(),
                record.ref().clientId(),
                request.nonce());
        final boolean reserved;
        try {
            reserved = nonceStore.reserve(
                    scope, now, NONCE_TTL_SECONDS);
        } catch (RuntimeException unavailable) {
            return new AuthResult(
                    Decision.NONCE_STORE_ERROR, null);
        }
        if (!reserved) {
            return new AuthResult(
                    Decision.REPLAY_REJECTED, null);
        }

        return new AuthResult(
                Decision.AUTHENTICATED,
                new Principal(
                        record.ref().clientId(),
                        record.ref().audience(),
                        record.ref().keyId()));
    }

    // Demo business authorization. Owner comes from DB/server,
    // not from an untrusted JSON tenant field.
    public static boolean mayCommitOrder(
            Principal principal,
            String orderOwnerFromTrustedDb) {
        return principal != null
                && principal.clientId().equals(
                        orderOwnerFromTrustedDb);
    }

    private static Request request(
            long now, String nonce, String requestId, byte[] body) {
        return new Request(
                "POST", "/v1/orders?mode=commit",
                "application/json", Long.toString(now),
                nonce, requestId, body);
    }

    private static void require(boolean value, String label) {
        if (!value) throw new AssertionError(label);
    }

    private static void testKnownAnswer() throws Exception {
        // RFC 4231 HMAC-SHA-256 Test Case 1.
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0B);
        byte[] msg = "Hi There"
                .getBytes(StandardCharsets.US_ASCII);
        String expected =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        require(
                HexFormat.of().formatHex(
                    computeHmac(key, msg)).equals(expected),
                "RFC 4231 known-answer HMAC");
    }

    // Using secret B, forge a key record for A in TEST,
    // while server looks up real secret A => MAC mismatch.
    private static KeyRecord fakeSigner(
            KeyRef claimedA, byte[] secretOfB) {
        return new KeyRecord(
                claimedA, KeyState.ACTIVE, 0L, secretOfB);
    }

    private static void concurrencyTest(
            KeyRecord key, Map<KeyRef, KeyRecord> keys,
            Clock clock, SecureRandom random) throws Exception {
        final int attempts = 12;
        long now = clock.instant().getEpochSecond();
        byte[] body = "{\"orderId\":\"same-op\",\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        Request r = request(
                now, freshRandomId(random),
                freshRandomId(random), body);
        String signature = sign(r, key);
        NonceStore sharedNonceStore = new NonceStore();

        ExecutorService pool =
                Executors.newFixedThreadPool(attempts);
        CountDownLatch ready = new CountDownLatch(attempts);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<AuthResult>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < attempts; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return authenticate(
                            r, List.of(signature),
                            keys, sharedNonceStore, clock);
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "Workers must become ready");
            start.countDown();

            int accepted = 0, replays = 0;
            for (Future<AuthResult> future : futures) {
                Decision decision = future.get().decision();
                if (decision == Decision.AUTHENTICATED) accepted++;
                if (decision == Decision.REPLAY_REJECTED) replays++;
            }
            require(accepted == 1,
                    "Only one identical nonce may be reserved");
            require(replays == attempts - 1,
                    "Every other identical request rejected");
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        testKnownAnswer();

        SecureRandom rng = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        byte[] secretAOld = new byte[32];
        byte[] secretANew = new byte[32];
        byte[] secretB = new byte[32];
        rng.nextBytes(secretAOld);
        rng.nextBytes(secretANew);
        rng.nextBytes(secretB);

        // Same keyId text "shared" across TWO clients.
        KeyRef aOldRef = new KeyRef(
                AUDIENCE, "merchant-a", "shared");
        KeyRef aNewRef = new KeyRef(
                AUDIENCE, "merchant-a", "a-new");
        KeyRef bRef = new KeyRef(
                AUDIENCE, "merchant-b", "shared");

        KeyRecord aOld = new KeyRecord(
                aOldRef, KeyState.VERIFY_ONLY,
                now + 120L, secretAOld);
        KeyRecord aNew = new KeyRecord(
                aNewRef, KeyState.ACTIVE,
                0L, secretANew);
        KeyRecord b = new KeyRecord(
                bRef, KeyState.ACTIVE,
                0L, secretB);
        Map<KeyRef, KeyRecord> keys = new HashMap<>();
        keys.put(aOldRef, aOld);
        keys.put(aNewRef, aNew);
        keys.put(bRef, b);

        // Different per-client secrets even with the same keyId text.
        require(!Arrays.equals(
                aOld.secret(), b.secret()),
                "Clients must not share key material");

        NonceStore nonces = new NonceStore();
        byte[] bodyA = "{\"orderId\":\"A-123\",\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);

        // First authenticated request from A, old key still VERIFY_ONLY.
        String sameNonce = freshRandomId(rng);
        Request firstA = request(
                now, sameNonce, freshRandomId(rng), bodyA);
        String headerA = sign(firstA, aOld);
        AuthResult acceptedA = authenticate(
                firstA, List.of(headerA), keys, nonces, clock);
        require(acceptedA.decision() == Decision.AUTHENTICATED,
                "Client A old key must verify inside overlap");
        require("merchant-a".equals(
                acceptedA.principal().clientId()),
                "Principal comes from trusted A key record");

        // Replay original HTTP request is denied.
        require(authenticate(
                firstA, List.of(headerA), keys, nonces, clock)
                .decision() == Decision.REPLAY_REJECTED,
                "Exact replay must fail");

        // Rotation: new A key, same nonce -> STILL replay.
        String rotatedHeader = sign(firstA, aNew);
        require(authenticate(
                firstA, List.of(rotatedHeader),
                keys, nonces, clock).decision()
                == Decision.REPLAY_REJECTED,
                "Key rotation must not reset nonce namespace");

        // B can independently use the SAME nonce under B secret.
        String headerB = sign(firstA, b);
        AuthResult acceptedB = authenticate(
                firstA, List.of(headerB), keys, nonces, clock);
        require(acceptedB.decision() == Decision.AUTHENTICATED,
                "Different client namespace permits same nonce");
        require("merchant-b".equals(
                acceptedB.principal().clientId()),
                "Verified B principal");
        require(!mayCommitOrder(
                acceptedB.principal(), "merchant-a"),
                "Authenticated B cannot commit order owned by A");

        // Change clientId in A Authorization to B while keeping A tag:
        // Both records use keyId "shared" but secrets differ.
        String identityTampered = headerA.replace(
                "client_id=\"merchant-a\"",
                "client_id=\"merchant-b\"");
        Request freshForForgery = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        String validForFreshA = sign(freshForForgery, aOld);
        String tamperedFreshIdentity = validForFreshA.replace(
                "client_id=\"merchant-a\"",
                "client_id=\"merchant-b\"");
        require(authenticate(
                freshForForgery, List.of(tamperedFreshIdentity),
                keys, nonces, clock).decision()
                == Decision.AUTHN_REJECTED,
                "A MAC cannot authenticate B");
        require(identityTampered.contains(
                "client_id=\"merchant-b\""),
                "Identity tampering setup");

        // B knows only secret B and CANNOT sign as A.
        KeyRecord fakeAWithBSecret =
                fakeSigner(aOldRef, secretB);
        Request fakeRequest = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        String forgedAsA = sign(
                fakeRequest, fakeAWithBSecret);
        require(authenticate(
                fakeRequest, List.of(forgedAsA),
                keys, nonces, clock).decision()
                == Decision.AUTHN_REJECTED,
                "B secret cannot impersonate A");

        // A authentic request with the same nonce as forgery is
        // still allowed: failed MAC must not poison the nonce.
        require(authenticate(
                fakeRequest, List.of(sign(fakeRequest, aOld)),
                keys, nonces, clock).decision()
                == Decision.AUTHENTICATED,
                "Forged request does not reserve A nonce");

        // Tamper key selector from A-old to A-new without re-signing.
        Request keyTamperRequest = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        String oldSigned = sign(keyTamperRequest, aOld);
        String swappedKey = oldSigned.replace(
                "key_id=\"shared\"",
                "key_id=\"a-new\"");
        require(authenticate(
                keyTamperRequest, List.of(swappedKey),
                keys, nonces, clock).decision()
                == Decision.AUTHN_REJECTED,
                "Key selector must be signed");

        // Change raw body after signature creation -> MAC mismatch.
        Request correct = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        String valid = sign(correct, aNew);
        Request modifiedBody = new Request(
                correct.method(), correct.rawTarget(),
                correct.contentType(), correct.timestamp(),
                correct.nonce(), correct.requestId(),
                "{\"orderId\":\"A-123\",\"amount\":900000}"
                    .getBytes(StandardCharsets.UTF_8));
        require(authenticate(
                modifiedBody, List.of(valid),
                keys, nonces, clock).decision()
                == Decision.AUTHN_REJECTED,
                "Body tampering must invalidate MAC");
        require(authenticate(
                correct, List.of(valid),
                keys, nonces, clock).decision()
                == Decision.AUTHENTICATED,
                "Failed MAC must not reserve nonce");

        // Client A tries to use B credential selector but A secret.
        Request wrongOwner = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        KeyRecord claimBWithASecret = fakeSigner(
                bRef, secretAOld);
        require(authenticate(
                wrongOwner, List.of(sign(wrongOwner,
                        claimBWithASecret)),
                keys, nonces, clock).decision()
                == Decision.AUTHN_REJECTED,
                "A secret cannot authenticate B even with same keyId");

        // Key explicitly revoked, despite signer knowing old bytes.
        KeyRef revokedRef = new KeyRef(
                AUDIENCE, "merchant-b", "b-revoked");
        KeyRecord revoked = new KeyRecord(
                revokedRef, KeyState.REVOKED,
                0L, secretB);
        keys.put(revokedRef, revoked);
        Request revokedRequest = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        require(authenticate(
                revokedRequest, List.of(sign(revokedRequest, revoked)),
                keys, nonces, clock).decision()
                == Decision.KEY_REVOKED,
                "Revoked key may not verify");

        // Expired VERIFY_ONLY A old key.
        keys.put(aOldRef, new KeyRecord(
                aOldRef, KeyState.VERIFY_ONLY,
                now - 1L, secretAOld));
        Request expired = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        require(authenticate(
                expired, List.of(sign(expired, aOld)),
                keys, nonces, clock).decision()
                == Decision.KEY_EXPIRED,
                "Verify-only deadline enforced");

        // Stale timestamp is rejected even with a correct MAC.
        Request stale = request(
                now - 301L, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        require(authenticate(
                stale, List.of(sign(stale, aNew)),
                keys, nonces, clock).decision()
                == Decision.TIMESTAMP_REJECTED,
                "Timestamp freshness enforced");

        // Reject duplicate Authorization fields; do not pick first.
        Request duplicateRequest = request(
                now, freshRandomId(rng),
                freshRandomId(rng), bodyA);
        String oneHeader = sign(duplicateRequest, aNew);
        require(authenticate(
                duplicateRequest, List.of(oneHeader, oneHeader),
                keys, nonces, clock).decision()
                == Decision.AUTHN_REJECTED,
                "Duplicate Authorization rejected");

        // Concurrency: 12 identical signed requests, same client/nonce.
        concurrencyTest(aNew, keys, clock, rng);

        // Best-effort cleanup for demo's original byte[] copies.
        Arrays.fill(secretAOld, (byte) 0);
        Arrays.fill(secretANew, (byte) 0);
        Arrays.fill(secretB, (byte) 0);
        System.out.println("PASS multi-client independent-secret HMAC tests");
    }
}
~~~

### 9.2. How to run

Save the code to `MultiClientHmacDemo.java` and use JDK 17 or newer:

~~~bash
javac MultiClientHmacDemo.java
java MultiClientHmacDemo
~~~

**Expected** output:

~~~text
PASS multi-client independent-secret HMAC tests
~~~

This is an **educational example**: in STEP 4, `javac`/`java` and runtime tests were not executed. The PASS statements in the example are **expected assertions when run**, not an execution report.

### 9.3. Purpose of each test

| Test | What it proves |
|---|---|
| HMAC RFC 4231 known-answer | JCA primitive outputs match an independent vector |
| A and B share text `keyId=shared` | Lookup must bind `(audience, clientId, keyId)` |
| A uses valid old key VERIFY_ONLY | Rotation overlap applies only to A |
| A request resent verbatim | Nonce replay is rejected |
| A switches to new key yet keeps nonce | Cannot bypass replay via rotation |
| B uses same nonce text as A, signed with B secret | Per-client nonce scopes are isolated |
| Change `client_id=A` to B while keeping tag A | Cannot impersonate B |
| B uses secret B to forge credential claiming A | MAC mismatches trusted secret A |
| Forged MAC arrives before real A request | No nonce poisoning |
| Change A key ID from old to new without re-signing | Selector is bound into MAC |
| Change body amount after signing | MAC fails; nonce not reserved |
| A uses own secret to claim B credential | Server does not accept |
| B key is `REVOKED` | Key policy rejects despite knowing bytes |
| A `VERIFY_ONLY` key expired | No longer accepts requests |
| Timestamp `now - 301` | Blocks overly old request |
| Two `Authorization` fields | Reject, no first/last wins |
| 12 threads replay same nonce | Only one `AUTHENTICATED` within the JVM |

### 9.4. Where the demo does not replace production

- `HashMap` and `KeyRecord.secret()` hold bytes in RAM; production uses Secret Manager/KMS/key handles, workload IAM, material access audits, and lifecycles.
- `NonceStore` is atomic only within one JVM and lacks background cleanup; multi-region requires a shared store with proper consistency/TTL.
- The demo lacks Redis, transactional idempotency, a persistent business ledger, or an HTTP gateway implementation.
- HMAC integrity **is not** TLS confidentiality; always protect transport and storage.
- `SecretKeySpec`/JCA providers may copy secrets; `Arrays.fill` on one `byte[]` **does not guarantee** zeroing every copy in the JVM.
- The parser accepts a custom Authorization subset; real HTTP adapters must validate message framing, field multiplicity, signed headers, raw target, and body encoding.
- `MessageDigest.isEqual` covers comparing the HMAC tag; the full pipeline does not automatically become constant-time.
- Key states from a `Map` can become stale when distributed; revocation propagation and fail-safe policy are required.
- Tests sharing `sign` and `authenticate` helpers may share the same canonicalization bug. `RFC 4231` test vectors, cross-language golden canonical fixtures, and integration tests are needed.

## 10. Mandatory test matrix for the per-client secret model

For a multi-client endpoint, checking “valid MAC returns 200” is not enough. The test suite must prove **tenant isolation**, **correct key lookup**, **replay namespacing**, and **authorization** do not break when a client intentionally manipulates another client's identifiers.

### 10.1. Testing identity, key selection, and secret independence

| Case | Available key records | Request/attacker | Expected |
|---|---|---|---|
| A1 | A/keyA/KA | A claims A/keyA and signs KA | Authentication passes if fresh |
| A2 | B/keyB/KB | B claims B/keyB and signs KB | Authentication passes if fresh |
| A3 | A/keyA/KA, B/keyB/KB | A claims B/keyB yet signs KA | **MAC fail** |
| A4 | A/keyA/KA, B/keyB/KB | B claims A/keyA yet signs KB | **MAC fail** |
| A5 | A/`shared`/KA, B/`shared`/KB | A claims B/`shared`, keeps tag A | **MAC fail**, despite identical key ID text |
| A6 | A/`shared`/KA, B/`shared`/KB | B sends valid B/`shared`/KB | Passes in B's namespace |
| A7 | A/keyA/KA | A claims A/unknown, tag KA | **Lookup reject**, no fallback |
| A8 | A/keyA/KA | A changes keyA → keyA2 after signing | **MAC fail** or lookup reject |
| A9 | A/keyA/KA | A changes client A → client B after signing | **MAC fail** or lookup reject |
| A10 | A/keyA/KA | Change audience production → staging | Staging does not use production secret |
| A11 | A-old/KAold VERIFY_ONLY | A signs KAold before deadline | Verifiable if MAC/nonce/time pass |
| A12 | A-old/KAold VERIFY_ONLY | A signs KAold after deadline | **KEY_EXPIRED** |
| A13 | A-old/KAold REVOKED | A signs KAold while key revoked | **KEY_REVOKED**, even with valid MAC |
| A14 | B/keyB/KB | A sends secret A via Authorization to “select” secret | Reject: never accept plaintext secret in request |
| A15 | A/keyA/KA | A sends `alg=none` or HMAC-SHA1 | Reject unsupported scheme/algorithm |
| A16 | A/keyA/KA | Truncated/padded/hex tag | Reject strict signature encoding |

The KA/KB values in tests are **fixture-only key material**; never put raw bytes into production logs. Scenarios A3 and A4 are especially important: **even when an attacker holds another client's secret**, the receiver must still use the **claimed target client's** secret to verify.

### 10.2. Nonce and retry tests in multi-client

| Client | Key | Nonce | HTTP attempt | Expected |
|---|---|---|---|---|
| A | a-old | N1 | First, valid MAC | Pass, reserve `(audience,A,N1)` |
| A | a-old | N1 | Exact replay | **REPLAY** |
| A | a-new | N1 | Re-sign with new key but reuse nonce | **REPLAY** |
| A | a-new | N2 | New attempt, new timestamp/signature | Pass if policy permits |
| B | b-key | N1 | B's first, own valid MAC | Pass because B's namespace is independent |
| B | b-key | N1 | B's replay | **REPLAY** |
| A | a-new | N3 | Forged MAC arrives before real MAC | Forged MAC **does not** reserve nonce |
| A | a-new | N3 | Real request arrives after forged MAC | Pass if still fresh |
| A | a-new | N4 | Two replicas receive concurrently | **One** reservation succeeds on distributed store |
| A | a-new | N5 | Nonce store down | Fail closed if anti-replay is mandatory |

**Distinction:** Identical nonce text between A and B does not imply two identical requests. Meanwhile, **one nonce N1** of A must not be reused under **A's own** new key ID if the uniqueness policy is per client.

### 10.3. Authorization tests with complex tenant mappings

Include at least these cases:

1. A-web and A-batch are two client applications of the same tenant A; both sign with **separate** secrets, yet have **different permissions**.
2. A-web with read scope can view orders belonging to tenant A, **cannot commit** without the scope.
3. A-batch with commit scope works on resources belonging to A.
4. B-web with a valid HMAC cannot view/modify orders belonging to A.
5. A sends a request body claiming `tenantId=B` while the DB confirms order owner B; **deny**.
6. Client ID alone is insufficient to infer tenant if the account–tenant relationship is revoked or transferred; use the trusted current mapping.
7. User delegation, if any, must be designed separately: an HMAC client credential does not automatically represent an end user.
8. Authorization is checked **after authentication** yet **before business side effects**, even if the idempotency key has already been seen.

### 10.4. Negative tests for format and canonicalization

| Input | Expected |
|---|---|
| Missing Authorization | Reject |
| Two Authorization fields (even with same value) | Reject at HTTP adapter |
| Duplicate `client_id`/`key_id`/`signature` auth-params | Reject |
| Client ID containing CR/LF, NUL, Unicode, or whitespace | Reject strict grammar |
| Key ID exceeding 64 characters | Reject before key lookup |
| 22-char Base64URL nonce with wrong pad bits | Reject canonical round-trip |
| 43-char signature that does not decode to a canonical 32-byte tag | Reject |
| Truncated/hex/standard-base64 signature | Reject |
| Millisecond timestamp under seconds contract | Reject freshness |
| Query reordered/percent-encoded outside contract | Reject or MAC mismatch per raw-target signing |
| JSON body with same semantics but different raw bytes | MAC computed on new bytes; old tag fails |
| Content-Type other than application/json | Reject |
| Proxy alters method or request target | MAC fail |
| HTTP/2 `:path` through gateway differs from HTTP/1.1 origin-form | Must define trusted canonical boundary, cross-protocol integration tests |

### 10.5. Durability, multi-region, and fault-injection tests

- Two verifier nodes process an exact replay concurrently: the **shared nonce store** ensures one winner, rather than each node having a separate `ConcurrentHashMap`.
- Verifier A already knows key A is revoked while verifier B still caches old ACTIVE metadata: test consistency/cutover SLA and unavailable-store policy.
- Secret Manager fails on key A: **do not** fall back to secret B or a default key to “save the request”.
- Production and staging audiences share the same client ID and key ID: records/secret versions must be **environment-isolated**, with no cross-environment signing.
- A client sends many requests with forged `clientId=other` to exhaust Secret Manager lookups: rate/resource budgets and auditing prevent cascading DoS.
- Payment retry across key rotation: authentication of both attempts may pass, yet business idempotency creates only **one** side effect within retention.
- Crash after business commit but before idempotency result: database transaction/outbox/reconciliation prevents duplicate creation; nonces alone do not solve this.
- Gateway translates HTTP/2 ↔ HTTP/1.1 or adds WAF rules: signed targets, signed fields, and raw bodies are still interpreted consistently.
- Attempting to use A's TLS connection pool to send credential B: **do not** infer client identity from IP, connection ID, or `Host` when the signing protocol requires an HMAC principal.
- Key theft incident: revoking only A succeeds; B continues working without leaking key B in audits/debug logs.
- KMS IAM policy change: the verifier cannot read B without permission; if a service identity must verify multiple clients, apply scoping, auditing, and controls over all that read capability.

## 11. Proxy/gateway: per-client consistency end to end

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant G as Gateway
    participant V as Verifier
    participant K as Trusted Key Store
    participant N as Shared Nonce Store
    participant X as Authorization / Business
    A->>G: HMAC(A secret, clientId=A, keyId=A-old)
    B->>G: HMAC(B secret, clientId=B, keyId=B-current)
    G->>G: Strip internal identity headers, validate multiplicity
    G->>V: Preserve signed raw method/target/headers/body
    V->>K: Lookup (audience,A,A-old)
    K-->>V: Secret A, state VERIFY_ONLY
    V->>V: Verify A full HMAC
    V->>N: Reserve nonce in scope A
    V->>X: Principal A if fresh
    V->>K: Lookup (audience,B,B-current)
    K-->>V: Secret B, state ACTIVE
    V->>V: Verify B full HMAC
    V->>N: Reserve nonce in scope B
    V->>X: Principal B if fresh
    X->>X: Authorize each action/resource separately
~~~

### 11.1. Why not trust `X-Client-Id` at the edge?

The `X-Client-Id` header (or `client_id` in Authorization) is a **selector claim**, needed to look up the candidate key. Before a valid HMAC, however, it is unverified. The gateway must not do:

~~~text
principal = request.header("X-Client-Id")
proxy.setHeader("X-Verified-Client", principal)
backend.authorize(principal)
~~~

If the gateway verifies the HMAC, it should emit trusted principal metadata **only after verification**, strip any internal headers a client might send, and transmit the result over a trusted channel (mTLS/service identity or signed internal context per design). The backend must still enforce authorization.

### 11.2. Rewrites that commonly break HMAC

| Gateway behavior | Impact | Remediation |
|---|---|---|
| Rewrite `/api/v1/orders` → `/v1/orders` | Sender/verifier sign different targets | Pin target at trust boundary or trusted original-target contract |
| Decode `%2F`, normalize `//`, resolve dot segments | Route and canonical path may diverge | Reject ambiguous paths or enforce one fixed canonical rule |
| Reorder/drop duplicate query params | Bytes/semantics may differ | Canonical query contract + golden fixtures |
| Re-serialize JSON, decompress/recompress body | Raw body SHA-256 differs | Verify over agreed raw bytes |
| Add/replace signed `X-Request-Id` | HMAC fails | Generate a separate server-side edgeRequestId |
| Remove `Authorization` | Credential lost | Reject; configure trusted header forwarding |
| Forward duplicate `Authorization` | First/last parsers differ | Reject duplicates before verification |
| Lowercase HTTP **field names** | HTTP field names are case-insensitive | Map names per contract; never alter signed values |
| Lowercase client/key **values** | Identity/key lookup changes | Do not normalize values |
| Cache 401/200 before authentication | Client may receive another tenant's response | Never bypass HMAC/authz or mis-scope cache policy |
| Inject `X-Verified-Client` from Internet | Spoofed verified principal | Strip and use trusted backend channel |

### 11.3. Audience and multi-service protection

If the same client has access to multiple APIs, **do not use A-production's secret for A-staging** or leave service context ambiguous. Audience must be determined by trusted gateway/service config. In this lesson, the second line of the canonical request is `orders-api-production`. The sender signs that audience; key lookup stays strictly within that audience.

Putting the audience in the canonical text is insufficient if the receiver arbitrarily derives the audience from an untrusted `Host` and serves keys by that value. Route-to-audience mapping belongs in trusted server configuration.

## 12. Observability, auditing, and per-client incident response

### 12.1. What should be recorded in authentication audits?

An event may include:

~~~json
{
  "eventType": "HMAC_AUTHENTICATION",
  "schemaVersion": "hmac-auth-audit-v1",
  "serviceAudience": "orders-api-production",
  "edgeRequestId": "server-generated-attempt-0007",
  "outcome": "AUTHENTICATED",
  "claimedClientId": "merchant-a",
  "claimedKeyId": "a-v1",
  "verifiedClientId": "merchant-a",
  "verifiedKeyId": "a-v1",
  "verifiedKeyState": "ACTIVE",
  "canonicalVersion": "hmac-multiclient-v1",
  "nonceOutcome": "RESERVED"
}
~~~

In a `MAC_MISMATCH` event, **`verifiedClientId` and `verifiedKeyId` must be null** (or use a distinct `macVerifiedKeyId` field with accurate semantics): never mark client B as “verified” simply because attacker A claimed B. For replays, the MAC may be valid yet the attempt is rejected; never count `MAC_VERIFIED` as `AUTHENTICATED`.

### 12.2. Which logs must never contain secrets?

~~~text
DO NOT LOG:
  sharedSecret / SecretKeySpec raw bytes
  full received or expected HMAC
  raw Authorization field
  private API credentials / service tokens
  raw request body carrying PII/payment data
  raw nonce by default
  secret manager plaintext
  stack traces embedding credential values
~~~

A key ID may not be a secret, yet it can reveal inventory or rotation timelines. Restrict read access, pseudonymize if needed, and avoid using attacker-chosen raw clientId/keyId as unbounded-cardinality metric labels. Use a structured log serializer with escaping and reject CR/LF/NUL before writing.

### 12.3. Useful metrics

| Metric | Query/investigation |
|---|---|
| `auth_success_count{audience}` | Volume of authenticated requests |
| `auth_reject_count{reason}` | Replay, key revoked, MAC mismatch, malformed |
| `key_rotation_verify_only_usage` | Which clients still use old keys (based on **verified events**) |
| `nonce_store_latency/errors` | Is replay protection failing closed? |
| `key_lookup_latency/errors` | IAM/Secret Manager/rate anomalies |
| `secret_cache_hit_rate` | Cache pressure (never infer HMAC success from cache hits) |
| `authz_deny_count{resourceType}` | Broken access/permission misuse |
| `audit_delivery_lag` | Are security logs lost/delayed? |
| `gateway_canonical_mismatch_count` | Routing/body transformations causing 401 |
| `credential_revoke_propagation_lag` | Stale keys across multiple nodes |

Avoid metric labels keyed on **every claimed client ID/key ID** sent from the Internet. For per-customer drill-downs, use privileged dashboards over verified IDs or bounded aggregation. Audit storage should be append-only/durable per policy rather than treating print logs as reliable evidence.

### 12.4. When one client's secret is compromised

Short playbook:

1. Check leak indicators and credential versions of client A; preserve audits/traces and resource scope.
2. Revoke A's compromised credential; if needed, issue A a new secret over a trusted provisioning channel.
3. Verify current key state/revocation propagation across **all verifiers**, ensuring stale caches stop accepting.
4. Analyze A's authenticated attempts, timestamp/nonce patterns, operations, and authorization denials.
5. Reconcile business ledger/idempotency results to spot double charges or unauthorized actions.
6. Check whether the incident is confined to client/tenant A or affects the verifier/KMS master/workload identity — in which case more clients may need rotation.
7. Never post raw secrets into tickets or public errors; audit the key record/version, reason, and actions.
8. Test negative cases (A-old revoked) and positive cases (A-new/B-unchanged), confirming B suffers no unwarranted downtime.

Replay nonces **do not prevent an attacker holding secret A from making a new request as A**: the attacker can generate a fresh timestamp/nonce and a valid HMAC. You must revoke/rotate and review authorization/rate limiting.

## 13. Common mistakes in multi-client HMAC design

1. **One `GLOBAL_HMAC_SECRET` for all clients:** one client losing its secret can sign requests claiming any other client.
2. **Deriving secrets via `SHA256(clientId)`:** client IDs are predictable and lack secret entropy.
3. **Looking up secrets by `keyId` alone:** may pick a key from another tenant or audience.
4. **After lookup, trusting raw `X-Client-Id` as the principal:** key ID and claimed ID are only selectors prior to HMAC verification.
5. **Trying all secrets on a tag mismatch:** creates cross-tenant confusion, timing oracles, and DoS.
6. **Falling back to a default secret when a key is missing or KMS fails:** breaks isolation and defeats key revocation.
7. **Omitting client/key ID from the canonical request:** selectors can be altered outside the signed message.
8. **Omitting audience from signing:** requests can be misrouted across services/environments when routing is misconfigured.
9. **Relying on untrusted `Host` to choose audience/secret:** attackers can manipulate routing context.
10. **Giving a new key the same bytes as the old key:** rotation does not actually change key material.
11. **One tenant sharing one credential needlessly across multiple apps:** increases blast radius and loses per-app authorization.
12. **Storing secrets in git, logs, or URLs:** creates trivial exposure paths.
13. **Failing to distinguish key ID from Secret Manager record/version:** audits/rotation cannot explain history.
14. **Treating Base64 as secret encryption:** encoding does not protect key material.
15. **Skipping key-state checks when secrets are cached:** `REVOKED` keys continue to be accepted.
16. **Using a pre-revocation request timestamp as justification to allow a revoked key:** clients control timestamps.
17. **Unintentionally putting key ID into the nonce namespace:** rotation lets the same client reuse nonces.
18. **Using raw client ID in the nonce namespace before MAC verification:** attackers can occupy a real client's nonces.
19. **Using a local nonce store per node:** replays are accepted across multiple replicas.
20. **Setting nonce TTL shorter than the full timestamp acceptance interval:** replays can slip through after eviction.
21. **Using nonces instead of business idempotency:** clients must change nonces on retries, so nonces do not prevent duplicate side effects.
22. **Putting nonce/timestamp/key ID into idempotency scope:** every retry/rotation spawns a new business operation.
23. **Treating a valid MAC as permission to edit any order:** skipping resource/action authorization causes BOLA/IDOR.
24. **Trusting `X-Verified-Client` from the Internet:** bypasses the HMAC verifier entirely.
25. **Proxy silently rewriting signed path/query/body:** causes HMAC mismatches or router/verifier divergence.
26. **Allowing duplicate Authorization or signed headers:** WAF and backend may select different credentials.
27. **Letting clients pick weak algorithms or truncated tags:** causes algorithm confusion and weak MAC checks.
28. **Comparing HMAC tags by prefix or `String.equals`:** timing and partial-match pitfalls.
29. **Counting claimed clientId/keyId in logs as authenticated usage:** attackers can skew rotation reports.
30. **Forgetting server-side secret storage isolation:** a compromised verifier with access to all secrets breaks isolation even when clients hold separate keys.
31. **Assuming HMAC provides confidentiality or absolute non-repudiation:** HMAC does not encrypt content, and shared secrets are known by at least two parties.
32. **Confusing HTTP authn success with business commit:** side effects still require idempotency/transactions/ledgers.

## 14. Hands-on exercises

**Exercise 1 — Global secret:** A system has 1,000 clients sharing `GLOBAL_HMAC_SECRET`. Client A's key leaks. Describe how an attacker can impersonate B and plan a migration to per-client secrets without disrupting B or C.

**Exercise 2 — KeyRef:** A and B both declare `keyId=primary`. Design the primary key in the metadata store, key cache, and audit log so the verifier never picks the wrong KA/KB.

**Exercise 3 — Client claim:** An attacker sends `clientId=B` with a tag computed using KA. Why must the server never construct principal B solely from the client header? Which steps establish identity?

**Exercise 4 — Key selector binding:** A signs `clientId=A,keyId=A1`, and a proxy changes it to `keyId=A2`. If key A2 has a different secret and the key ID is in the canonical request, what happens?

**Exercise 5 — Random secrets:** Write `SecureRandom` code generating 32 bytes for A and 32 bytes for B. Why is `SHA256("client-A")` unsuitable as a shared secret?

**Exercise 6 — KMS:** The verifier workload needs to look up client secrets via Secret Manager. What policies distinguish viewing metadata, reading plaintext, rotating, revoking, and deleting? Why is the actor in a Secret Manager audit not automatically the authenticated HTTP client?

**Exercise 7 — Rotation:** A has A-old VERIFY_ONLY until D and A-new ACTIVE; B keeps B-key unchanged. Plan the key transition, verified-usage audit, and revocation of A-old with zero downtime for B.

**Exercise 8 — Nonce:** A already used nonce N. B happens to use N with its own KB and a valid MAC. If nonce policy is scoped per authenticated client, is B accepted? What if A re-signs with A-new using the same N?

**Exercise 9 — Forged nonce poisoning:** An attacker does not know KA, yet sends claimed A + nonce N + forged MAC. Why is reserving the nonce before HMAC verification a bug? Write a test proving a genuine request from A with N can still pass.

**Exercise 10 — Timestamp:** A sender uses Unix milliseconds when the contract requires seconds. Why might the tag still be mathematically valid while freshness rejects? How should clock skew be handled?

**Exercise 11 — HTTP/2 gateway:** A client signs `:path=/v1/orders?mode=commit`, and the gateway rewrites the path before the verifier. Propose a trusted boundary and golden fixtures so Java/Go/Node SDKs produce identical canonical bytes.

**Exercise 12 — Cross-tenant BOLA:** A has a valid HMAC and a request body referencing B's order. Write two separate decisions: authentication and authorization. Who is the trusted source of resource ownership?

**Exercise 13 — One tenant, multiple apps:** Tenant A has web and batch apps. If batch may only commit while web may only read, should they use one secret or two? What mappings are needed in authorization?

**Exercise 14 — Idempotency:** A retries a payment with a new key, new nonce, and the same idempotency key. How many HMAC authentication events may occur, and how many real business commits should occur?

**Exercise 15 — Revocation:** Verifier A revoked a key while verifier B still caches ACTIVE. What can go wrong? What metadata versioning, invalidation, max cache TTL, and fail-safe policies are needed?

**Exercise 16 — Shared store concurrency:** Send 100 identical signed requests to 10 replicas. Design distributed nonce reservation ensuring only one passes; state the limits of the `ConcurrentHashMap` demo.

**Exercise 17 — Client B compromise:** If KB leaks while KA stays secret, how do per-client secrets protect A? In what cases must all clients be re-evaluated (e.g., provider workload/root store compromise)?

**Exercise 18 — Audit:** A log shows `claimedKeyId=B-key` across millions of bad-MAC requests. Does that prove B is using the key? Which field should be queried to count legitimate verified usage?

**Exercise 19 — Error messages:** Design a public 401 response that prevents attackers from inferring whether a client/key ID exists, while preserving internal reason codes adequate for troubleshooting.

**Exercise 20 — Canonical fixture:** Create a fixture with audience, client/key IDs, method, exact raw target/body bytes, timestamp, nonce, request ID, a test-only secret, LF-delimited canonical bytes, and expected HMAC tag. Cross-check with two independent implementations.

**Exercise 21 — Operational isolation:** Client A sends 10,000 HMAC requests/s and triggers frequent key lookup misses. Propose quotas/rate limiting, key caching, and log sampling policies ensuring B does not suffer a DoS.

**Exercise 22 — Threat modeling:** Name 5 trust boundaries along the path client → gateway → verifier → Secret Manager → backend DB; at each boundary, identify what is trusted and what must be re-validated.

## 15. Production checklist

| Area | Check |
|---|---|
| **Client inventory** | Explicit principal/client application, server-managed mapping to tenants/actions |
| **Per-client key material** | 32-byte independent CSPRNG secrets, no global secret or weak derivation |
| **Credential key** | `(audience,clientId,keyId)` lookup with owner/version/status |
| **Key store** | Secret Manager/KMS, least-privilege IAM, production/staging separation |
| **Provisioning** | Secure delivery, controlled reveal, never log/email/plaintext URL |
| **Versioning** | Immutable secret version ID, no uncontrolled key-record reuse |
| **Rotation** | ACTIVE/VERIFY_ONLY/REVOKED, bounded overlap, emergency revoke |
| **Key caching** | Scoped with audience/client/key/version, invalidation policy, and safe cache TTL |
| **Signing contract** | Versioned, signed method/raw URI/query, content type, client/key IDs, timestamp/nonce/requestId, raw body digest |
| **Signature** | Full 32-byte HMAC-SHA-256 tag, unpadded Base64URL, strict round-trip decoding |
| **JCA verification** | `Mac.getInstance("HmacSHA256")` and `MessageDigest.isEqual` over raw bytes |
| **HTTP grammar** | Reject duplicate Authorization/signed fields, control characters, oversized headers |
| **Principal creation** | Derived only from trusted key record after MAC/freshness/nonce pass |
| **Replay** | Seconds timestamp, 16-byte CSPRNG nonce, per-authenticated-client scope, atomic shared store, sufficient TTL |
| **Idempotency** | Business key scoped per authenticated client/audience, preserved across retries and key rotation |
| **Authorization** | Check action/resource owner/tenant after authentication; never trust body tenant claims |
| **Gateway** | No rewriting signed selectors, raw URI/body before verification; trusted internal identity handoff |
| **Multi-region** | Key-state consistency/revocation propagation, shared nonce enforcement, time sync |
| **Error handling** | Uniform public 401, sanitized internal errors, no secret fallback/algorithm downgrade |
| **Audit** | Claimed vs verified IDs, verified key state, rotation usage, no secret/tag/body logging |
| **Observability** | Per-audience auth/replay/key errors, gateway mismatches, key-store latency |
| **Security QA** | Cross-client impersonation, cross-key rotation replay, concurrent duplicates, BOLA, gateway proxy |
| **Incident response** | Revoke/rotate compromised client, verify others unaffected, assess backend/KMS exposure |

## 16. Conclusion

**Per-client secrets** are the foundation for protecting identity boundaries in a multi-tenant HMAC HTTP API. Instead of letting every client sign with the same key, each client receives **independent secret material**, and the server uses the tuple **(trusted audience, claimed client ID, claimed key ID)** to select the exact record and verify owner and key state. Client ID and key ID are merely claims prior to HMAC; the authenticated principal is derived from the trusted record **only after MAC, timestamp, and nonce all pass**.

When client A's secret leaks, proper design limits impersonation of client B; when A rotates, B is not forced to change keys; when two clients happen to collide on a nonce or key ID text, the system keeps namespaces separated. However, per-client secrets **do not replace** TLS, Secret Manager/KMS, least privilege, anti-replay, durable key-state propagation, business idempotency, or resource-level authorization.

**Implementation goal:** isolate material per client, bind identity in the canonical request, verify with the secret matching the exact owner/audience, reject replays and revoked credentials, and then authorize each action and resource independently. Tests that deliberately share **the same key ID text between A and B** and **change secrets across rotation** are effective probes for catching cross-client confusion bugs before reaching production.

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC fundamentals with shared secrets.
- [RFC 4231 — HMAC-SHA-256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): independent HMAC test vectors.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP authentication, Authorization, and method semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, duplicate fields, intermediaries.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:method`, `:path`, HTTP/2↔HTTP/1.1 gateways.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): raw URI syntax and percent-encoding.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL and canonical pad bits.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard; `hmac-multiclient-v1` is a **custom learning protocol**.
- [RFC 5869 — HKDF](https://www.rfc-editor.org/rfc/rfc5869): if key derivation is needed, use a standard KDF with threat modeling and domain separation, never hash client IDs ad hoc.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle, states, and key management.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, issuing, and rotating secrets.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): broken object-level authorization and common API flaws.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting audits, log injection, and sensitive data.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): CSPRNG source for secrets/nonces.
- [Java SE 17 — Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `HmacSHA256` in JCA.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): `isEqual` and SHA-256.
- [Java SE 17 — Base64](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): strict URL-safe encoding/decoding.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic `compute` within one JVM, not a replacement for a distributed nonce store.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): testing freshness/rotation with clock injection.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): `NX`, `EX`, and `PX` in atomic nonce reservation.
