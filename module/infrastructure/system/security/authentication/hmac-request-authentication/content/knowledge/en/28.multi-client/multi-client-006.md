# Per-Client Rotation

## 1. Context: each client must rotate keys independently

In an **HMAC HTTP request authentication** system serving multiple partners, each client holds one or more **shared secrets** to sign canonical requests. When a secret is due for replacement or suspected of exposure, **per-client rotation** is required: replace the key material and key version for **only the affected client** without changing keys, disrupting traffic, or expanding privileges for the remaining clients.

Suppose a payment API serves three partners:

```text
Client           Current signing key     Verify-only key
----------------------------------------------------------
client-42        k-2026-11               k-2026-10
client-99        k-2026-11               (none)
client-100       k-2026-08               k-2026-07
```

Notice that `client-42` and `client-99` may share the **same key ID string** `k-2026-11` yet **must never share raw secrets** or suffer cross-lookup confusion. If an application enforces globally unique key IDs, it imposes a stronger constraint; **at a minimum**, the key resolver must identify the exact ownership scope.

The lesson **“Per-client rotation”** belongs to the **Multi-client** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The module designs HTTP request authentication with **HMAC and a shared secret**, **canonical requests comprising method, URI, headers, and/or body per signing contract**, signature verification, replay protection with timestamps/nonces, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Learning objectives:**

- Explain why there should not be **one system-wide shared secret** for all partners.
- Define **namespace and ownership** for each key by authenticated client, tenant, environment, purpose, and key version.
- Design **client-specific rotation** with states PENDING, CURRENT_SIGNER, VERIFY_ONLY, REVOKED, and bounded grace periods.
- Distinguish the **key currently picked by the sender to sign** from **keys the server still accepts for verification**.
- Use **atomic compare-and-set/transactions** to prevent two rotation operations from concurrently changing a client's current signing key.
- Write Java 17 and JUnit 5 for scoped lookup, HMAC signing/verification, and cross-client substitution tests.
- Apply timestamp/nonce anti-replay, idempotency, authorization, and secret management across key rotation.
- Plan per-client rollouts, monitor cache/multi-region propagation lag, and handle compromises.

> **Critical invariant:** Rotating `client-42` **does not** alter `client-99`'s keys; a request asserting `clientId/keyId` is authenticated only by a key version **belonging to that exact client** and still verify-eligible, and only then assigned a principal and checked for business authorization.

## 2. Multi-client rotation differs from rotating one global secret

With one global key, all clients can suffer downtime if the secret changes abruptly:

```text
BAD: global HMAC secret
  client-42  ─┐
  client-99  ─┼── shared-secret-G ── verifier
  client-100 ─┘

Leak of client-42 => attacker can impersonate other clients
unless the protocol/key resolver has separate binding.
```

Per-client design:

```mermaid
flowchart LR
    A[client-42] --> A1[Keyset A: old + new]
    B[client-99] --> B1[Keyset B]
    C[client-100] --> C1[Keyset C]
    A1 --> V[HMAC verifier + trusted key resolver]
    B1 --> V
    C1 --> V
    V --> Z[Authenticated principal + authorization]
```

| Topic | Global secret | Per-client rotation |
| --- | --- | --- |
| Blast radius on secret leak | Very large | Bounded to the client's keyset if properly isolated |
| Rotation schedule | All at once | Driven by each client's needs |
| Key state | Easily collapses to one global flag | Per `(client, purpose, environment, version)` |
| Tracking rollout progress | Hard to attribute failures | Per client and key ID |
| Emergency revocation | Risks breaking everyone | Can block only the affected client/key |
| Operational complexity | Less metadata yet high risk | Requires catalog, ownership, audit, caching, and CAS |
| Cross-tenant authorization | Still mandatory | Still mandatory, separate from HMAC |

### 2.1. Separate keys are not enough if the resolver is flawed

If two clients have separate secrets yet the verifier merely runs:

```java
// WRONG: keyId may collide across two clients.
byte[] secret = secretStore.getByKeyId(keyId);
```

an unscoped lookup can fetch the wrong key, causing random 401s or trust-boundary vulnerabilities.

In multi-client systems, the resolver must bind **client identity + key version + environment/purpose**, and confirm **record ownership** before fetching the secret.

### 2.2. Rotation never grants new permissions

Issuing a new key to a client **does not** grant additional permissions. `client-42` remains restricted to its own merchant/resources. Issuing, rotating, or revoking keys **never replaces business-API authorization**.

## 3. Identifying identity, namespace, and key scope

Distinguish:

| Data | Trusted source after authentication | Purpose |
| --- | --- | --- |
| `X-Client-Id` | Client-claimed pre-HMAC; verified via key ownership/MAC | Lookup hint |
| `X-Key-Id` | Client-claimed pre-HMAC | Select secret version |
| `principalId` | Metadata of HMAC-verified credential | Authenticated identity |
| `tenantId` | Trusted catalog/authorization service | Data/permission partitioning |
| `environment` | Endpoint/workload config, never arbitrarily from Internet | Separate staging/production |
| `purpose` | Allowed server route/protocol | Separate PAYMENT_REQUEST, WEBHOOK, … |
| `secretLocator` | Server-side catalog/secret manager | Read or invoke key material |
| `currentSigningKeyId` | Authoritative state of client keyset | Key sender should use for new requests |

Suggested **key ownership tuple**:

```text
KeyLookup = (
  authenticated-client registration: clientId,
  environment: PRODUCTION,
  purpose: PAYMENT_REQUEST_AUTH,
  keyId: k-2026-11
)
```

Inside the HTTP verifier, `clientId` is **unverified** at lookup time, yet the catalog can treat it as a **bounded hint** to find the **candidate key belonging to that client**. Only after the HMAC matches is `principalId` copied from the record into the security context.

### 3.1. Must Key IDs be globally unique?

Two valid contracts exist:

**Contract A — Globally unique Key ID:** `keyId` uniquely identifies a key record, yet the verifier **still validates signed client/tenant ownership**.

**Contract B — Key ID unique within a client scope:** two clients may share `k-2026-11`. The verifier must look up by `(clientId,environment,purpose,keyId)`.

This lesson chooses **Contract B** to illustrate common pitfalls in multi-client systems. `clientId` and `keyId` **are not secrets**. Security rests on key ownership, random secrets, and HMAC verification.

### 3.2. Never accept an arbitrary secret locator over HTTP

Never do:

```text
GET secret(path = request.header("X-Secret-Path"))
```

An attacker could turn the verifier into a **confused deputy** reading another tenant's secret. Secret locators must come solely from the trusted catalog after checking namespace and state.

## 4. Threat model: failure modes specific to per-client rotation

| Threat | Scenario | Invariant to maintain |
| --- | --- | --- |
| **Cross-client key confusion** | `client-42` and `client-99` share a key ID; resolver queries key ID alone | Lookup must verify client ownership and scope |
| **Global rotation accident** | Operator intends to rotate client-42 yet updates all clients | Mutations must enforce client scope |
| **Unauthorized rotation** | Caller without permissions on client-99 activates a key for client-99 | RBAC/ABAC scoped to target client |
| **Compromised old key** | Secret A leaks yet API keeps a long grace window | Emergency-revoke A immediately per policy |
| **Stale cache** | Region 2 still treats A as active after revocation | Revocation propagation and fail-closed contract |
| **Duplicate active keys** | Two operators rotate client-42 A→B and A→C simultaneously | CAS on the exact client keyset |
| **Key ID/secret mismatch** | Metadata for B points to A's or another client's secret | Immutable locator/version and readback/proof |
| **Nonce scope bug** | Nonce from A gets reused after switching to B | Replay scope by authenticated principal when policy requires |
| **Idempotency scope bug** | Payment retry switching HMAC key alters business operation key | Idempotency scope stable by principal |
| **Snapshot rollback** | Backup restores REVOKED key A back to ACTIVE | Authoritative revocation ledger and restore policy |
| **Environment confusion** | Staging request uses production secret because IDs match | Server-derived environment scope |
| **Scheme downgrade** | Unknown key ID causes verifier to try legacy HMAC/short tag | Single scheme/version allowlist, fail closed |
| **Side-channel enumeration** | Public errors reveal whether client/key exists | Uniform error contract, rate limits, internal observability |
| **Client fleet version skew** | Some client-42 instances still sign with A after cutover | Grace window, telemetry, migration plan |

