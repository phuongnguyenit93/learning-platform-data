# Active key

## 1. What is an active key and why is it not just an `enabled=true` flag?

In an **HMAC request authentication** system, a client and server share a **shared secret**. The client uses the secret of a key version to sign a **canonical HTTP request**; the server uses `clientId` and `keyId` to look up the corresponding key, computes the HMAC itself, and verifies the signature. When **key rotation** occurs, the system may have multiple key versions existing simultaneously.

The question “Which key is active?” usually has **two distinct meanings**:

1. **Current signing key**: the key that the client **should choose to generate signatures for new requests**.
2. **Verify-eligible key**: a key that the server **still accepts for verifying requests** within a policy-permitted time window.

During a zero-downtime transition, these two sets **do not necessarily coincide**. The client should sign with the new key B, while the verifier may temporarily verify both the new key B and the old key A:

```text
Client client-42:
  k-old-01     -> VERIFY_ONLY          (still verifiable during grace)
  k-active-02  -> ACTIVE_SIGNING       (selected key for new signing)

Current signing key:    k-active-02
Verify-eligible keys:   k-active-02, k-old-01
```

If there is only an `active=true` column without specifying **active for signing vs. active for verification**, developers easily introduce one of two bugs: rejecting every old-key request the instant the key changes (causing downtime), or continuing to sign with the old key forever because the server still accepts it (the grace period never ends).

The lesson **“Active key”** belongs to the **Key rotation** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The module focuses on HTTP request authentication using HMAC with a shared secret and a canonical request containing the HTTP method, URI, headers, or body per the signing contract; signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Lesson objectives:**

- Distinguish **keys active for signing**, **verify-eligible keys**, **keys pending activation**, and **revoked keys**.
- Define the state machine, time validity, and the “one current signer per client/purpose” policy.
- Perform activation/rotation via **atomic update or compare-and-set**, preventing two keys from being published as current due to a race.
- Avoid bugs such as picking an arbitrary secret, using a key ID from the wrong tenant, or falling back to an old key after revocation.
- Design a zero-downtime **A → B** cutover with a grace period, cache invalidation, and recovery paths.
- Write Java 17 code for key policy, active signer selection, HMAC verification, and golden vectors.
- Test timestamps/nonces, proxies, multi-node setups, authorization, and operational failures related to active keys.

**Key takeaway:** *active* is a **lifecycle decision with specific semantics**, not synonymous with “this secret exists in the database”.

## 2. How does an HMAC request use an active key?

Illustrative request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: k-active-02
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

`X-Key-Id` is a **key version identifier**, not a secret. The request does not carry the raw shared secret. The server:

1. Parses headers, rejecting duplicate/missing/malformed fields.
2. Uses the unauthenticated tuple `(clientId,keyId)` as a **lookup hint**.
3. Reads the metadata of that exact key version and verifies it is **verify-eligible at the server's verification time**.
4. Retrieves the corresponding shared secret from the secret store or calls an HSM/KMS HMAC API.
5. Builds canonical bytes from the **actually received** request and verifies the full HMAC-SHA-256 tag.
6. Checks the signed timestamp and atomically reserves the nonce to prevent replay.
7. Only when authentication succeeds does it establish the authenticated principal.
8. Checks **authorization** on the merchant/resource and executes the business operation.

In the sample above, the fixed timestamp and all-`A` nonce are **test fixtures**. Production must generate a timestamp close to send time and a fresh nonce with adequate entropy for every HTTP attempt.

### 2.1. Why must the active key not send the raw secret?

```text
HTTP request:
  clientId   = client-42
  keyId      = k-active-02
  signature  = HMAC(secret, canonicalRequest)

Secret manager:
  (client-42, k-active-02) -> secret bytes
```

If an application accepts an `X-Shared-Secret` header and uses the caller-supplied value as the verification key, an attacker can pick their own secret and compute a valid MAC; that check **does not authenticate the caller against a registered credential**.

### 2.2. An active key does not prove business access permission

A partner knowing the valid secret of `client-42` can still try calling `merchantId=m-99`. HMAC authenticates the holder of the key; **authorization** checks whether that principal is permitted to create a payment for `m-99`.

A key state of `ACTIVE_SIGNING` **does not imply admin privileges** or access to arbitrary tenants.

## 3. States that must be distinguished

There is no single standard set of HMAC state names across all applications. This lesson uses an illustrative profile:

| State | Client allowed to pick for signing new requests? | Server allowed to verify business requests? | Meaning |
| --- | --- | --- | --- |
| `PENDING` | No | No | Newly generated/provisioned key not yet activated |
| `READY_FOR_ACTIVATION` | No | No | Secret distributed, enrollment/approval requirements met |
| `ACTIVE_SIGNING` | **Yes** | **Yes** | Current key for signing and verification |
| `VERIFY_ONLY` | **No per policy** | **Yes**, during grace window | Old key during the transition phase |
| `REVOKED` | No | No | Revoked; never fall back to verify it |
| `EXPIRED` | No | No | Validity period elapsed per policy |

**Note:** a client **can still compute an HMAC** if it still holds the raw secret of a `VERIFY_ONLY` key. From a valid MAC alone, the server cannot prove whether the signature was generated just now or before the state transition. `VERIFY_ONLY` is a **rule that clients should stop selecting that key to sign**, while the server accepts MACs under that key until the grace period ends.

### 3.1. Why active is not synonymous with existing

```text
Key material present in Vault:               yes
Key metadata state:                          REVOKED
Verifier allowed to use secret to accept:    no
```

A key may still exist in backups or a retention store without being allowed to verify. Conversely, a metadata catalog saying `ACTIVE_SIGNING` when secret material was not validly provisioned is a **workflow bug**, not a reason to skip HMAC checks.

### 3.2. State and time are two independent conditions

A key in state `ACTIVE_SIGNING` whose `verifyUntil` has passed **is no longer verify-eligible**. We can define:

```text
canVerify(key, now) =
    (key.state == ACTIVE_SIGNING || key.state == VERIFY_ONLY)
    && verifyFrom <= now < verifyUntil
    && key not revoked/disabled

canSign(key, now) =
    key.state == ACTIVE_SIGNING
    && signFrom <= now < signUntil
    && canVerify(key, now)
```

Both `signFrom/signUntil` and `verifyFrom/verifyUntil` are **policy times evaluated against a trusted clock at the decision point**, never trusting a client-claimed timestamp.

## 4. What scope governs an active signing key?

The statement “there is only one active key” is true only when **the scope is defined**. A partner may have multiple environments and multiple signing purposes:

```text
principal = partner-42
  environment = production
    purpose = PAYMENT_REQUEST
      current signer: k-active-02
  environment = staging
    purpose = PAYMENT_REQUEST
      current signer: k-stage-05
  environment = production
    purpose = WEBHOOK_CALLBACK
      current signer: k-hook-07
```

A policy may require **at most one current signing key per tuple**:

\[
(\text{principal},\text{environment},\text{purpose})
\]

Meanwhile, the verifier may have **multiple verify-eligible versions** in the same scope due to rotation.

### 4.1. Do not confuse the current key with all active credentials of an account

A client may have multiple verify-eligible keys, or hold two credentials used by **two independent applications**. Applying a unique constraint solely on `clientId` without accounting for purpose/environment could accidentally reject another valid credential.

Conversely, if the scope is “one active signing key for production HTTP PAYMENT requests”, prevent two provisioning workers from simultaneously publishing two keys as current within that same scope.

### 4.2. Client ID and key ID are only hints before HMAC

If an attacker sends:

```http
X-Client-Id: client-42
X-Key-Id: k-active-02
```

that **does not yet prove** the attacker is `client-42`. The resolver may only select the **candidate secret belonging to that exact tuple and policy**; the authenticated principal must come from protected metadata **after the full MAC matches**.

## 5. Lifecycle from PENDING to active signing key

A state transition diagram can look like:

```mermaid
flowchart TD
    A[PENDING / key generated] --> B[READY_FOR_ACTIVATION]
    B --> C[ACTIVE_SIGNING]
    C --> D[VERIFY_ONLY]
    D --> E[EXPIRED]
    C -- compromised --> R[REVOKED]
    D -- compromised --> R
    B -- aborted --> X[DISABLED / cleanup]
    C -- emergency policy --> R
```

