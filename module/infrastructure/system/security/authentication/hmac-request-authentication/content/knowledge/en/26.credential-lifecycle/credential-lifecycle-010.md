# Credential Status Tracking in the HMAC Authentication Lifecycle

## 1. Why Must Credential Status Be Tracked?

In HTTP request authentication using HMAC, each client is issued a **credential** consisting of a key identifier (`key ID`) and a shared secret (`shared secret`). The client computes a signature over a canonical request per signing contract; the server looks up the matching credential to verify the signature. A valid signature only proves the sender possessed the matching secret at verification time. The server must also determine **whether that credential is still permitted to be used**.

For example, a payment partner sends a request with an existing key ID and valid signature, yet an administrator already revoked the key due to suspected exposure. If the server verifies only the HMAC without checking credential status, the request is wrongly accepted. Similarly, an expired or suspended key must not sign new requests even though the secret itself has not changed.

Tracking credential status serves two closely linked responsibilities:

1. **Enforcing policy at authentication time:** deciding whether a key ID remains eligible to verify incoming requests.
2. **Operational lifecycle observability:** knowing which keys are active, nearing expiration, suspended, rotating, or revoked; detecting status inconsistencies across instances and preserving change evidence.

This lesson focuses on the credential lifecycle within HMAC request authentication. Canonical request checks, timestamp/nonce anti-replay, and authorization remain necessary yet serve distinct responsibilities from credential status checks.

## 2. Distinguishing Configured State from Effective State

Never cram all information into a single status field. A credential might be recorded as `ACTIVE` in the database while already past its expiration timestamp. A clean design separates:

- **Configured state (lifecycle state):** changed by provisioning, suspension, resumption, retirement, or revocation actions.
- **Effective state:** the result of evaluating configured state **together with** validity time bounds and security conditions at the instant the server processes the request.

Sample set of configured states:

| State | Meaning | Permitted to authenticate requests? |
| --- | --- | --- |
| `PENDING` | Record created but provisioning/activation incomplete | No |
| `ACTIVE` | Permitted for use if within validity window | Conditionally |
| `SUSPENDED` | Temporarily paused for investigation or pending resolution | No |
| `REVOKED` | Revoked due to loss of trust, exposure, or security decision | No; terminal state |
| `RETIRED` | Decommissioned on schedule, typically after key rotation | No; terminal state |

In addition to the states above, **`NOT_YET_VALID`** and **`EXPIRED`** are time-evaluated outcomes. Using a half-open validity interval:

> A credential is valid in time when `valid_from ≤ current server time` and (`expires_at` is unset or `current server time < expires_at`).

At the exact instant `expires_at`, the credential is **expired**. You do not need a background job to flip `ACTIVE` to `EXPIRED` in order to block authentication: the server must evaluate `expires_at` inline during request processing. A periodic job can mark or aggregate expired credentials for reporting, yet that job must never be a prerequisite for rejecting expired keys.

**Precedence rules:** if a credential is simultaneously revoked and expired, return internal verdict `REVOKED` to preserve revocation context; if `ACTIVE` yet before `valid_from`, return `NOT_YET_VALID`; if `ACTIVE` and past `expires_at`, return `EXPIRED`. Regardless of internal reason codes, external clients receive standardized authentication responses to avoid leaking details about key existence.

### Lifecycle Diagram

~~~mermaid
flowchart LR
    P[PENDING] -->|Activate| A[ACTIVE]
    A -->|Suspend| S[SUSPENDED]
    S -->|Controlled resume| A
    A -->|Revoke| R[REVOKED]
    S -->|Revoke| R
    A -->|Finish rotation| T[RETIRED]
    S -->|Decommission| T
    A -.->|Past expires_at| E[EXPIRED - effective state]
~~~

This is **one illustrative policy**, not a mandatory state list for the HMAC protocol. Projects may choose fewer states or add approval workflows, yet must explicitly define which states accept requests and which cannot be recovered. Under this illustrative policy, never transition `REVOKED` or `RETIRED` directly back to `ACTIVE`; to resume service, issue a new credential with a new key ID and new secret.

## 3. Data Needed for Enforcement and Monitoring