**Per-client rotation has failed** if requests for client-42 are still accepted under the old key **after the committed revocation time**, or if client-42's new key can authenticate an identity it does not own.

## 5. States within each client's keyset

No single enum is mandated by HTTP. This lesson adopts an explicit contract:

```mermaid
flowchart LR
    A[PENDING] --> B[READY]
    B --> C[CURRENT_SIGNER]
    C --> D[VERIFY_ONLY]
    D --> E[EXPIRED]
    A --> X[ABORTED]
    B --> X
    C -- compromise --> R[REVOKED]
    D -- compromise --> R
```

| State | Sender uses for new requests? | Verifier accepts MAC? | Notes |
| --- | --- | --- | --- |
| `PENDING` | No | No | Newly created or not yet ready |
| `READY` | No | **Not yet** under this contract | Provisioned and eligible for activation |
| `CURRENT_SIGNER` | Yes, within sign window | Yes, within verify window | At most one current signer per scope |
| `VERIFY_ONLY` | Client **should not** sign new requests | Yes until end of grace | Instances that have not yet cut over may still sign with A |
| `REVOKED` | No | **No** | Emergency or intentional revocation |
| `EXPIRED` | No | No | Verification window ended |

Two **policy predicates** are needed:

```text
canSign(key, now) =
  state == CURRENT_SIGNER
  AND signFrom <= now < signUntil
  AND canVerify(key, now)

canVerify(key, now) =
  state IN (CURRENT_SIGNER, VERIFY_ONLY)
  AND verifyFrom <= now < verifyUntil
  AND NOT revoked
```

**`VERIFY_ONLY` does not mathematically prevent a client holding the old secret from computing new HMACs.** It is a rule that senders switch to the new key while verifiers still accept A during grace. Grace periods must therefore be **bounded** and never granted to keys known to be compromised.

### 5.1. Only one current signer per client scope

For scope `(clientId,environment,purpose)`, enforce **at most one current signing key** in that scope. Other keys may stay `VERIFY_ONLY` during verification overlap.

If a client runs two applications with **two distinct purposes**, enforce the single-signer rule **per purpose**, rather than forcing all apps to share one secret.

### 5.2. Unprovisioned credentials must never become ACTIVE

A record existing in the catalog or secret manager **is not enough** to move `PENDING/READY` to `CURRENT_SIGNER`. Ensure the exact version's key material is persisted, the caller is authorized, the client received the key, and verifiers can use it when traffic shifts.

## 6. Independent rotation timeline: client-42 A → B

Suppose client-42 uses:

```text
Old A: k-2026-10
New B: k-2026-11
Other client-99: k-2026-11 (different secret, UNCHANGED)
```

A planned rotation proceeds as:

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / rotation workflow
    participant D as Key catalog
    participant S as Secret manager
    participant C as client-42 sender fleet
    participant V as HMAC verifier fleet
    O->>D: Check authorization on target client-42
    O->>S: Generate/store secret B with separate locator
    O->>D: Register key B = PENDING, immutable keyId
    O->>C: Deliver B over protected channel, require enrollment/ack
    C-->>O: Proof-of-possession or readiness ack
    O->>D: Atomic CAS: current A -> B; A VERIFY_ONLY
    D-->>V: Invalidate/update key metadata
    O-->>C: Cutover: sign new requests with B
    C->>V: POST signed with keyId B + fresh nonce
    V->>V: Verify B and check replay/authorization
    Note over C,V: Grace: in-flight A traffic still verifies before expiry
    O->>D: Grace ends, expire/revoke A
    D-->>V: Invalidate A across all regions
```

An operator lacking permissions on client-99 **cannot** incidentally modify client-99's keyset. After switching A→B, the count of active signer/verify-only keys for client-99 remains unchanged.

### 6.1. Happy-path timeline

| Point in time | client-42 key A | client-42 key B | client-99 key |
| --- | --- | --- | --- |
| Before rotation | CURRENT_SIGNER | Not present | CURRENT_SIGNER |
| After provisioning B | CURRENT_SIGNER | PENDING/READY | CURRENT_SIGNER |
| After cutover | VERIFY_ONLY | CURRENT_SIGNER | CURRENT_SIGNER |
| Grace ends | EXPIRED/REVOKED | CURRENT_SIGNER | CURRENT_SIGNER |

### 6.2. What if client-42 runs multiple apps/backends?

Some pods of client-42 may not have received B when an operator starts cutover. The server cannot update client-side processes in a SQL transaction. You need:

- Secure key distribution to the **entire sender fleet**.
- Canary tests on a subset of requests/enrollment channel.
- Explicit cutover markers/announcements.
- A grace period long enough for rollouts and network queues per policy.
- Metrics on the ratio of A/B keys per region and client application.
- A hard cutoff for A plus a support plan for lagging clients.

## 7. Catalog, ownership, and per-client current pointer

An illustrative schema can separate **key versions** from the **current signing pointer**:

```sql
-- Pseudo-SQL; time types, FKs, and constraints depend on your DB.
CREATE TABLE hmac_key_version (
    client_id        VARCHAR(100) NOT NULL,
    environment      VARCHAR(40)  NOT NULL,
    purpose          VARCHAR(80)  NOT NULL,
    key_id           VARCHAR(100) NOT NULL,
    principal_id     VARCHAR(100) NOT NULL,
    tenant_id        VARCHAR(100) NOT NULL,
    algorithm        VARCHAR(40)  NOT NULL,
    state            VARCHAR(40)  NOT NULL,
    secret_locator   VARCHAR(500) NOT NULL,
    verify_from      TIMESTAMP NOT NULL,
    verify_until     TIMESTAMP NOT NULL,
    version          BIGINT NOT NULL,
    PRIMARY KEY(client_id, environment, purpose, key_id)
);

CREATE TABLE hmac_signing_scope (
    client_id          VARCHAR(100) NOT NULL,
    environment        VARCHAR(40)  NOT NULL,
    purpose            VARCHAR(80)  NOT NULL,
    current_key_id     VARCHAR(100) NOT NULL,
    scope_version      BIGINT NOT NULL,
    PRIMARY KEY(client_id, environment, purpose)
);
```

This is a **conceptual model**, not a production migration. It needs FKs/composite ownership, indexes, state constraints, unique principals, proper time types, encryption policies, and DB-specific consistency guarantees.

**Two invariants to keep consistent:**

1. `hmac_signing_scope.current_key_id` points to a **key version belonging to that exact client/scope** in state `CURRENT_SIGNER`.
2. A rotation transaction never produces two current signing keys in one scope or points to a REVOKED/PENDING key.

### 7.1. CAS update of the current pointer

Suppose the current scope version is `12` and A is current. Switching to B succeeds only if state has not been changed by another operator:

```sql
-- Inside a locked transaction checking ownership/READY B.
UPDATE hmac_signing_scope
SET current_key_id = :new_key_id,
    scope_version = scope_version + 1
WHERE client_id = :client_id
  AND environment = :environment
  AND purpose = :purpose
  AND current_key_id = :expected_old_key_id
  AND scope_version = :expected_scope_version;