Mandatory preconditions before `READY_FOR_ACTIVATION → ACTIVE_SIGNING` typically include:

- Secret material is written under the **exact version** in Vault/KMS/secret store.
- Client has received/can use the secret, or passed an enrollment proof-of-possession step per policy.
- Key metadata is bound to the exact `clientId`, principal, environment, purpose, and algorithm.
- No revocation/disable flags are set.
- Operator/provisioning service permissions are verified.
- Catalog and runtime verifiers can see the key version without seeing stale state for too long.
- Switching the current signing selection is updated **atomically**.

### 5.1. Do not generate a new active key on every server restart

Key material must be **stable** per key version on both sender and verifier. If an API pod restarts and generates a new secret for the same `keyId`, client requests signed with the old key will break.

Correct workflow:

```text
Provision:
  generate secret -> store securely -> register metadata -> activate

At request time:
  resolve existing key version -> use secret -> verify MAC
```

### 5.2. Key B is provisioned, but the client is not ready yet

If the server switches B to current too early before the client has received B, the sender may keep signing with A. The server needs **grace verification for A** and a delivery/activation handshake; if policy demands B immediately, downtime must be anticipated.

## 6. Separating sender switching from verifier eligibility

In rotation, there are two **control planes**:

**Sender signing selection:**

```text
For client-42:
  currentKeyId = k-active-02
  signer fetches secret for that key
  generates new timestamp + new nonce
  signs exact-byte canonical request
```

**Server verification eligibility:**

```text
Request carries X-Key-Id = k-old-01
  -> look up key A
  -> if A is VERIFY_ONLY and within grace: may verify
  -> if A is REVOKED/EXPIRED: reject
  -> NEVER pick key B to verify in place of A
```

The system can accept **both A and B** during the transition, but **the client should not sign new requests with A** after cutover per rule.

### 6.1. Never “try every secret until one matches”

This is an antipattern:

```java
// WRONG: ignores keyId, tries every secret of the account and all versions.
for (byte[] secret : allKnownSecrets) {
    if (verify(secret, request)) {
        return authenticated();
    }
}
```

It defeats the purpose of key IDs, incurs cost/DoS risk, makes revocation hard to enforce, and risks accidentally accepting an out-of-policy key. A proper resolver picks **the key by exact scope and `keyId`**, checks status, and uses that single candidate secret.

### 6.2. A revoked key must never be used as a “fallback”

If `k-old-01` is revoked, a request carrying `keyId=k-old-01` must **be rejected**, even if an HMAC would match the old secret. Never recompute with the new key, try a legacy algorithm, or accept a shorter tag just because the old key is no longer valid.

## 7. Zero-downtime A → B active key cutover procedure

Suppose `client-42` currently signs with key A and needs to transition to B.

```mermaid
sequenceDiagram
    autonumber
    participant P as Credential operator
    participant S as Secret manager/catalog
    participant C as Client signer
    participant V as API verifier fleet
    P->>S: Provision B (PENDING), do not overwrite A
    P->>C: Deliver B over protected channel
    C->>P: Enrollment/ack B
    P->>S: Activate B + set A VERIFY_ONLY atomically
    S-->>V: Metadata/cache invalidation
    P-->>C: Publish cutover to B
    Note over C,V: B is current signer; A verify-only during grace
    C->>V: New request with keyId=B, HMAC(B,...)
    V->>V: Verify with B
    C->>V: Older request/worker still using A
    V->>V: Verify with A if grace still valid
    P->>S: End of grace: expire/revoke A
    S-->>V: Invalidate A across entire verifier fleet
```

Practical steps:

1. **Provision B**: generate a **new** secret (32 CSPRNG bytes per profile) and assign a **new** key ID.
2. **Store B** in the secret store, with metadata in `PENDING` or `READY_FOR_ACTIVATION`.
3. **Deliver B** over a protected channel to the client signer and confirm the client holds the right key.
4. **Prepare the verifier fleet**: verifiers can look up B when activation takes effect, with no conflicting caches/replicas.
5. **Atomic switch**: one commit promotes B to current signer and moves A to `VERIFY_ONLY` within the exact scope; or an authoritative current pointer alongside consistent state transitions.
6. **Client cutover**: signer selects B; all new requests use `keyId=B`, secret B, and a new signature.
7. **Observe grace**: monitor remaining requests using A and un-updated client versions/regions.
8. **Expire/revoke A** on schedule; remove verification eligibility and invalidate caches.
9. **Audit and cleanup**: update inventory, backup/retention policies, and runbooks.

**Important:** steps 5 and 6 cannot be assumed to be a single atomic transaction spanning **server and client systems**. Therefore, the server must maintain a controlled **verification overlap** while senders gradually move to B.

### 7.1. Grace period must be bounded

A grace period that is too short causes errors for older requests/network queues. One that is too long keeps a potentially exposed old secret valid and widens the attack surface.

Choose it based on:

- Key distribution time and client rollout duration.
- Timestamp acceptance window, network latency, and queue delays.
- Number of services/instances signing requests.
- Risk of the business endpoint, e.g., payments.
- Visibility into old-key usage and emergency revocation capability.

**Do not** keep an infinite grace period simply because “we don't know which clients still use A”.

### 7.2. Planned rotation differs from a compromised key

If **key A has been exposed**, accepting A for days just to avoid downtime gives attackers room to forge new requests. **Emergency revoke** must prioritize stopping forgery alongside a recovery plan for affected clients.

Grace is a migration mechanism **when there are no signs of key compromise**, not a default for secret leaks.

## 8. Catalog data model for active keys

A catalog can store:

| Column | Meaning |
| --- | --- |
| `principal_id` | Registered principal associated with the key |
| `client_id` | Caller ID used in the protocol |
| `environment` | Production/staging or managed namespace |
| `purpose` | `HTTP_REQUEST_AUTH`, webhook, … |
| `key_id` | Key version, protected by unique constraint |
| `algorithm` | e.g., `HmacSHA256`, disallowing arbitrary downgrades |
| `state` | `PENDING, ACTIVE_SIGNING, VERIFY_ONLY, REVOKED` |
| `sign_from/sign_until` | Policy window for client signing selection |
| `verify_from/verify_until` | Policy window for verifier acceptance |
| `secret_locator` | Trusted reference, never the raw key |
| `version` | Used for compare-and-set / optimistic locking |
| `created_at, activated_at, revoked_at` | Audit |
| `rotation_group_id` | Links A/B in the same rotation operation |

Pseudo-SQL example:

```sql
CREATE TABLE hmac_key_version (
    principal_id        VARCHAR(100) NOT NULL,
    client_id           VARCHAR(100) NOT NULL,
    environment         VARCHAR(40) NOT NULL,
    purpose             VARCHAR(80) NOT NULL,
    key_id              VARCHAR(100) NOT NULL,
    state               VARCHAR(40) NOT NULL,
    algorithm           VARCHAR(40) NOT NULL,
    secret_locator      VARCHAR(500) NOT NULL,
    sign_from           TIMESTAMP NOT NULL,
    sign_until          TIMESTAMP NOT NULL,
    verify_from         TIMESTAMP NOT NULL,
    verify_until        TIMESTAMP NOT NULL,
    version             BIGINT NOT NULL,
    PRIMARY KEY (client_id, environment, purpose, key_id)
);
```

This is a **conceptual schema**; it does not settle SQL dialect, timezone data types, isolation levels, indexes, or multi-region consistency. Secret bytes must never reside in plaintext in the catalog.

### 8.1. Unique partial index for the current signing key

If the database supports partial indexes, a rule like this can be applied:

```sql
-- Pseudo-SQL: exact syntax depends on database.
CREATE UNIQUE INDEX one_current_signer_per_scope
ON hmac_key_version(client_id, environment, purpose)
WHERE state = 'ACTIVE_SIGNING';
```

However, **this index alone** does not fully handle **multi-row activations** or overlapping future schedules. If keys are scheduled to activate in the future, add overlap checks or an atomically switched **current signing pointer**.