A credential record typically needs the following attributes:

| Field | Purpose |
| --- | --- |
| `credential_id` | Stable internal identifier of the record |
| `key_id` | Identifier sent by client with requests for server key lookup |
| `principal_id` | Identity of the application/partner owning the credential |
| `secret_ref` | Reference to the secret inside a secret management system |
| `lifecycle_state` | `PENDING`, `ACTIVE`, `SUSPENDED`, `REVOKED`, or `RETIRED` |
| `valid_from`, `expires_at` | Validity interval; evaluated against server time |
| `revoked_at` | Revocation timestamp for enforcement and auditing |
| `state_changed_at`, `version` | Timestamp and version of state mutations |
| `created_at` | Record issuance timestamp |
| `rotated_from_id` | Link to previous credential, if issued during rotation |

Simplified PostgreSQL schema example:

~~~sql
CREATE TABLE hmac_credentials (
    credential_id UUID PRIMARY KEY,
    key_id VARCHAR(96) NOT NULL UNIQUE,
    principal_id UUID NOT NULL,
    secret_ref VARCHAR(256) NOT NULL,
    lifecycle_state VARCHAR(16) NOT NULL
        CHECK (lifecycle_state IN (
            'PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED', 'RETIRED'
        )),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    state_changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0,
    rotated_from_id UUID REFERENCES hmac_credentials(credential_id),
    CHECK (expires_at IS NULL OR expires_at > valid_from)
);
~~~

This schema uses `secret_ref` to point to a secret protected inside Vault/KMS or an equivalent secret store; **never store plaintext secrets in logs, events, or admin APIs**. If an implementation allows null `expires_at`, establish a separate policy governing maximum lifetimes and auditing non-expiring credentials. `key_id` must be unique and never silently reused for a different secret, preventing lookup caches or historical logs from attributing the wrong credential.

**Actual usage metrics** should reside in a separate telemetry/audit pipeline—such as `last_successful_use_at`, failed authentication counts, last usage timestamp, and failure reason buckets. Never update the `hmac_credentials` row on every successful request: doing so creates write contention, adds database load, and couples the authentication path to analytics availability. If `last_successful_use_at` updates asynchronously, admin UIs must note data staleness and never treat it as proof the credential is still `ACTIVE`.

## 4. Status Checks in the Request Authentication Flow

A typical HMAC processing flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / API
    participant R as Credential registry
    participant N as Replay store
    C->>G: HTTP request + keyId + timestamp + nonce + signature
    G->>R: Fetch credential by keyId
    R-->>G: Status, validity bounds, secret reference, version
    G->>G: Check effective state
    G->>G: Check canonical request contract and HMAC
    G->>G: Check timestamp inside acceptance window
    G->>N: Record nonce if absent (atomic)
    N-->>G: Succeeded / already used
    G->>G: Authorize principal for resource
    G-->>C: Accept or reject request
~~~

Preserve these boundaries:

1. **Lookup by key ID:** if no credential is found or status retrieval fails without a trusted source, fail authentication closed.
2. **Eligibility check:** allow only `ACTIVE` credentials within `valid_from`/`expires_at` to proceed. Never rely on cached "key was once `ACTIVE`" entries past defined freshness limits.
3. **Signature verification:** retrieve the secret via `secret_ref`, reconstruct the canonical request per the agreed signing contract (method, URI, query, headers, body or body digest per design), and compare HMACs without leaking matched prefix length. Invalid signatures always fail even when the credential is `ACTIVE`.
4. **Anti-replay:** check timestamp against the server clock and register the nonce via an atomic insert-only operation (e.g., Redis `SET` with `NX` and `TTL`) in a store shared across instances. Place nonce verification and recording after signature validation so clients cannot arbitrarily burn someone else's valid nonces. TTL must cover the entire accepted timestamp window, including permitted clock skew.
5. **Authorization:** an authenticated principal may still lack permission for a specific API. That is an authorization decision independent of credential status.

In practice, syntax and timestamp skew checks can run early to save resources, yet nonces should enter the replay store only after signature validation. A request carrying a disabled/revoked credential must be rejected even when signature, timestamp, and nonce are all valid.

