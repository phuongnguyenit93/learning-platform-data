# Disabled Clients in Multi-Client HMAC Authentication Systems

## 1. What does a disabled client mean?

An API service may accept requests from multiple internal applications, partners, or tenants. With **HMAC request authentication**, each client typically owns at least one credential consisting of a **key ID** and a **shared secret** to generate signatures from a canonical request. The server uses the key ID to look up the secret, reconstructs the canonical request per the signing contract, and verifies the signature.

However, a client may have been **disabled** due to contract termination, policy violations, suspected compromise, incident response, or administrative suspension of access. When disabled, **no credential belonging to that client may authenticate new requests**, even when:

- The key ID still exists in the registry;
- The secret still computes a valid HMAC;
- One or more key versions remain ACTIVE and unexpired;
- The timestamp falls inside the acceptance window and the nonce has never been used;
- The client previously held permission to call the endpoint.

In other words, a valid HMAC signature proves possession of the secret bound to a credential; **client status** decides whether that application identity is still admitted by the system. Passing authentication is still not enough to access resources: **authorization** must check the client's permissions for each business action.

For example, suppose a system has three clients:

| Client ID | Client status | Credential | Credential status | Outcome |
| --- | --- | --- | --- | --- |
| partner-a | ENABLED | a-k5 | ACTIVE | Can proceed to HMAC and permission checks |
| partner-a | ENABLED | a-k4 | REVOKED | Reject credential a-k4 |
| partner-b | DISABLED | b-k7 | ACTIVE | Reject every request from partner-b |
| partner-b | DISABLED | b-k8 | ACTIVE | Still reject even after switching to the new key |
| partner-c | ENABLED | c-k2 | ACTIVE | Operates independently, unaffected by partner-b |

If only one key of partner-b is disabled while another key remains ACTIVE, the client can keep sending requests with the remaining key. That is why **client disabled** must be an independent check spanning **every credential of that client**.

## 2. Distinguishing disabled clients, revoked credentials, and access permissions

These controls often coexist yet have distinct scopes and consequences:

| Mechanism | Scope | Common causes | Blocks requests using another key of the same client? |
| --- | --- | --- | --- |
| Client DISABLED | Entire client identity | Integration stopped, suspected breach, manual lock | **Yes** |
| Credential SUSPENDED | One credential or key version | Temporarily pausing a key for investigation | No, unless extra rules apply |
| Credential REVOKED | One credential/key version | Secret leaked or key no longer trusted | No, if the client has another valid key |
| Credential EXPIRED | One credential at check time | Issued validity window ended | No |
| Authorization DENIED | One action or resource | Missing role, scope, or tenant ownership | Depends on action; does not govern credential state |
| Rate limit exceeded | Client/request per quota | Traffic exceeded threshold | Usually rejects only within the limit window |

An organization may add SUSPENDED or CLOSED states at the client level. To avoid ambiguity, this lesson uses two minimal configured states:

- **ENABLED:** the client proceeds if credential, signature, timestamp, nonce, and access permissions are valid.
- **DISABLED:** the client is rejected at the authentication gate regardless of which credential is sent.

The system may store disabling reasons such as SECURITY_INCIDENT, CONTRACT_TERMINATED, ADMINISTRATIVE, or POLICY_VIOLATION. **Reasons are internal metadata** and must not be echoed verbatim to unauthenticated callers, as they can leak partner account states.

### One client, multiple key versions

During key rotation, partner-a may simultaneously use a-k5 and a-k6 during the transition window. While partner-a is ENABLED, both keys may verify depending on each credential's status. If an administrator moves partner-a to DISABLED, **both a-k5 and a-k6 are immediately blocked by policy**. Activating a new key, changing key versions, or rotating the shared secret **does not automatically re-enable the client**.

In a secret-leak incident, **both** measures may be needed: DISABLED at the client level to block every entry point and REVOKED at the compromised credential level to guarantee it cannot be reused once the client is re-enabled. Move back to ENABLED only after the compromise is remediated and an authorized party approves.

## 3. Identifying the right client in a multi-client environment

A request may send headers X-Client-Id and X-Key-Id or X-Key-Version:

