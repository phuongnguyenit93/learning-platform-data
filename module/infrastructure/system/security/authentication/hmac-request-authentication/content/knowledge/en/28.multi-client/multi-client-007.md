# Per-Client Revocation in Multi-Client HMAC Request Authentication

**Per-client revocation** is the ability to **invalidate the authentication authority of a specific client** in a system where multiple clients call an API using HMAC, while all other clients continue operating normally. Once a client is revoked, **every HMAC credential and key version within that client's revocation scope must be blocked**, including an old `RETIRING` key, a new `ACTIVE` key, a `STAGED` key, and any key someone attempts to add after revocation. Revoking only a single `keyId` is insufficient if the client still holds other secrets.

This lesson belongs to the **Multi-client** chapter of module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. The module designs HTTP request authentication using **HMAC with a shared secret** and a canonical request containing method, URI, signed headers/body; signature verification, timestamps/nonces against replay, key rotation, proxy/gateway testing, and separating **authentication** from **authorization**. The focus of this lesson is **isolation boundaries between clients and the enforcement of revocation decisions**, rather than simply deleting a secret from a map.

> **Security invariant:** When `client=partner-42` is `REVOKED` in scope `prod/payments-api`, every subsequent request carrying identity `partner-42` in that scope **must be rejected** regardless of a valid HMAC under any key version. `partner-77` on the same API **is unaffected**. Never “revive” a revoked client by activating a new key, rolling back a registry snapshot, or accepting another key ID.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **client-level revocation**, **individual key revocation**, **credential expiry**, **authorization denial**, and **temporary disabling**.
2. Define exact **client scopes**, such as `(environment, audience, clientId)`, and recognize when revocation is required at a broader account/global scope.
3. Design **client status** independently of key records so one revocation blocks **all old and new keys**.
4. Enforce revocation with **dedicated administrative privileges, transactions/CAS, revisions, and revocation epochs**, ensuring effectiveness under concurrent rotation/caching.
5. Explain **propagation lag** and races between in-flight requests and revocation commits; select appropriate SLAs, consistency models, and business commit fences.
6. Handle fail-closed behavior when the registry/KMS/nonce store fails; never bypass authentication or fall back to new keys.
7. Write Java 17 illustrating a multi-client registry, HMAC-SHA256 signer/verifier, timestamp/nonce, per-key vs. per-client revocation, and concurrency tests.
8. Test gateways, audits, caching, idempotency, secret compromise, and separation of **authentication** from **business authorization**.

## 2. Problem: two clients, multiple key versions

Suppose `payments-api` serves two independent partners:

| Client | Audience | Credential | State before revocation |
| --- | --- | --- | --- |
| `partner-42` | `payments-api` | `key-2026-11` / secret A1 | `RETIRING` |
| `partner-42` | `payments-api` | `key-2026-12` / secret A2 | `ACTIVE` |
| `partner-77` | `payments-api` | `key-2026-12` / secret B1 | `ACTIVE` |

The name `key-2026-12` may collide across two clients, yet `partner-42`'s and `partner-77`'s secrets must live under **two distinct locators**. A sample request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-12
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <sha256-body-hex>
X-Signature: <base64-standard-padded-hmac-sha256>

{"orderId":"ord-123","amount":50000}
~~~

Values in `<...>` are placeholders. `X-Client-Id` and `X-Key-Id` are merely **untrusted lookup hints** prior to valid HMAC verification.

If the security team discovers `partner-42`'s secret A1 leaked:

- **Revoking key A1** suffices when only A1 is compromised and the client may keep using A2 **if risk assessment permits**.
- **Revoking client `partner-42`** is necessary when the partner/device/identity is no longer trusted or it is unclear which keys leaked. Then **both A1 and A2 must be rejected**, even if A2 already completed rotation.
- **`partner-77` keeps verifying** with B1 because it is outside the revocation scope.

This is the key difference between **per-client revocation** and merely rotating secrets: **revoking a principal/subject** rather than **a single key string**.

### 2.1. Client-level status separated from key-level status

~~~text
ClientPolicy(env=prod, audience=payments-api, client=partner-42)
    state = REVOKED
    revocationEpoch = 4

KeyRecord(..., partner-42, key-2026-11)
    state = RETIRING

KeyRecord(..., partner-42, key-2026-12)
    state = ACTIVE

Decision = CLIENT_REVOKED  // takes precedence to block both key records
~~~

Key-record statuses may stay intact during audits/reconciliation; **you do not have to bulk-update thousands of key rows simultaneously** just to block a client. Safety rests on **every verification path enforcing client-level status**.

### 2.2. Is deleting all keys enough?

Deleting key records is lifecycle hygiene, **not a complete revocation strategy** if:

- Gateway caches still hold keys A1/A2 and keep accepting requests.
- A rotation controller is running and mints key A3 **after you deleted A1/A2**.
- Another replica holds an older snapshot.
- Key IDs are reused or auto-re-onboarded with the same client ID.

**Persisting a revocation tombstone with revision/epoch and enforcing it on both management and verification paths** prevents these bugs. Retain key metadata and tombstones per retention policy, minimize exposure, and never log secrets.

## 3. Revocation scope: one client on one service or system-wide?

Before revoking, answer **“which client, in which trust domain?”**.

~~~text
ClientScope = (
    environment,    // prod, staging
    audience,       // payments-api, admin-api
    clientId        // partner-42
)

KeyLocator = (
    ClientScope,
    keyId
)
~~~

| Decision scale | Example | Things to note |
| --- | --- | --- |
| Revoke **one key version** | `prod/payments-api/partner-42/key-2026-11` | Key A2 of the same client may remain active. |
| Revoke **client in one audience** | `prod/payments-api/partner-42` | Blocks all client keys in payments-api; **does not automatically block** admin-api. |
| Revoke **entire account/organization** | `partner-42` across all audiences/prod | Requires **parent account status** or verified policy fan-out. |
| Revoke **one environment** | `partner-42` in prod yet not staging | Never assume staging state reflects prod or vice versa. |
| Pause due to rate limit | Quota exceeded | Do not confuse with **security revocation**; policy and recovery differ. |

This lesson uses **client-level revocation on `(prod, payments-api, clientId)`**. If the requirement is “lock out a partner across every API”, add a **parent/global deny** check across services, or coordinate revocation with explicit acknowledgment/consistency SLAs. Never call revoking one audience “system-wide lockout”.

### 3.1. A client ID may reappear in another environment

`partner-42` in staging may use its own test secret. Never let a request header `X-Environment: prod` pick the scope: environment and audience must come from **server configuration and trusted-ingress routing/identity**.

### 3.2. Key ID does not identify the client

Two clients may both name a key `key-2026-12` while holding different secrets. Looking up keys **by `keyId` alone** risks selecting the wrong secret and breaking isolation. Lookup must use exact `(env, audience, claimedClientId, keyId)`; the client claim is trusted only after the HMAC tag verifies.

## 4. Where does the revocation decision sit in the pipeline?

~~~mermaid
flowchart TD
    A["HTTP request at trusted ingress"] --> B["Strict parse, reject duplicate security headers"]
    B --> C["Server selects env/audience + claimed client/key ID"]
    C --> D["Lookup scoped ClientPolicy + KeyRecord"]
    D --> E{"Client revoked? Key active/scope valid?"}
    E -->|Deny / unknown| R["Reject authentication, no side effect"]
    E -->|Allowed| F["Canonical method/URI/headers/body HMAC"]
    F --> G{"Full HMAC tag valid?"}
    G -->|No| R
    G -->|Yes| H["Freshness timestamp + epoch/revocation check"]
    H --> I{"Still allowed?"}
    I -->|No| R
    I -->|Yes| J["Atomic nonce claim (client/audience/nonce)"]
    J -->|Replay or store failure| R
    J -->|Pass| K["Authenticated identity"]
    K --> L["Authorization + idempotency + business commit fence"]
~~~