**HTTP note:** `401` usually fits authentication failures from missing, invalid, expired, or revoked credentials; `403` fits authenticated callers lacking permission. APIs should apply a consistent response contract and avoid disclosing whether a key ID exists or was locked. Detailed reason codes belong in access-controlled internal security logs.

## 5. Java Example: Evaluating Credential Eligibility

Isolating decision rules into a dedicated function lets the API gateway, auth service, and operational audit jobs share one definition. The Java 17 example below uses `Instant` and a looked-up snapshot; it evaluates status only and does not verify HMACs yet:

~~~java
import java.time.Instant;

public final class CredentialEligibility {
    enum State {
        PENDING, ACTIVE, SUSPENDED, REVOKED, RETIRED
    }

    enum Decision {
        ALLOW,
        UNKNOWN,
        NOT_ACTIVE,
        SUSPENDED,
        REVOKED,
        RETIRED,
        NOT_YET_VALID,
        EXPIRED
    }

    record Snapshot(
        String keyId,
        State state,
        Instant validFrom,
        Instant expiresAt,
        Instant revokedAt,
        long version
    ) {}

    static Decision decide(Snapshot credential, Instant serverNow) {
        if (credential == null) {
            return Decision.UNKNOWN;
        }

        // Revocation always takes precedence, even if record says ACTIVE.
        if (credential.state() == State.REVOKED
                || credential.revokedAt() != null) {
            return Decision.REVOKED;
        }

        if (credential.state() == State.RETIRED) {
            return Decision.RETIRED;
        }
        if (credential.state() == State.SUSPENDED) {
            return Decision.SUSPENDED;
        }
        if (credential.state() != State.ACTIVE) {
            return Decision.NOT_ACTIVE;
        }
        if (serverNow.isBefore(credential.validFrom())) {
            return Decision.NOT_YET_VALID;
        }
        if (credential.expiresAt() != null
                && !serverNow.isBefore(credential.expiresAt())) {
            return Decision.EXPIRED;
        }
        return Decision.ALLOW;
    }

    public static void main(String[] args) {
        Snapshot credential = new Snapshot(
            "partner-a-2026-11",
            State.ACTIVE,
            Instant.parse("2026-11-20T00:00:00Z"),
            Instant.parse("2026-12-01T00:00:00Z"),
            null,
            4L
        );
        System.out.println(decide(
            credential, Instant.parse("2026-11-28T09:00:00Z")
        )); // ALLOW
        System.out.println(decide(
            credential, Instant.parse("2026-12-01T00:00:00Z")
        )); // EXPIRED: expires at exact expiresAt
    }
}
~~~

Real applications should inject a `Clock` or trusted server time source into the service calling this function to test boundary instants accurately. Never use client-sent timestamps to evaluate `valid_from`/`expires_at`: request timestamps serve only for replay-window checks. Never let `decide` returning `ALLOW` become the sole condition to admit a request; HMAC, nonce, and access permissions must still be verified.

Nor should an `ALLOW` decision for a key ID be cached indefinitely. That decision depends on **the state version and evaluation time**, so it could turn false one second later or immediately upon revocation.

## 6. Safe and Traceable State Transitions

Every mutation should originate from an explicitly authorized administrative action with a reason and audit trail. An illustrative state transition policy:

| Action | Precondition | Next State |
| --- | --- | --- |
| Activate | `PENDING`, secret provisioned and valid principal | `ACTIVE` |
| Suspend | `ACTIVE`, investigation/incident response requested | `SUSPENDED` |
| Resume | `SUSPENDED`, approved and unexpired | `ACTIVE` |
| Emergency revoke | `ACTIVE` or `SUSPENDED` | `REVOKED` |
| Retire post-rotation | `ACTIVE` or `SUSPENDED` | `RETIRED` |

To prevent two admins updating concurrently from clobbering state, use **optimistic locking** via the `version` column. Illustrative SQL syntax with named parameters supplied by the data access layer:

~~~sql
UPDATE hmac_credentials
SET lifecycle_state = 'SUSPENDED',
    state_changed_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE credential_id = :credential_id
  AND lifecycle_state = 'ACTIVE'
  AND version = :expected_version