~~~http
POST /v1/orders?region=vn HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-b
X-Key-Id: partner-b-k7
X-Timestamp: 2026-11-28T03:20:00Z
X-Nonce: 8d9cf2a7-a2dc-4e88-89f1-ef48ce53f119
X-Signature: <base64-signature-value>

{"orderId":"ord-841"}
~~~

This is an illustrative request, not a complete HMAC test vector. The server must treat **X-Client-Id and X-Key-Id as sender-claimed data** until signature verification passes. Never use X-Client-Id alone to assign an authenticated identity, run sensitive actions, or record “partner-b logged in”.

Lookup design should guarantee:

1. **Key ID identifies exactly one credential.** The credential record has an immutable owner `client_id`.
2. When a request asserts both client ID and key ID, **both must match** the credential's `client_id`; if they differ, reject. Never silently adjust one value from the other.
3. If using `(client_id, key_version)` pairs, that pair must uniquely identify one secret and never be reused.
4. Never let one credential belong to multiple clients. Never use partner-a's key to authenticate partner-b even if secrets accidentally match or config is corrupt.
5. Client/key IDs have strict length, charset, and canonicalization rules, rejecting duplicate headers, multi-valued fields, or ambiguous representations.

In multi-tenant systems, **tenant status** may also be checked alongside client status. For example, locking a tenant blocks every client in that tenant; meanwhile, one client becoming DISABLED never affects clients in other tenants. Enforce these rules directly in the authentication path rather than solely in an admin UI.

## 4. Putting client status into the HMAC authentication path

An HMAC verifier in a multi-client system can follow these steps:

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Parse and validate key ID, client ID, signed headers"]
    B --> C["Look up credential and owning client"]
    C --> D{"Client ENABLED and registry fresh enough?"}
    D -->|No| X["Reject authentication"]
    D -->|Yes| E{"Credential ACTIVE and valid?"}
    E -->|No| X
    E -->|Yes| F["Build canonical request per contract"]
    F --> G{"HMAC matches selected secret?"}
    G -->|No| X
    G -->|Yes| H{"Timestamp valid?"}
    H -->|No| X
    H -->|Yes| I{"Fresh nonce recorded atomically?"}
    I -->|No| X
    I -->|Yes| J["Establish authenticated identity"]
    J --> K{"Authorized to call endpoint?"}
    K -->|No| Y["Reject authorization"]
    K -->|Yes| L["Execute business logic"]
~~~

The **client ENABLED** check is mandatory. It must not run only on initial onboarding, only in admin tools, or only when issuing credentials. HMAC request authentication is typically **per-request** authentication, so every admission decision must rely on sufficiently fresh client status.

Some systems verify HMAC first and check client status afterward to reduce response-timing differences or simplify pipeline wiring. This can be safe provided **every acceptance path verifies client status before authentication completes and before business execution**. Specific ordering must be reviewed for information disclosure and compute load; no HMAC check ever substitutes for checking DISABLED.

### Why key rotation must never bypass a disabled client

Suppose partner-b is DISABLED yet keeps sending valid HMACs using new key b-k8. If the server checks only that b-k8 is ACTIVE and unexpired and then authenticates it, client disabling has been completely bypassed. The system must compute **combined eligibility**:

> Client is ENABLED **and** that client's credential is ACTIVE **and** within validity **and** the request satisfies the signing contract and anti-replay; only then evaluate authorization.

These conditions cannot be combined with OR. An ACTIVE credential never “overrides” a DISABLED client status.

### Canonical request caveats through proxies/gateways

A signing contract may specify a canonical request containing method, path/query, selected headers, timestamp, nonce, and body hash. For example:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders?region=vn
partner-b
partner-b-k7
2026-11-28T03:20:00Z
8d9cf2a7-a2dc-4e88-89f1-ef48ce53f119
<sha256-hex-of-body-bytes>
~~~

This example illustrates structure only; replace the last line with the actual digest and define exact delimiters/newlines before testing. Client ID and key ID should be bound into signed data per contract so a sender cannot alter credential-selection headers without altering canonical bytes.