**Important:** if relying on a unique index while swapping A/B inside one transaction, database update order, locking, and constraint checking must be tested. Some databases enforce uniqueness immediately between statements; safer approaches include locking the scope record, updating states in a controlled order, or updating a single authoritative `current_key_id` row.

### 8.2. A current-key pointer is easier to control in some systems

```text
credential_scope:
  principal = partner-42
  client = client-42
  environment = production
  purpose = HTTP_REQUEST_AUTH
  currentSigningKeyId = k-active-02
  version = 13

key_versions:
  k-old-01     VERIFY_ONLY
  k-active-02  ACTIVE_SIGNING
```

The current pointer and key version state must still remain **consistent within a transaction**; a pointer referencing a revoked or unprovisioned key is a critical bug. The verifier should not trust the pointer alone: whichever key ID a request carries, it must validate **that version's status**.

## 9. Concurrency: two operators activating two keys simultaneously

Suppose operator P wants to switch A→B, while operator Q wants to switch A→C. If both read `current = A` and write unconditionally:

```text
P: reads current = A
Q: reads current = A
P: writes current = B
Q: writes current = C
Result: B was published to clients while the server persisted C
```

A strategy using **compare-and-set with version**:

```text
P: compareAndSet(expectedVersion=12, expectedCurrent=A, newCurrent=B)
   -> success, version=13

Q: compareAndSet(expectedVersion=12, expectedCurrent=A, newCurrent=C)
   -> conflict, must re-read and decide
```

Never use implicit “last write wins” for credential state. State transitions should carry **audit, reason, operator identity, and rotation operation ID**.

### 9.1. A single transaction cannot span the client and the secret manager

Even if the catalog switch is atomic in one DB, the client sender may still be rolling out key B. The secret manager may lag behind the catalog, or key B may not be ready in one region. Therefore:

- Do not activate B before secret material **is provisioned and verified ready**.
- Tie activation to **version/etag** and proof-of-readiness.
- Define cache propagation/reconciliation on failure.
- Keep A/B verification overlap during planned rotation until client switching stabilizes.
- If verifying B cannot be guaranteed, never silently skip MAC verification.

## 10. Time windows: when is an active key valid?

In HMAC request authentication, there are **two time windows**:

1. **Key validity**: `verifyFrom <= serverNow < verifyUntil` and a verify-eligible state.
2. **Request freshness**: `serverNow - maxPast <= signedTimestamp <= serverNow + maxFuture`.

They must be checked **separately**.

### 10.1. Example: key A approaching grace expiry

Suppose key A has:

```text
state = VERIFY_ONLY
verifyFrom = 2026-11-20T00:00:00Z
verifyUntil = 2026-11-28T03:00:00Z
```

A request carries a client-claimed timestamp `2026-11-28T02:59:59Z` but is received by the server at `03:00:01Z`.

If policy evaluates **key validity at server receive/verification time**, A **has expired**, and the request must be rejected even though the signed timestamp may still sit within the freshness window.

Never use an unauthenticated or signed timestamp to “extend key usability” past `verifyUntil`. Even an HMAC-protected timestamp does not prove the key is still permitted at the moment the server makes its decision.

### 10.2. Time boundaries must be governed by contract

For example:

```text
verifyFrom = inclusive
verifyUntil = exclusive

now == verifyFrom  -> key may verify
now == verifyUntil -> key does not verify
```

Use `java.time.Instant` and `Clock` to avoid local timezones and enable deterministic unit tests. Synchronize wall clocks across the server fleet; if nodes have clock skew, key activation and expiry will be evaluated inconsistently.

### 10.3. Should grace equal exactly 300 seconds?

**Not by default.** A request signed with A might spend time in a queue or network transit. If client rollout takes hours, a 300-second grace is too short. Conversely, a compromised key A should not be kept accepted just because 300 seconds have not elapsed.

**Key grace duration is a rotation policy**; **request freshness window is an anti-replay policy**. The two are operationally related, not the same parameter.

## 11. Cache and propagation: active in catalog is not automatically active on every pod

Systems typically cache key metadata and secret material to avoid calling Vault/KMS on every request. During an A→B transition, caches can diverge:

```text
Authoritative catalog: B ACTIVE_SIGNING, A VERIFY_ONLY
Node 1 cache:          B ACTIVE_SIGNING, A VERIFY_ONLY
Node 2 cache (stale):  A ACTIVE_SIGNING, B PENDING
```

Node 2 can reject valid B-signed requests due to stale metadata, or keep accepting A after revocation. If cached state and material are not versioned, a node can even use the wrong key bytes under the right key ID.

### 11.1. Safer cache design

- Cache by `(clientId, environment, purpose, keyId, keyVersion)`.
- Old-version key material **is never overwritten** under the same key ID.
- Metadata state and revocation policy must have **short TTLs or effective invalidation**.
- Re-read authoritative metadata for sensitive policies or upon receiving a revocation signal.
- Emit metrics for cache age, hit/miss, invalidation lag, and unexpected key states.
- Bound memory and retention duration for raw secret bytes.
- Never use a secret store failure as an excuse to **accept** a request without checking the MAC.

### 11.2. Fail closed when cache/store is uncertain

If a node lacks secret B or the secret store is unavailable, it cannot compute the expected HMAC. **Never**:

```java
// WRONG: cannot find secret, so treat as valid.
if (keyStoreUnavailable) {
    return authenticatedPrincipal;
}
```

Some systems have a policy allowing continued use of a **cached key still verify-eligible per sufficiently fresh metadata evidence** during brief outages. That is a documented and tested availability/revocation trade-off, not a blanket “accept anything in cache” rule.

### 11.3. Multi-region requires explicit consistency

If two regions flip the current signing pointer on lagging replicas and allow independent writes, **two current keys in two regions** can emerge. Use a single authoritative writer / strong conditional updates / quorum / fencing per the threat model, or explicitly document the achieved consistency level.

Never claim “instant global active switch” when relying on eventual consistency with no update SLA.

## 12. HMAC golden vectors showing both keyId and key material affect the signature

This section uses two **public test secrets**, distinct between keys A and B. **Never use these keys/timestamps/nonces in production**.

Exact **51-byte UTF-8** body with no trailing LF:

```json
{"orderId":"O-42","amount":250000,"currency":"VND"}
```

SHA-256 lowercase hex:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

### 12.1. Key A — old verify-only key

```text
clientId: client-42
keyId:    k-old-01

Secret A, 32 raw bytes (HEX):
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
```

Canonical request **10 LF-delimited lines, no trailing LF**:

```text
HMAC-ROTATION-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-old-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Independently computed output:

```text
Canonical length: 235 bytes
HMAC-SHA-256 raw tag hex:
585a09c3551a0dff72ee89146b0c9d7b9caf355ecccbe3b09e6a76f0bc022608

Base64 Basic padded (44 chars):
WFoJw1UaDf9y7okUawyde5yvNV7My+Ownmp28LwCJgg=
```

### 12.2. Key B — current active signing key

```text
clientId: client-42
keyId:    k-active-02

Secret B, 32 raw bytes (HEX):
ffeeddccbbaa99887766554433221100ffeeddccbbaa99887766554433221100
```

Canonical request changing only the key ID line:

```text
HMAC-ROTATION-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-active-02
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Output:

```text
Canonical length: 238 bytes
HMAC-SHA-256 raw tag hex:
a127810da942df26b77cafc63e32320108090cc950c9c9676e9a2e400badea57

Base64 Basic padded (44 chars):
oSeBDalC3ya3fK/GPjIyAQgJDMlQyclnbpouQAut6lc=
```

**Note:** the two tags differ because **both the secret and the key ID** changed. To isolate the effect of the key ID, you can deliberately pair **Secret A + canonical `keyId=B`** in **test-only** mode:

```text
Secret = A
Canonical key ID = k-active-02
Expected tag Base64:
xEU62LOgBjtLLlk/n/XGSdfaIc2XxcqBllivRkELtJA=
```

This third value also differs from the old A tag. This confirms **key ID is bound into the canonical data**. In real production, never alias two key IDs to the same raw secret; each rotated key version should have fresh material.

### 12.3. Golden vectors do not prove active state

A mathematically valid MAC under Secret A **can still be computed after key A is revoked**. The server must **check state/validity** before accepting a request; golden vectors only prove canonical bytes, secret bytes, algorithm, and encoding consistency.