**Client-status checks may run before HMAC** to save CPU and block revoked clients early. At that stage, however, `claimedClientId` is still **not an authenticated identity**: never leak status/key-existence details externally, never run business logic, and never log “authenticated”.

**Re-check policy close to the side-effect decision.** A verifier might read `ACTIVE`, spend milliseconds computing HMAC, while a controller commits a revocation. Without fencing/consistency, the request could be admitted **after the revocation committed**.

### 4.1. Defining the effective cutoff

The system must define its SLA:

- **At the trusted verifier:** requests starting verification **after revocation commit** must be rejected within the published propagation bound.
- **In-flight requests:** if already authenticated prior to revocation, may they finish business execution? Policy must decide by sensitivity.
- **Sensitive side effects:** if policy requires “no payment commits after revocation”, a **business authorization/commit gate** must check client status/revocation epoch consistently in coordination with the transaction or downstream calls.

Simply placing `if (client.revoked) return 401` at the start of the API **does not prove** “no commits after revocation”. Define the linearization point and test races.

### 4.2. Do not confuse with the `Authorization` header

`X-Client-Id`, `X-Key-Id`, or `Authorization: HMAC ...` are authentication inputs. **Per-client revocation** governs **client credential validity**. After HMAC and nonce PASS, the backend must still verify the client's **authorization** for tenant/action/resource — an ACTIVE client is not automatically permitted to transfer funds from every account.

## 5. Client states and invariants

Minimal model:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Client onboarded/approved
    ACTIVE --> REVOKED: Authorized security revoke
    REVOKED --> [*]: Retention/audit, no revival of same identity
~~~

Here **`REVOKED` is a terminal state for that specific credential identity**. If the business wants to reinstate a partner, a **re-onboarding** workflow must issue a **new identity/credential set or distinct generation with explicit approval**, never silently flipping `REVOKED → ACTIVE` from an old backup.

### 5.1. Revocation epoch / revision

A client record:

~~~text
ClientPolicy:
    scope             = (prod, payments-api, partner-42)
    state             = REVOKED
    revision          = 18
    revocationEpoch   = 3
    revokedAt         = 2026-11-28T02:10:00Z
    revokedBy         = security-incident-controller
    reasonCode        = CREDENTIAL_COMPROMISE
~~~

**`revision`** enables CAS/optimistic concurrency when multiple controllers update concurrently. **`revocationEpoch`** detects when access changed while a request was in flight: the verifier can attach the epoch it observed and the backend/commit gate requires that epoch to **still be current**.

Keep epochs/deny tombstones in a store with suitable consistency; never rely on “waiting for cache TTL to expire” if the security SLA is shorter than the TTL.

### 5.2. Revoking one key vs. revoking a client

~~~text
revokeKey(client=partner-42, kid=key-2026-11):
    key-2026-11 -> REVOKED
    key-2026-12 -> ACTIVE
    client       -> ACTIVE

revokeClient(client=partner-42):
    client       -> REVOKED
    key-2026-11 -> effectively DENIED
    key-2026-12 -> effectively DENIED
    future keys -> PROVISION/ACTIVATE DENIED
~~~

On a full-client revocation, **never** try to “preserve availability” by falling back to secret A2 in the verifier or minting ID A3 outside governance.

### 5.3. Authenticated administrative actor

Only a principal with dedicated administrative permission, authenticated via IAM/mTLS/SSO+MFA as appropriate, may revoke a client. Never let a client pass `X-Is-Admin: true` or turn a public HMAC endpoint into an unauthenticated lifecycle API.

Separate permissions for `REVOKE_CLIENT`, `REVOKE_KEY`, `PROVISION_KEY`, `ROTATE_KEY`, `READ_METADATA`, and `EXPORT_SECRET`. Permission to revoke does not imply permission to read/export raw secrets; emergency workflows require proper auditing and approval.

## 6. Atomic revocation and blocking concurrent key rotation

Incidents often happen when one controller rotates keys while another revokes the client:

~~~mermaid
sequenceDiagram
    participant K as Rotation controller
    participant S as Security controller
    participant D as Authoritative registry
    K->>D: Read client ACTIVE revision=17
    S->>D: Revoke client expectedRevision=17
    D-->>S: COMMIT REVOKED revision=18 epoch=3
    K->>D: Activate new key with stale snapshot rev=17
    D-->>K: REJECT client REVOKED / revision mismatch
    Note over K,D: New key cannot resurrect client
~~~

**Control-plane invariant:** every `stage/provision/activate/rotate` on a client must reference the authoritative client policy **within the same transaction/serialization boundary** as `revokeClient`. If it merely checks status and then writes keys independently in another store, revocation can race.

### 6.1. CAS and tombstones

Conceptual operation:

~~~text
revokeClient(scope, expectedRevision, actor, reason, now):
    authenticate actor and require REVOKE_CLIENT on scope
    BEGIN SERIALIZABLE TRANSACTION
        lock/conditionally update exact ClientPolicy(scope)
        if already REVOKED -> ALREADY_REVOKED, no extra lifecycle effect
        require revision == expectedRevision
        update state=REVOKED, revision++, revocationEpoch++, revokedAt
        append audit/outbox event (same durable transaction)
    COMMIT
    publish invalidate/cache-version event
    confirm verifier/route enforcement according to SLA
~~~

Returning **ALREADY_REVOKED** on a retry after timeout for the same scope/state can be idempotent behavior. Yet if it is unknown whether the first request committed due to a network error, the controller should re-read the **authoritative revision/state** rather than minting new secrets or overwriting data.

### 6.2. Illustrative SQL schema

~~~sql
CREATE TABLE hmac_client_policy (
    environment      text NOT NULL,
    audience         text NOT NULL,
    client_id        text NOT NULL,
    status           text NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    revision         bigint NOT NULL DEFAULT 1,
    revocation_epoch bigint NOT NULL DEFAULT 0,
    revoked_at       timestamptz,
    PRIMARY KEY (environment, audience, client_id)
);

CREATE TABLE hmac_key_record (
    environment text NOT NULL,
    audience    text NOT NULL,
    client_id   text NOT NULL,
    key_id      text NOT NULL,
    state       text NOT NULL,
    active_from timestamptz NOT NULL,
    expires_at  timestamptz NOT NULL,
    secret_ref  text NOT NULL,  -- Internal KMS/secret-manager reference
    PRIMARY KEY (environment, audience, client_id, key_id),
    FOREIGN KEY (environment, audience, client_id)
        REFERENCES hmac_client_policy(environment, audience, client_id)
);
~~~

Conditional revocation:

~~~sql
UPDATE hmac_client_policy
SET status = 'REVOKED',
    revision = revision + 1,
    revocation_epoch = revocation_epoch + 1,
    revoked_at = now()
WHERE environment = $1 AND audience = $2 AND client_id = $3
  AND status = 'ACTIVE' AND revision = $4
RETURNING revision, revocation_epoch, revoked_at;
~~~

One returned row means the **transition occurred inside the transaction**. Zero rows could mean **already revoked, wrong revision, or not found** — inspect cleanly to classify rather than assuming success. Write **audit/outbox events in the same transaction**, and ensure key creation/activation locks or reads the client policy compatibly to avoid TOCTOU races.

**Never** store plaintext secrets in audit tables; `secret_ref` is a controlled internal reference, never built from arbitrary HTTP-caller paths or `kid` values.

### 6.3. Parent/global deny across multiple audiences

If revoking `partner-42` across **all** services is required, maintain a parent policy:

~~~text
accountStatus(partner-42) = REVOKED
OR clientStatus(prod,payments-api,partner-42) = REVOKED
    -> REJECT
~~~

All APIs must check the parent deny within defined consistency/caching SLAs; simple fan-out to dozens of services **does not automatically guarantee** system-wide atomic revocation.

## 7. Caching, key managers, and multi-replica revocation

Updating a central registry to `REVOKED` does not guarantee all gateways see it immediately. If `gateway-a` caches `ACTIVE` for 30 minutes, the revocation committed yet the gateway keeps accepting old requests.