RETURNING credential_id, lifecycle_state, version;
~~~

If zero rows are updated, the operation must re-read state and report a conflict or handle idempotency per contract; never silently overwrite. Within the **same transaction** as the state change, record an audit event capturing `credential_id`/`key_id`, version, old/new states, timestamp, actor, reason, request ID, and correlation ID. Never write shared secrets or request signatures into audit events.

If gateways use caches, mutations must also emit cache invalidation events. Use a transactional outbox to persist events in the same transaction and publish post-commit, preventing committed DB state changes with lost invalidations. Consumers should inspect `version` and ignore late out-of-order events carrying older versions.

**Practical limits of instant revocation:** after `REVOKED` commits, instances holding old snapshots can still accept requests until their caches refresh. For sensitive APIs, design high-freshness check points (consistent reads from the authoritative state store, reliable invalidation, or rapidly updated revocation lists), define the maximum acceptable revocation lag, and measure it. Requests that cleared the decision point prior to revocation may still be executing; define in-flight cancellation separately if business logic requires it.

## 7. Observing Status in Product UIs and Operations

A useful admin interface separates **current status** from **recent activity**:

- Configured state, effective state evaluated at view time, creation/activation/expiration/revocation timestamps, and version.
- Owning principal and application, key ID, and old/new key links during rotation; never display secrets.
- Latest success timestamp and failure rates over time windows; explicitly label aggregation lag.
- State change history: who acted, why, and from which version to which version.
- Credentials nearing expiration, stuck in `SUSPENDED` too long, or still receiving traffic after `REVOKED`/`RETIRED`.

Example response for an **authorized-only admin API**:

~~~json
{
  "credentialId": "8db45986-5efa-49f1-a877-2835537d764c",
  "keyId": "partner-a-2026-11",
  "principalId": "7ceacfe8-540a-40e9-aaca-51e80212b5ff",
  "configuredState": "ACTIVE",
  "effectiveState": "EXPIRED",
  "evaluatedAt": "2026-12-02T09:00:00Z",
  "validFrom": "2026-11-20T00:00:00Z",
  "expiresAt": "2026-12-01T00:00:00Z",
  "lastSuccessfulUseAt": "2026-11-30T18:42:00Z",
  "version": 4
}
~~~

`effectiveState` must be evaluated using server-side `evaluatedAt` and current status; `lastSuccessfulUseAt` is observational telemetry that may lag and **never** proves a credential is still valid. If a client needs to inspect its own credential status, bind the query to the authenticated principal and minimize returned data so the endpoint never becomes an oracle for enumerating other partners' key IDs.

To find `ACTIVE` credentials expiring within the next seven days:

~~~sql
SELECT credential_id, key_id, principal_id, expires_at
FROM hmac_credentials
WHERE lifecycle_state = 'ACTIVE'
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND expires_at <= CURRENT_TIMESTAMP + INTERVAL '7 days'
ORDER BY expires_at;
~~~

Recommended operational signals:

| Signal | Interpretation / Action |
| --- | --- |
| Count of `ACTIVE` credentials nearing expiration | Remind owners to rotate before expiry |
| Requests using `REVOKED`/`RETIRED` keys | Investigate un-updated clients or potential abuse |
| Spike in state/expiry rejections | Check rotation rollouts, data sync, and deployment configs |
| Credentials `SUSPENDED` past resolution SLA | Nudge owners to close incident or approve resumption |
| Revocation event propagation lag and cache versions | Control window during which revoked keys could still pass |
| Registry/vault read errors and nonce store errors | Detect authentication outages and fail-closed rejection rates |

Metrics should use bounded labels like service, environment, state category, or rejection code. Never put high-cardinality key IDs, principal IDs, or secrets into Prometheus labels to avoid cardinality explosions and data leakage. When investigating individual keys, use access-controlled security logs carrying correlation IDs, internal reason codes, and masked or properly protected identifiers. Never log headers containing secrets/signatures, canonical requests with sensitive data, or full business bodies.

## 8. Example Rotation with a Transition Window