## 13. Java 17: representing KeyRecord and active/verify-eligible rules

The example below uses `Clock` to decouple key policy from the real system clock. It is not a full Spring framework application.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ActiveKeyPolicyV1 {
    private ActiveKeyPolicyV1() {}

    public enum State {
        PENDING,
        READY_FOR_ACTIVATION,
        ACTIVE_SIGNING,
        VERIFY_ONLY,
        REVOKED
    }

    public record KeyRecord(
            String principalId,
            String clientId,
            String keyId,
            String environment,
            String purpose,
            String secretLocator,
            String algorithm,
            State state,
            Instant signFrom,
            Instant signUntil,
            Instant verifyFrom,
            Instant verifyUntil,
            long version) {

        public KeyRecord {
            Objects.requireNonNull(principalId, "principalId");
            Objects.requireNonNull(clientId, "clientId");
            Objects.requireNonNull(keyId, "keyId");
            Objects.requireNonNull(environment, "environment");
            Objects.requireNonNull(purpose, "purpose");
            Objects.requireNonNull(secretLocator, "secretLocator");
            Objects.requireNonNull(algorithm, "algorithm");
            Objects.requireNonNull(state, "state");
            Objects.requireNonNull(signFrom, "signFrom");
            Objects.requireNonNull(signUntil, "signUntil");
            Objects.requireNonNull(verifyFrom, "verifyFrom");
            Objects.requireNonNull(verifyUntil, "verifyUntil");

            if (principalId.isBlank()
                    || !clientId.matches("[A-Za-z0-9._-]{1,80}")
                    || !keyId.matches("[A-Za-z0-9._-]{1,100}")
                    || environment.isBlank() || purpose.isBlank()
                    || secretLocator.isBlank()
                    || !"HmacSHA256".equals(algorithm)
                    || !signFrom.isBefore(signUntil)
                    || !verifyFrom.isBefore(verifyUntil)
                    || version < 0) {
                throw new IllegalArgumentException(
                        "Invalid key metadata");
            }
        }
    }

    public static boolean canVerifyAt(
            KeyRecord record, Instant now) {
        Objects.requireNonNull(record);
        Objects.requireNonNull(now);

        boolean allowedState =
                record.state() == State.ACTIVE_SIGNING
                || record.state() == State.VERIFY_ONLY;

        return allowedState
                && !now.isBefore(record.verifyFrom())
                && now.isBefore(record.verifyUntil());
    }

    public static boolean canSignAt(
            KeyRecord record, Instant now) {
        Objects.requireNonNull(record);
        Objects.requireNonNull(now);

        return record.state() == State.ACTIVE_SIGNING
                && !now.isBefore(record.signFrom())
                && now.isBefore(record.signUntil())
                && canVerifyAt(record, now);
    }

    public static boolean canVerifyNow(
            KeyRecord record, Clock clock) {
        return canVerifyAt(record, Instant.now(clock));
    }
}
```

**Points to note:**

- `State.ACTIVE_SIGNING` represents the **current key per policy**, while `VERIFY_ONLY` remains verify-eligible.
- `canVerifyAt` rejects `PENDING` and `REVOKED` even if the time interval has not expired.
- `verifyFrom` is inclusive; `verifyUntil` is exclusive.
- `canSignAt` requires **simultaneously** the signing state, signing window, and verify window.
- `KeyRecord` holds the trusted catalog's `secretLocator`, **never the raw secret**.
- This code does not yet enforce **one current signer per scope**; that belongs to the catalog/selection and transaction layer.

### 13.1. Why not pass `X-Timestamp` as `now` into `canVerify`?

The request timestamp is data signed by the client; it **does not represent the server's policy clock**. If a client uses an expired key and re-signs with an old timestamp, checking key validity against the client timestamp could allow an expired key to keep working.

The server must use **server receive/verification time** per the key lifecycle contract. Request freshness is checked separately, and both checks must pass.

## 14. Java 17: selecting a single current signing key

This is the key selection layer **on the trusted sender/backend side**; client apps must not arbitrarily pick `VERIFY_ONLY` keys to sign new requests.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class ActiveSigningKeySelectorV1 {
    private ActiveSigningKeySelectorV1() {}

    public static ActiveKeyPolicyV1.KeyRecord select(
            List<ActiveKeyPolicyV1.KeyRecord> candidates,
            String clientId,
            String environment,
            String purpose,
            Clock clock) {

        Objects.requireNonNull(candidates, "candidates");
        Objects.requireNonNull(clientId, "clientId");
        Objects.requireNonNull(environment, "environment");
        Objects.requireNonNull(purpose, "purpose");
        Objects.requireNonNull(clock, "clock");

        Instant now = Instant.now(clock);
        ActiveKeyPolicyV1.KeyRecord selected = null;

        for (var record : candidates) {
            if (record == null) {
                throw new IllegalStateException(
                        "Invalid catalog record");
            }

            // Prevent keys from another client/tenant/purpose leaking in.
            if (!clientId.equals(record.clientId())
                    || !environment.equals(record.environment())
                    || !purpose.equals(record.purpose())) {
                continue;
            }

            if (!ActiveKeyPolicyV1.canSignAt(record, now)) {
                continue;
            }

            if (selected != null) {
                // Never guess via alphabetical/time sorting of keyId.
                throw new IllegalStateException(
                        "Multiple active signing keys");
            }

            selected = record;
        }

        if (selected == null) {
            throw new IllegalStateException(
                    "No current signing key");
        }

        return selected;
    }
}
```

**Note:** filtering by client/environment/purpose here is only defense-in-depth. The catalog must enforce **authorized scope** and ownership policy; callers of the selector must never turn unauthenticated HTTP client strings into permission to view another tenant's secret.

### 14.1. Never select by “highest key ID”

Wrong:

```java
// WRONG: key ID order is not state/activation policy.
String chosen = allKeyIds.stream()
        .sorted()
        .reduce((a, b) -> b)
        .orElseThrow();
```

Key IDs can be random, rotation can roll back, and the newest key might be `PENDING` or `REVOKED`. Select strictly by **authoritative state/current pointer and time validity**.

### 14.2. Two ACTIVE keys are a misconfiguration, not automatic load balancing

If policy dictates **exactly one current signer**, the selector must error when finding two `ACTIVE_SIGNING` records in the same scope. Never “pick the first key arbitrarily”, which causes requests from the same client to alternate signatures across uncoordinated keys.

## 15. Java 17: canonical request binding key ID and HMAC