```

The updated row count **must equal 1**. If 0, there is a conflict or wrong scope; **never** treat 0 as success. Within the transaction, update states of A and B with expected-version checks and appropriate database constraints.

### 7.2. Unique key version vs. unique signer

`PRIMARY KEY(client_id, environment, purpose, key_id)` prevents two versions from sharing an ID **within the same scope**, yet **does not by itself** prevent two rows from holding state `CURRENT_SIGNER`.

If relying on status rows instead of a pointer, use a **partial unique index** for current signer (if supported by your DB) and transactional locking when swapping A→B. A current pointer in an authoritative row makes atomic selection switching easier, while the versions' states must still stay aligned.

### 7.3. When two clients share a key ID

`client-42/k-2026-11` and `client-99/k-2026-11` are **two distinct rows**. Never create a `Map<String,Secret>` keyed by key ID alone or share a cache key `"k-2026-11"`.

## 8. Transaction boundaries and secret provisioning

Rotation modifies **at least two state stores**:

- **Key catalog** in the database.
- **Secret material** in Vault/KMS/secret manager.

They usually do not share a distributed transaction. If metadata marks `READY` before the secret store holds secret B, requests using B fail. If secret B writes successfully yet the catalog transaction rolls back, an **orphan secret** remains.

A resilient workflow:

```text
1. AuthZ operator on client-42
2. Claim rotationOperationId (idempotent operation)
3. Catalog INSERT B = PENDING under unique tuple
4. Generate 32 random secret bytes via CSPRNG
5. Put immutable secret B in secret manager with trusted locator
6. Readiness check / enrollment; catalog B = READY
7. CAS current A -> B; A = VERIFY_ONLY; B = CURRENT_SIGNER
8. Sender fleet cutover + monitoring
9. Expire/revoke A after grace and invalidate caches
```

Never mark `CURRENT_SIGNER` without confirming steps 5 and 6 completed.

### 8.1. Retries on provisioning timeout

An operator sends a rotation request, the server writes B, and the response is lost. Retries **must reuse `rotationOperationId`**, query the state of that same operation, and **never generate a new key C on every HTTP timeout**.

A 503 from the secret manager also does not prove the put never happened. Use **idempotent immutable secret writes** with operation IDs, versioning, and reconciliation.

### 8.2. When the client loses the new secret

Do not add an endlessly readable `GET /credentials/{keyId}/secret` endpoint. Some systems use **one-time delivery** over an authenticated TLS channel with acknowledgment of possession. If delivery is lost, **revoke the PENDING/READY key B and mint a new key C**, or use a controlled authenticated re-delivery channel with bounded retention. **Never guarantee absolutely** that “the client saw the secret exactly once” based on a `delivered` flag alone.

## 9. Request verification flow while multiple clients rotate keys

An API request contains:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: k-2026-11
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <hmac-sha256-base64>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

The server should:

```mermaid
flowchart TD
    A[HTTP raw request] --> B[Strict parse + reject duplicate signed headers]
    B --> C[Validate clientId/keyId syntax, method/URI/body limits]
    C --> D[Trusted lookup by clientId, environment, purpose, keyId]
    D --> E{Key matches owner and verify-eligible?}
    E -- No --> X[Reject]
    E -- Yes --> F[Get secret B via exact locator or HSM VerifyMac]
    F --> G[Canonical request from method/URI/headers/raw body]
    G --> H{Full 32-byte HMAC match?}
    H -- No --> X
    H -- Yes --> I[Check signed timestamp in window]
    I --> J[Atomically reserve nonce by authenticated principal]
    J --> K{Fresh nonce?}
    K -- No --> X
    K -- Yes --> L[Authenticated principal from key record]
    L --> M[Authorize merchant/resource/scope]
    M --> N[Business operation + idempotency]
```

**Right:** for a request carrying `keyId=k-2026-10`, the verifier selects key A of **client-42** if A is still `VERIFY_ONLY` and within grace. If A is revoked, reject. The verifier **does not** switch to trying key B merely because A is no longer valid.

**Wrong:** authenticating against “whichever key is currently active” while ignoring the signed keyId, or trying secrets across all clients until one matches.

### 9.1. Identity before and after MAC verification

```text
Before HMAC:
  clientId = UNTRUSTED_LOOKUP_HINT
  keyId    = UNTRUSTED_LOOKUP_HINT

After HMAC + valid key state:
  principalId = AUTHENTICATED_FROM_TRUSTED_RECORD

After authorization:
  mayCreatePaymentForMerchant = true/false
```

Never let untrusted `X-Client-Id` grant permissions directly, and never turn a `catalog.find` match into a principal before comparing the signature.

### 9.2. Signed key ID and client ID

Both `X-Client-Id` and `X-Key-Id` should appear in the canonical request per contract. If an attacker mutates `clientId/keyId` while keeping the old MAC, the expected MAC must change or the resolver must reject the mismatched identity.

**Never protect only the body while leaving key-selection metadata unsigned.** In multi-client systems, binding identity/key metadata into signed input prevents ambiguous interpretation.

## 10. Golden HMAC vectors: two clients may share a key ID without sharing a key

To test per-client architecture, this lesson provides **three public fixtures**. Never use these raw keys/timestamps/nonces in production.

The **illustrative protocol `HMAC-MULTICLIENT-V1`** has **exactly 10 lines** in the canonical message, joined by LF with **no trailing LF**:

```text
HMAC-MULTICLIENT-V1
POST
/v1/payments
merchantId=<merchant-id>
content-type:application/json
client-id:<client-id>
key-id:<key-id>
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
<body-sha256-lowercase-hex>
```

The contract pins raw path `/v1/payments`, raw query `merchantId=m-42` or `merchantId=m-99`, Content-Type `application/json`, and SHA-256 over **exact raw body bytes**; never let clients send a body hash for the server to trust.

### 10.1. client-42 — old key A

```text
clientId: client-42
merchant: m-42
keyId:    k-2026-10

Raw secret A (32 bytes, HEX):
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
```

Body **56 UTF-8 bytes**, no newline:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

SHA-256 of body:

```text
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Canonical request **239 bytes**; padded standard Base64 of full HMAC-SHA-256 tag:

```text
AFrMIs6At2Zyi/rLjwopxetZOkvTYBFqDx3TM5JhAr4=
```

### 10.2. client-42 — new key B

```text
clientId: client-42
merchant: m-42
keyId:    k-2026-11

Raw secret B (32 bytes, HEX):
ffeeddccbbaa99887766554433221100ffeeddccbbaa99887766554433221100
```

Body **identical to A**, canonical still **239 bytes**. Expected HMAC Base64:

```text
SuKv8MPVAVBb3W1l7/MFkRRWvSyUTxKb189Ptwl0q/g=
```

Because both key ID and raw secret changed, signature B differs from A. A valid signature **does not prove key B is ACTIVE** — the verifier must still check metadata state.

### 10.3. client-99 — same key ID text, separate secret C

```text
clientId: client-99
merchant: m-99
keyId:    k-2026-11

Raw secret C (32 bytes, HEX):
102132435465768798a9bacbdcedfe0f102132435465768798a9bacbdcedfe0f
```

Body **56 UTF-8 bytes**, no newline:

```json
{"orderId":"O-99","amountMinor":250000,"currency":"VND"}
```

SHA-256 of body:

```text
da4f7bca238d4e349f4664bcfb90255256afd3f5a690610bfade335f41a37f3a
```

Canonical **239 bytes**; expected HMAC Base64:

```text
nGXaURo5r2rUemsJu9cnUNiwdqJZiPMVe00v3CUaEZ8=
```

### 10.4. Meaning of the vector suite

| Fixture | Client | Key ID | Raw secret | Expected signature |
| --- | --- | --- | --- | --- |
| A | `client-42` | `k-2026-10` | A | `AFrMIs6At2Zyi/rLjwopxetZOkvTYBFqDx3TM5JhAr4=` |
| B | `client-42` | `k-2026-11` | B | `SuKv8MPVAVBb3W1l7/MFkRRWvSyUTxKb189Ptwl0q/g=` |
| C | `client-99` | `k-2026-11` | C | `nGXaURo5r2rUemsJu9cnUNiwdqJZiPMVe00v3CUaEZ8=` |

The tags above **are computed independently from raw key bytes and canonical bytes**. If a server looks up `keyId=k-2026-11` and picks C when the request claims `clientId=client-42`, it violates ownership; the HMAC will fail fixture B. If another layer uses C's metadata to authorize client-42, that is also an **authorization vulnerability**, not merely an interoperability issue.

## 11. Java 17: modeling per-client key ownership and rotation policy

The data model below keeps raw secrets out of the key catalog. It separates **key lifecycle** from **authentication requests**.

```java
import java.time.Instant;
import java.util.Objects;

public final class ClientKeyPolicyV1 {
    private ClientKeyPolicyV1() {}

    public enum State {
        PENDING, READY, CURRENT_SIGNER,
        VERIFY_ONLY, REVOKED
    }

    public record KeyScope(
            String clientId, String environment,
            String purpose) {
        public KeyScope {
            Objects.requireNonNull(clientId);
            Objects.requireNonNull(environment);
            Objects.requireNonNull(purpose);
            if (!clientId.matches("[A-Za-z0-9._-]{1,80}")
                    || !environment.matches("[A-Z_]{2,32}")
                    || !purpose.matches("[A-Z_]{2,64}")) {
                throw new IllegalArgumentException("Invalid key scope");
            }
        }
    }

    public record KeyVersion(
            KeyScope scope,
            String keyId,
            String principalId,
            String tenantId,
            String secretLocator,
            State state,
            Instant verifyFrom,
            Instant verifyUntil,
            long version) {

        public KeyVersion {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(secretLocator);
            Objects.requireNonNull(state);
            Objects.requireNonNull(verifyFrom);
            Objects.requireNonNull(verifyUntil);

            if (!keyId.matches("[A-Za-z0-9._-]{1,80}")
                    || principalId.isBlank() || tenantId.isBlank()
                    || secretLocator.isBlank()
                    || !verifyFrom.isBefore(verifyUntil)
                    || version < 0) {
                throw new IllegalArgumentException("Invalid key version");
            }
        }
    }

    public static boolean canVerify(
            KeyVersion key, Instant serverNow) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(serverNow);
        return (key.state() == State.CURRENT_SIGNER
                 || key.state() == State.VERIFY_ONLY)
                && !serverNow.isBefore(key.verifyFrom())
                && serverNow.isBefore(key.verifyUntil());
    }

    public static boolean isCurrentSigner(
            KeyVersion key, Instant serverNow) {
        return key.state() == State.CURRENT_SIGNER
                && canVerify(key, serverNow);
    }
}
```