When a proxy rewrites URLs, normalizes queries, transcodes characters, or alters headers, client and server must agree on the exact canonical request. **SIGNATURE_MISMATCH** caused by a proxy does not mean the client is DISABLED. Separate internal error reason codes for accurate troubleshooting without leaking details in public responses.

## 5. Designing the client and credential status registry

Separating the client and credential tables lets a client-level DISABLED transition take effect across all key versions without error-prone bulk updates across key rows:

~~~sql
CREATE TABLE hmac_clients (
    client_id VARCHAR(128) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    lifecycle_state VARCHAR(16) NOT NULL
        CHECK (lifecycle_state IN ('ENABLED', 'DISABLED')),
    disabled_at TIMESTAMPTZ,
    disabled_reason_code VARCHAR(64),
    state_changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    row_version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE hmac_credentials (
    key_id VARCHAR(128) PRIMARY KEY,
    client_id VARCHAR(128) NOT NULL
        REFERENCES hmac_clients(client_id),
    secret_ref VARCHAR(256) NOT NULL,
    lifecycle_state VARCHAR(16) NOT NULL
        CHECK (lifecycle_state IN
            ('PENDING', 'ACTIVE', 'SUSPENDED', 'REVOKED', 'RETIRED')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    key_version INTEGER NOT NULL CHECK (key_version > 0),
    row_version BIGINT NOT NULL DEFAULT 0,
    UNIQUE (client_id, key_version),
    CHECK (expires_at > valid_from)
);

CREATE INDEX hmac_credentials_owner_idx
    ON hmac_credentials(client_id, lifecycle_state);
~~~

This is an illustrative schema. In real production systems, `tenant_id` needs a foreign key, tenant status needs its own mechanism, and immutability invariants can be enforced with transactions and update permissions. Plaintext secrets never appear in the table: **`secret_ref`** points to a restricted secret vault. When a client is DISABLED, **you do not need to mark every credential REVOKED** if the goal is merely pausing the client; if a secret leaked, however, you must still revoke that credential.

One way to query for authentication:

~~~sql
SELECT
    k.key_id,
    k.client_id,
    k.secret_ref,
    k.lifecycle_state AS credential_state,
    k.valid_from,
    k.expires_at,
    k.revoked_at,
    c.lifecycle_state AS client_state,
    c.row_version AS client_row_version
FROM hmac_credentials AS k
JOIN hmac_clients AS c ON c.client_id = k.client_id
WHERE k.key_id = :key_id
  AND k.client_id = :claimed_client_id;
~~~

Results must be evaluated **right at authentication time** against server time. When 0 rows return, conclude there is no valid credential for the request; never probe other keys or automatically pick the newest key. Avoid combining client and credential snapshots from inconsistent sources/caches without an explicit handling policy.

If client state changes to DISABLED while multiple gateways are handling traffic, committing to the database does not guarantee every instance sees it immediately; that propagation problem is analyzed in Section 8.

## 6. Java 17 example: deciding whether client and credential are eligible

Encoding the rule in an explicit policy avoids bugs on endpoints that forget to check client status. The Java 17 example below evaluates only **eligibility to proceed to HMAC verification**. It does not itself verify signatures, timestamps, nonces, or authorization.

~~~java
import java.time.Instant;
import java.util.Objects;

public final class MultiClientCredentialPolicy {
    enum ClientState {
        ENABLED, DISABLED
    }

    enum KeyState {
        PENDING, ACTIVE, SUSPENDED, REVOKED, RETIRED
    }

    enum Decision {
        ELIGIBLE_FOR_HMAC,
        UNKNOWN_OR_MISMATCHED,
        CLIENT_DISABLED,
        KEY_NOT_ACTIVE,
        KEY_REVOKED,
        KEY_NOT_YET_VALID,
        KEY_EXPIRED
    }

    record ClientSnapshot(
        String clientId,
        ClientState state,
        long rowVersion
    ) {}

    record CredentialSnapshot(
        String keyId,
        String ownerClientId,
        KeyState state,
        Instant validFrom,
        Instant expiresAt,
        Instant revokedAt
    ) {}

    static Decision evaluate(
        String claimedClientId,
        String requestedKeyId,
        ClientSnapshot client,
        CredentialSnapshot credential,
        Instant serverNow
    ) {
        Objects.requireNonNull(serverNow, "serverNow");

        if (client == null || credential == null
                || claimedClientId == null || requestedKeyId == null
                || !claimedClientId.equals(client.clientId())
                || !requestedKeyId.equals(credential.keyId())
                || !client.clientId().equals(credential.ownerClientId())) {
            return Decision.UNKNOWN_OR_MISMATCHED;
        }

        // Client status overrides every credential belonging to that client.
        if (client.state() != ClientState.ENABLED) {
            return Decision.CLIENT_DISABLED;
        }

        if (credential.state() == KeyState.REVOKED
                || credential.revokedAt() != null) {
            return Decision.KEY_REVOKED;
        }

        if (credential.state() != KeyState.ACTIVE) {
            return Decision.KEY_NOT_ACTIVE;
        }

        if (serverNow.isBefore(credential.validFrom())) {
            return Decision.KEY_NOT_YET_VALID;
        }

        // Validity interval [validFrom, expiresAt).
        if (!serverNow.isBefore(credential.expiresAt())) {
            return Decision.KEY_EXPIRED;
        }

        return Decision.ELIGIBLE_FOR_HMAC;
    }

    public static void main(String[] args) {
        var client = new ClientSnapshot(
            "partner-b", ClientState.DISABLED, 9L
        );
        var activeKey = new CredentialSnapshot(
            "partner-b-k8",
            "partner-b",
            KeyState.ACTIVE,
            Instant.parse("2026-11-01T00:00:00Z"),
            Instant.parse("2027-02-01T00:00:00Z"),
            null
        );
        var result = evaluate(
            "partner-b",
            "partner-b-k8",
            client,
            activeKey,
            Instant.parse("2026-11-28T04:00:00Z")
        );
        System.out.println(result); // CLIENT_DISABLED
    }
}
~~~

The snippet enforces three invariants:

1. **Never let a request borrow another client's key.** `claimedClientId`, client snapshot, and credential owner must all match; never trust header `client_id` as identity before HMAC verifies.
2. **Client DISABLED blocks all keys, even ACTIVE ones.** Replacing b-k8 with b-k9 while the client stays DISABLED yields the exact same result.
3. **Validity checks use the server clock.** The request timestamp prevents replays; it does not determine credential expiration.

Real systems must also fetch client/credential state with suitable freshness; only proceed when policy returns `ELIGIBLE_FOR_HMAC`, then load the secret from the secret manager to compute HMAC per contract, compare signatures in constant time, check timestamp/nonce, and finally verify access authorization. Never expose internal `Decision` codes directly in public responses if they create an oracle for key IDs or client statuses.

If the registry or secret manager is unreachable, never assume the client is ENABLED. When current status cannot be proved for a request, apply **fail-closed** policy.

## 7. Safe, auditable disable/enable operations

Never allow a disabled client to call a normal HMAC endpoint to re-enable itself. Administrative mutations require a **separate admin authentication channel**, proper authorization, a recorded reason, and—for sensitive cases—approvals or dual controls.

### Disabling a client

Optimistic-locking update in PostgreSQL:

~~~sql
UPDATE hmac_clients
SET lifecycle_state = 'DISABLED',
    disabled_at = CURRENT_TIMESTAMP,
    disabled_reason_code = :reason_code,
    state_changed_at = CURRENT_TIMESTAMP,
    row_version = row_version + 1
WHERE client_id = :client_id
  AND lifecycle_state = 'ENABLED'
  AND row_version = :expected_row_version
RETURNING client_id, lifecycle_state, disabled_at, row_version;
~~~

The application must verify UPDATE returns **exactly one row**. If zero rows update, re-read the row and distinguish missing client, already DISABLED, or version conflict. Never silently overwrite newer state committed by a concurrent operation.

Write an **audit record** and an **outbox event** inside the same transaction as the state change—e.g., `CLIENT_DISABLED` carrying `client_id`, new `row_version`, actor, `reason_code`, timestamp, and incident/correlation ID. Publishing to the message bus can happen post-commit; consumers compare `row_version` so an older `ENABLED` event cannot overwrite newer state.

### Re-enabling a client

Moving `DISABLED → ENABLED` must be an **explicit decision**, requiring:

- An authorized owner confirms the suspension reason has been resolved;
- If compromise was suspected, the client environment and secret delivery path were investigated;
- Any exposed credentials are `REVOKED` and fresh safe credentials exist;
- The client still belongs to a valid tenant/owner and policy permits operation;
- Verifiers and caches have a consistent mechanism to pick up the new state;
- The action, approval, and timestamp are recorded in the audit log.

**Enabling a client does not automatically re-enable credentials.** If b-k7 was `REVOKED` during an incident, once partner-b returns to ENABLED, b-k7 must remain rejected. Only valid ACTIVE keys can be used.

### Concurrent admin operations

Admin A disables a client while Admin B enables it from an old ticket. Without `row_version` and preconditions, B could accidentally re-open a client just locked due to a breach. Pair `row_version` and status checks with permissions, approval gates, and security-decision versioning. Emergency disables may apply a principal/tenant lock that only explicit approval can lift.

## 8. Propagating disabled state to multiple gateways

Client status is often cached to cut lookup latency. That is the largest risk when rapid disabling is required.

Suppose:

- At 10:00:00, gateway A reads `partner-b=ENABLED` and caches it for 60 seconds.
- At 10:00:10, the admin plane writes `partner-b=DISABLED` to the registry.
- At 10:00:15, the client sends a new request with a valid HMAC through gateway A.

If gateway A trusts its stale snapshot until 10:01:00, the request **will be wrongly admitted**. A 60-second TTL cannot meet an immediate-cutoff guarantee.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant R as Client registry
    participant E as Event/Outbox
    participant A as Gateway A
    participant B as Gateway B
    O->>R: DISABLE partner-b
    R->>R: Commit DISABLED, rowVersion=10
    R-->>O: Source state persisted
    R-->>E: Outbox event version 10
    E->>A: Invalidate partner-b
    E--xB: B temporarily disconnected
    A->>R: Reload latest state
    R-->>A: DISABLED version 10
    Note over B: Stale cache ENABLED version 9
    B->>B: Must check freshness or fail closed
~~~

Design options:

| Mechanism | Benefit | What needs control |
| --- | --- | --- |
| Short TTL | Caps stale-snapshot window in normal operation | A stale window still exists; not instantaneous |
| Event invalidation + version | Cuts propagation lag, prevents old events overwriting new ones | Nodes missing events can still hold stale caches |
| Gateway client denylist | Blocks specific clients quickly | Must cover every ingress path with measurable freshness |
| Consistent registry read on auth path | Meets strict freshness guarantees | Adds load/latency; must handle outages and consistency |
| Freshness policy + fail closed | Distrusts snapshots older than threshold | May reject valid requests when dependencies fail |
| Client status epoch / revision | Detects out-of-order events | A higher revision alone does not prove a node knows the latest revision |

**Guarantees must be stated accurately.** If the product promises “every request starting after the DISABLED commit is rejected”, every verifier must read/propagate state freshly enough not to miss that commit, or reject when it cannot verify. Pub/sub plus TTL alone cannot prove that promise. Also specify whether requests already past authentication **before** the commit may finish; sensitive operations may re-check status right before business commit.

If the system issues JWTs/sessions after HMAC authentication, clarify whether disabling a client must invalidate active tokens/sessions. Blocking new HMAC requests does not automatically revoke already-issued tokens. In such architectures, token-accepting endpoints must also check epoch/status or a dedicated revocation mechanism per security contract.

## 9. HTTP responses, logging, and information security

Requests presenting a nonexistent key ID and requests for a DISABLED client should often return the **same authentication-failure shape** so outsiders cannot probe which identities are registered or locked.

Example public response:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"authentication_failed"}
~~~

Choosing HTTP 401 or another code must follow the API contract and authentication challenge conventions consistently. **403 Forbidden** normally indicates an authenticated principal lacking permission for an action. In many designs, a DISABLED client is **ineligible to authenticate**, so using the same 401 response as invalid credentials makes sense. Never return “client partner-b exists yet has been disabled” to unauthenticated callers.

Internally, log fixed reason codes such as `CLIENT_DISABLED`, `KEY_REVOKED`, `SIGNATURE_MISMATCH`, `REPLAY_DETECTED`, `CLIENT_KEY_MISMATCH`, and `REGISTRY_UNAVAILABLE`. Record correlation ID, environment, verifier ID, protected client/key ID formatting, and server timestamp; restrict read permissions, retention, and verbosity per policy.

Never log shared secrets, HMAC signatures, full canonical requests containing sensitive data, or business bodies. Never make high-cardinality key IDs unbounded metric labels; aggregate dashboards should stick to bounded labels like environment, service, result_code, and region. Detailed per-client audits belong in access-controlled logs.

### Avoiding status leaks via timing

If missing keys fail in microseconds while DISABLED clients cause extra DB reads, latency differences can hint at client existence. Evaluate side-channel exposure, rate-limit requests, avoid stark error-path divergences, and standardize responses. Do not promise “constant-time for the whole pipeline” since DB and cache lookups are not constant-time; full-length HMAC comparisons must still use timing-safe comparison functions.

## 10. Monitoring disabled clients and investigation workflows

A useful admin view separates **configured registry state** from **the state currently enforced by verifiers**.

| Information | Operational use |
| --- | --- |
| Client ID, tenant ID, owner | Identify exact subject and ownership boundary |
| ENABLED/DISABLED, disabled_at, reason_code | See current decision and controlled reason |
| state_changed_at, row_version | Order events, support auditing |
| Credential list, key versions, statuses | Verify every related key is covered |
| Requests rejected due to CLIENT_DISABLED | Spot clients still sending traffic after lockout |
| State propagation lag per gateway/region | Verify practical blocking effectiveness |
| Enable/disable actions, actor, ticket, approval | Trace changes and post-incident reviews |
| Requests using REVOKED keys | Investigate old-secret reuse or anomalies |

When a client is disabled due to suspected compromise, high blocked-request counts do not automatically prove an active attack: old application instances often keep retrying. Correlate timestamps, source IPs, endpoints, key IDs, and other signals without exposing secrets.

Example query listing disabled clients:

~~~sql
SELECT client_id, tenant_id, disabled_at,
       disabled_reason_code, row_version
FROM hmac_clients
WHERE lifecycle_state = 'DISABLED'
ORDER BY disabled_at DESC;
~~~

Configure alerts when: a gateway accepts a client request past the committed disabled cutoff; a node drops invalidation events; a client is re-enabled outside process; revoked keys keep arriving; or propagation lag exceeds operational thresholds.

## 11. Common mistakes in multi-client systems

### Disabling only the current key version

The client still has an older ACTIVE version inside the rotation window and continues calling the API. Fix: check **client** status across all key versions, and mark compromised keys `REVOKED` separately.

### Trusting the header client ID before HMAC verification

An attacker sets `X-Client-Id: partner-a` to impersonate a partner. Fix: treat the value strictly as a controlled lookup key; assign authenticated principal only after signature verification, requiring `credential.owner_client_id` to match.

### Endpoint A checks disabled status while endpoint B forgets

APIs use different middleware, or an internal endpoint/direct route bypasses the main gateway. Fix: centralize the authentication decision or shared policy across all ingress paths; test bypass and internal paths as well.

### Registry updated while cache stays ENABLED

The admin console shows DISABLED while one node missed the invalidation. Fix: measure real propagation lag, enforce revisions and freshness policy, and fail closed when current state cannot be proved.

### Deleting everything when disabling a client

Deleting client/credential rows on suspension destroys audit trails, obscures requests using old keys, and complicates safe recovery. Fix: retain state and history per retention policy with tight ACLs, purging/destroying secrets on schedule per defined security rules.

### Re-enabling a client also restores compromised keys

If enabling automatically flips all credentials back to ACTIVE, a REVOKED secret becomes usable again. Fix: decouple client and credential lifecycles; REVOKED is terminal per policy.

### Turning off nonce/timestamp checks to ease client errors

A client was disabled after an incident, and during recovery the API disables nonces because the replay store was slow—removing replay protection. Fix: continue requiring in-window timestamps and atomically recorded nonces in a shared store across verifiers. Record nonces only after signature verification to prevent pre-occupying legitimate senders' nonces.

## 12. Test scenario suite

| Scenario | Expected |
| --- | --- |
| Client ENABLED, credential ACTIVE, valid HMAC, fresh timestamp/nonce | Passes authentication; proceeds to authorization |
| Client DISABLED, credential ACTIVE, valid HMAC | Authentication rejected |
| Client DISABLED with two ACTIVE key versions | Both versions blocked |
| Client DISABLED, new ACTIVE key provisioned | Still rejected; rotation cannot bypass disabled status |
| Client ENABLED, credential REVOKED | Revoked key rejected |
| Client re-enabled, old credential still REVOKED | Old key stays rejected |
| claimedClientId = partner-a, key belongs to partner-b | Mismatch rejected; never assigns partner-a identity |
| Nonexistent Client ID | Rejected with generic public response leaking nothing from registry |
| Bad HMAC for ENABLED client | Rejected without setting authenticated identity |
| Valid HMAC with duplicate nonce on another instance | Replay rejected |
| Duplicate `X-Client-Id` header with multiple values | Ambiguous syntax rejected |
| Client A DISABLED, client C ENABLED | Only A blocked; C operates independently |
| Client DISABLED via gateway A, request hits gateway B with stale cache | B must honor freshness commitment or fail closed |
| ENABLED event revision 8 arrives after DISABLED revision 9 | Cache must not regress to ENABLED revision 8 |
| Two admins race status update with same row_version | Only one update succeeds; the other sees conflict |
| Registry/secret manager/nonce store unavailable | Never admit without checks; fail closed per policy |
| Client ENABLED and valid HMAC yet lacks API permissions | Authorization denied; not a client-status error |
| Proxy URI rewrite causes HMAC mismatch | Signature rejected; internal reason distinct from CLIENT_DISABLED |
| Pre-disable token/session still unexpired | Must honor separate token/session revocation policy if required |
| Request authenticated before disable commit | Apply in-flight policy; re-check before sensitive actions if needed |

### Case study exercise

A system has three customers A, B, and C. Each has two ACTIVE key versions due to rotation. At 09:30:00, an administrator disables B after detecting risk. The registry writes `B=DISABLED`, `row_version=15`. Gateway 1 receives the event immediately; Gateway 2 drops off the event bus for 45 seconds and still holds `B=ENABLED` version 14. Meanwhile, client B sends a validly signed request with its new key B-k8.

Answer the following:

1. Why are B-k8 being ACTIVE and the HMAC valid still insufficient to authenticate?
2. If Gateway 2 simply uses its cache until the 60-second TTL expires, what is the specific risk?
3. To guarantee no new requests from B are accepted after disable time, what capability must Gateway 2 have when the event bus disconnects?
4. May Gateway 2 fall back to checking key B-k7 if B-k8 fails signature verification?
5. What ensures A and C are not accidentally disabled? If B is later re-enabled, do previously REVOKED keys B-k7/B-k8 automatically recover?

**Hints:** (1) Client DISABLED status overrides every credential. (2) A stale ENABLED snapshot can admit policy-violating requests. (3) Must verify sufficiently fresh state from the trusted authority or reject when freshness cannot be proved. (4) No: always look up the exact specified key version with no fallback. (5) Lock mutations by exact client ID, bind credentials to owners, isolate tenant data, and test per client; re-enabling a client must never flip REVOKED credentials back to ACTIVE.

## 13. Implementation principles

In multi-client HMAC authentication, **client disabled is an identity-level participation control**, independent of each credential's status and secret key. To ensure a client is truly blocked, the system must bind keys accurately to clients, enforce client status across every authentication path with sufficiently fresh state, maintain full HMAC verification and replay protection, and monitor DISABLED enforcement across all gateways.

By separating client status, credential lifecycle, and authorization, an incident on partner B can be isolated without disrupting partners A and C; issuing new keys or re-enabling a client must pass separate, auditable security gates.