To verify the golden vectors, create a utility specific to the illustrative endpoint `POST /v1/payments?merchantId=m-42`.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RotationHmacV1 {
    private RotationHmacV1() {}

    public record SignedInput(
            String method,
            String publicRawPath,
            String rawQuery,
            String contentType,
            String clientId,
            String keyId,
            String timestampSeconds,
            String nonce,
            byte[] body) {

        public SignedInput {
            Objects.requireNonNull(body, "body");
            body = body.clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    public static byte[] canonical(SignedInput request)
            throws GeneralSecurityException {

        Objects.requireNonNull(request);
        if (!"POST".equals(request.method())
                || !"/v1/payments".equals(request.publicRawPath())
                || !"merchantId=m-42".equals(request.rawQuery())
                || !"application/json".equals(request.contentType())
                || request.clientId() == null
                || !request.clientId().matches(
                        "[A-Za-z0-9._-]{1,80}")
                || request.keyId() == null
                || !request.keyId().matches(
                        "[A-Za-z0-9._-]{1,100}")
                || request.timestampSeconds() == null
                || !request.timestampSeconds().matches(
                        "0|[1-9][0-9]{0,11}")
                || request.nonce() == null
                || !request.nonce().matches(
                        "[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Invalid HMAC-ROTATION-V1 signed fields");
        }

        byte[] rawNonce;
        try {
            rawNonce = Base64.getUrlDecoder()
                    .decode(request.nonce());
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException(
                    "Invalid nonce", malformed);
        }
        if (rawNonce.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(rawNonce)
                    .equals(request.nonce())) {
            throw new IllegalArgumentException(
                    "Noncanonical nonce");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.body()));

        String value = String.join("\n",
                "HMAC-ROTATION-V1",
                request.method(),
                request.publicRawPath(),
                request.rawQuery(),
                "content-type:" + request.contentType(),
                "client-id:" + request.clientId(),
                "key-id:" + request.keyId(),
                "x-timestamp:" + request.timestampSeconds(),
                "x-nonce:" + request.nonce(),
                bodyHash);

        return value.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] mac(
            byte[] ownedSecret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Objects.requireNonNull(ownedSecret);
        Objects.requireNonNull(canonicalBytes);
        if (ownedSecret.length != 32) {
            throw new IllegalArgumentException(
                    "V1 expects 32-byte key material");
        }

        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(
                ownedSecret, "HmacSHA256"));
        return hmac.doFinal(canonicalBytes);
    }

    public static String sign(
            byte[] ownedSecret, SignedInput request)
            throws GeneralSecurityException {

        return Base64.getEncoder().encodeToString(
                mac(ownedSecret, canonical(request)));
    }

    public static boolean validFullTag(
            String signatureB64, byte[] expectedTag) {

        if (signatureB64 == null
                || signatureB64.length() != 44
                || expectedTag == null
                || expectedTag.length != 32) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getDecoder()
                    .decode(signatureB64);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        // 32-byte HMAC-SHA-256 -> 44 Base64 Basic chars,
        // padded, canonical representation.
        boolean canonical = supplied.length == 32
                && Base64.getEncoder()
                    .encodeToString(supplied)
                    .equals(signatureB64);

        return canonical && MessageDigest.isEqual(
                expectedTag, supplied);
    }
}
```

**Scope limitation:** this is an illustrative class, not a generic signer for arbitrary URIs. In real applications, canonical method/path/query/headers/body must be built from the **actually received request** per API contract and gateway policy; never hardcode `merchantId=m-42` for all clients. The `Arrays` import can be removed if unused; raw secret arrays should be best-effort zeroized when no longer needed per ownership contract.

### 15.1. Why must key ID be in the canonical bytes?

If a request alters `X-Key-Id` after signing, the expected HMAC must change because key ID is protected. Furthermore, the server will look up different key material by key ID, so the MAC will also mismatch due to a different secret.

Signing key ID prevents ambiguity in interpreting key-selection metadata. Yet you **must still** check key ownership/status: a mathematically valid HMAC does not mean the key is still valid in its lifecycle.

### 15.2. Why not compare Base64 Strings with `equals`?

Verification should decode the 32 raw tag bytes and compare against expected with `MessageDigest.isEqual`. The re-encode equality step serves solely to validate canonical Base64 format; it does not replace byte-level MAC comparison.

## 16. Java 17: verifier checks key state before accepting a request

A pseudo-production flow needs three explicit dependencies: metadata catalog, secret store/HSM, and replay store.

```java
import java.time.Instant;
import java.util.Optional;

public final class ActiveVerifierContractsV1 {
    private ActiveVerifierContractsV1() {}

    @FunctionalInterface
    public interface KeyCatalog {
        // Must look up exact tuple and scope.
        Optional<ActiveKeyPolicyV1.KeyRecord> find(
                String clientId, String keyId);
    }

    @FunctionalInterface
    public interface SecretStore {
        // Return owned 32-byte raw key per trusted locator,
        // or throw on backend failure. Never use a default key.
        byte[] readOwned(String trustedLocator);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // Atomic insert-if-absent by authenticated principal.
        boolean reserveOnce(
                String principalId, String nonce, long ttlSeconds);
    }
}
```

The following verifier example uses a single fixed clock for **key policy and timestamp freshness**:

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;

public final class ActiveRequestVerifierV1 {
    private static final long MAX_PAST = 300;
    private static final long MAX_FUTURE = 60;
    private static final long REPLAY_MARGIN = 60;

    private ActiveRequestVerifierV1() {}

    public static Optional<String> verifyAndReserve(
            RotationHmacV1.SignedInput req,
            String signatureB64,
            Clock clock,
            ActiveVerifierContractsV1.KeyCatalog catalog,
            ActiveVerifierContractsV1.SecretStore secrets,
            ActiveVerifierContractsV1.ReplayStore replay)
            throws GeneralSecurityException {

        if (req == null || clock == null
                || catalog == null || secrets == null
                || replay == null) {
            throw new IllegalArgumentException(
                    "Missing verifier dependency");
        }

        // Single clock source for key eligibility and freshness.
        Instant now = Instant.now(clock);

        // Parse/validate input; canonical() never trusts
        // caller-claimed digests.
        final byte[] canonical;
        try {
            canonical = RotationHmacV1.canonical(req);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        var maybeKey = catalog.find(
                req.clientId(), req.keyId());
        if (maybeKey.isEmpty()) return Optional.empty();

        var record = maybeKey.get();
        if (!req.clientId().equals(record.clientId())
                || !req.keyId().equals(record.keyId())
                || !"production".equals(record.environment())
                || !"HTTP_REQUEST_AUTH".equals(record.purpose())
                || !"HmacSHA256".equals(record.algorithm())
                || !ActiveKeyPolicyV1.canVerifyAt(record, now)) {
            return Optional.empty();
        }

        // Decrypt key only via trusted catalog locator.
        byte[] secret = secrets.readOwned(
                record.secretLocator());
        if (secret == null) {
            throw new IllegalStateException(
                    "Secret backend returned no key");
        }

        final byte[] expected;
        try {
            expected = RotationHmacV1.mac(
                    secret, canonical);
        } finally {
            // Best-effort zeroization of owned buffer.
            Arrays.fill(secret, (byte) 0);
        }

        if (!RotationHmacV1.validFullTag(
                signatureB64, expected)) {
            return Optional.empty();
        }

        // MAC verified: canonical timestamp is protected.
        long signed = Long.parseLong(
                req.timestampSeconds());
        long serverSeconds = now.getEpochSecond();

        final long min;
        final long max;
        final long ttl;
        try {
            min = Math.subtractExact(serverSeconds, MAX_PAST);
            max = Math.addExact(serverSeconds, MAX_FUTURE);
            if (signed < min || signed > max) {
                return Optional.empty();
            }

            long expiry = Math.addExact(signed, MAX_PAST);
            ttl = Math.max(1L, Math.addExact(
                    Math.subtractExact(expiry, serverSeconds),
                    REPLAY_MARGIN));
        } catch (ArithmeticException overflow) {
            return Optional.empty();
        }

        if (!replay.reserveOnce(
                record.principalId(), req.nonce(), ttl)) {
            return Optional.empty();
        }

        // Authenticated principal: authorization occurs at a later layer.
        return Optional.of(record.principalId());
    }
}
```

### 16.1. Limitations of the example

1. The example pins scope to `production` and `HTTP_REQUEST_AUTH` and rechecks metadata; in real deployments, `catalog.find` must be **scoped by the endpoint's environment/purpose/tenant** before reading any secret. Never let a request pick a different environment to read secrets.
2. Never skip MAC on lookup, Vault, or replay store errors: **fail closed**.
3. `verifyAndReserve` allows **`VERIFY_ONLY`** during grace, whereas `ActiveSigningKeySelectorV1` does not select `VERIFY_ONLY` for new signatures.
4. Enforces the full **32-byte** HMAC-SHA-256 tag with canonical padded Base64; never let the client choose tag length or algorithm.
5. Key state and validity are **part of authorization to use the credential**, separate from business authorization.
6. Nonce TTL spans until the signed timestamp ceases to be valid, plus a margin. A 60-second margin is a **lesson assumption**, not sufficient for every cluster.
7. The replay store must be **atomic and shared across nodes**; never use a local `HashSet` with multiple pods.
8. The header adapter must reject **duplicate signed headers** and manage the exact public canonical URI before calling the verifier.
9. Returning `Optional.of(principalId)` means authenticated, **not yet authorized for payments** if tenant/scope is invalid.
10. The server never uses the `active signing pointer` to **override the `keyId` sent by the signed request**; it verifies that exact specified version if verify-eligible.

### 16.2. Ordering of HMAC, freshness, and key lookup

The illustrative code checks key state and HMAC before freshness to keep the narrative clear. A real system may **check syntax and time window early** to avoid unnecessary lookups, but must never **reserve the nonce, assign a principal, or trigger business side effects** before the MAC matches.