**Meaning:** `canVerify` enforces key state/validity; `KeyScope` binds **client ID, environment, purpose**. `principalId` must only be trusted after the request's MAC matches the secret tied to that record.

Production requires additional fields such as approval, signFrom/signUntil, emergency revoked version, immutable secretRef version, and transition audits if policy demands; do not assume a single enum models the full lifecycle.

### 11.1. How should the current signer be selected?

When a client backend signs a new request, it must pick **exactly one `CURRENT_SIGNER` key** within its scope:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class ClientSigningSelectorV1 {
    private ClientSigningSelectorV1() {}

    public static ClientKeyPolicyV1.KeyVersion choose(
            ClientKeyPolicyV1.KeyScope scope,
            List<ClientKeyPolicyV1.KeyVersion> candidates,
            Clock clock) {

        Objects.requireNonNull(scope);
        Objects.requireNonNull(candidates);
        Instant now = Objects.requireNonNull(clock).instant();

        ClientKeyPolicyV1.KeyVersion found = null;
        for (var key : candidates) {
            if (key == null) {
                throw new IllegalStateException("Null catalog key");
            }
            if (!scope.equals(key.scope())
                    || !ClientKeyPolicyV1.isCurrentSigner(key, now)) {
                continue;
            }
            if (found != null) {
                throw new IllegalStateException(
                        "Two current signing keys for one client scope");
            }
            found = key;
        }

        if (found == null) {
            throw new IllegalStateException(
                    "No current signing key for this client");
        }
        return found;
    }
}
```

**Never pick “the newest key in lexicographic order”.** The newest key might be PENDING or REVOKED. Never pick VERIFY_ONLY merely because CURRENT_SIGNER is temporarily unavailable.

## 12. Java 17: canonical request with signed client ID and key ID

To verify the test vectors from Section 10, the V1 example intentionally limits method/path/query/Content-Type transparently; it is **not** a general canonicalization library for every API.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiClientHmacV1 {
    private MultiClientHmacV1() {}

    public record Request(
            String method,
            String rawPath,
            String rawQuery,
            String contentType,
            String clientId,
            String keyId,
            String timestampSeconds,
            String nonce,
            byte[] bodyBytes) {
        public Request {
            Objects.requireNonNull(bodyBytes);
            bodyBytes = bodyBytes.clone();
        }

        @Override public byte[] bodyBytes() {
            return bodyBytes.clone();
        }
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        Objects.requireNonNull(r);

        // Illustrative endpoint contract; never rewrite URI implicitly.
        if (!"POST".equals(r.method())
                || !"/v1/payments".equals(r.rawPath())
                || r.rawQuery() == null
                || !r.rawQuery().matches("merchantId=m-[0-9]{1,12}")
                || !"application/json".equals(r.contentType())
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,80}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,80}")
                || r.timestampSeconds() == null
                || !r.timestampSeconds().matches(
                        "0|[1-9][0-9]{0,11}")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        // 128-bit nonce, Base64URL unpadded, canonical.
        final byte[] rawNonce;
        try {
            rawNonce = Base64.getUrlDecoder().decode(r.nonce());
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException(
                    "Invalid nonce encoding", malformed);
        }
        if (rawNonce.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(rawNonce).equals(r.nonce())) {
            throw new IllegalArgumentException("Noncanonical nonce");
        }

        String hash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(r.bodyBytes()));

        String canonical = String.join("\n",
                "HMAC-MULTICLIENT-V1",
                r.method(),
                r.rawPath(),
                r.rawQuery(),
                "content-type:" + r.contentType(),
                "client-id:" + r.clientId(),
                "key-id:" + r.keyId(),
                "x-timestamp:" + r.timestampSeconds(),
                "x-nonce:" + r.nonce(),
                hash);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmacSha256(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret);
        Objects.requireNonNull(canonical);
        if (secret.length != 32) {
            throw new IllegalArgumentException(
                    "V1 requires 32-byte key");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static String sign(byte[] secret, Request r)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                hmacSha256(secret, canonicalBytes(r)));
    }

    public static boolean matchesFullMac(
            byte[] expected, String base64Signature) {
        if (expected == null || expected.length != 32
                || base64Signature == null
                || base64Signature.length() != 44
                || !base64Signature.matches(
                        "[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] got;
        try {
            got = Base64.getDecoder().decode(base64Signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        boolean canonical = got.length == 32
                && Base64.getEncoder().encodeToString(got)
                        .equals(base64Signature);
        return canonical && MessageDigest.isEqual(expected, got);
    }
}
```

**Security note:** `MultiClientHmacV1.canonicalBytes` signs client ID, key ID, method, raw URI, Content-Type, timestamp, nonce, and SHA-256 of the body bytes. Client and server must agree on a **specific canonical contract**; if a gateway mutates path/query/body after signing, the signature fails.

The query/path regexes here intentionally accept a narrow contract; production needs parsers handling percent encoding, duplicate query parameters, signed host/scheme, proxy trust boundaries, and general signed-header policies.

### 12.1. Base64 MACs and Base64 secrets are distinct encodings

- Secret key: raw random bytes; may be Base64URL-encoded during provisioning, **decoded back before HMAC**.
- HMAC tag: raw 32 bytes; in this profile carried over the wire as **padded standard Base64**.
- Nonce: raw 16 bytes; carried over the wire as **unpadded Base64URL**.

Never use `Base64.getMimeDecoder()` to ignore unexpected characters when parsing signatures, or pass Base64 key text as raw `SecretKeySpec` bytes.

## 13. Java 17: verifier selecting secrets by exact client scope

Define interfaces separating **catalog, secret manager, replay store, and authorization**. These are educational contracts; no real JDBC/Redis/KMS implementations exist in this lesson.

```java
import java.util.Optional;

public final class ClientVerifierPortsV1 {
    private ClientVerifierPortsV1() {}

    @FunctionalInterface
    public interface Catalog {
        // Read record by exact tuple; server pins environment/purpose
        // rather than taking them from headers.
        Optional<ClientKeyPolicyV1.KeyVersion> find(
                ClientKeyPolicyV1.KeyScope scope, String keyId);
    }

    @FunctionalInterface
    public interface SecretReader {
        // Return independent byte[32] that caller may zeroize.
        // Throw when secret store unavailable; never use a default secret.
        byte[] readOwned(String trustedLocator);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // Atomic insert-if-absent across all verifier nodes.
        boolean reserveOnce(
                String authenticatedPrincipal, String nonce,
                long ttlSeconds);
    }
}
```

Educational verifier:

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;

public final class MultiClientVerifierV1 {
    private static final long MAX_PAST = 300L;
    private static final long MAX_FUTURE = 60L;
    private static final long NONCE_MARGIN = 60L;

    private MultiClientVerifierV1() {}