| Component | Risk | Control |
| --- | --- | --- |
| Positive client policy cache | Stale `ACTIVE` after revocation. | Version/epoch invalidation, bounded TTL, and revocation barrier. |
| Key cache | Old/new secret stays in RAM. | Policy gate **independent of cached key material**; minimize key exposure, clear on revoke. |
| Negative cache | Newly onboarded client/key not seen yet. | Short TTL/invalidation; never use cache misses to grant access. |
| Multi-region gateways | Region A sees revoked, B still accepts. | Strong consistency as required or routing gate/acknowledged propagation. |
| KMS/secret manager | Pod still holds raw key even after control-plane revocation. | Never treat secret possession as an auth grant; enforce client status and access policy. |
| Client signer | Client still retains its issued secret. | Revoke **server-side acceptance**; never rely on clients deleting keys. |
| Replay nonce store | Another region has not yet seen the nonce. | Shared atomic store/consistent partition and sufficient TTL. |

**SLAs must be realistic.** If a design uses eventual consistency, never promise “instant global revocation” merely because one SQL update ran. If the requirement is stopping requests **at the moment of revocation commit**, verifiers must read from a sufficiently consistent authority or isolate/reroute replicas that have not reached the minimum revision.

### 7.1. Revocation barrier / fencing

One pattern attaches **revocation epoch** to internal tokens/assertions:

~~~text
VerifiedAssertion:
    authenticatedClientId = partner-42
    audience              = payments-api
    revocationEpochSeen   = 2
    canonicalDigest       = ...
~~~

Before producing side effects, the backend queries authoritative policy:

~~~text
require currentClientState == ACTIVE
require assertion.revocationEpochSeen == currentRevocationEpoch
require authorization(client, tenant, action, resource)
~~~

If a controller bumped the epoch to 3, an epoch-2 assertion is rejected. **Checking at a moment prior to commit can still race with a revocation right afterward**; if policy strictly requires “no commit after revocation”, **synchronize the decision/commit with revocation** (e.g., row locking/transactions on the same authority, outbox/downstream fencing, or an equivalent protocol).

### 7.2. In-flight request policy

| Timing | Scenario | Decision needed |
| --- | --- | --- |
| Request arrives **after** revocation; verifier has new state | Must not be admitted. | Reject authentication. |
| Request is computing HMAC as revocation commits | May have read stale state. | Re-check epoch or authoritative gate before proceeding. |
| Request verified and payment committed **before** revocation | Side effect validly occurred under policy at that time. | Do not “erase” past transactions via revocation alone. |
| Request verified before revocation yet payment **not yet** committed | System-dependent risk. | Business commit fence if policy forbids post-revocation commits. |
| Downstream external provider processing | Outcome may be unknown at revocation time. | Reconciliation/idempotency; never retry blindly. |

## 8. Canonical request and signed client identity

To prevent key mixing across clients, use the illustrative contract **HMAC-MULTI-CLIENT-REVOKE-V1**:

~~~text
HMAC-MULTI-CLIENT-REVOKE-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-12
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<64-hex-lowercase>
~~~

This is an **educational contract**, not a universal HMAC standard. Join lines with **LF 0x0A**, UTF-8 encoded, with no trailing LF. `X-Signature` **is excluded from the canonical string** because the tag is computed from it.

| Field | Why must it be signed? |
| --- | --- |
| Method `POST` | Prevents reusing the MAC for another action. |
| Raw path/query | Binds the tag to the exact endpoint and executed parameters. |
| Audience | Prevents cross-service reuse. |
| **Client ID** | Prevents swapping client name after signing to borrow key/nonce policy. |
| **Key ID** | Selects the exact secret; no fallback to another secret. |
| Timestamp + nonce | Freshness and replay guard. |
| Content-Type + body digest | Protects payload representation. |

**Do not treat `X-Client-Id` as an authenticated principal upon parsing.** The server uses it only to look up the scoped client/key, check policy, rebuild the canonical string, and verify the full HMAC tag. Only after the HMAC matches and the nonce is claimed is the identity authenticated; tenant/resource authorization remains a separate step.

### 8.1. Unscoped key lookup breaks isolation

Wrong:

~~~java
// WRONG: keyId can collide between two clients.
// KeyRecord key = allKeys.get(request.keyId());
~~~

Right:

~~~java
KeyLocator locator = new KeyLocator(
    serverEnvironment,
    serverAudience,
    request.claimedClientId(),
    request.signedKeyId()
);
KeyRecord key = registry.lookup(locator);
~~~

If `partner-42` is revoked while `partner-77` uses the same text `key-2026-12`, policy blocks only `partner-42`'s key. **Never** delete or disable all keys sharing the `keyId` string across every client.

### 8.2. Key ID rotation must not reopen client access

A severe bug:

~~~text
if (keyRecord.active) {
    // verify request without ever checking client status
}
~~~

A revoked client still has an active `key-2026-12` record; this branch accepts the request. Correct logic:

~~~text
clientStatus == ACTIVE
AND keyStatus IN {ACTIVE, RETIRING}
AND key.scope matches client/audience/environment
AND full HMAC valid
AND signed timestamp fresh
AND nonce atomically claimed
~~~

## 9. Timestamp, nonce, and idempotency after revocation

### 9.1. Timestamps do not replace revocation

Example freshness:

\[
\operatorname{fresh}(ts,now) \iff now-300\le ts\le now+60
\]

Key-state validity uses **server verification time**. **Client status `REVOKED` must reject requests even when the HMAC was signed before `revokedAt` and `ts` is still fresh**. Never use a client-chosen signed timestamp to treat a credential as still authorized in the past.

### 9.2. Nonce namespace across multiple clients

For HMAC-V1 in this lesson:

~~~text
nonceKey = encodeTuple(audience, authenticatedClientId, nonce)
~~~

**The same nonce can be valid for two different clients** if each signs with its own secret, because namespaces differ. Yet the **same client** reusing that nonce across old/new key IDs must be rejected by the replay guard within the retention window.

With `P=300`, `F=60`, and a 10-second margin, conservative nonce TTL from claim is **370 seconds**, or retained past `signedTs + P + margin`. The nonce store must be atomic across replicas and fail closed when unavailable. Nonce rejection must never be used as a client-revocation mechanism, since anyone holding the secret can generate fresh nonces.

### 9.3. Revocation and idempotency response caches

A client might send payment request `K`, the server commits, and the response is lost. If the **client is later revoked**, a retry carrying the same `Idempotency-Key=K`, a fresh timestamp/nonce, and a valid signature under the old secret **must not automatically receive the cached business response**. Current authentication and authorization must be checked **before reading/returning sensitive cached responses**.

Additionally:

- Revocation does not automatically “roll back” committed payments; refunds/disputes require separate business workflows.
- Downstream payment `UNKNOWN` states must still be reconciled, never blindly re-executed.
- If legitimate customers need to query historical transaction outcomes post-revocation, provide a **separate authenticated support/authorization channel**, rather than reviving revoked HMAC credentials.

## 10. Java 17: per-client revocation with keyring and HMAC verifier

The example below in **`PerClientRevocationExample.java`** uses the Java 17 standard library. It demonstrates:

- `ClientScope` isolated by `prod/payments-api/clientId`; `KeyLocator` adds `keyId`.
- Two key versions of `partner-42` and one key of `partner-77` (which may share **text** key ID).
- Revoking **one key** blocks only that key, whereas **revoking the client** blocks all key versions and future provisioning.
- Revocation enforces **admin principal, expected revision, monotonic state, epoch**, idempotent retries, and forbids re-onboarding a revoked client.
- The verifier computes HMAC-SHA256 from the canonical string, strict padded Base64 full 32 bytes, timestamp freshness, atomic nonce claim, and **re-checks client policy** before returning VERIFIED.
- Tests stale timestamps, bad tags, wrong client ID, overlapping key IDs across two clients, cross-key nonce replay, outages, 8 concurrent requests, and revoking A without affecting B.