Never let attackers distinguish which keys exist via public error responses or easily exploitable timing; use a uniform error contract, rate limiting, and internal metrics.

## 17. JUnit 5: testing active signer and verify-only behavior

Examples use `Clock.fixed` so tests do not depend on the CI run date.

### 17.1. Testing policy with key A verify-only and B active

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class ActiveKeyPolicyV1Test {
    private static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");

    private static final Clock FIXED =
            Clock.fixed(NOW, ZoneOffset.UTC);

    static ActiveKeyPolicyV1.KeyRecord record(
            String keyId, ActiveKeyPolicyV1.State state) {

        return new ActiveKeyPolicyV1.KeyRecord(
                "partner-42", "client-42", keyId,
                "production", "HTTP_REQUEST_AUTH",
                "vault://test-only/client-42/" + keyId,
                "HmacSHA256", state,
                Instant.parse("2026-11-20T00:00:00Z"),
                Instant.parse("2026-12-01T00:00:00Z"),
                Instant.parse("2026-11-20T00:00:00Z"),
                Instant.parse("2026-12-05T00:00:00Z"),
                1L);
    }

    @Test
    void selectsOnlyBForNewSignatures() {
        var a = record("k-old-01",
                ActiveKeyPolicyV1.State.VERIFY_ONLY);
        var b = record("k-active-02",
                ActiveKeyPolicyV1.State.ACTIVE_SIGNING);

        assertTrue(ActiveKeyPolicyV1.canVerifyNow(a, FIXED));
        assertTrue(ActiveKeyPolicyV1.canVerifyNow(b, FIXED));

        assertFalse(ActiveKeyPolicyV1.canSignAt(a, NOW));
        assertTrue(ActiveKeyPolicyV1.canSignAt(b, NOW));

        var chosen = ActiveSigningKeySelectorV1.select(
                List.of(a, b), "client-42",
                "production", "HTTP_REQUEST_AUTH", FIXED);

        assertEquals("k-active-02", chosen.keyId());
    }

    @Test
    void failsOnTwoCurrentSigningKeys() {
        var a = record("k-old-01",
                ActiveKeyPolicyV1.State.ACTIVE_SIGNING);
        var b = record("k-active-02",
                ActiveKeyPolicyV1.State.ACTIVE_SIGNING);

        assertThrows(IllegalStateException.class,
                () -> ActiveSigningKeySelectorV1.select(
                        List.of(a, b),
                        "client-42", "production",
                        "HTTP_REQUEST_AUTH", FIXED));
    }

    @Test
    void revokedKeyIsNeverVerifyEligible() {
        var revoked = record("k-old-01",
                ActiveKeyPolicyV1.State.REVOKED);
        assertFalse(
                ActiveKeyPolicyV1.canVerifyAt(revoked, NOW));
    }

    @Test
    void excludesVerifyUntilBoundary() {
        var a = record("k-old-01",
                ActiveKeyPolicyV1.State.VERIFY_ONLY);

        Instant end = Instant.parse(
                "2026-12-05T00:00:00Z");

        assertTrue(ActiveKeyPolicyV1.canVerifyAt(
                a, end.minusNanos(1)));

        assertFalse(ActiveKeyPolicyV1.canVerifyAt(
                a, end));
    }
}
```

### 17.2. Cases to test when no current key exists

In addition to two current keys, test **zero current keys** (only `PENDING` or `VERIFY_ONLY` remaining), which must reject new signing. Never auto-select a verify-only key as signer merely because no active one exists.

Test with distinct `clientId/environment/purpose` values to ensure scopes are never mixed.

## 18. JUnit 5: verifying golden vectors when changing the active key

Tests use raw fixture secrets, never production credentials.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class RotationHmacGoldenVectorTest {
    private static RotationHmacV1.SignedInput input(
            String keyId) {

        return new RotationHmacV1.SignedInput(
                "POST", "/v1/payments", "merchantId=m-42",
                "application/json", "client-42", keyId,
                "1795856400", "AAAAAAAAAAAAAAAAAAAAAA",
                ("{\"orderId\":\"O-42\",\"amount\":250000,"
                 + "\"currency\":\"VND\"}")
                .getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void keyAAndBMatchIndependentHmacVectors()
            throws Exception {

        byte[] keyA = HexFormat.of().parseHex(
                "00112233445566778899aabbccddeeff"
              + "00112233445566778899aabbccddeeff");

        byte[] keyB = HexFormat.of().parseHex(
                "ffeeddccbbaa99887766554433221100"
              + "ffeeddccbbaa99887766554433221100");

        var requestA = input("k-old-01");
        var requestB = input("k-active-02");

        assertEquals(235,
                RotationHmacV1.canonical(requestA).length);
        assertEquals(238,
                RotationHmacV1.canonical(requestB).length);

        assertEquals(
                "WFoJw1UaDf9y7okUawyde5yvNV7My+Ownmp28LwCJgg=",
                RotationHmacV1.sign(keyA, requestA));

        assertEquals(
                "oSeBDalC3ya3fK/GPjIyAQgJDMlQyclnbpouQAut6lc=",
                RotationHmacV1.sign(keyB, requestB));

        // Isolate the effect of signed key ID using the same test key A.
        assertEquals(
                "xEU62LOgBjtLLlk/n/XGSdfaIc2XxcqBllivRkELtJA=",
                RotationHmacV1.sign(keyA, requestB));
    }

    @Test
    void rejectsTamperedSignatureAndTruncatedTag()
            throws Exception {

        byte[] keyB = HexFormat.of().parseHex(
                "ffeeddccbbaa99887766554433221100"
              + "ffeeddccbbaa99887766554433221100");

        byte[] canonicalB =
                RotationHmacV1.canonical(input("k-active-02"));
        byte[] expected = RotationHmacV1.mac(
                keyB, canonicalB);

        assertTrue(RotationHmacV1.validFullTag(
                "oSeBDalC3ya3fK/GPjIyAQgJDMlQyclnbpouQAut6lc=",
                expected));

        assertFalse(RotationHmacV1.validFullTag(
                "WFoJw1UaDf9y7okUawyde5yvNV7My+Ownmp28LwCJgg=",
                expected));

        // Truncated MAC is disallowed under profile V1.
        String shortTag = Base64.getEncoder()
                .encodeToString(
                    java.util.Arrays.copyOf(expected, 16));

        assertFalse(RotationHmacV1.validFullTag(
                shortTag, expected));
    }
}
```

These tests verify canonical bytes and HMAC **independently of the state machine**. A signature computed validly with key A after A is `REVOKED` **must still be rejected by policy**. Integration tests must verify that verifier and key resolver ordering allows no bypass.

## 19. Key rotation, timestamp/nonce, and idempotency

These three mechanisms protect different things:

| Mechanism | Primary identifier | Changes on key rotation? |
| --- | --- | --- |
| Shared secret/key ID | Key version A → B | **Yes**, new material and key ID |
| Timestamp + nonce | One signed HTTP attempt | **New per attempt**, regardless of rotation |
| Idempotency-Key | One business operation/intent | **Unchanged** for the same intent on retry |
| Authenticated principal | Client/partner identity | Usually **stable** across rotation |
| Authorization scope | Permissions on merchant/resource | Per business policy; never auto-expanded on rotation |

### 19.1. Replay store should not scope by key ID by default

If policy requires **single-use nonces per authenticated principal**, the replay key should look like:

```text
replayKey =
    "hmac:v1:" + authenticatedPrincipal + ":" + nonce
```

If scoped by `(principal, keyId, nonce)`, the same nonce can be accepted again after the client switches A→B. That can violate the system's single-use anti-replay policy.

However, never oversimplify by merging all principals/tenants into one namespace such that one client's nonce accidentally blocks another client.

### 19.2. A verify-only key A does not rescue an already-used nonce

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant V as Verifier
    participant R as Replay store
    C->>V: POST key A, timestamp T1, nonce N1, HMAC A
    V->>V: A VERIFY_ONLY within grace; MAC valid
    V->>R: reserve(principal,N1)
    R-->>V: accepted
    Note over C,V: Client retries same business intent
    C->>C: Switch to B, generate T2,N2, sign HMAC B
    C->>V: POST key B, T2,N2,HMAC B, same Idempotency-Key
    V->>V: B ACTIVE_SIGNING; MAC valid
    V->>R: reserve(principal,N2)
    R-->>V: accepted
    V->>V: Business idempotency recognizes same intent