    public static Optional<String> verifyAndReserve(
            MultiClientHmacV1.Request request,
            String signatureB64,
            Clock serverClock,
            ClientVerifierPortsV1.Catalog catalog,
            ClientVerifierPortsV1.SecretReader secrets,
            ClientVerifierPortsV1.ReplayStore replay)
            throws GeneralSecurityException {

        if (request == null || serverClock == null
                || catalog == null || secrets == null
                || replay == null) {
            throw new IllegalArgumentException(
                    "Missing verifier dependency");
        }

        final byte[] canonical;
        try {
            canonical = MultiClientHmacV1.canonicalBytes(request);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        Instant now = serverClock.instant();
        // Server pins scope from route/config.
        var requestedScope = new ClientKeyPolicyV1.KeyScope(
                request.clientId(), "PRODUCTION",
                "PAYMENT_REQUEST_AUTH");

        var found = catalog.find(requestedScope, request.keyId());
        if (found.isEmpty()) return Optional.empty();

        var key = found.get();
        if (!requestedScope.equals(key.scope())
                || !request.keyId().equals(key.keyId())
                || !ClientKeyPolicyV1.canVerify(key, now)) {
            return Optional.empty();
        }

        // Key catalog supplies trusted locator; untrusted headers
        // must never directly control secret-store paths.
        byte[] secret = secrets.readOwned(key.secretLocator());
        if (secret == null) {
            throw new IllegalStateException(
                    "Secret store returned no secret");
        }

        final byte[] expected;
        try {
            expected = MultiClientHmacV1.hmacSha256(
                    secret, canonical);
        } finally {
            Arrays.fill(secret, (byte) 0);
        }

        if (!MultiClientHmacV1.matchesFullMac(
                expected, signatureB64)) {
            return Optional.empty();
        }

        // Only after valid HMAC, use signed timestamp for
        // freshness, never to extend validity of a revoked key.
        long signedAt = Long.parseLong(
                request.timestampSeconds());
        long serverNow = now.getEpochSecond();

        final long ttl;
        try {
            long min = Math.subtractExact(serverNow, MAX_PAST);
            long max = Math.addExact(serverNow, MAX_FUTURE);
            if (signedAt < min || signedAt > max) {
                return Optional.empty();
            }
            long expiry = Math.addExact(signedAt, MAX_PAST);
            ttl = Math.max(1L, Math.addExact(
                    Math.subtractExact(expiry, serverNow),
                    NONCE_MARGIN));
        } catch (ArithmeticException overflow) {
            return Optional.empty();
        }

        if (!replay.reserveOnce(
                key.principalId(), request.nonce(), ttl)) {
            return Optional.empty();
        }

        // Authenticated principal. merchantId not yet authorized.
        return Optional.of(key.principalId());
    }
}
```

**Boundaries of the demo:**

- `KeyScope` takes `clientId` from the request as a lookup hint while **environment/purpose are server-pinned**; the catalog must ensure valid owner/tenant. Complex systems must scope by realm, organization, and real trust domains.
- `KeyVersion` holds a catalog-trusted `tenantId`. Business authorization must verify `principalId` against `merchantId` and tenant; the demo returns only the principal.
- The verifier uses only the **exact key ID the request signed**. Verify-only key A is accepted during grace; revoked key A is never accepted.
- Secret store timeouts must **fail closed**; never catch exceptions and return a successful principal.
- `ReplayStore.reserveOnce` must be atomic across nodes and namespaced by authenticated principal under a one-nonce-per-client policy; never use a local `HashSet` in multi-node setups.
- Timestamp window and key validity are **two independent checks**.
- Header parsing, duplicate-header rejection, request size limits, TLS, and proxy canonical contracts live in the HTTP adapter before the verifier.
- `Arrays.fill` is best-effort memory hygiene and does not prove the JVM/crypto provider scrubbed all key copies.

### 13.1. Never borrow client-99's new key to rescue client-42's signature

If a request carries:

```text
client-id:client-42
key-id:k-2026-11
```

and client-42's key B is unavailable, the verifier must **reject or surface an infrastructure error**, **never** fall back to `client-99/k-2026-11` even though both clients share the same key ID text.

This requires the catalog, key cache, and secret locator **all** to preserve scope, not merely the verifier layer.

## 14. Transactions/CAS when two rotation operations race on the same client

Suppose two operators simultaneously try to rotate client-42 from A→B and A→C:

```mermaid
sequenceDiagram
    autonumber
    participant O1 as Operator 1
    participant O2 as Operator 2
    participant DB as Authoritative catalog
    O1->>DB: Read current=A, scopeVersion=12
    O2->>DB: Read current=A, scopeVersion=12
    O1->>DB: CAS(A,12 -> B,13)
    DB-->>O1: SUCCESS
    O2->>DB: CAS(A,12 -> C,13)
    DB-->>O2: CONFLICT
    O2->>DB: Re-read current=B, scopeVersion=13
    Note over O2,DB: Never silently overwrite B. Require approval or reconcile.
```

**Protected invariant:** within a single client scope, there is only one authoritative current signer, and every state transition carries a version and operator context.

### 14.1. Must rotations on two different clients be globally serialized?

**Not by default.** Rotations for client-42 and client-99 should proceed independently:

```text
scope=client-42: version 12 -> 13
scope=client-99: version  7 -> 8
```

Holding a global transaction lock across all clients lets a single partner's onboarding failure block rotations for hundreds of other partners. Design locking/CAS **per client scope** while controlling secret-manager/global quotas.

### 14.2. Retrying when a CAS response is lost

If the DB commits switching current to B yet the operator misses the response, retrying with the same `rotationOperationId` must read authoritative state:

- If current is already B transitioned by **this exact operation**, report succeeded/idempotent.
- If current became C via another operation, report conflict/reconciliation.
- Never revert to A or mint a key D merely because the response was lost.

## 15. Grace periods, clock skew, caching, and multi-region

A per-client rotation may be marked complete in the catalog yet **not applied uniformly** across the fleet:

```text
Authoritative catalog:
  client-42 A VERIFY_ONLY, B CURRENT_SIGNER

Region 1 cache:
  client-42 A VERIFY_ONLY, B CURRENT_SIGNER

Region 2 stale cache:
  client-42 A CURRENT_SIGNER, B PENDING

client-99 remains unchanged across both regions
```

### 15.1. Cache keys must include client scope

Wrong:

```text
cacheKey = "k-2026-11"
```

Conceptually right (not concrete code):

```text
cacheKey = (
  clientId, environment, purpose,
  keyId, immutable key material version
)
```

If cached state goes stale, a node may reject B or keep accepting A past revocation. Caches may exist within the published **revocation SLA**; if that SLA cannot be met, use push invalidation, short TTLs, or read authoritative metadata for sensitive decisions.

### 15.2. Key validity time differs from timestamp freshness

```text
Key verify policy: verifyFrom <= serverNow < verifyUntil
Request freshness: serverNow - 300 <= signedAt <= serverNow + 60
```

A `signedAt` timestamp, even with a valid HMAC, **must not** extend use of a key that has been revoked or passed `verifyUntil`. With `verifyUntil = 03:00:00Z`, a server verifying at `03:00:01Z` must reject that key even if the request was signed before 03:00 and remains freshness-valid.

### 15.3. Multi-region and single authority

If two regions can update the current pointer under eventual consistency without strong conditional writes, the same client can end up with two current keys in two regions. Architecturally enforce a **single authority, quorum/CAS, or ownership/fencing mechanism**.

Never claim rotation is “globally atomic” if it just updates a local DB and replicates asynchronously.

### 15.4. Revocation propagation is an SLO, not guesswork

Measure explicitly: from the moment an admin revokes A until **every verifier node stops accepting A**, how long does it take? Alert on threshold breaches. Never keep a “fallback A” when metadata reports revoked; doing so defeats revoking a compromised key.

## 16. Replay protection across rotation, not keyed by key ID

A client may retry a request after switching from A to B:

```text
Attempt 1:
  client-42 key=A, timestamp=T1, nonce=N1, signature=HMAC(A,...)

Attempt 2 (valid retry):
  client-42 key=B, timestamp=T2, nonce=N2, signature=HMAC(B,...)
```

**If the anti-replay policy is single-use nonces per authenticated principal**, the replay key must use the stable identity:

```text
replayKey = (
    protocolVersion,
    authenticatedPrincipalId,
    nonce
)
```

If the replay key included key ID and both A and B were verify-eligible, the same nonce could enter two separate namespaces, violating the per-client single-use contract.

Still, **tenant/principal scope is essential**: client-42's nonce must not occupy namespace and cause rejections for client-99's valid requests.

### 16.1. Anti-replay does not stop key compromise

An attacker holding secret A can generate **fresh nonces, fresh timestamps, and fresh HMACs** as long as A remains verifiable. The nonce store blocks **reuse** of a recorded nonce; it **cannot** distinguish an attacker holding the secret from the legitimate sender.

When only client-42's key is compromised, **revoke client-42's A**—do not wipe the nonce store for all clients.

### 16.2. Nonce TTL and credential retention differ

Nonce TTL must cover the timestamp acceptance span plus margin; key material and rotation history may require days/months of retention or separate policies. Example with max past 300s, future 60s, and margin 60s:

```text
serverNow=1000
signedTimestamp=1060 (future boundary)
expiresWhen=1060+300=1360
ttl=1360-1000+60=420 seconds
```

Never set replay TTL equal to credential lifetime or grace period.

## 17. Business idempotency and client permissions across rotation

Suppose `client-42` sends `POST /v1/payments`, times out after the server commits, and retries using key B.

| Component | Initial attempt (A) | Retry (B) | Reason |
| --- | --- | --- | --- |
| Authenticated principal | `partner-42` | `partner-42` | Identity stays stable across rotation |
| `X-Key-Id` | `k-2026-10` | `k-2026-11` | New key version |
| HMAC secret | A | B | Different raw bytes |
| `X-Timestamp` | T1 | T2 | Each attempt has a new signing time |
| `X-Nonce` | N1 | N2 | Replay protection |
| `X-Signature` | S1 | S2 | HMAC re-signed per key/version/attempt |
| `Idempotency-Key` | `PAY-O42` | `PAY-O42` | Same business intent; no duplicate payment |
| Business request fingerprint | F1 | F1 if intent unchanged | Detects key reuse with altered payload |

**Idempotency keys must belong to a stable business scope** (e.g., authenticated principal + operation + idempotency key), never scoped by `keyId`; scoping by key version lets a post-rotation retry create a second transaction.

### 17.1. Cached results still require authentication and authorization

A retry carrying a valid idempotency key must still pass HMAC verification with a currently verify-eligible key, anti-replay, and permission checks. Never let `client-99` guess `PAY-O42` and read client-42's cached payment.

### 17.2. Authorization must not change just because a client rotated secrets

If client-42 lacks access to `merchantId=m-99`, a request HMAC-signed with B is still denied at business authorization. Issuing a new credential **never grants extra tenant access**.

## 18. Planned rotation, emergency compromise, and per-client rollback

**Planned rotation:** key A is not known to be compromised; goal is minimizing downtime.

```text
client-42:
  A CURRENT -> B READY -> B CURRENT, A VERIFY_ONLY -> A EXPIRED

client-99:
  C CURRENT (unchanged)
```

**Emergency compromise:** client-42's secret A is leaked; goal is stopping impersonation.

```text
client-42 A -> REVOKED immediately per policy
client-42 B/C -> provision via secure channel, activate when ready
client-99 C -> unchanged (unless broader blast radius indicated)
```

### 18.1. Incident response procedure when a client reports a secret leak

1. Verify the reporter's identity and incident-operator permissions.
2. Identify **client ID, key ID, environment, purpose**, and suspected exposure time.
3. Revoke the affected key version, invalidate caches, and block old-key fallback.
4. Inspect recent requests signed by A, payment side effects, and signs of abuse.
5. Provision a new key for the **affected client** over a protected channel.
6. Confirm sender/recipient fleets have switched and zero traffic remains on A.
7. Check whether the incident escaped client scope (shared identity, bad IAM, global key copy).
8. Audit and report per process and retention policy.

Do not blindly rotate all 500 clients merely because one client leaked **if** the architecture proves per-client isolation. Conversely, if a **global secret** or shared secret-manager IAM is compromised, broaden response scope accordingly.

### 18.2. Roll back only when the old key remains trusted

If B has a configuration error while A is uncompromised and policy allows, roll back via **CAS, auditing, and state transitions**. Never restore an A revoked due to compromise just for availability; issue a new key C instead.

### 18.3. Never let backups resurrect old keys

Restoring a backup can reintroduce old `CURRENT_SIGNER` metadata unless an **authoritative revocation ledger** or post-restore reconciliation prevents it. Verify restores and failovers never make a revoked key verify-eligible again.

## 19. Monitoring per-client progress without leaking secrets

Per-client rotation needs **partitionable** metrics, such as:

```text
key_rotation_operation_total{outcome="success|failed"}
hmac_request_verify_total{key_state="current|verify_only|revoked"}
hmac_bad_mac_total{region="r1"}
key_cache_invalidation_lag_seconds
secret_store_lookup_latency_seconds
rotation_grace_remaining_seconds
```

When client/key IDs have high cardinality, avoid placing raw client IDs on every Prometheus label; use **access-controlled logs/audits or aggregated mappings** balancing observability and cardinality bounds. Crucially, you must still be able to tell which clients **have not yet cut over**.

### 19.1. Dashboard for rolling out 500 clients

| Group | Metric/observation | Action |
| --- | --- | --- |
| Not yet due | Current key valid | Schedule rotation |
| New key issued | B READY, not cut over | Check delivery/enrollment |
| Transitioning | A verify-only, B current | Monitor old-key request rate |
| Past grace | A requests continue | Reject per policy, contact client |
| Revoked | Zero accepted A | Confirm with e2e tests |
| Stale cache | One region accepts old A longer | Alert, invalidate/quarantine verifier |
| Secret store error | Lookup B fails | Fail closed and resolve availability |

Never log raw shared secrets, Base64-encoded secrets, full expected HMACs, or full sensitive signed requests. Transition audits must capture operator identity, scope, old/new key IDs, version, timestamps, and reason.

## 20. JUnit 5: testing policy, selection, and client isolation

The Java classes above are **documentation examples**; the tests below show scenarios to run once integrated into a project. Never use production secrets.

### 20.1. Testing current signer and VERIFY_ONLY on the same client

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class ClientSigningSelectorV1Test {
    static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");
    static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);

    static ClientKeyPolicyV1.KeyVersion key(
            String clientId, String keyId,
            ClientKeyPolicyV1.State state,
            String principal) {

        var scope = new ClientKeyPolicyV1.KeyScope(
                clientId, "PRODUCTION", "PAYMENT_REQUEST_AUTH");

        return new ClientKeyPolicyV1.KeyVersion(
                scope, keyId, principal, "tenant-" + clientId,
                "vault://test-only/" + clientId + "/" + keyId,
                state,
                Instant.parse("2026-11-01T00:00:00Z"),
                Instant.parse("2026-12-31T00:00:00Z"),
                1L);
    }

    @Test
    void choosesNewBButStillVerifiesOldA() {
        var a = key("client-42", "k-2026-10",
                ClientKeyPolicyV1.State.VERIFY_ONLY, "partner-42");
        var b = key("client-42", "k-2026-11",
                ClientKeyPolicyV1.State.CURRENT_SIGNER, "partner-42");

        var chosen = ClientSigningSelectorV1.choose(
                b.scope(), List.of(a, b), CLOCK);

        assertEquals("k-2026-11", chosen.keyId());
        assertTrue(ClientKeyPolicyV1.canVerify(a, NOW));
        assertTrue(ClientKeyPolicyV1.canVerify(b, NOW));
    }

    @Test
    void rotationDoesNotChangeOtherClientSigner() {
        var b = key("client-42", "k-2026-11",
                ClientKeyPolicyV1.State.CURRENT_SIGNER, "partner-42");
        var c = key("client-99", "k-2026-11",
                ClientKeyPolicyV1.State.CURRENT_SIGNER, "partner-99");

        assertEquals("k-2026-11",
                ClientSigningSelectorV1.choose(
                    c.scope(), List.of(b, c), CLOCK).keyId());

        // Keys sharing keyId across different clients are separate records.
        assertNotEquals(b.scope(), c.scope());
    }

    @Test
    void rejectsTwoCurrentSignersForOneClient() {
        var a = key("client-42", "k-2026-10",
                ClientKeyPolicyV1.State.CURRENT_SIGNER, "partner-42");
        var b = key("client-42", "k-2026-11",
                ClientKeyPolicyV1.State.CURRENT_SIGNER, "partner-42");

        assertThrows(IllegalStateException.class,
                () -> ClientSigningSelectorV1.choose(
                    b.scope(), List.of(a, b), CLOCK));
    }

    @Test
    void revokedOldKeyIsNotVerifyEligible() {
        var a = key("client-42", "k-2026-10",
                ClientKeyPolicyV1.State.REVOKED, "partner-42");
        assertFalse(ClientKeyPolicyV1.canVerify(a, NOW));
    }
}
```

**Limitation:** selector unit tests do not prove atomic CAS across database nodes. Concurrent integration tests using real DB transactions and multiple worker processes are required.

### 20.2. Testing three golden HMAC vectors

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class MultiClientHmacV1Test {
    private static MultiClientHmacV1.Request req(
            String client, String keyId,
            String merchant, String order) {

        byte[] body = (
                "{\"orderId\":\"" + order
              + "\",\"amountMinor\":250000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        return new MultiClientHmacV1.Request(
                "POST", "/v1/payments", "merchantId=" + merchant,
                "application/json", client, keyId,
                "1795856400", "AAAAAAAAAAAAAAAAAAAAAA",
                body);
    }

    @Test
    void threeClientsAndVersionsMatchKnownHmacTags()
            throws Exception {

        byte[] a = HexFormat.of().parseHex(
                "00112233445566778899aabbccddeeff"
              + "00112233445566778899aabbccddeeff");
        byte[] b = HexFormat.of().parseHex(
                "ffeeddccbbaa99887766554433221100"
              + "ffeeddccbbaa99887766554433221100");
        byte[] c = HexFormat.of().parseHex(
                "102132435465768798a9bacbdcedfe0f"
              + "102132435465768798a9bacbdcedfe0f");

        var ra = req("client-42", "k-2026-10", "m-42", "O-42");
        var rb = req("client-42", "k-2026-11", "m-42", "O-42");
        var rc = req("client-99", "k-2026-11", "m-99", "O-99");

        assertEquals(56, ra.bodyBytes().length);
        assertEquals(239, MultiClientHmacV1.canonicalBytes(ra).length);
        assertEquals(239, MultiClientHmacV1.canonicalBytes(rb).length);
        assertEquals(239, MultiClientHmacV1.canonicalBytes(rc).length);

        assertEquals(
                "AFrMIs6At2Zyi/rLjwopxetZOkvTYBFqDx3TM5JhAr4=",
                MultiClientHmacV1.sign(a, ra));
        assertEquals(
                "SuKv8MPVAVBb3W1l7/MFkRRWvSyUTxKb189Ptwl0q/g=",
                MultiClientHmacV1.sign(b, rb));
        assertEquals(
                "nGXaURo5r2rUemsJu9cnUNiwdqJZiPMVe00v3CUaEZ8=",
                MultiClientHmacV1.sign(c, rc));
    }

    @Test
    void wrongClientSecretNeverMatchesExpectedTag()
            throws Exception {
        byte[] c = HexFormat.of().parseHex(
                "102132435465768798a9bacbdcedfe0f"
              + "102132435465768798a9bacbdcedfe0f");
        var rb = req("client-42", "k-2026-11", "m-42", "O-42");

        String wrong = MultiClientHmacV1.sign(c, rb);

        byte[] b = HexFormat.of().parseHex(
                "ffeeddccbbaa99887766554433221100"
              + "ffeeddccbbaa99887766554433221100");
        byte[] expected = MultiClientHmacV1.hmacSha256(
                b, MultiClientHmacV1.canonicalBytes(rb));

        assertFalse(MultiClientHmacV1.matchesFullMac(
                expected, wrong));
    }
}
```

**Note:** the vectors use fixed timestamps/nonces and public test keys, so **never** use them to send production HTTP requests. Golden HMAC tests confirm byte/encoding consistency; freshness, replay, and authorization require separate fixtures and time control.

## 21. Multi-client rotation and failure-injection test matrix

### 21.1. Unit tests and property tests

| ID | Scenario | Expected |
| --- | --- | --- |
| U01 | Client-42 A VERIFY_ONLY / B CURRENT | Sender picks B; server can verify A+B |
| U02 | Client-99 keeps C CURRENT while client-42 rotates A→B | Zero mutation on client-99 |
| U03 | Two clients share key ID | Lookup/cache keep scopes separated |
| U04 | Two CURRENT_SIGNERs in same client scope | Reject configuration |
| U05 | No CURRENT_SIGNER | Fail closed; never sign with VERIFY_ONLY |
| U06 | PENDING/READY key has valid math MAC | Does not verify business requests |
| U07 | Key A REVOKED while validity unexpired | Reject |
| U08 | Key A at exact verifyFrom | Accept per inclusive start if state valid |
| U09 | Key A at exact verifyUntil | Reject per exclusive end |
| U10 | Client ID/key ID contains newline, slash/path escape | Grammar reject |
| U11 | Cross-client secret locator swapped | Not read / not verified |
| U12 | HMAC over differing raw body bytes | Tags differ |
| U13 | Client ID altered after signing | Signature mismatch / lookup reject |
| U14 | Key ID altered after signing | Signature mismatch / lookup reject |
| U15 | Tag truncated to 16 bytes | Reject; V1 requires full HMAC |
| U16 | Noncanonical standard Base64 | Reject |
| U17 | Noncanonical Base64URL nonce | Reject |
| U18 | Same key ID with two different secrets | Fixture HMAC tags differ |
| U19 | Signed timestamp modified keeping signature | Reject |
| U20 | Method/path/query modified keeping signature | Reject |

### 21.2. Integration/concurrency tests

| ID | Scenario | Expected |
| --- | --- | --- |
| I01 | Two operators race CAS A→B and A→C on client-42 | Only one wins; the other hits conflict |
| I02 | Two clients rotate in parallel | Independent progress, no unreasonable global lock |
| I03 | Secret B saved while catalog not yet READY | Does not verify B prematurely |
| I04 | Catalog B CURRENT while region cannot yet read B | Fail closed, roll back/reconcile per policy |
| I05 | Client-42 cuts over to B, client-99 uses C with same key ID | No cross-client key confusion |
| I06 | Grace for A unexpired | Verify-only A accepted when HMAC/freshness valid |
| I07 | Grace for A ends | A rejected across all nodes |
| I08 | Emergency revoke A | Invalidate A within revocation SLA |
| I09 | Redis replay nonce store timeout | Never pass to business logic |
| I10 | Nonce N1 used with A then B under same principal | Under single-use/principal policy, B rejected |
| I11 | Same nonce on client-42 and client-99 | Two independent principal namespaces |
| I12 | Payment retry A→B keeping idem key | Single operation, no double payment |
| I13 | Retry after rotation changes idem key mistakenly | Business unique-constraint/contract test catches it |
| I14 | Valid HMAC B without merchant permission | Authorization denies |
| I15 | Key cache keyed by keyId alone | Integration test catches cross-client collision |
| I16 | HTTP gateway mutates signed URI/body | HMAC mismatch |
| I17 | Duplicate `X-Client-Id` or `X-Key-Id` | Ingress rejects, no first/last-wins |
| I18 | Key resolver timeout, secret store unavailable | Never accept signed request |
| I19 | One region restores backup containing revoked A | Never reactivates A |
| I20 | Timestamp/key validity at exact boundary | Follows inclusive/exclusive contract |
| I21 | Rotation operation response lost after CAS | Retrying operation ID returns prior status, never activates another key |
| I22 | Client-99 tries to rotate client-42 | Authorization denies |
| I23 | Same key ID across environments/purposes | Never reads secret from wrong trust domain |
| I24 | HSM/KMS quota throttled during multi-client rollout | Rate-limit provisioning, fail-closed verifier |
| I25 | Client-42 slow to cut over to B | Metrics/alerts, hard grace deadline, never keep A forever |
| I26 | CI logs/snapshots expose production secret | Secret scanning, scoped incident rotation |
| I27 | Gateway verifies nonce then backend reserves again | Avoid double-consumption design |
| I28 | Two regions concurrently write current pointer | Quorum/single authority/CAS per architecture |
| I29 | Cache serves revoked key A past SLA | Alert and deny, no fallback |
| I30 | Public auth failures for unknown/revoked keys | Do not leak enumeration details |

### 21.3. Fault injection by milestone

```text
F1: Crash after creating rotation operation, before storing secret B
F2: Crash after secret-store put B, before updating catalog
F3: Crash after client enrollment/ack, before CAS current pointer
F4: CAS A->B commits, operator response lost
F5: Catalog B CURRENT, one region cache still sees B PENDING
F6: Client-42 secret A leaks, one verifier cache misses revocation
F7: HSM unavailable just as client rolls out key B
F8: Restore catalog snapshot from before A was revoked
F9: Two rotations for different clients share the same key ID text
F10: Gateway mutates request after client signed it
```

Every test must answer: **which client is affected**, **which key is current/verify-eligible**, **did anything fail open**, **was there cross-tenant leakage**, **did business effects replay**, and **which reconciliation step does the operator take**.

## 22. Operational runbook for hundreds of clients

An operational plan should execute **per client scope** rather than an uncontrolled “rotate all secrets” command:

1. Query rotation candidates from the catalog by due date/key age, **without downloading raw secrets**.
2. Prioritize by risk and SLA; bound concurrent client rotations to avoid Vault/KMS overload.
3. For each client, verify principal, environment/purpose, current A, owner, policy, and operator authorization.
4. Create a unique rotation operation ID, catalog PENDING B, generate shared secret B with CSPRNG, and store it in the secret manager.
5. Deliver B securely to the **right client**; verify client fleet/enrollment/ack.
6. Prewarm/verify verifier readiness across regions before B traffic ramps.
7. CAS current A→B strictly within the **right client scope**; transition A→VERIFY_ONLY atomically in the transaction.
8. Announce cutover and monitor A/B key requests; client-99 and other customers continue unaffected.
9. When grace ends, disable A and verify all regions reject A requests.
10. Complete audit, metrics, post-rotation testing, and policy cleanup.
11. If compromise is detected, abort planned grace, revoke affected keys immediately, and evaluate blast radius.
12. When outcomes are uncertain due to an outage, **reconcile operation state** rather than blindly starting another rotation.

**Never use production secrets as test data.** Public fixtures in Section 10 suffice for unit tests; IAM/Vault/KMS integration tests must use dedicated namespaces/keys.

### 22.1. Code review checklist

- [ ] Rotation actions are restricted by **target client/tenant/environment/purpose**.
- [ ] Request Client ID/key ID are **untrusted lookup hints** before HMAC.
- [ ] Catalog, secret locator, and key cache preserve the **full ownership tuple**.
- [ ] Two clients sharing a key ID still keep independent raw secrets with no cross-lookup.
- [ ] New keys get a **new key ID/version**, never overwriting A's material.
- [ ] Key material is provisioned before activation; secrets never leak via logs/CI.
- [ ] Current signing pointer switches via **atomic CAS/transaction** per client scope.
- [ ] Two rotations on the same client conflict; different clients proceed independently.
- [ ] Client transition includes readiness/ack and a **deadline-bounded** grace period.
- [ ] Revoked keys never verify, even if still present in caches/backups.
- [ ] Headers/URI/body are canonicalized per contract with key ID/client ID signed.
- [ ] Full 32-byte HMAC-SHA-256 compared via `MessageDigest.isEqual`.
- [ ] Fresh timestamp/nonce per HTTP attempt; atomic replay store scoped by authenticated principal.
- [ ] `Idempotency-Key` stays stable for the same business intent across HMAC key changes.
- [ ] Authenticated principal comes from the **verified record**, never raw client headers alone.
- [ ] Merchant/resource authorization checked **independently**.
- [ ] Proxies/gateways neither mutate signed requests nor trust forged headers.
- [ ] Cache invalidation, multi-region propagation, and revocation SLA are measured.
- [ ] Unit tests, cross-client integration tests, concurrent CAS, and failure injection have coverage.
- [ ] Debug logs never contain raw secrets or full MACs/sensitive signed requests.

## 23. Hands-on exercise: rotation across 500 partners

You operate a backend-to-backend API serving **500 partners**, each with its own secret, key ID, and principal. The system spans two regions with a secret manager, database key catalog, replay nonce store, and payment idempotency ledger.

**Scenario:** client-42 signs with A (`k-2026-10`) and needs to rotate to B (`k-2026-11`). Client-99 happens to share key ID text `k-2026-11`, yet holds completely different raw secret bytes.

**Questions:**

1. Why shouldn't all 500 clients share one global secret?
2. Is Key ID a secret credential? May two clients share the same key ID text?
3. If key IDs may overlap across clients, which tuple must the resolver look up?
4. Why does `X-Client-Id` not yet prove an authenticated principal?
5. An attacker sends `X-Secret-Path` pointing to another client's secret: how must the server respond?
6. Define CURRENT_SIGNER, VERIFY_ONLY, PENDING, and REVOKED within a keyset.
7. Why can the server verify both A/B during grace while the sender should sign only with B?
8. Why is storing a new key in Vault insufficient to mark it ACTIVE?
9. Should an operator authorized only on client-42 be allowed to rotate client-99?
10. Two operators simultaneously rotate client-42 A→B and A→C; how should CAS behave?
11. Two operators rotate client-42 and client-99 concurrently; must a global lock be held?
12. If the server committed CAS A→B yet the operator's response was lost, what must a rotation retry do?
13. If the client has not yet received B, should A be revoked immediately during a planned rotation?
14. If A is compromised, should a long grace period remain to avoid downtime?
15. Valid HMAC B with an expired timestamp: should it be accepted?
16. Valid HMAC A while A is REVOKED: should it be accepted?
17. Nonce N1 used with A is reused with B under the same principal: what should a per-principal anti-replay system do?
18. Retrying a payment after rotation changes which HMAC fields and keeps which business fields?
19. What bug arises from a cache keyed solely by `keyId` when client-42 and client-99 share an ID?
20. Client-42 sends a valid HMAC request for unauthorized merchant m-99: which layer rejects?
21. Client-99 also uses keyId `k-2026-11`: what is the expected HMAC of fixture C in this lesson?
22. If region 2 verifiers lag on receiving A's revocation, which metrics/SLOs should be tracked?
23. If KMS is unavailable and no valid cached key exists, may the API skip MAC verification?
24. Write database concurrency tests for two rotations on the same client vs. two rotations on different clients.
25. Design a fault-injection test for “secret B saved yet catalog update failed” and its reconciliation path.

**Suggested answers:**

1. Limits blast radius and enables per-client revocation.
2. Not secret; overlap is allowed if namespaces, catalogs, and caches preserve client scope.
3. `(clientId,environment,purpose,keyId)` along with verified tenant ownership.
4. The header has not been HMAC-verified; it is only a lookup hint.
5. Reject; locators come solely from the trusted catalog and IAM.
6. Current signs/verifies; verify-only verifies only during grace; pending does not verify; revoked never verifies.
7. Sender uses one current key, while server overlap prevents rollout disruption.
8. Requires delivery/readiness, policy, activation transaction, and metadata state.
9. No; authorization is scoped to the target client.
10. Only one CAS succeeds; the other gets conflict/reconciles.
11. Not by default; rotations can stay independent per client scope.
12. Query operation ID/state rather than generating key C.
13. No during a planned rotation before B is ready; use grace/cutover.
14. No once compromise is confirmed; emergency revoke.
15. No; request freshness is independent of key state.
16. No; key lifecycle rejects before accepting the MAC.
17. Replay store rejects N1 under single-use per principal.
18. Key ID/secret, timestamp/nonce/signature change; retain the intent's Idempotency-Key.
19. Can fetch the wrong client's secret/state, causing HMAC mismatches or trust-boundary failures.
20. Business authorization.
21. `nGXaURo5r2rUemsJu9cnUNiwdqJZiPMVe00v3CUaEZ8=`.
22. Revocation propagation lag, stale-cache rejects/accepts, and old-key traffic.
23. No; fail closed.
24. CAS within the same scope detects conflicts; distinct scopes do not overwrite each other.
25. Use PENDING/READY plus cleanup/reconciliation; never mark ACTIVE before readiness.

## 24. Summary

**Per-client rotation** replaces the HMAC credentials of **one specific client** while leaving all other clients intact. This is a critical distinction from sharing a global secret. The key catalog, secret manager, caches, current signing pointer, and key states **must all carry explicit scope and ownership**; identical key ID strings must never mix clients or tenants.

A safe rotation plan consists of **provisioning an independent key B**, delivering it over a protected channel, verifying readiness, **atomically CAS-switching current A→B**, holding A as `VERIFY_ONLY` for a bounded grace window, monitoring traffic, and then revoking/expiring A. Concurrent rotations on the same client must resolve conflicts; rotations across different clients should remain independent whenever possible. On a secret leak, emergency-revoke the affected keyset and **never keep a grace window for a compromised key**.

On every request, the verifier must still **validate the exact client-owned key version, valid policy state, full HMAC over canonical method/URI/headers/body, timestamp, and anti-replay nonce**, and only then establish the principal to check **authorization**. Across rotation retries, key ID/secret/signature may change, yet the **Idempotency-Key for the same business intent must not vary by key version**.

Security in multi-client systems must be backed by **test vectors, tenant-isolation tests, atomic CAS concurrency, cache/revocation propagation, proxy/gateway tests, and incident drills**. Being able to “rotate a secret” is only step one; what matters is that **only the intended client changes while every security boundary holds**.