Suppose partner A uses old credential `K1` and will migrate to `K2` over one week. Typical workflow:

1. **Day 1:** create `K2` with a distinct key ID and secret tied to the same principal; place in `PENDING` while confirming secret delivery and signing tests.
2. **Day 2:** transition `K2` to `ACTIVE`. `K1` stays `ACTIVE` for an explicitly bounded transition window so both key IDs verify against their respective secrets.
3. **Days 3–6:** observe successful requests by key ID to confirm the client gradually shifted to `K2`. "`K2` is `ACTIVE`" does not prove every client instance migrated.
4. **Day 7:** once the transition window closes and remaining `K1` clients are verified clear, transition `K1` to `RETIRED`; thereafter all `K1`-signed requests are rejected.
5. **If `K1` is suspected compromised on Day 4:** immediately transition `K1` to `REVOKED` and trigger urgent status propagation; never wait for the transition window to finish.

Never share the same secret between `K1` and `K2`. The replay store should bind nonces alongside key IDs and verification intervals using cluster-wide atomic operations. When two keys are concurrently `ACTIVE`, check status against the **exact key ID in the request**, avoiding bugs that grab an arbitrary secret of the principal and verify against an unintended key.

Proxies/gateways may also normalize URIs, query strings, or headers differently between signing and verification points. Canonicalization bugs typically manifest as HMAC mismatches rather than `EXPIRED`/`SUSPENDED`. Separate internal reason codes so operations never "accidentally unlock" a credential when the root cause is a gateway request rewrite.

## 9. Scenarios Requiring Testing

| Scenario | Expected |
| --- | --- |
| `ACTIVE`, past `valid_from`, before `expires_at`, valid HMAC, fresh nonce | Passes authentication; proceeds to authorization |
| `ACTIVE` yet server time equals exact `expires_at` | Rejected with internal reason `EXPIRED` |
| `PENDING` or before `valid_from` | Rejected, even with valid signature |
| `SUSPENDED`, secret still valid | Rejected; resume only via authorized operation |
| `REVOKED`, record still shows future `expires_at` | Rejected; cannot be rescued by editing expiration |
| `RETIRED` post-rotation, client still uses old key | Rejected and lingering request volume monitored |
| `ACTIVE`, bad HMAC | Rejected for signature, credential state unchanged |
| `ACTIVE`, valid signature yet duplicate nonce | Replay rejected across all instances |
| `K1` `REVOKED`, `K2` `ACTIVE` under same principal | `K1` rejected; `K2` evaluated independently |
| Two state transitions targeting same version | Only one succeeds; the other sees conflict |
| Stale-version invalidation event arrives after newer version | Cache never reverts to older state |
| Registry/vault/nonce store unavailable | Fails closed and emits outage signal |

Specifically test **cross-node divergence**: revoke `K1` in one place, immediately send requests through multiple gateways/regions, and measure which nodes still accept. Seeing "`REVOKED` in the database" proves only source state, not fleet-wide enforcement. Test with server clocks skewed within permitted bounds to isolate credential `expires_at` issues from anti-replay timestamp windows.

## 10. Applied Exercise

A system runs three gateway instances caching credential status for 60 seconds. At 10:00:00, an administrator revokes credential `K1` due to suspected exposure. At 10:00:10, a client signs a request with `K1` carrying a valid HMAC, fresh timestamp, and unused nonce. The second gateway still holds an `ACTIVE` snapshot from 09:59:50.

Determine three distinct outcomes: **source state** of `K1`, **possible outcome** on the second gateway when relying solely on cache, and **additional requirements** if the system mandates rejecting all requests initiated after revocation commits. Guided solution: `K1` is `REVOKED` at the source; the second gateway may still accept due to its stale snapshot; achieving stronger guarantees requires decision points reading sufficiently fresh state or acknowledged revocation synchronization, including handling disconnected nodes. Explicitly state distributed-system limits and fail-closed policies whenever current state cannot be proven.

When designing credential status tracking, completion criteria are: every request is accepted only under a valid credential; every state change carries audit evidence; administrative data never leaks secrets; and suspension/revocation propagation lag is measured, tested, and backed by operational SLAs.