```

A valid retry must generate a **fresh nonce and signature**; the same `Idempotency-Key` should be preserved if the endpoint requires idempotent POST. **Anti-replay** governs HTTP delivery attempts; **idempotency** governs business side effects.

### 19.3. Do not mitigate secret exposure with nonces

If an attacker knows secret A while A is still `VERIFY_ONLY`, they can forge **a new request** under A with an unused nonce. The replay store cannot tell whether that fresh nonce came from the legitimate client or an attacker.

Therefore, detecting compromise must lead to **revoking A**, not merely shortening nonce TTL.

## 20. Proxy/gateway: the active key must match at the exact verification boundary

A system may look like:

```text
Client signer
    |
    v
CDN / WAF
    |
    v
API Gateway  ----> Secret manager / key catalog
    |
    v
Backend service
    |
    v
Payment provider
```

Questions that must be settled:

- Is the gateway or backend responsible for **verifying HMAC**?
- Is current key metadata cached at multiple layers?
- Does any proxy rewrite URI, query, `Content-Type`, or body bytes **after the client signs**?
- Does the gateway forward the authenticated principal over a **trusted internal channel**?
- If the gateway already reserved the nonce, could the backend accidentally reserve the same nonce again?
- Are lowercased HTTP/2 header names handled properly?
- During A→B rotation, if one tier knows B while another only knows A, will errors occur?

### 20.1. Never trust client-supplied identity headers

If the gateway verifies and adds `X-Authenticated-Principal`, it must **strip any same-named header from the Internet** and protect the gateway → backend hop (mTLS, service identity, signed internal assertion, or equivalent internal mechanism).

Never let a client declare `X-Verified-Key-State: ACTIVE` and have the backend skip the key resolver.

### 20.2. Each tier must use one clear canonical contract

An active key B and valid secret B **cannot rescue** a request whose body/path was rewritten by a gateway when the client signed different bytes. Verify at the proper trust boundary or preserve a trusted representation of the public canonical request target.

In particular, never take `X-Original-URI` directly from the Internet and blindly substitute it as the request target in canonicalization unless the gateway authenticated/protected that header.

## 21. Active key failure modes and controls

| Failure | Impact | Control |
| --- | --- | --- |
| Activate B before storing secret B | API cannot verify new requests | Readiness check + PENDING workflow |
| Activate B before client receives key | Client still signs A, causing downtime | Delivery/ack + overlap verification |
| Overwrite secret A under same key ID | Client/server HMAC mismatch | Immutable versions, new key ID |
| Two current signing pointers due to race | Clients select inconsistent keys | CAS/transaction + unique scope |
| Resolver picks latest key, ignoring key ID | May pick wrong key or wrong policy | Exact tuple lookup |
| Fall back to revoked A | Compromised key keeps authenticating | Fail closed |
| Metadata cache B=ACTIVE on only part of fleet | Some nodes reject B | Cache invalidation/prewarming + rollout |
| A revoked but node still caches A | Node still accepts old MACs | Revocation SLA, fencing, urgent invalidation |
| Signing client uses VERIFY_ONLY A forever | Grace never terminates | Client rollout controls + telemetry |
| Clock skew between regions | `VerifyFrom`/`Until` evaluated inconsistently | NTP health, bounded skew, reliable clock |
| Valid HMAC, altered body | Wrong requests accepted if body unsigned | Canonical raw-body hash |
| Omit key ID/client ID from signing | Key-selection metadata can be tampered with | Bind identity/key selection in canonical input |
| Secret store fails and request passes | Authentication bypass | Fail closed |
| Truncated HMAC tag outside contract | Weak MAC validation | Fixed 32-byte full tag |
| Nonces stored separately per key ID when policy is client-wide | Nonce reused across rotation | Replay key by authenticated principal |
| Business retry generates a new idempotency key | Risk of double payment | Stable business intent key |
| No authorization check after HMAC | Client crosses tenant/resource bounds | Independent authz |
| Multi-region eventual writes create two actives | Inconsistent state | Single authority / strong conditional update |
| Revoke A while leaving old-key fallback flag enabled | Revocation rendered ineffective | Remove legacy fallback, test revoked path |
| Roll back from B to compromised A | Reopens exposed credential | Issue new key C; never restore compromised A |

## 22. Monitoring, runbook, and testing active key transitions

In production, active key is **dynamic operational state**, not just a config line. Measure:

- Request verification share per **key ID/version** (avoid logging secrets/signatures).
- Cutover timestamp, old-key traffic, and scheduled grace expiry.
- Key state distribution across verifier nodes/regions.
- Cache age/invalidation lag and secret lookup errors.
- `bad_mac`, `key_revoked`, `key_expired`, `unknown_key`, `nonce_replayed`.
- Clock drift and verify-window boundary failures.
- Failed retries and downstream business anomalies after rotation.
- Audit trail of operators/services executing state transitions.

A rotation runbook may include:

1. Check catalog current state and client ownership, quotas, and IAM.
2. Generate and provision **new key B**; ensure no secrets are printed to logs.
3. Verify all relevant server nodes can verify B **on schedule**.
4. Confirm client received/tested B via enrollment or sandbox.
5. Perform **atomic switch** of current signer A→B.
6. Monitor MAC errors and old-key usage.
7. Maintain verification overlap for A during a bounded grace period.
8. End grace by expiring/revoking A and invalidating caches.
9. Run security tests: A-signed requests rejected, valid B accepted.
10. Close rotation operation with audit, compliance, and backup review.

### 22.1. How should rollback work?

If new B is misconfigured while A **is not compromised** and policy permits, a controlled rollback transition with approval/audit may be used. Ensure **current pointer, sender rollout, state, and caches** update safely together.

If A was compromised or revoked due to a security incident, **never roll back to A**. Provision key C and resolve access through the incident runbook.

### 22.2. Never log raw secrets or expected HMACs

When debugging “key B fails to verify”, log only permitted metadata:

```text
client=client-42
keyId=k-active-02
keyState=ACTIVE_SIGNING
lookupResult=FOUND
macResult=MISMATCH
region=region-a
canonicalContract=HMAC-ROTATION-V1
```

Never log raw secrets, Base64 secrets, full expected MACs, or full replayable signed requests. In CI/tests, use **public fixtures** to dump canonical bytes if needed.

## 23. Test matrix for active keys

Test both **policy state** and the **HMAC protocol**, not just enum-comparison unit tests.

### 23.1. Unit tests — states and key selection

| ID | Scenario | Expected |
| --- | --- | --- |
| U01 | One B `ACTIVE_SIGNING` | Sender picks B |
| U02 | A `VERIFY_ONLY`, B `ACTIVE_SIGNING` | Sender picks B; verifier accepts A+B |
| U03 | Two `ACTIVE_SIGNING` in same scope | Config error raised; never pick arbitrarily |
| U04 | Zero `ACTIVE_SIGNING` keys | Do not sign new requests; fail closed |
| U05 | B `PENDING` even though `verifyFrom` reached | Never picked to sign or verify |
| U06 | A `REVOKED` while validity not expired | Never verifies |
| U07 | A `VERIFY_ONLY` at `verifyFrom` | Accepted per inclusive start |
| U08 | A `VERIFY_ONLY` at `verifyUntil` | Rejected per exclusive end |
| U09 | B `ACTIVE_SIGNING` past `signUntil` | Never picked to sign |
| U10 | B `ACTIVE_SIGNING` past `verifyUntil` | Never picked to sign/verify |
| U11 | Key in different environment/purpose | Excluded from selection scope |
| U12 | Different client ID, same key ID | Resolver never picks wrong key |
| U13 | Catalog record algorithm not in V1 | Reject |
| U14 | Key B missing material | Never use default secret |
| U15 | Key ID changes in canonical, secret unchanged | Signature changes per golden vector |
| U16 | Distinct secrets A and B, same signed message | Signatures differ |
| U17 | Full 32-byte SHA256 tag | Format accepted if HMAC matches |
| U18 | 16-byte tag or unpadded Base64 | Rejected per V1 |
| U19 | Signed request body tampered | HMAC differs |
| U20 | Timestamp or nonce altered without re-signing | HMAC differs |

### 23.2. Integration/concurrency tests — rotation and infrastructure

| ID | Scenario | Expected |
| --- | --- | --- |
| I01 | Two operators concurrently activate B/C on current A version 12 | Only one CAS succeeds |
| I02 | Concurrent signing during cutover | Key selected from consistent snapshot |
| I03 | B active in catalog, one pod lacks material | Fail closed / handled by rollout, no bypass |
| I04 | Client switches to signing B, server keeps A verify-only | Overlap works properly |
| I05 | A verify-only reaches end of grace | A not verified after cutoff |
| I06 | A emergency revoked | All nodes stop verifying A within SLA |
| I07 | Another region receives rotation late | Alert/mitigate propagation lag |
| I08 | Cache holds A ACTIVE after revocation | Test catches stale cache |
| I09 | Secret store times out verifying B | Never accept |
| I10 | Redis replay store times out | Do not execute business logic |
| I11 | Replay same nonce with A then B | Rejected if principal single-use scope applies |
| I12 | Retry payment with B using new nonce, old idem key | Single business intent |
| I13 | Valid B HMAC, principal lacks merchant permission | Authorization denies |
| I14 | Gateway rewrites signed target | MAC mismatch |
| I15 | Gateway verifies, then backend re-reserves same nonce | Test catches double reservation |
| I16 | Client signs with B but sends key ID A | Server does not try all keys to fix it |
| I17 | Secrets A/B accidentally swapped in store | MAC mismatch; alert |
| I18 | Two clients use identical key ID string | Tenant isolation |
| I19 | Roll back B→A when A uncompromised | State transitions per policy/audit |
| I20 | Attempt rollback to compromised A | Blocked by incident policy |
| I21 | Key `verifyUntil` at exact second/nanosecond boundary | Inclusive/exclusive rules exact |
| I22 | Clock skew between API nodes | Handled per policy; never bypass key expiry |
| I23 | Restore backup with revoked key A | A never reactivated |
| I24 | CI source/secret scan | Zero production secrets in source/logs |

### 23.3. Step-by-step fault injection

```text
F1: Crash after provisioning B, before writing metadata
F2: Crash after READY metadata, before client ack
F3: Crash after client ack, before current pointer CAS
F4: DB commits pointer CAS, response to operator lost
F5: Cache invalidation to region B delayed
F6: Key A revoked, but one verifier still holds raw material
F7: KMS/HSM unavailable right as B activates
F8: One node's clock jumps backward right at verifyUntil
```

For each case, ask: **who is the authoritative current signer**, **which versions remain verify-eligible**, **can any request fail open**, **are duplicate business side effects possible**, and **what will reconciliation do**.

## 24. Hands-on exercise: switching the active key for a payment API

You operate an HMAC payment API for 500 partners. Each client has a keyset in secret manager, metadata in a database, a shared replay store, and two API regions. Client `client-42` currently uses A and is about to switch to B.

**Questions:**

1. Distinguish `ACTIVE_SIGNING` from `VERIFY_ONLY`. Which key should the client use to sign new requests?
2. Why may the server temporarily accept both A and B during rotation while the sender should only pick B?
3. Does key A still having material in Vault mean A is still verify-eligible?
4. Is `X-Key-Id` a secret or proof of identity?
5. If the catalog returns two `ACTIVE_SIGNING` keys for the same `(client,environment,purpose)`, what should the selector do?
6. Why not pick the latest key ID by alphabetical order?
7. May `PENDING` state be used to verify production requests?
8. What should the ordering be for provisioning B, delivery, activation, and client cutover?
9. Why does a single database transaction not automatically guarantee the client has switched to signing with B?
10. Two operators concurrently activate B and C with version 12; how does CAS resolve the race?
11. If key A is `VERIFY_ONLY` and `verifyUntil` has passed, should the server accept a request with a fresh timestamp?
12. If key A is exposed, should you keep a one-week grace period to avoid downtime?
13. If region B's metadata cache still sees A active and B pending, what errors can occur?
14. Why not try every secret when the request's key ID is not found?
15. Can the HMAC signature change when only the key ID in the canonical string changes while keeping the same secret?
16. With the 51-byte body and key B fixture, what is the expected padded Base64 full HMAC for `HMAC-ROTATION-V1`?
17. If the signed timestamp is valid but an old nonce is resent, which layer rejects it?
18. Should key ID be inside the replay key when policy mandates single-use nonces per authenticated principal?
19. Retrying a payment after timeout and after key rotation: which fields must change, and which should stay unchanged for the same intent?
20. Key B HMAC is valid, but `client-42` lacks permission for merchant `m-99`; what must happen?
21. Gateway alters the path after the client signs; is having the right active key enough to proceed?
22. Why is a key grace period different from a timestamp replay window?
23. If secret manager is out and no valid cached secret exists, may the verifier accept the request?
24. Key A was `REVOKED`, yet a backup restore sets A's metadata to `ACTIVE`. How do you detect/prevent this?
25. Design a multi-node test confirming key A revocation and key B activation are enforced within the revocation SLA.

### Answer hints

1. `ACTIVE_SIGNING` is current signer + verify; `VERIFY_ONLY` only verifies during grace.
2. To let clients roll out gradually without downtime; signing policy designates one current key.
3. No, state/validity govern eligibility.
4. No; it is only a lookup hint prior to MAC verification.
5. Fail closed and raise a configuration error; requires CAS/unique current pointer.
6. IDs do not encode policy and may be random, `PENDING`, or `REVOKED`.
7. No.
8. Provision B, store secret/metadata, deliver/ack, prepare verifiers, switch current, client cutover, grace A, revoke A.
9. The client is a separate distributed system outside the DB transaction.
10. One CAS wins; the other receives a conflict and must reconcile.
11. No; key validity is evaluated against server clock at verification time.
12. No if A is compromised; perform emergency revocation.
13. May reject B, accept expired A, or use wrong material; requires invalidation/rollout.
14. Breaks key scoping, risks bypassing revocation, and enables DoS.
15. Yes, key ID is inside the canonical data.
16. `oSeBDalC3ya3fK/GPjIyAQgJDMlQyclnbpouQAut6lc=`.
17. The atomic replay nonce store.
18. Not by default; scope by principal if policy specifies it.
19. Key ID/secret switch to B, timestamp/nonce/signature are fresh; keep `Idempotency-Key` for the business intent.
20. Authorization denies.
21. No; the canonical target must match the signing contract.
22. Key grace supports migration; timestamp window bounds request age.
23. No; fail closed.
24. Keep an authoritative ledger/audit for revocation state; restore policy and tests preventing revival of compromised keys.
25. Integration tests covering authoritative state, cross-node cache invalidation, boundary times, and signature acceptance/rejection.

## 25. Summary

**Active key** in Key rotation must be understood accurately: it can mean the **current signing key** or a **verify-eligible key** during a transition window. When key B is selected to sign new requests, the server may still permit key A in **`VERIFY_ONLY`** state to avoid rollout disruption. This state is bounded and **does not apply as an exception** for exposed or revoked keys.

Managing active keys safely requires a **catalog with clear scope/owner/key ID**, per-version secret material, a state machine, validity intervals, a unique current pointer or compare-and-set transactions, secret delivery/readiness, cache invalidation, and cross-region monitoring. The server must verify **the exact key version specified by the request** if verify-eligible, never trying all secrets or falling back to an old key after revocation.

Active state **does not replace HMAC authentication**: the server must still reconstruct exact-byte canonical method/URI/signed headers/body, bind the key ID in the signed payload, compare full HMAC-SHA-256 tags, check timestamp/nonce against replay, and then run **authorization** on the principal/resource. On retries, timestamp/nonce/signature are new while the `Idempotency-Key` for the same business intent stays stable.

A reliable rotation is not simply a “config change”, but a **controlled transition of state and verification capability** backed by tests for concurrency, clocks, caches, secret stores, gateways, replay, and emergency revocation.