**This is only a single-JVM model**, not production code: `synchronized`/`ConcurrentHashMap` provide neither distributed transactions, policy replication, nor KMS. Returning `VERIFIED` in the example **does not** prove business side effects cannot commit after revocation; an authoritative business commit gate matching the SLA in Section 7 is required.

### 10.1. Self-contained source code

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PerClientRevocationExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String ENV = "prod";
    private static final String AUD = "payments-api";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String TYPE = "application/json";
    private static final String A = "partner-42";
    private static final String B = "partner-77";
    private static final String OLD = "key-2026-11";
    private static final String NEW = "key-2026-12";
    private static final String ADMIN =
        "workload:security-client-revoker-prod";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;
    private static final long NONCE_MARGIN = 10L;

    enum ClientStatus { ACTIVE, REVOKED }
    enum KeyStatus { ACTIVE, RETIRING, REVOKED }
    enum AdminOutcome {
        REVOKED, ALREADY_REVOKED, ACCESS_DENIED,
        NOT_FOUND, VERSION_CONFLICT, REGISTRY_UNAVAILABLE,
        KEY_REVOKED, CLIENT_REVOKED, APPLIED
    }
    enum VerifyOutcome {
        VERIFIED, MALFORMED, STALE_TIMESTAMP,
        UNKNOWN_CLIENT, CLIENT_REVOKED, UNKNOWN_KEY,
        KEY_INACTIVE, BAD_SIGNATURE, REPLAY,
        REGISTRY_UNAVAILABLE, NONCE_UNAVAILABLE
    }

    record Scope(String env, String audience, String clientId) {}
    record Locator(Scope scope, String keyId) {}
    record ClientInfo(
        Scope scope, ClientStatus status, long revision,
        long revocationEpoch, Instant revokedAt
    ) {}
    record KeyInfo(
        Locator locator, byte[] secret, KeyStatus state,
        Instant activeFrom, Instant expiresAt
    ) {}
    record Snapshot(KeyInfo key, long epoch, VerifyOutcome denial) {}
    record Request(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String contentType,
        String bodyHash, String signature, byte[] body
    ) {}

    // Demo registry with one lock for ALL client/key policy mutations.
    // Production requires an authoritative transactional data store.
    static final class Registry {
        private final Map<Scope, ClientInfo> clients = new HashMap<>();
        private final Map<Locator, KeyInfo> keys = new HashMap<>();
        private boolean available = true;

        synchronized void setAvailable(boolean value) {
            available = value;
        }

        synchronized boolean onboard(Scope scope) {
            if (!available || scope == null ||
                !ENV.equals(scope.env()) ||
                !AUD.equals(scope.audience()) ||
                !validId(scope.clientId()) ||
                clients.containsKey(scope)) {
                return false;
            }
            clients.put(scope, new ClientInfo(
                scope, ClientStatus.ACTIVE, 1L, 0L, null));
            return true;
        }

        synchronized boolean provisionKey(Locator loc, byte[] secret,
                KeyStatus status, Instant from, Instant until) {
            if (!available || loc == null || loc.scope() == null ||
                !validId(loc.keyId()) || secret == null ||
                secret.length < 32 || from == null ||
                until == null || !from.isBefore(until) ||
                status != KeyStatus.ACTIVE ||
                keys.containsKey(loc)) {
                return false;
            }
            ClientInfo c = clients.get(loc.scope());
            if (c == null || c.status() != ClientStatus.ACTIVE) {
                return false; // Revoked client cannot acquire fresh key.
            }
            keys.put(loc, new KeyInfo(
                loc, secret.clone(), status, from, until));
            return true;
        }

        synchronized AdminOutcome revokeKey(
                String actor, Locator loc) {
            if (!ADMIN.equals(actor)) {
                return AdminOutcome.ACCESS_DENIED;
            }
            if (!available) {
                return AdminOutcome.REGISTRY_UNAVAILABLE;
            }
            KeyInfo key = keys.get(loc);
            if (key == null) {
                return AdminOutcome.NOT_FOUND;
            }
            if (key.state() == KeyStatus.REVOKED) {
                return AdminOutcome.KEY_REVOKED;
            }
            keys.put(loc, new KeyInfo(
                key.locator(), key.secret(), KeyStatus.REVOKED,
                key.activeFrom(), key.expiresAt()));
            return AdminOutcome.KEY_REVOKED;
        }

        synchronized AdminOutcome revokeClient(
                String actor, Scope scope,
                long expectedRevision, Instant now) {
            // Production: actor is platform-authenticated; user-supplied
            // strings must never grant administrative authority.
            if (!ADMIN.equals(actor)) {
                return AdminOutcome.ACCESS_DENIED;
            }
            if (!available) {
                return AdminOutcome.REGISTRY_UNAVAILABLE;
            }
            ClientInfo c = clients.get(scope);
            if (c == null) {
                return AdminOutcome.NOT_FOUND;
            }
            if (c.status() == ClientStatus.REVOKED) {
                return AdminOutcome.ALREADY_REVOKED;
            }
            if (c.revision() != expectedRevision) {
                return AdminOutcome.VERSION_CONFLICT;
            }
            clients.put(scope, new ClientInfo(
                scope, ClientStatus.REVOKED, c.revision() + 1,
                c.revocationEpoch() + 1, now));
            return AdminOutcome.REVOKED;
        }

        synchronized Snapshot select(Locator loc, Instant now) {
            if (!available) {
                throw new IllegalStateException("Registry unavailable");
            }
            ClientInfo client = clients.get(loc.scope());
            if (client == null) {
                return new Snapshot(null, 0L,
                    VerifyOutcome.UNKNOWN_CLIENT);
            }
            if (client.status() != ClientStatus.ACTIVE) {
                return new Snapshot(null, client.revocationEpoch(),
                    VerifyOutcome.CLIENT_REVOKED);
            }
            KeyInfo key = keys.get(loc);
            if (key == null) {
                return new Snapshot(null, client.revocationEpoch(),
                    VerifyOutcome.UNKNOWN_KEY);
            }
            if (!(key.state() == KeyStatus.ACTIVE ||
                  key.state() == KeyStatus.RETIRING) ||
                key.secret() == null || key.secret().length < 32 ||
                now.isBefore(key.activeFrom()) ||
                !now.isBefore(key.expiresAt())) {
                return new Snapshot(null, client.revocationEpoch(),
                    VerifyOutcome.KEY_INACTIVE);
            }
            return new Snapshot(key, client.revocationEpoch(), null);
        }

        // A second check closes a subset of verify-vs-revoke races.
        // It is NOT a durable business commit fence by itself.
        synchronized VerifyOutcome stillEligible(
                Locator loc, long seenEpoch, Instant now) {
            if (!available) {
                throw new IllegalStateException("Registry unavailable");
            }
            ClientInfo c = clients.get(loc.scope());
            if (c == null) {
                return VerifyOutcome.UNKNOWN_CLIENT;
            }
            if (c.status() != ClientStatus.ACTIVE ||
                c.revocationEpoch() != seenEpoch) {
                return VerifyOutcome.CLIENT_REVOKED;
            }
            KeyInfo key = keys.get(loc);
            if (key == null || !(key.state() == KeyStatus.ACTIVE ||
                  key.state() == KeyStatus.RETIRING) ||
                now.isBefore(key.activeFrom()) ||
                !now.isBefore(key.expiresAt())) {
                return VerifyOutcome.KEY_INACTIVE;
            }
            return VerifyOutcome.VERIFIED;
        }

        synchronized long revision(Scope scope) {
            ClientInfo c = clients.get(scope);
            return c == null ? -1L : c.revision();
        }
    }

    // Local demonstration only: no cluster-wide atomicity or persistence.
    static final class Nonces {
        private final ConcurrentHashMap<String, Long> expiry =
            new ConcurrentHashMap<>();
        private volatile boolean available = true;

        void setAvailable(boolean value) {
            available = value;
        }

        boolean claim(String audience, String client, String nonce,
                long now, long expiresAt) {
            if (!available) {
                throw new IllegalStateException("Nonce store unavailable");
            }
            if (expiresAt <= now) {
                return false;
            }
            String k = audience.length() + ":" + audience
                + client.length() + ":" + client
                + nonce.length() + ":" + nonce;
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiry.compute(k, (key, previous) -> {
                if (previous != null && previous > now) {
                    return previous;
                }
                inserted.set(true);
                return expiresAt;
            });
            return inserted.get();
        }
    }

    static boolean validId(String s) {
        return s != null && s.matches("[a-z0-9][a-z0-9-]{0,39}");
    }

    static byte[] secret() {
        byte[] bytes = new byte[32];
        RNG.nextBytes(bytes);
        return bytes;
    }

    static String nonce() {
        byte[] bytes = new byte[16];
        RNG.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static String sha256Hex(byte[] data)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data));
    }

    static byte[] hmac(byte[] secret, String message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            message.getBytes(StandardCharsets.UTF_8));
    }

    static Long parseTime(String value) {
        if (value == null ||
            !value.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean fresh(long signed, long now) {
        try {
            return signed >= Math.subtractExact(now, PAST) &&
                signed <= Math.addExact(now, FUTURE);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static String canonical(Request req, String actualBodyHash) {
        if (req == null ||
            !METHOD.equals(req.method()) ||
            !TARGET.equals(req.target()) ||
            !TYPE.equals(req.contentType()) ||
            !validId(req.clientId()) ||
            !validId(req.keyId()) ||
            parseTime(req.timestamp()) == null ||
            req.nonce() == null ||
            !req.nonce().matches("[0-9a-f]{32}") ||
            actualBodyHash == null ||
            !actualBodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "Invalid HMAC-MULTI-CLIENT-REVOKE-V1 fields");
        }
        return String.join("\n",
            "HMAC-MULTI-CLIENT-REVOKE-V1",
            req.method(), req.target(),
            "audience:" + AUD,
            "x-client-id:" + req.clientId(),
            "x-key-id:" + req.keyId(),
            "x-timestamp:" + req.timestamp(),
            "x-nonce:" + req.nonce(),
            "content-type:" + req.contentType(),
            "x-content-sha256:" + actualBodyHash);
    }

    static byte[] decodeTag(String text) {
        if (text == null ||
            !text.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] tag = Base64.getDecoder().decode(text);
            if (tag.length != 32 ||
                !Base64.getEncoder().encodeToString(tag)
                    .equals(text)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    static Request sign(String client, String kid, byte[] key,
            Clock clock, String nonce, byte[] body)
            throws GeneralSecurityException {
        String timestamp =
            Long.toString(clock.instant().getEpochSecond());
        String digest = sha256Hex(body);
        Request unsigned = new Request(
            METHOD, TARGET, client, kid, timestamp, nonce,
            TYPE, digest, "", body.clone());
        String signature = Base64.getEncoder().encodeToString(
            hmac(key, canonical(unsigned, digest)));
        return new Request(
            METHOD, TARGET, client, kid, timestamp, nonce,
            TYPE, digest, signature, body.clone());
    }

    static VerifyOutcome verify(Request req, Registry registry,
            Nonces nonces, Clock clock)
            throws GeneralSecurityException {
        if (req == null || req.body() == null ||
            req.body().length > 65536 ||
            !validId(req.clientId()) || !validId(req.keyId())) {
            return VerifyOutcome.MALFORMED;
        }
        Long ts = parseTime(req.timestamp());
        byte[] supplied = decodeTag(req.signature());
        if (ts == null || supplied == null) {
            return VerifyOutcome.MALFORMED;
        }
        Instant nowInstant = clock.instant();
        long now = nowInstant.getEpochSecond();
        if (!fresh(ts, now)) {
            return VerifyOutcome.STALE_TIMESTAMP;
        }

        final String message;
        try {
            String bodyHash = sha256Hex(req.body());
            if (!bodyHash.equals(req.bodyHash())) {
                return VerifyOutcome.BAD_SIGNATURE;
            }
            message = canonical(req, bodyHash);
        } catch (IllegalArgumentException malformed) {
            return VerifyOutcome.MALFORMED;
        }

        Scope scope = new Scope(ENV, AUD, req.clientId());
        Locator locator = new Locator(scope, req.keyId());
        final Snapshot snapshot;
        try {
            snapshot = registry.select(locator, nowInstant);
        } catch (IllegalStateException unavailable) {
            return VerifyOutcome.REGISTRY_UNAVAILABLE;
        }
        if (snapshot.denial() != null) {
            return snapshot.denial();
        }

        byte[] expected = hmac(snapshot.key().secret(), message);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return VerifyOutcome.BAD_SIGNATURE;
        }

        // Re-check current client/key state after HMAC. Production
        // business transaction still needs its own commit fence.
        try {
            VerifyOutcome gate = registry.stillEligible(
                locator, snapshot.epoch(), clock.instant());
            if (gate != VerifyOutcome.VERIFIED) {
                return gate;
            }
        } catch (IllegalStateException unavailable) {
            return VerifyOutcome.REGISTRY_UNAVAILABLE;
        }

        final long expiresAt;
        try {
            expiresAt = Math.addExact(ts,
                Math.addExact(PAST, NONCE_MARGIN));
        } catch (ArithmeticException overflow) {
            return VerifyOutcome.STALE_TIMESTAMP;
        }
        try {
            return nonces.claim(AUD, req.clientId(), req.nonce(),
                    now, expiresAt)
                ? VerifyOutcome.VERIFIED : VerifyOutcome.REPLAY;
        } catch (IllegalStateException unavailable) {
            return VerifyOutcome.NONCE_UNAVAILABLE;
        }
    }

    static Request withClientId(Request req, String changed) {
        return new Request(req.method(), req.target(), changed,
            req.keyId(), req.timestamp(), req.nonce(),
            req.contentType(), req.bodyHash(),
            req.signature(), req.body());
    }

    static Request withBody(Request req, byte[] changed) {
        return new Request(req.method(), req.target(), req.clientId(),
            req.keyId(), req.timestamp(), req.nonce(),
            req.contentType(), req.bodyHash(),
            req.signature(), changed);
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(expected.equals(
            HexFormat.of().formatHex(hmac(key, "Hi There"))),
            "RFC 4231 HMAC-SHA256 known-answer vector");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        Instant t0 = Instant.parse("2026-11-28T02:00:00Z");
        Clock clock = Clock.fixed(t0, ZoneOffset.UTC);
        Instant from = t0.minusSeconds(3600);
        Instant until = t0.plusSeconds(86400);
        byte[] aOldSecret = secret();
        byte[] aNewSecret = secret();
        byte[] bSecret = secret();
        byte[] body =
            "{\"orderId\":\"ord-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        Scope a = new Scope(ENV, AUD, A);
        Scope b = new Scope(ENV, AUD, B);
        Locator aOld = new Locator(a, OLD);
        Locator aNew = new Locator(a, NEW);
        Locator bNew = new Locator(b, NEW);  // SAME key ID text.
        Registry registry = new Registry();
        check(registry.onboard(a) && registry.onboard(b),
            "Two independent clients onboarded");
        check(registry.provisionKey(aOld, aOldSecret,
                KeyStatus.ACTIVE, from, until),
            "A old key provisioned");
        check(registry.provisionKey(aNew, aNewSecret,
                KeyStatus.ACTIVE, from, until),
            "A new key provisioned");
        check(registry.provisionKey(bNew, bSecret,
                KeyStatus.ACTIVE, from, until),
            "B key provisioned with reused ID text");

        // Two versions of A and B verify independently.
        Request aOldRequest = sign(
            A, OLD, aOldSecret, clock, nonce(), body);
        Request aNewRequest = sign(
            A, NEW, aNewSecret, clock, nonce(), body);
        Request bRequest = sign(
            B, NEW, bSecret, clock, nonce(), body);
        Nonces store = new Nonces();
        check(verify(aOldRequest, registry, store, clock)
                == VerifyOutcome.VERIFIED, "A old verified");
        check(verify(aNewRequest, registry, store, clock)
                == VerifyOutcome.VERIFIED, "A new verified");
        check(verify(bRequest, registry, store, clock)
                == VerifyOutcome.VERIFIED, "B verified");

        HttpRequest sample = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", aNewRequest.contentType())
            .header("X-Client-Id", aNewRequest.clientId())
            .header("X-Key-Id", aNewRequest.keyId())
            .header("X-Timestamp", aNewRequest.timestamp())
            .header("X-Nonce", aNewRequest.nonce())
            .header("X-Content-SHA256", aNewRequest.bodyHash())
            .header("X-Signature", aNewRequest.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(
                aNewRequest.body()))
            .build(); // Demonstrate wire headers only; do not send.
        check(METHOD.equals(sample.method()), "HTTP method");

        // Same kid text on client B does NOT let A borrow B's secret.
        Request wrongClient =
            withClientId(aNewRequest, B);
        check(verify(wrongClient, registry,
                new Nonces(), clock) == VerifyOutcome.BAD_SIGNATURE,
            "Signed client ID cannot be rewritten to another client");
        Request aWithBSecret = sign(
            A, NEW, bSecret, clock, nonce(), body);
        check(verify(aWithBSecret, registry,
                new Nonces(), clock) == VerifyOutcome.BAD_SIGNATURE,
            "Key ID text alone never selects other client's secret");

        // Nonce is separated by client, but SHARED across key versions.
        String reused = nonce();
        Nonces cross = new Nonces();
        Request sameNonceAOld = sign(
            A, OLD, aOldSecret, clock, reused, body);
        Request sameNonceANew = sign(
            A, NEW, aNewSecret, clock, reused, body);
        Request sameNonceB = sign(
            B, NEW, bSecret, clock, reused, body);
        check(verify(sameNonceAOld, registry, cross, clock)
                == VerifyOutcome.VERIFIED, "First A nonce claimed");
        check(verify(sameNonceANew, registry, cross, clock)
                == VerifyOutcome.REPLAY,
            "A cannot reuse nonce across key rotation");
        check(verify(sameNonceB, registry, cross, clock)
                == VerifyOutcome.VERIFIED,
            "B same nonce is separate client scope");

        // Bad body/MAC never consumes a genuine nonce.
        Request freshA = sign(
            A, NEW, aNewSecret, clock, nonce(), body);
        byte[] tamperedBody = body.clone();
        tamperedBody[0] ^= 1;
        Nonces bodyStore = new Nonces();
        check(verify(withBody(freshA, tamperedBody), registry,
                bodyStore, clock) == VerifyOutcome.BAD_SIGNATURE,
            "Body tampering rejected");
        check(verify(freshA, registry, bodyStore, clock)
                == VerifyOutcome.VERIFIED,
            "Bad MAC did not burn a nonce");

        // Revoke ONLY A old key. A new and B still pass.
        check(registry.revokeKey(ADMIN, aOld)
                == AdminOutcome.KEY_REVOKED, "Old A key revoked");
        check(verify(aOldRequest, registry,
                new Nonces(), clock) == VerifyOutcome.KEY_INACTIVE,
            "Single key revoke denies A old");
        check(verify(aNewRequest, registry,
                new Nonces(), clock) == VerifyOutcome.VERIFIED,
            "Single key revoke does not deny A new");
        check(verify(bRequest, registry,
                new Nonces(), clock) == VerifyOutcome.VERIFIED,
            "Single key revoke does not deny B");

        // Unauthenticated/public client cannot invoke admin revoke.
        check(registry.revokeClient(
                "workload:external-client", a, 1L, t0)
                == AdminOutcome.ACCESS_DENIED,
            "Revoke requires independent admin identity");
        check(registry.revokeClient(ADMIN, a, 99L, t0)
                == AdminOutcome.VERSION_CONFLICT,
            "CAS revision prevents stale administrative update");

        // Revoke A CLIENT: all A versions must now fail, even A new.
        check(registry.revokeClient(ADMIN, a, 1L, t0)
                == AdminOutcome.REVOKED,
            "Client A security revocation committed");
        check(registry.revision(a) == 2L,
            "Client revision increments");
        check(registry.revokeClient(ADMIN, a, 1L, t0)
                == AdminOutcome.ALREADY_REVOKED,
            "Idempotent repeat revoke, no resurrection");
        check(!registry.onboard(a),
            "Cannot re-onboard revoked identity via onboarding path");
        check(!registry.provisionKey(
                new Locator(a, "key-2027-01"), secret(),
                KeyStatus.ACTIVE, from, until),
            "Rotation cannot provision new keys for revoked client");
        Request aAgain = sign(
            A, NEW, aNewSecret, clock, nonce(), body);
        check(verify(aAgain, registry,
                new Nonces(), clock) == VerifyOutcome.CLIENT_REVOKED,
            "Revoked A client denied even with valid new-key HMAC");
        check(verify(aOldRequest, registry,
                new Nonces(), clock) == VerifyOutcome.CLIENT_REVOKED,
            "Revoked A client status overrides individual key status");

        // Per-client isolation: B must stay fully operational.
        Request bAfter = sign(
            B, NEW, bSecret, clock, nonce(), body);
        check(verify(bAfter, registry,
                new Nonces(), clock) == VerifyOutcome.VERIFIED,
            "Revoke A must not affect client B");

        // Eight concurrent attempts after A revoked: A denied,
        // B authorized independently. No shared global revoke flag.
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch ready = new CountDownLatch(8);
        CountDownLatch go = new CountDownLatch(1);
        List<Future<VerifyOutcome>> results = new ArrayList<>();
        try {
            for (int i = 0; i < 8; i++) {
                final boolean fromA = (i % 2 == 0);
                Request request = fromA
                    ? sign(A, NEW, aNewSecret, clock, nonce(), body)
                    : sign(B, NEW, bSecret, clock, nonce(), body);
                results.add(pool.submit(
                    (Callable<VerifyOutcome>) () -> {
                        ready.countDown();
                        go.await();
                        return verify(request, registry,
                            new Nonces(), clock);
                    }));
            }
            ready.await();
            go.countDown();
            for (int i = 0; i < results.size(); i++) {
                VerifyOutcome got = results.get(i).get();
                VerifyOutcome want = (i % 2 == 0)
                    ? VerifyOutcome.CLIENT_REVOKED
                    : VerifyOutcome.VERIFIED;
                check(got == want,
                    "Concurrent per-client revocation isolation " + i);
            }
        } finally {
            go.countDown();
            pool.shutdownNow();
        }

        // A registry/KMS outage must NOT bypass revocation checks.
        registry.setAvailable(false);
        check(verify(bAfter, registry, new Nonces(), clock)
                == VerifyOutcome.REGISTRY_UNAVAILABLE,
            "Registry outage must fail closed");
        registry.setAvailable(true);
        Nonces down = new Nonces();
        down.setAvailable(false);
        check(verify(bAfter, registry, down, clock)
                == VerifyOutcome.NONCE_UNAVAILABLE,
            "Nonce store outage must fail closed");

        // Freshness still matters for an ACTIVE client B.
        Request staleB = sign(B, NEW, bSecret,
            Clock.offset(clock, Duration.ofSeconds(-301)),
            nonce(), body);
        check(verify(staleB, registry, new Nonces(), clock)
                == VerifyOutcome.STALE_TIMESTAMP,
            "Active client does not bypass freshness");

        System.out.println(
            "PASS: per-client revoke, multi-key isolation, 8-way test");
    }
}
~~~

### 10.2. Why does the code check client status before key status?

~~~java
ClientInfo client = clients.get(loc.scope());
if (client.status() != ClientStatus.ACTIVE) {
    return new Snapshot(
        null, client.revocationEpoch(),
        VerifyOutcome.CLIENT_REVOKED);
}
KeyInfo key = keys.get(loc);
~~~

This is an internal decision. Once a client is revoked, **every key becomes invalid for authentication** without needing to loop over and update every key record. Never expose internal `CLIENT_REVOKED` directly in a public message that reveals which client has been revoked.

### 10.3. Re-checking policy after HMAC

~~~java
VerifyOutcome gate = registry.stillEligible(
    locator, snapshot.epoch(), clock.instant());
if (gate != VerifyOutcome.VERIFIED) {
    return gate;
}
~~~

If revocation occurs while the verifier is computing the HMAC, `stillEligible` detects the epoch/state change before the nonce claim. **However, revocation can still happen right after that line**, before the business commit. Guaranteeing “no commit after revocation” requires a **commit-time fence ordered consistently** with the revocation operation; this Java sample does not provide that guarantee.

### 10.4. Reliability of the demo and production limitations

- `Registry` uses `synchronized` to serialize within **one JVM**; it lacks distributed consensus, real SQL transactions, policy cache invalidation, or persistent audits.
- `KeyInfo.secret` in the demo holds raw key bytes; production should use a secret manager/KMS/HSM, workload identity/least privilege, and avoid copies/logs/heap dumps.
- `Nonces` uses `ConcurrentHashMap.compute` in one process. Production needs an atomic store **shared across gateways/regions** with TTL matching freshness policy.
- `ClientStatus.REVOKED` is retained as a tombstone; production must define retention, delete/re-onboarding policies, global account denies, and admin revocation permissions.
- `Request` assumes pre-parsed headers and does not detect duplicate security headers, oversized HTTP messages, or URI normalization differences. Trusted ingress must handle those.
- The program does not execute real payments or demonstrate a distributed business commit fence. Integration tests must evaluate **in-flight requests, downstream idempotency, and external provider reconciliation**.
- The `VerifyOutcome` classification is **internal**; public HTTP responses should return generic errors to minimize enumeration and sensitive leaks.

## 11. Proxies/gateways, nonce stores, and multi-region

~~~mermaid
sequenceDiagram
    participant C as Client partner-42
    participant P as Untrusted proxy
    participant G as Trusted gateway
    participant R as Client+Key authority
    participant N as Shared nonce store
    participant B as Payment backend
    C->>P: Signed request with clientId, kid, ts, nonce
    P->>G: Forward / retry / possible rewrite
    G->>G: Strict parse, reject duplicate/security ambiguity
    G->>R: Lookup client status + scoped key
    alt Client REVOKED
        R-->>G: DENY independently of key version
        G-->>C: Generic authentication failure
    else Client ACTIVE + key permitted
        R-->>G: Snapshot + policy epoch
        G->>G: Verify canonical HMAC, freshness, epoch
        G->>N: Atomic nonce claim after HMAC
        alt New nonce
            N-->>G: CREATED
            G->>B: Verified identity + epoch/signed semantics
            B->>B: Authorization + idempotency + commit fence
        else Replay or unavailable
            N-->>G: Deny / unavailable
            G-->>C: Reject, no side effect
        end
    end
~~~

| Scenario | Risk | Defense |
| --- | --- | --- |
| Gateway A sees REVOKED while B still caches ACTIVE | Client can still call B. | Revoke propagation SLA, version barrier, fail-closed routing. |
| HTTP/1.1 → HTTP/2 | Header names lowercase/URI semantics shift. | Case-insensitive header name parsing, sign exact raw method/target/body. |
| Duplicate `X-Client-Id`/`X-Key-Id` | Gateway and backend pick different values. | Reject duplicate security fields before coalescing. |
| Proxy adds `X-Verified: true` | Backend believes client is authenticated. | Strip spoofed headers, authenticated internal channel/mTLS. |
| Backend directly public | Bypasses gateway HMAC/revocation. | Network isolation and a single authoritative authentication boundary. |
| Gateway/client nonce store split by key ID | Nonce reuse across rotation. | Shared namespace by client/audience, not key ID. |
| Client sends another client's key ID | Cross-client key borrowing. | Exact scoped lookup and sign client/key ID in canonical string. |
| Registry outage | Cannot confirm whether client is revoked. | Fail closed; never fall back to default secret or fake status=ACTIVE. |
| Replay response cache after revocation | Returns sensitive data to unprivileged client. | Authn/authz and revocation check before idempotency lookup. |
| Secret remains in RAM after revocation | HMAC can still compute even though policy denies. | Never treat secret availability as an auth grant; independent revocation gate. |

### 11.1. Revocation and gateway retries

Proxies sometimes retry an HTTP request verbatim after a connection error. Keeping the old nonce must be rejected by the atomic replay guard if the first attempt claimed it. Once a client is revoked, neither a retry with the **old nonce** nor a retry with a **fresh nonce and valid HMAC** may pass the client-status gate. Retries cannot “slip past” revocation by switching `kid`.

### 11.2. Do not penalize client B

When revoking A, never wipe caches by shared `keyId`, never wipe the **entire nonce store**, avoid restarting clusters when better alternatives exist, and never flip a global `denyAllClients` switch just to stop A. If exposure of a **shared global secret** across multiple clients is suspected, the incident scope is wider: acknowledge the real blast radius and revoke/rekey affected clients rather than pretending keys were isolated.

## 12. HTTP responses, auditing, and monitoring

### 12.1. Public responses must not become oracles

Never return responses like:

~~~json
{
  "error": "partner-42 was revoked at 2026-11-28T02:10:00Z",
  "remainingActiveKeys": ["key-2026-12"]
}
~~~

For unauthenticated callers, `unknown client`, `revoked client`, `unknown key`, and `bad signature` can all map to:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="payments-api"
Content-Type: application/json
Cache-Control: no-store

{"error":"INVALID_AUTHENTICATION"}
~~~

`HMAC-V1` is an illustrative scheme. On registry/nonce store unavailability, a generic 503 response may be suitable, while **never admitting** the request. **401** is an authentication outcome; if the HMAC is valid and the client is ACTIVE yet lacks business permission, **403 Forbidden** is typically appropriate.

### 12.2. Safe audit events

~~~json
{
  "event": "hmac_client_revoked",
  "environment": "prod",
  "audience": "payments-api",
  "clientScope": "partner-42",
  "oldState": "ACTIVE",
  "newState": "REVOKED",
  "oldRevision": 17,
  "newRevision": 18,
  "newRevocationEpoch": 3,
  "actor": "workload:security-client-revoker-prod",
  "reasonCode": "CREDENTIAL_COMPROMISE",
  "requestId": "req-opaque-123"
}
~~~

Audit records require **authenticated actor, scope, reason, revision/epoch, timestamp, outcome, and approval** (when required by process), while omitting raw shared secrets, full signatures, HTTP Authorization headers, or PII-bearing bodies. Attacker-sent raw client IDs can have high cardinality; restrict using them as metric labels.

### 12.3. Useful metrics

| Metric | Meaning |
| --- | --- |
| Revoked-client verification attempts | Client/attacker continues using revoked credentials. |
| Per-client revoked/active counts | Track impacted scope; avoid accidentally deleting client B. |
| Revocation propagation lag p95/p99 | How long a replica stays ACTIVE after control-plane commit. |
| Client policy epoch drift | Which revisions gateways/backends are currently enforcing. |
| Unauthorized revoke attempts | Clients or unauthorized workloads attempting lifecycle mutations. |
| Key provisioning attempts after revoke | Does rotation/onboarding ignore the client-level tombstone? |
| HMAC failure/unknown key/replay | Distinguish canonical errors, key IDs, nonces, or attacks. |
| Secret manager/nonce store outages | Verify fail-closed behavior. |
| In-flight operations at revoke time | Risk of post-revocation commit / reconciliation needs. |
| Post-revocation business side effects | Critical incident requiring investigation if SLA forbids post-revocation commits. |

Audits and telemetry must enforce access controls and retention; never expose raw key IDs or customer metadata on public dashboards.

## 13. Per-client revocation test matrix

In real distributed systems, add integration tests for **DB transactions/CAS, multi-region caches, gateway failover, client policy epochs, and business commit gates**. The Java example tests only within one JVM.

| Case | Setup and action | Expected result |
| --- | --- | --- |
| Both clients active | A and B sign with separate secrets | Both verify when policy is valid. |
| One client with old/new keys | A has A1 `RETIRING` and A2 `ACTIVE` | Both verify before revocation. |
| Two clients share `keyId` text | A2 and B1 share ID text yet differ in secret | Lookup uses client scope; never picks wrong secret. |
| Revoke **one key** of A | Only A1 revoked | A1 rejected; A2 and B1 still accepted. |
| **Revoke client A** | A status `ACTIVE→REVOKED` | Both A1/A2 rejected; B1 still accepted. |
| Revoking A leaves B intact | Send fresh request from B | Authentication PASSES, independent nonce. |
| Revoke A then rotate A3 | Controller attempts to provision A3 | Denied; client-level tombstone holds. |
| Re-onboard A after revoke | Reuse same scope/client ID | Denied; requires controlled new workflow/generation. |
| Repeat revoke after lost ACK | Same scope, state already revoked | Idempotent `ALREADY_REVOKED`, epoch not reset. |
| Stale admin revision | Expected revision mismatches | CAS conflict, no overwrite. |
| Unauthorized actor | Client calls revoke API directly | Access denied, state unchanged. |
| Unknown client | Claimed ID has no record | Rejected, no auto-registration or default secret. |
| Wrong scope | Payments key sent to admin API | Rejected by server-side audience. |
| Signed client ID altered | Swap A to B keeping A's tag | HMAC fails or wrong scope; never blindly tries B's secret. |
| Body tampered | Modify JSON after signing | Bad signature, nonce not claimed. |
| Known key bad MAC | Full 32-byte tag with flipped byte | Rejected, never tries another client's secret. |
| Fresh timestamp while client revoked | A signs fresh nonce/timestamp | **REVOKED**, cannot bypass. |
| Signed timestamp before revocation | A sends delayed request with valid HMAC | Rejected per **current server policy**, no backdating. |
| Duplicate nonce across A old/new | Same A + same nonce, two key versions | Second treated as replay within window. |
| Identical nonce across A and B | Same nonce text, two distinct clients | Both may pass when MACs valid; independent namespaces. |
| Nonce TTL too short | Evicted before freshness cutoff | Test catches replay gap. |
| 8 concurrent requests post-revoke | 4 A + 4 B requests | All A rejected, all B pass under consistent store/policy. |
| Revoke between HMAC and claim | Concurrency race | Epoch re-check catches revocation committed before re-check. |
| Revoke after re-check before payment commit | Late race | Only a commit-time authoritative fence meets strict policy. |
| Registry outage | Unable to read client status | Fail closed; never treat cached key as sufficient. |
| Nonce store outage | Unable to claim nonce | Fail closed; no side effects. |
| Gateway stale ACTIVE | Replica has not yet received new epoch | Test revocation SLA/version barrier/traffic gating. |
| Global vs. audience revocation | A remains active in admin-api | Per contract; global requires parent deny. |
| Idempotency cache after revocation | A retries same K with fresh nonce | Authn rejects before reading/returning cached response. |
| Business authz post-verification | Active B lacks tenant permission | Authentication PASS, authorization DENY. |
| Old secret compromised | Attacker mints new HMAC for A | Revoked A is rejected even with valid tag. |

### Self-check questions

1. Why does revoking `partner-42`'s `key-2026-11` not equal revoking **the entire client**?
2. Why should client-level `REVOKED` be stored independently of A1/A2 states to prevent rotation bugs?
3. If `partner-42` and `partner-77` both use `key-2026-12`, how must key lookup and revocation distinguish them?
4. Why is `X-Client-Id` a lookup hint rather than an authenticated identity before HMAC verification?
5. What two distinct problems do `revision` and `revocationEpoch` solve?
6. A request verified before revocation has not committed its payment yet: may it proceed, and what mechanism ensures “no commit after revocation”?
7. If a gateway caches client ACTIVE for 30 minutes, is claiming “instant revocation” accurate?
8. Why must retries with a fresh timestamp/nonce and still-valid HMAC not pass client-level revocation?
9. Why must the idempotency response cache not return a body to client A after revocation?
10. During a secret manager outage, may cached secrets be used while skipping client-status checks for availability?

## 14. Design and implementation checklist

- [ ] Lock down revocation scope: **single key**, **client within audience/environment**, or **entire account**; document in the API/security contract without over-claiming scope.
- [ ] Maintain an independent `ClientPolicy` per `(environment,audience,clientId)` with `status, revision, epoch, revokedAt`; keep tombstones for the required retention window.
- [ ] Key records sit under `(scope,keyId)`; never look up or delete all keys merely because `kid` text overlaps across clients.
- [ ] Verification paths always check **client-level ACTIVE** and **key-level ACTIVE/RETIRING, validity, scope**, never key-material existence alone.
- [ ] Revocation requires a dedicated `REVOKE_CLIENT`-privileged principal authenticated via trusted IAM/mTLS/SSO; never let clients toggle lifecycle via headers.
- [ ] Commit revocations with atomic CAS/transactions plus audit/outbox in the same transaction; make retries idempotent and prevent snapshot rollbacks from reviving REVOKED clients.
- [ ] Every `provision/activate/rotate` checks authoritative client state inside the same serialization boundary, preventing A3 creation after client A is revoked.
- [ ] Establish a revocation propagation SLA: cache TTL/version invalidation, gateway routing/barriers, multi-region consistency; **fail closed** when client status is unknown.
- [ ] Where policy forbids side effects after revocation, implement an **authoritative business commit-time fence**/epoch check coordinated with revocation, not just a pre-HMAC check.
- [ ] Canonical requests sign method, raw URI/query, audience, client ID, key ID, timestamp, nonce, content type/body SHA-256; reject duplicate security headers.
- [ ] HMAC-SHA256 uses full 32-byte tags, strict padded Base64, and `MessageDigest.isEqual`; never fall back to another key on `kid`/HMAC failure.
- [ ] Server clock enforces timestamp freshness; nonces are atomically claimed after valid HMAC in namespace `(audience,authenticatedClientId,nonce)` without key ID.
- [ ] Nonce retention covers `P+F+margin` or up to `signedTs+P+margin`; shared store across replicas fails closed on outages.
- [ ] Prevent revoked clients from reading **idempotency response caches** or sensitive data prior to current authentication and authorization.
- [ ] Secret manager/KMS enforces least privilege; never expose raw secrets/logs, and never treat cached secret presence as proof a client is active.
- [ ] Gateways/backends enforce clear trust boundaries, strip spoofed identity headers, use mTLS/authenticated hops, block direct bypass, and preserve signed request semantics.
- [ ] Public HTTP errors never leak whether a client/key is revoked; detailed classification stays in redacted internal audits/telemetry.
- [ ] Measure revocation lag, policy epoch drift, unauthorized admin calls, post-revocation key provisioning attempts, HMAC/replay events, and post-revocation business commits.
- [ ] Test key revocation vs. client revocation, A/B isolation, colliding key IDs, 8-way concurrency, in-flight/TOCTOU races, multi-region stale caches, HMAC tampering, nonce TTLs, registry/nonce outages, and business authorization.

**Conclusion:** **Per-client revocation** in a multi-tenant HMAC system is a decision about **identity and authentication scope**, not just deleting or rotating one secret. To revoke `partner-42` while continuing to serve `partner-77`, the system needs **independent client policies, scoped key lookups, atomic non-revivable transitions, consistent revocation state across verifiers, and commit gates where required**, alongside canonical HMAC requests, timestamp/nonce anti-replay, authorization, and idempotency. An old secret lingering in memory **is not authority to authenticate**; current revocation policy alone decides whether a client may still be served.
