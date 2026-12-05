# Auditing Revocations

## 1. What is auditing revocations and why is it important?

A system using **opaque access tokens** can verify tokens by having the Resource Server (RS) call the **Authorization Server (AS)** via the introspection endpoint (RFC 7662). The AS can also provide a revocation endpoint per RFC 7009 for clients to request token revocation.

However, two statements must be distinguished:

- **"The AS has accepted the revocation request."**
- **"Every relevant RS has stopped accepting that token."**

**Auditing revocations** is the design of evidence logs and observability for the token revocation process, sufficient to answer who requested it, when, what the AS decided and committed, how far the event propagated, and how long an RS continued accepting the token, **without exposing Bearer tokens or unnecessary personal information**.

Typical latency timeline:

~~~text
t0   Administrator clicks "Revoke session".
t1   AS commits authoritative token state: REVOKED.
t2   AS returns HTTP 200 on revoke request.
t3   Orders RS still has positive introspection cache (active=true).
t4   Orders RS accepts one more request using revoked token.
t5   Cache invalidation event reaches Orders RS.
t6   Orders RS stops accepting that token.
t7   Payments RS in another region catches up later.
~~~

If only `t2` is logged, the organization cannot know whether any request was still accepted at `t4`. If only `active:false` is logged during introspection, it is still unknown whether the token was revoked, expired, unknown, or whether the caller was unauthorized to introspect, unless there is trustworthy internal evidence.

### 1.1. Module context

The **Auditing Revocations** lesson belongs to the **Observability** chapter in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module covers opaque OAuth 2.0 access tokens versus JWTs, introspection, scope/audience, lifetime, revocation, caching, and fault tolerance. The focus of this lesson is **observing the lifecycle and enforcement of revocation** across the AS, event bus, cache, RS, and audit pipeline.

### 1.2. Learning objectives

1. Distinguish between revocation request accepted, state committed, event published, RS invalidated, and deny observed.
2. Understand RFC 7009 HTTP 200 and RFC 7662 `active:false` accurately without over-interpreting them.
3. Design an audit event schema with actor, target, correlation ID, reason, timestamp, issuer, scope, and privacy controls.
4. Measure propagation lag from the AS to RSs/regions, distinguishing observed metrics from guarantees.
5. Design a tamper-evident audit store, access controls, and retention without logging raw tokens.
6. Detect stale caches, in-flight races, outbox issues, retries, ordering issues, queue outages, and AS replication lag.
7. Instrument Spring Security and Java at the proper authentication/revocation boundary.
8. Build dashboards, alerts, integration tests, incident runbooks, and production acceptance criteria.

## 2. RFC 7009 and RFC 7662: signals with different meanings

### 2.1. The revocation endpoint receives a revocation request

Per RFC 7009, an authorized client can send:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <authenticated-test-client>
Content-Type: application/x-www-form-urlencoded

token=opaque-synthetic-token&token_type_hint=access_token
~~~

Successful response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Key points to remember:

- **HTTP 200 does not prove the token was previously active.** RFC 7009 specifies a success response even for requests containing an invalid token to prevent token probing.
- Revoking one token **may** affect other tokens within the same authorization grant depending on AS policy; do not automatically assume all of a user's tokens are revoked.
- If the client times out after sending a revoke request, the AS **may have already committed**; reconciliation or idempotent retry per contract is required rather than marking the state `NOT_REVOKED` just because the response was lost.
- `token_type_hint` is a hint, not the source of truth for the token type.
- The credential calling revoke may be an authorized OAuth client, workload, or admin; it is not necessarily the user who owns the token.

### 2.2. The introspection endpoint verifies a token

The RS sends:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <authenticated-rs-caller>
Content-Type: application/x-www-form-urlencoded

token=opaque-synthetic-token
~~~

The AS responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

`active:false` is a **negative introspection decision per caller/context**, without specifying the cause. The token may be unknown, expired, revoked, invalid, or the AS may not be permitted to disclose metadata to that RS caller.

Therefore:

- The AS can internally log `TOKEN_REVOKED` when it has committed the state.
- The RS can log `INTROSPECTION_INACTIVE` when receiving `active:false`, **without assuming `reason=REVOKED`**.
- The two sources should only be linked using a **stable, controlled correlation identifier**, never through raw tokens appearing in logs.

### 2.3. What do HTTP and telemetry prove?

| Evidence | Valid inference | Cannot be inferred |
| --- | --- | --- |
| RFC 7009 HTTP 200 | Endpoint returned success | Token was previously active; all RSs have denied it |
| AS DB transaction commit | Authoritative state was persisted | Event has reached RSs |
| Outbox event committed | Event is durable in the same transaction | Consumer has received and processed it |
| Event broker publish ack | Broker received the message per config | Every RS has invalidated |
| RS invalidation ack | RS instance processed invalidation per contract | Other instances have also processed it |
| Fresh AS introspection active=false | Token is not active for the current caller | Exact reason is revocation |
| RS HTTP 401 invalid_token | That specific request was rejected | No RS still allows the token |
| No allow logs observed | No allows in the collected telemetry set | No allows occurred or no logs were lost |
| Controlled probe denied | The probed point rejected at the time of probe | All APIs/regions always deny |

**Audits must represent the level of evidence and never turn "observed" into "guaranteed".**

### 2.4. Do not conflate authentication and authorization

~~~text
active=true + wrong audience -> token rejected for this RS
active=true + missing scope  -> authenticated, action forbidden
active=false                -> authentication cannot be established
AS unavailable              -> status unknown, fail closed unless allowed valid cache
~~~

A user receiving `403 insufficient_scope` or a tenant ACL deny is **not** evidence that the token was revoked. Event types must be separated so dashboards do not falsely report a revocation spike.

## 3. Audit architecture: AS, bus, RS, and evidence store

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Admin / OAuth Client
    participant AS as Authorization Server
    participant DB as Token State DB
    participant OB as Transactional Outbox / Broker
    participant R1 as Orders RS Region A
    participant R2 as Payments RS Region B
    participant AU as Audit Pipeline
    A->>AS: Revoke token/grant
    AS->>DB: Commit state + outbox event
    DB-->>AS: Transaction committed
    AS-->>A: Safe revocation response
    AS->>OB: Publish revocation event
    OB-->>AU: Audit event
    OB-->>R1: Cache invalidation event
    OB-->>R2: Cache invalidation event
    R1-->>AU: Applied generation / ack
    R2-->>AU: Applied generation / ack
    A->>R1: Controlled test probe
    R1->>AS: Fresh introspection
    AS-->>R1: active=false
    R1-->>AU: Authn rejected
~~~

This is an **illustrative model with outbox/event-driven invalidation**. Systems without a broker still need AS commit audits plus expiry-bounded RS caching. Having a broker **does not automatically guarantee exactly-once delivery or that all RSs receive events immediately**.

### 3.1. Source of truth for each component

| Component | Source of truth for | Does not prove on its own |
| --- | --- | --- |
| AS authoritative store | Token/grant state | RS sees the update |
| AS revocation endpoint | Request/caller authentication | All APIs have denied |
| AS outbox transaction | Event durable with state commit | Event was processed |
| Event broker | Publish/offset/delivery | RS enforced the deny |
| RS introspection client | AS visibility at call time | Other RSs share the same state |
| RS positive cache | Cached verified decision + hard TTL | Latest state when cache is stale |
| RS authn gate | Actual request allow/deny on the instance | No other request was allowed |
| Central audit store | Telemetry received | Zero missing events |

### 3.2. Revocation scopes to identify

- **Individual access token:** targets one specific token.
- **Refresh token:** blocks subsequent refreshes and may affect the grant family depending on policy.
- **Authorization grant/session family:** AS may revoke multiple tokens belonging to one grant.
- **Logout/SSO session:** do not assume all access tokens are inactive if policy does not link them.
- **Disable OAuth client:** may block issuance/refresh or mark tokens inactive per AS policy; do not assume all tokens are revoked immediately.
- **Compromised DPoP key / mTLS certificate:** may require revoking tokens tied to that binding.
- **Tenant membership/role removal:** may be an authorization change rather than `active:false` if dynamic membership is used.

Audits must preserve `target_type` and `effective_scope`, and never use a single `LOGOUT` event to claim all grants are invalidated.

## 4. State transitions and timestamps that must be observed separately

### 4.1. State machine of auditing revocations

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: Caller unauthorized or bad request
    Received --> Unknown: Client timeout / no response
    Received --> Accepted: Accepted under policy
    Accepted --> Committed: AS state persisted
    Committed --> Published: Outbox publish acknowledged
    Published --> PartiallyApplied: Some RS instances processed event
    PartiallyApplied --> AllExpectedApplied: All known expected instances ack
    Committed --> VerifiedDeny: Fresh check / controlled probe denies
    AllExpectedApplied --> VerifiedDeny: Probe confirms
    Unknown --> Reconciled: Authoritative reconciliation
    VerifiedDeny --> [*]
    Rejected --> [*]
~~~

This is an **internal state machine of the observability system**, not standard OAuth states. A revocation request for an already-invalid token may only emit `REVOCATION_REQUEST_ACCEPTED` or `REVOCATION_NOOP`, without emitting a fake `TOKEN_STATE_CHANGED` event.

`AllExpectedApplied` only holds within the **set of identified instances that acknowledged**. It cannot be inferred that every RS missing from the inventory was updated.

### 4.2. Five minimum timestamps

- `t_req_received`: AS receives the revocation request.
- `t_commit`: authoritative transaction commits token state.
- `t_event_published`: broker confirms publish.
- `t_rs_applied[r]`: RS instance r applies invalidation or observes the new state via introspection.
- `t_deny_observed[r]`: at RS r, a request/probe experiences a token-level deny.

A token revoked at the AS does not mean the RS cache is invalidated immediately. **Authority effectiveness** and **enforcement effectiveness** must be placed in separate columns.

### 4.3. Last observed allow and first observed deny

~~~text
10:00:00.000  AS commits revoke T1.
10:00:00.120  RS-1 still allows T1 using positive cache.
10:00:00.250  RS-1 applies revocation event.
10:00:00.400  RS-1 denies fresh T1 request.
~~~

We know **there was an allow after commit up to at least 120 ms** if clocks and correlation are accurate; a deny was observed at 400 ms. However, an event ack at 250 ms does not prove all in-flight requests have stopped. An RS with no deny logs may simply have **received no requests**, not necessarily updated its state.

If probes run periodically, the time when acceptance stopped is **bounded by an observation interval**, not determined down to the exact millisecond.

### 4.4. In-flight requests and business commits

~~~text
authn_checked_at
access_decision_at
business_action_committed_at
resource_server_id
token_state_version_observed
request_correlation_id
~~~

A request that passed authentication **before** `t_commit` may complete its transaction after t_commit. Security policy must define whether it "forbids authentication checks starting after commit" or "forbids any sensitive business commits after commit". The latter may require fresh revalidation before commit and cannot be solved by cache invalidation alone.

### 4.5. Overlapping expiration and revocation

~~~text
ACCESS_TOKEN_EXPIRED at exp
REVOCATION_REQUEST_RECEIVED later
REVOCATION_NOOP_ALREADY_INACTIVE (internal only if reliably known)
~~~

RFC 7009 external HTTP 200 does not disclose token existence. Richer internal reason codes must have restricted access and retention.

## 5. Event taxonomy: knowing what evidence each event provides

| Event type | Emitter | When | Evidence class |
| --- | --- | --- | --- |
| `REVOCATION_REQUEST_RECEIVED` | AS edge | Caller sends request | Attempt |
| `REVOCATION_REQUEST_DENIED` | AS | Caller unauthorized/malformed | Decision |
| `REVOCATION_REQUEST_ACCEPTED` | AS | Request is accepted | Decision |
| `TOKEN_STATE_REVOKED` | AS transaction/outbox | Actual state transitions active→revoked | Authority commit |
| `GRANT_FAMILY_REVOKED` | AS | Grant/family state actually changes | Authority commit |
| `REVOCATION_NOOP` | AS protected audit | No new state change | Internal-only |
| `REVOCATION_EVENT_PUBLISHED` | Outbox publisher | Broker acks publish | Transport |
| `REVOCATION_EVENT_RECEIVED` | RS consumer | Event received | Delivery observation |
| `RS_CACHE_INVALIDATED` | RS/cache service | Entry/generation invalidated | Local enforcement |
| `RS_POLICY_GENERATION_APPLIED` | RS | New generation active | Local enforcement |
| `RS_TOKEN_AUTHN_ALLOWED` | RS authn gate | A request passes authn | Enforcement observation |
| `RS_TOKEN_AUTHN_DENIED` | RS authn gate | Token-level reject | Enforcement observation |
| `RS_AUTHZ_DENIED` | RS policy | Scope/tenant/object deny | Authorization observation |
| `REVOCATION_PROPAGATION_BREACH` | Monitor | Exceeds SLO or missing evidence | Monitoring |
| `AUDIT_DELIVERY_FAILED` | Pipeline | Audit event not ingested | Telemetry health |

It is not always necessary to log every per-request `RS_TOKEN_AUTHN_ALLOWED` synchronously in high-throughput systems; however, **sampled allow telemetry does not prove "no more allows"**. Critical revocations may require targeted unsampled enforcement evidence within a defined window.

### 5.1. Three types of identifiers

- `event_id`: unique per event, supporting deduplication.
- `revocation_operation_id`: links REQUEST/COMMIT/PUBLISH of one workflow.
- `token_ref`: pseudonymous identifier or trusted internal token ID to correlate states **without containing the raw Bearer token**.

One operation may revoke multiple tokens, one event may be delivered multiple times, and one token may receive multiple idempotent revocation requests. **Do not use the same ID for all of them.**

### 5.2. Reason codes are not free-text PII

Illustrative enums:

~~~text
USER_LOGOUT
ADMIN_SESSION_TERMINATION
RISK_DETECTED
CLIENT_CREDENTIAL_COMPROMISE
CONSENT_WITHDRAWN
KEY_COMPROMISE
GRANT_REVOKED
TOKEN_EXPIRED_ALREADY
UNKNOWN_OR_NOT_DISCLOSED
~~~

Include a ticket/approval ID from a trusted system if needed; avoid logging emails, passwords, or raw tokens in free-text reason fields. Do not turn `RS_TOKEN_AUTHN_DENIED(reason=INTROSPECTION_INACTIVE)` into `TOKEN_REVOKED` without AS authority evidence.

### 5.3. Separating security audit and telemetry

Security audits must be durable, access-controlled, and retention-compliant. Operational metrics/traces may be aggregated/sampled. A bounded correlation ID may be shared, but **do not push full security audit payloads into metric labels, public traces, or client-facing errors**.

## 6. Audit event schema: example with pseudonymous token identifiers

Event produced by the AS after an authoritative state transaction:

~~~json
{
  "schema_version": 1,
  "event_id": "evt-1001",
  "event_type": "TOKEN_STATE_REVOKED",
  "revocation_operation_id": "revop-0079",
  "issuer_id": "commerce-as-prod",
  "target": {
    "target_type": "ACCESS_TOKEN",
    "token_ref": "tokref:v3:synthetic-digest-001",
    "grant_ref": "grantref:g-183",
    "state_version": 42
  },
  "actor": {
    "actor_type": "ADMIN",
    "actor_ref": "actorref:security-17",
    "authentication_assurance": "MFA",
    "approval_ref": "INC-294"
  },
  "decision": "STATE_CHANGED",
  "reason_code": "ADMIN_SESSION_TERMINATION",
  "effective_scope": "TOKEN_ONLY",
  "occurred_at": "2030-04-01T10:00:00.110Z",
  "committed_at": "2030-04-01T10:00:00.125Z",
  "policy_version": "revocation-v7",
  "request_correlation_id": "req-79",
  "producer": "as-token-state-service",
  "region": "region-a"
}
~~~

**Illustrative event envelope, not an RFC 7009/7662 mandated audit schema.** All IDs and times are synthetic.

### 6.1. Minimum field meanings

| Field | Purpose |
| --- | --- |
| `schema_version` | Parsing/schema evolution |
| `event_id` | Deduplication for at-least-once delivery |
| `revocation_operation_id` | Join REQUEST/COMMIT/PUBLISH |
| `issuer_id` | AS/token namespace |
| `target_type` | Access/refresh/grant/key/session |
| `token_ref`/`grant_ref` | Restricted correlation without containing Bearer |
| `state_version` | Fencing and out-of-order handling |
| `actor_ref`/`authentication_assurance` | Verified actor and MFA/security context |
| `approval_ref` | Approval from IAM/ticket |
| `reason_code` | Controlled enum |
| `effective_scope` | TOKEN_ONLY/GRANT_FAMILY/... |
| `committed_at` | Authority time |
| `policy_version` | Rules producing the decision |
| `request_correlation_id` | Join trace/request |
| `producer`/`region` | SRE attribution |

### 6.2. RS confirmation event is a different class of evidence

~~~json
{
  "schema_version": 1,
  "event_id": "evt-rs-1002",
  "event_type": "RS_CACHE_INVALIDATED",
  "revocation_operation_id": "revop-0079",
  "issuer_id": "commerce-as-prod",
  "target_ref": "tokref:v3:synthetic-digest-001",
  "state_version_applied": 42,
  "resource_server": "orders-api",
  "instance_id": "orders-region-a-pod-12",
  "region": "region-a",
  "cache_layer": "l1-and-l2",
  "result": "APPLIED",
  "received_at": "2030-04-01T10:00:00.180Z",
  "applied_at": "2030-04-01T10:00:00.230Z",
  "trace_id": "trace-390"
}
~~~

`RS_CACHE_INVALIDATED` proves the consumer processed invalidation; it **does not on its own prove that every new request is denied**: there may be in-flight requests, policy bugs, or un-invalidated cache layers.

### 6.3. A grant family comprises multiple tokens

If the AS revokes an entire grant family, the `GRANT_FAMILY_REVOKED` event carries `grant_ref`, state version, and count if appropriate. Do not emit a list of raw token strings onto the broker. Consumers need an explicit token→grant mapping contract or grant generation; do not assume "revoke whole user" from a single token event.

### 6.4. Do not trust client-asserted actors

~~~text
HTTP X-Actor: admin-17            -> untrusted request metadata
Verified admin Authentication     -> trusted identity
AS authorization decision         -> trusted policy result
Operator approval in IAM/ticket   -> separately verified evidence
~~~

Audit actors must be obtained from verified security context and authorization decisions, not from untrusted body/header fields. An admin approval reference is one piece of evidence and does not replace MFA or operational permissions.

### 6.5. Schema evolution

~~~text
AS emits v2 with new state_version and issuer_id.
RS consumers support v1/v2 during rolling upgrade.
Monitor unknown_schema_version_total.
Retire v1 after all consumers migrated.
~~~

If the `tokenRef` format or enums change, correlation must be maintained with an approved migration; do not retain secret keys indefinitely just to join logs.

## 7. Safe token correlation: never log raw Bearer tokens

An opaque token is a **Bearer credential**. Any log, trace, error, or queue message containing a raw token could enable an attacker to use the token before expiry/revocation.

### 7.1. Data excluded from public audits/metrics

~~~text
Authorization: Bearer ot_live_secret
POST /introspect body=token=ot_live_secret
POST /revoke body=token=ot_live_secret
Authorization: Basic rs-client:private-secret
DPoP: <signed-proof>
Set-Cookie: refresh_token=...
Full principal attributes: email/phone/roles/tenant/private claims
~~~

Scrub **ingress, HTTP clients, AS endpoints, reverse proxies, APM exporters, exception mappers, event pipelines, support consoles, and CI artifacts**. Do not inspect only a single service's logger.

### 7.2. Preferred sources for token references

1. **AS-internal random token record ID** that is not a Bearer token, passed via a protected event contract.
2. **Revocation operation ID + secure mapping** between the AS and authorized consumers.
3. **HMAC fingerprint** when the RS/AS must match a raw token and no other opaque internal ID is available.

Do not use:

~~~text
token_ref = rawToken
token_ref = token.substring(0, 16)
token_ref = token.length + ":" + firstCharacters
token_ref = plain SHA256(token) if linkability/dictionary risk unacceptable
~~~

A digest can still be a **pseudonymous identifier** and does not automatically become public data just because it is not the raw token.

### 7.3. Domain-separated HMAC token reference

An illustrative definition:

\[
ref(T)=\text{"tokref:v3:"}\parallel\operatorname{Hex}\left(
\operatorname{HMAC}_{SHA256}
\left(K_{\mathrm{audit,v3}},\;
\mathrm{UTF8}("opaque-audit-v1")\parallel 0x00\parallel
\mathrm{UTF8}(issuerId)\parallel 0x00\parallel T\right)\right).
\]

Where:

- `K_audit,v3` is a dedicated secret in KMS/secret manager.
- `issuerId` prevents accidental linking of identical token text across issuers.
- The domain separator prevents reusing the HMAC in other contexts.
- The version prefix `v3` supports key rotation.
- Raw token T is processed only in memory; the input is never logged.

**Do not share the audit HMAC key across all RSs without a clear threat model.** Widely sharing a correlation secret increases the blast radius; replace it with an AS-issued protected identifier/mapping if possible.

### 7.4. HMAC still carries privacy risks

A stable fingerprint can correlate requests, sessions, and services. It is necessary to:

- Use it only in a controlled security audit store.
- Restrict query permissions by purpose/role.
- Set transparent retention and key rotation policies.
- Never use `tokenRef` as a Prometheus label.
- Never return `tokenRef` in 401/403 bodies.
- Prevent trace sampling/scraping from exposing `grantRef`/`userRef`.
- When deleting/suppressing data, comply with applicable retention/forensic hold procedures under governing law.

### 7.5. Multi-RS correlation does not require sharing keys

Orders and Payments can record different **local keyed fingerprints**, while a restricted correlation service at the AS maintains the internal token ID ↔ local references mapping with access auditing. This approach reduces RS privileges at the cost of higher complexity; choose based on data classification and risk rather than defaulting to a single global fingerprint.

### 7.6. Protecting event and actor data itself

Event `targetRef`/`actorRef` can be abused to infer user behavior. Protect the audit index, encryption-at-rest, query access, export controls, and retention, and ensure support agents cannot query revocations outside their authorized tenant/scope.

## 8. Transactional outbox: durable audit and controlled delivery

### 8.1. Dual-write creates a gap

If the AS performs two separate operations:

~~~text
1. UPDATE token state = REVOKED; COMMIT.
2. Publish Kafka event TOKEN_REVOKED.
~~~

and the process crashes between steps 1 and 2, the token is actually revoked, yet **the broker/RS may never receive the notification**, and the audit stream loses critical evidence.

### 8.2. Writing state and outbox in the same DB transaction

~~~sql
BEGIN;

UPDATE oauth_tokens
SET state = 'REVOKED',
    state_version = state_version + 1,
    revoked_at = CURRENT_TIMESTAMP
WHERE internal_token_id = :trusted_internal_token_id
  AND state = 'ACTIVE';

-- Only create STATE_REVOKED when update actually changed a row.
INSERT INTO security_outbox (
    event_id, aggregate_type, aggregate_id,
    event_type, schema_version, payload, created_at
)
VALUES (
    :event_id, 'OPAQUE_TOKEN', :trusted_internal_token_id,
    'TOKEN_STATE_REVOKED', 1, :sanitized_payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

**Illustrative SQL; do not run verbatim in production.** Must verify updated row count, unique operation ID, grant-family scope, concurrency, transaction isolation, and rollback behavior. An already-inactive token must not produce a fake state transition. If the update fails, the corresponding outbox record must not be committed either.

### 8.3. Publisher and at-least-once semantics

~~~text
read pending outbox records
publish each event_id with trusted broker credentials
wait for broker acknowledgment
mark as published in outbox
retry pending records after restart
~~~

The publisher can crash **after** the broker ack but **before** marking the record as published; the event is then resent. Consumers must deduplicate by `event_id` and fence by `state_version`. A transactional outbox **does not by itself provide end-to-end exactly-once semantics** across DB, broker, Redis, and RS.

### 8.4. Failure matrix

| Fault | Audit evidence | Recovery |
| --- | --- | --- |
| DB rollback | Received/Rejected, no commit event | Do not claim token is revoked |
| DB commit, publisher crash | Pending outbox with age | Retry publish |
| Broker ack timeout | Publish outcome unknown | Idempotent retry |
| Duplicate delivery | Same event ID/version | Dedupe |
| Out-of-order delivery | Version gap/older version | Fencing/reconcile |
| RS consumer offline | Missing ack + lag | Replay on restart |
| Broker partition | Pending outbox grows | Alert/backpressure |
| Audit sink outage | Durable spool/pending age | Replay when healthy |
| Revoke client timeout | Client result unknown | Authorized reconciliation |
| AS replica stale | Conflicting introspection state | Detect AS consistency lag |

### 8.5. Versioning per token/grant aggregate

~~~text
Token state v42 = REVOKED.
RS receives family policy v43.
Later a delayed event v41 arrives.
RS must not restore old positive state from v41.
~~~

Versions must be issued by the authoritative source, monotonic per aggregate with an issuer namespace, rather than relying solely on event timestamps for ordering.

### 8.6. Audit sink outage and fail-closed policy

For admin revokes with forensic requirements, the system can treat a durable local outbox/audit record as **part of the commit condition**. A slow remote audit sink should not cause DB transactions to hold locks while waiting on the network; use an outbox and monitor the backlog.

High-throughput per-request allow telemetry may use asynchronous sampling, but **security-critical revocation commit events require separate guarantees**. Do not use an audit sink outage as an excuse to bypass authentication or silently drop audit records for privileged actions.

## 9. RS cache invalidation and evidence of application

### 9.1. Multiple cache layers create multiple stale locations

~~~text
AS authoritative token state DB
 -> remote introspection endpoint
 -> Redis shared positive cache (L2)
 -> Caffeine/JVM in-process positive cache (L1)
 -> Spring Authentication for incoming API request
~~~

If only Redis is invalidated while L1 still holds `active:true`, the RS continues accepting the token. If only L1 is cleared, the next request may read the stale principal back from L2. Audits must record **cache layer, generation, number of impacted entries, and result** according to the implementation.

### 9.2. Controlled event-handling consumer

~~~text
1. Verify trusted producer, signature/broker ACL, schema, issuer, target.
2. Deduplicate event ID and reject obsolete state versions.
3. Invalidate all matching L1/L2 positive entries or bump generation.
4. Prevent in-flight cache loader from reinserting older positive result.
5. Persist/update applied state_version for local enforcement path.
6. Emit RS_CACHE_INVALIDATED with instance, region, version and outcome.
7. Reconcile/alert if any layer failed or consumer lag exceeded policy.
~~~

Do not accept a `TOKEN_REVOKED` event from a Kafka topic to which untrusted clients have publish permissions: an attacker could trigger mass logouts or mask real revocation gaps. Broker identity, topic ACLs, and event integrity are part of the trust boundary.

### 9.3. Preventing stale resurrection

~~~text
t0: RS starts introspection T1; AS replica will answer active=true.
t1: AS commits revoke T1, state version v42.
t2: RS applies revoke v42 and invalidates positive cache.
t3: Old active=true response from request at t0 arrives.
t4: Loader stores active=true again: BUG.
~~~

Simply calling `cache.invalidate(key)` does not stop an in-flight loader. Generation/version fencing on cache put, authoritative revalidation, or a race-safe design is required. Test using latches/fake clocks and delayed AS responses.

### 9.4. RS acknowledgments must classify results

~~~json
{
  "event_type": "RS_CACHE_INVALIDATED",
  "event_id_applied": "evt-1001",
  "issuer_id": "commerce-as-prod",
  "target_ref": "tokref:v3:synthetic",
  "state_version_applied": 42,
  "resource_server": "orders-api",
  "instance_id": "orders-pod-12",
  "region": "region-a",
  "l1_status": "INVALIDATED",
  "l2_status": "INVALIDATED",
  "result": "APPLIED",
  "applied_at": "2030-04-01T10:00:00.230Z"
}
~~~

A `NO_MATCH` result may be legitimate because the token was not cached. However, `NO_MATCH_CONFIRMED` must be distinguished from `INVALIDATION_FAILED` and `UNKNOWN_MAPPING`. Do not infer all consumers applied from a single ACK.

### 9.5. Scale-out and restarts

A new pod is not guaranteed to have received older events; it may read stale Redis L2. On startup:

- Load a revocation/policy generation snapshot if the architecture requires it.
- Do not use positive cache entries with outdated generations.
- If not yet synced, choose fresh introspection or deny protected routes according to risk policy.
- Readiness should reflect the ability to enforce policy, not merely that the JVM process is running.
- Audits must include instance lifecycle (start/stop/redeploy) to calculate the expected RS count accurately.

### 9.6. Systems without an event bus

If only introspection cache TTL is used:

~~~text
AS commits T1 revoked at t0.
RS positive entry remains valid up to hard TTL.
At expiry RS re-introspects, AS responds active=false.
~~~

Do not state "all consumers applied" when there are no consumers/acks at all. Instead, record **cache hard TTL**, AS read consistency, observed denials, and estimated bounds if assumptions are verified.

## 10. Measuring propagation lag and defining SLOs

### 10.1. Latency breakdown

Milestones:

- `t_c`: AS commit.
- `t_p`: broker publish ack.
- `t_r`: RS event received.
- `t_a`: RS applied invalidation.
- `t_d`: observed deny.

\[
L_{\mathrm{publish}}=t_p-t_c,\qquad
L_{\mathrm{delivery}}=t_r-t_p,\qquad
L_{\mathrm{apply}}=t_a-t_r.
\]

In a clock-synchronized system, one can compute:

\[
L_{\mathrm{propagation}}=t_a-t_c
=L_{\mathrm{publish}}+L_{\mathrm{delivery}}+L_{\mathrm{apply}}.
\]

**Timestamps from different machines have clock skew and uncertainty.** Use a monotonic clock for in-process durations; for cross-host measurement, synchronize via NTP/PTP, record clock error bounds, or measure using a trusted observer. A negative subtraction result should not be clamped to 0 and treated as meeting the SLO.

### 10.2. Illustrative numeric example

| Milestone | Time |
| --- | --- |
| AS state commit | 10:00:00.000 |
| Broker publish | 10:00:00.040 |
| RS-1 event received | 10:00:00.080 |
| RS-1 cache applied | 10:00:00.110 |
| RS-2 event received | 10:00:00.200 |
| RS-2 cache applied | 10:00:00.260 |
| RS-1 first observed deny | 10:00:00.320 |
| RS-2 first observed deny | 10:00:00.410 |

If clocks are sufficiently synchronized:

- Publish lag ≈ 40 ms.
- RS-1 apply lag ≈ 110 ms.
- RS-2 apply lag ≈ 260 ms.
- First observed deny lags ≈ 320 ms and 410 ms.

However, two probes do not prove that **every request after 410 ms is always denied**. Enforcement invariants/code proofs, cache TTL bounds, traffic coverage, and absence of stale races are needed.

### 10.3. Two types of SLOs

1. **Enforcement freshness guarantee** by design: AS state consistency, cache hard TTL, invalidation fencing, fail-closed behavior.
2. **Observed propagation SLO** from AS commit, broker, RS acknowledgments, and controlled probes.

A low p99 observed lag can still hide RSs that failed to report acks or dropped events. Do not treat a p99 metric as a safety proof if the denominator is missing.

### 10.4. Risk-based SLOs

Illustrative tiering, **not an RFC standard**:

| Risk | Scenario | Freshness policy |
| --- | --- | --- |
| Low | Less sensitive read-only data | Bounded positive TTL |
| Medium | Orders CRUD | TTL + event invalidation |
| High | Payment refund/admin export | Fresh introspection or strict short TTL/stronger checks |
| Critical | Credential theft/privileged grant compromise | Revoke grant family, priority invalidation, containment |

An SLO must define:

- Does measurement start at AS commit or client HTTP 200?
- Which tokens, audiences, RSs/pods/regions are in scope?
- Is there an exception for in-flight requests started before commit?
- Is the end milestone cache ACK or observed deny?
- Is missing consumer evidence treated as breach/unknown?
- How do AS outages/cache misses and replication partitions fail closed?

### 10.5. Expected consumers and denominator

"100% ACK" can be wrong if inventory only sees 8/10 pods. The denominator requires the set of **eligible RS enforcement points** in the time window: regions, active instances, cache consumer groups, and newly started pods requiring generation sync. A pod offline during an incident must not be silently excluded from impact; a genuinely decommissioned pod should not remain in the denominator indefinitely.

### 10.6. Missing evidence is not zero lag

Wrong:

~~~text
if missing RS ack:
    observedLag = 0
~~~

Better:

~~~text
state = MISSING_OR_UNKNOWN_EVIDENCE
elapsed = now - t_commit
overdue = elapsed > configured_window
~~~

Overdue cases are **right-censored/missing observations**; they must surface alerts and inventory coverage rather than being dropped from p95/p99 to make dashboards look better.

## 11. Metrics: revocation latency, gaps, and coverage

### 11.1. Instrumenting decision milestones

| Suggested metric | Source | Purpose |
| --- | --- | --- |
| `oauth_revocation_requests_total{result,target_type}` | AS endpoint | Attempt/accepted/denied |
| `oauth_revocation_commits_total{target_type,reason_class}` | AS DB | State transitions committed |
| `oauth_revocation_noops_total{reason_class}` | AS audit | Already invalid/no state change |
| `oauth_revocation_commit_seconds` | AS | Transaction latency |
| `oauth_revocation_outbox_pending` | Outbox | Unpublished events |
| `oauth_revocation_outbox_oldest_age_seconds` | Outbox | Long-running stuck events |
| `oauth_revocation_publish_failures_total{reason}` | Publisher | Broker errors |
| `oauth_revocation_event_delivery_lag_seconds{consumer_group}` | Broker/RS | Event delivery lag |
| `oauth_rs_revocation_apply_seconds{service,region}` | RS consumer | Time to apply |
| `oauth_rs_revocation_apply_total{service,result}` | RS | APPLIED/NO_MATCH/FAILED |
| `oauth_rs_revocation_ack_missing_total{service}` | Monitor | Missing evidence |
| `oauth_revocation_propagation_seconds{service,region}` | Correlator | AS commit→RS apply |
| `oauth_revocation_slo_breaches_total{risk_class}` | SLO monitor | Overdue propagation |
| `oauth_revocation_coverage_ratio{service,region}` | Inventory | Expected RS acknowledged |
| `oauth_introspection_results_total{service,result}` | RS/AS | Active/inactive/upstream errors |
| `oauth_introspection_cache_hits_total{service,result}` | RS | Cache behavior |
| `oauth_introspection_cache_stale_rejected_total{service}` | RS | Hard TTL rejection |
| `oauth_revoked_token_allow_observed_total{risk_class}` | Correlator | Allow after authoritative revoke |
| `oauth_audit_ingest_failures_total{sink}` | Pipeline | Evidence delivery health |
| `oauth_clock_offset_seconds{component}` | Time infrastructure | Time measurement uncertainty |

These are **suggested metric names, not automatically generated by Spring Security**. Their definitions must be implemented and documented. A successful `RS_CACHE_INVALIDATED` metric **does not on its own confirm** all business actions have been prevented.

### 11.2. Which labels are safe?

Allow low-cardinality labels such as `service=orders-api`, `region=region-a`, `result=APPLIED`, `target_type=ACCESS_TOKEN`, `risk_class=HIGH`, `reason_class=ADMIN_REVOKE`.

Do not put `raw_token`, `token_ref`, `subject_id`, `email`, `tenant_id`, `grant_id`, or `request_id` into metric labels: it both risks data leakage and causes a **cardinality explosion**.

### 11.3. Percentiles and missing denominator

A p99 lag of 200 ms only counts **sampled operations**. If 5% of RSs do not ack, a low p99 graph cannot prove the SLO. Dashboards also need:

- Lag p50/p95/p99 by service/region and risk class.
- Count of committed operations and published events.
- Count of overdue/missing acks.
- Expected RS instances vs observed ack coverage.
- AS consistency errors and revocation windows exceeding policy.

**Missing lag must be UNKNOWN/OVERDUE**, never defaulted to 0.

### 11.4. Example PromQL for histograms

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(oauth_revocation_propagation_seconds_bucket[5m])
  )
)
~~~

This is an example query when the histogram is properly instrumented; it does not represent missing probes or guarantee the p99 of unobserved revocations.

### 11.5. Symptom-based alerts

| Signal | Alert | Investigation direction |
| --- | --- | --- |
| Outbox oldest age rising | REVOCATION_EVENT_STUCK | AS publisher/broker |
| An RS missing ack | RS_INVALIDATION_OVERDUE | Consumer/pod/region |
| Observed allow after revoke | REVOKED_TOKEN_ALLOW_OBSERVED | Security incident |
| RS introspection 401 upstream | RS_CALLER_CREDENTIAL_FAILURE | Registration/rotation |
| AS 5xx and cache misses rising | AUTHN_VERIFICATION_UNAVAILABLE | AS availability |
| Audit sink missing commits | AUDIT_EVIDENCE_GAP | Pipeline/storage |
| Clock skew exceeds bound | LAG_MEASUREMENT_UNRELIABLE | Time synchronization |
| Region returns active=true long after revoke | AS_REPLICATION_STALE | AS replicas |
| High-risk revoke exceeds SLO | HIGH_RISK_REVOKE_OVERDUE | On-call containment |

Alerts should contain a link to the restricted audit record with a correlation ID, **not raw access tokens or secrets**.

## 12. Distributed tracing: linking events without replacing security audits

### 12.1. Spans and async links

A trace for a revoke HTTP request may contain: `authenticate_caller`, `authorize_target`, `token_state_transition`, `db_transaction_commit`, `outbox_insert`. Event publishers/consumers run asynchronously, so use **trace links** or event correlation rather than assuming they are always direct child spans.

A subsequent API request creates a separate trace: Bearer filter → cache hit/miss → introspection (if needed) → scope/tenant ACL → action. Link forensically only when query authorization is present.

### 12.2. Minimum span attributes

- `oauth.operation`: revoke/introspect.
- `oauth.target_type`: access_token/grant.
- `security.decision`: denied/applied.
- `revocation.reason_class`: permitted category.
- `resource_server.name` and `region`.
- `event.schema_version`.
- `broker.delivery_result`: acknowledged/error.
- `policy.version` when it does not expose internal policy to unauthorized parties.

**Do not record** Authorization headers, form tokens, Basic secrets, DPoP proofs, full introspection responses, user email/tenant, or private claims in span attributes/baggage. Trace exporters may send data to external vendors and are sampled; do not use traces as an immutable forensic store.

### 12.3. Sampling does not prove zero allows

If only 10% of request traces are sampled, **not seeing** `RS_TOKEN_AUTHN_ALLOWED` after revocation does not prove the remaining 90% of requests were denied. Proving enforcement requires tested cache invariants, durable targeted audits, acknowledgments, and controlled probes.

### 12.4. Correlation across multiple issuers

Two ASs can issue the same `sub=user-42`. Do not join traces by `sub` alone. Identity namespaces should include the trusted issuer, while token-specific audits use `issuer_id + protected token_ref + version/operation ID`.

### 12.5. Client-facing request ID

The response to a caller may include a `requestId` for support lookup; that **does not grant permission to view audits**. A propagating revocation operation must not be described as "all sessions logged out" based solely on AS HTTP 200.

## 13. Audit integrity, privacy, and retention

### 13.1. Tamper-evident audit store

Consider combining mechanisms:

- Append-only writer role, disallowing application UPDATE/DELETE on audit entries.
- Immutable/WORM storage where compliance actually requires it.
- Per-event signature/chained hash + independent anchoring to detect tampering.
- Object versioning, backup/replication, and point-in-time recovery.
- Separate producer/read/admin roles; security investigations require MFA/approval.
- Audit queries and exports of forensic data themselves.
- Key/certificate rotation for event signing and encryption at rest/in transit.
- Reconciliation between AS token state/outbox, broker offsets, and the central audit sink.

**Tamper-evident does not mean tamper-proof.** If an attacker compromises the AS producer before signing, they can forge events that still carry valid signatures; producer authentication, verified actors, independent reconciliation, and trust separation remain essential.

### 13.2. Illustrative hash chain

~~~text
eventHash[n] = SHA256(
    canonicalSerializedEvent[n] || eventHash[n-1]
)
periodically anchor headHash in independently controlled store
~~~

If an attacker can modify both the chain and the head hash in the same DB, they can recompute the entire chain. A separate trust anchor and a canonical serialization algorithm deterministic across schema versions are required. This is not a complete cryptographic protocol design.

### 13.3. Who can view or write what?

| Role | Should view/write |
| --- | --- |
| AS transaction writer | Append valid state/audit/outbox, cannot modify past events |
| RS consumer | Write only its own invalidation ACK and check expected events |
| SRE | Aggregate metrics, sanitized traces, backlog/lag |
| Security investigator | Restricted correlation of tokenRef, actor, target, policy per case approval |
| Tenant admin | Only tenant-scoped audit views authorized by the product |
| Application developer | Synthetic fixtures, no raw production audits |
| External auditor | Read-only approved exports + access audits |
| DBA | Infrastructure maintenance with separation of duties |

A support dashboard allowing searches on another tenant's `token_ref` can be **a privacy vulnerability**, even if `tokenRef` is HMAC-hashed.

### 13.4. Retention has no single default number

It must be determined by:

- Laws/privacy and security compliance applicable to the organization.
- Incident investigation windows and approved legal holds.
- Access-token/refresh-token/grant lifecycles.
- Data residency and cross-border audit replication.
- Right-to-delete/minimization workflows (where applicable).
- Key rotation, backup retention, and forensic evidence preservation.

Do not retain raw tokens "to make debugging revokes easier." Pseudonymization is still linkable data when the mapping/key exists; do not assume it is anonymous.

### 13.5. Log forging and event spoofing

A client may send plausible-looking `reason_code` or `X-Actor` values, which must be validated by AS security policy. The broker requires producer ACLs and authenticated event integrity. If an attacker can publish arbitrary `TOKEN_REVOKED` events, they can cause denial-of-service or corrupt the audit trail.

Text fields written to logs must use escaping/structured serialization to prevent attackers from injecting newlines to forge extra `REVOCATION_COMMITTED` lines.

### 13.6. Evidence incompleteness is an alertable state

Sometimes the audit sink is unavailable while the AS continues operating. If pending durable outbox items grow, the dashboard should display:

~~~text
EVIDENCE_INCOMPLETE
unpublished_event_count = ...
oldest_unpublished_age = ...
expected_consumer_ack_count = ...
observed_consumer_ack_count = ...
~~~

Do not conclude "no revocations occurred" merely because the audit pipeline is losing data.

## 14. Spring/Java: instrumenting at the authoritative AS boundary

### 14.1. Do not log only at the HTTP controller

A revocation REST controller may return HTTP 200 per RFC 7009 even when the token is unknown. The `TOKEN_STATE_REVOKED` audit event must be emitted **when the state actually transitions in the authoritative transaction**, not merely when the controller returns success.

Recommended layering:

~~~text
Authenticated revoke HTTP request
  -> check caller and target authorization
  -> RevocationService transactional operation
       -> conditional token/grant state transition
       -> insert durable outbox record for actual changes
  -> HTTP response per OAuth revocation contract
  -> independent outbox publisher
~~~

### 14.2. Illustrative service contract

~~~java
enum RevocationChange { CHANGED, ALREADY_INACTIVE, UNCHANGED_UNKNOWN }

record RevocationOutcome(
    RevocationChange change,
    String operationId,
    long newStateVersion) {}

interface TokenStateRepository {
    RevocationOutcome revokeIfActive(
        String trustedInternalTokenId,
        String operationId,
        Instant now);
}

interface SecurityOutbox {
    void appendStateChanged(
        String eventId,
        String operationId,
        String issuerId,
        String internalTokenId,
        long version,
        String verifiedActorRef,
        String reasonCode,
        Instant committedAt);
}
~~~

These types belong to the application domain and are not standard Spring Authorization Server APIs. Never write `rawAccessToken` into the audit outbox payload.

### 14.3. Transactional business code

~~~java
@Service
public class RevocationService {
    private final TokenStateRepository tokens;
    private final SecurityOutbox outbox;
    private final Clock clock;

    public RevocationService(TokenStateRepository tokens,
                             SecurityOutbox outbox,
                             Clock clock) {
        this.tokens = tokens;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public RevocationOutcome revoke(
            String trustedInternalTokenId,
            String verifiedIssuerId,
            String verifiedActorRef,
            String reasonCode,
            String operationId) {

        Instant now = clock.instant();
        RevocationOutcome outcome =
            tokens.revokeIfActive(trustedInternalTokenId,
                                 operationId, now);

        if (outcome.change() == RevocationChange.CHANGED) {
            outbox.appendStateChanged(
                UUID.randomUUID().toString(),
                operationId,
                verifiedIssuerId,
                trustedInternalTokenId,
                outcome.newStateVersion(),
                verifiedActorRef,
                reasonCode,
                now);
        }

        return outcome;
    }
}
~~~

This is an **illustrative skeleton**: `TokenStateRepository` must perform atomic compare-and-set/versioning and outbox writes within the same database transaction; `SecurityOutbox` must ensure `appendStateChanged` participates in the transaction without making hidden remote Kafka calls inside the method. The caller must already be authenticated and authorized; `reasonCode` and IDs must be validated; `trustedInternalTokenId` is not the raw Bearer token.

### 14.4. Avoiding premature commit reporting

A `@Transactional` service method may return before the proxy transaction commit finishes. Events inside the outbox are only **proposed transaction records** until commit completes. The audit pipeline should not publish commit success from the controller before the DB confirms commit. If an accurate `committed_at` is required, use DB transaction time/commit evidence according to DB capabilities, rather than assuming a timestamp taken from the JVM right before `UPDATE` is the exact commit timestamp.

### 14.5. Multi-token revocation

An admin operation may revoke an entire grant family. The service must record:

- Scope `GRANT_FAMILY`.
- Authoritative grant state/version.
- Number of affected tokens if reliably determinable.
- Mapping of the event to cache generation invalidation.
- Actor/admin approval.
- Distinct idempotent operation ID.

Do not emit a single `ACCESS_TOKEN_REVOKED` event for one token and assume all refresh tokens are revoked unless AS policy guarantees it and the event accurately reflects it.

### 14.6. External responses do not disclose state

The RFC 7009 revocation endpoint returns success for invalid tokens per standard; do not include `ALREADY_INACTIVE`, `UNKNOWN_TOKEN`, or internal token IDs in the response. Internal audits may record the distinction, subject to access controls.

### 14.7. AS outbox publisher has its own health

Do not hide pending outbox records if the event broker is unavailable. The publisher needs metrics:

- Pending count/oldest age.
- Publish attempts, retry reasons, ack latency.
- Duplicate/idempotent deliveries.
- Failed/delayed critical revocation operations.
- Per-aggregate version gaps/ordering issues.

If the backlog exceeds the SLO, high-risk actions require containment per security policy; do not mark the entire workflow complete merely because HTTP revoke returned 200.

## 15. Spring Security: observing introspection and decisions at the RS

### 15.1. Instrumentation placement in the Servlet flow

~~~text
HTTP Authorization: Bearer opaque
  -> BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
       -> optional positive cache
       -> HTTP AS introspection
       -> principal/attributes conversion
  -> verified Authentication
  -> scope, audience, tenant and business authorization
  -> business controller/service
~~~

Do not instrument only `@ControllerAdvice`: authentication failures are typically handled **within the filter chain**. Visibility is needed at the HTTP introspection adapter, cache hit/miss path, final authentication gate, and business authorization boundary.

### 15.2. Wrapper measuring introspection results with Micrometer

Java 17+/Spring Security Servlet example, **without sending network requests itself or logging tokens**:

~~~java
public final class ObservedIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry meters;

    public ObservedIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry meters) {
        this.delegate = delegate;
        this.meters = meters;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        Timer.Sample sample = Timer.start(meters);
        String result = "verification_unavailable";

        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);
            result = "verified_active";
            return principal;
        } catch (BadOpaqueTokenException ex) {
            result = "invalid_or_inactive";
            throw ex;
        } catch (OAuth2IntrospectionException ex) {
            result = "introspection_error";
            throw ex;
        } finally {
            meters.counter(
                "oauth_introspection_results_total",
                "service", "orders-api",
                "result", result
            ).increment();

            sample.stop(Timer.builder("oauth_introspection_latency")
                .tag("service", "orders-api")
                .tag("result", result)
                .register(meters));
        }
    }
}
~~~

**Technical note:** Exception classes and causes thrown by Spring's HTTP introspector may vary by Spring Security version or custom adapter. This snippet is illustrative code; imports and integration tests against the actual version are required. If the delegate throws an exception outside the two caught types, `finally` still records `verification_unavailable`, but the HTTP adapter should clearly classify network/AS caller/schema errors. **Do not assume `BadOpaqueTokenException` always means revoked**; it may represent a token that is invalid under policy.

### 15.3. The wrapper only sees what the delegate returns

If the delegate has a cache, an `introspect(token)` call may return a principal **from cache** without calling the AS. The wrapper only measures `verified_active` for results accepted by the delegate and **does not distinguish a fresh AS result from a cached positive**. To observe:

- HTTP AS call success/failure.
- Positive cache HIT/MISS.
- Cache hard TTL/generation rejections.
- Actual final authentication allow/deny.

each layer must be instrumented specifically rather than relying on a single `introspection_success` metric as evidence of fresh state.

### 15.4. Authn allow after AS commit: bounded correlation

To detect `revoked_token_allow_observed`, join **verified AS revocation `tokenRef`** with **RS authentication decisions** on the same `tokenRef`/issuer/time. If the RS is not permitted to generate global `tokenRef` values, use a restricted mapping service or secure targeted audit. Do not force the RS to log raw Bearer tokens on every request.

In the enforcement log, record only:

~~~json
{
  "event_type": "RS_TOKEN_AUTHN_ALLOWED",
  "resource_server": "orders-api",
  "instance_id": "orders-pod-12",
  "region": "region-a",
  "token_ref": "tokref:v3:synthetic",
  "decision_at": "2030-04-01T10:00:00.150Z",
  "credential_state_source": "POSITIVE_CACHE",
  "policy_version": "orders-token-v4",
  "request_correlation_id": "req-990"
}
~~~

Only use `targetRef` per security policy, protect log access, and do not use `tokenRef` as a metric label. With sampled allow logs, the result is **observed evidence**, not proof that no other allows occurred.

### 15.5. Deny classification

| RS outcome | Record reason class | Do not record |
| --- | --- | --- |
| AS `active:false` | INTROSPECTION_INACTIVE | "Revoke verified" without AS evidence |
| Wrong issuer/audience | TOKEN_POLICY_INVALID | "AS unavailable" |
| Expired `exp` | TOKEN_EXPIRED | "Admin revoked" |
| Missing scope | INSUFFICIENT_SCOPE | "Token invalid" |
| Tenant/object ACL deny | BUSINESS_FORBIDDEN | "Token revoked" |
| AS HTTP 401 Basic caller | AS_CALLER_AUTH_FAILED | "User token invalid" |
| AS HTTP 5xx/timeout | VERIFICATION_UNAVAILABLE | "Token active" |
| Cache past hard TTL | STALE_CACHE_REJECTED | "AS already revoked" |

### 15.6. Error paths must not create principals

When the AS is unavailable and there is a cache miss, the token cannot be verified, so it must fail closed. Do not use:

~~~java
catch (Exception ex) {
    return previousUserPrincipal;
}
~~~

If AS HTTP 401 occurs due to an incorrect RS secret, do not convert every error into `invalid_token` and cause a user login loop in the application; an external 503 mapping may be appropriate depending on the API contract and must be tested with actual authentication filters.

### 15.7. Scope, audience, and sender binding are still checked

Even when the AS cache reports verified active:

- The Resource Server checks expected audience/issuer/time per contract.
- The action's required scope is enforced.
- Tenant/owner ACLs are still enforced.
- Sender-constrained tokens (DPoP/mTLS) must verify the request's proof/certificate, not just introspection metadata.
- A revocation event only affects token state; it does not bypass other authorization checks.

## 16. Audit queries and reconciliation: from events to conclusions

### 16.1. An illustrative audit table

~~~sql
CREATE TABLE security_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    issuer_id TEXT NOT NULL,
    token_ref TEXT,
    operation_id TEXT,
    resource_server TEXT,
    region TEXT,
    state_version BIGINT,
    occurred_at TIMESTAMPTZ NOT NULL,
    committed_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);
~~~

Illustrative schema; production requires indexes, row-level access/purpose limitation, data retention partitions, append-only write policy, encryption, and event signatures/integrity. `token_ref` is pseudonymous restricted data, **not a raw token**.

### 16.2. Finding observed allows after revocation

~~~sql
WITH revoked AS (
    SELECT issuer_id, token_ref,
           MIN(committed_at) AS committed_at
    FROM security_events
    WHERE event_type = 'TOKEN_STATE_REVOKED'
      AND committed_at IS NOT NULL
    GROUP BY issuer_id, token_ref
)
SELECT a.resource_server, a.region,
       a.issuer_id, a.token_ref,
       r.committed_at, a.occurred_at AS allow_at
FROM security_events a
JOIN revoked r
  ON r.issuer_id = a.issuer_id
 AND r.token_ref = a.token_ref
WHERE a.event_type = 'RS_TOKEN_AUTHN_ALLOWED'
  AND a.occurred_at > r.committed_at;
~~~

**Mandatory caveats:** The `committed_at` column must be recorded from trustworthy AS commit evidence; a timestamp arbitrarily assigned by the producer before transaction commit does not prove DB commit time. This query is **illustrative**: it must account for clock uncertainty, replayed/duplicate events, in-flight request policy, and the investigator's permissions. Do not run broad-privilege forensic queries against the real audit database without approval.

### 16.3. Finding RSs that did not ACK per operation

Query logic:

~~~text
expectedRS = eligible RS instances at revocation commit time
observedACKs = distinct (issuer, tokenRef, eventId, instance, appliedVersion)
missing = expectedRS minus observedACKs
overdue = missing with elapsed > riskBasedSLO
~~~

Do not join only on `resource_server=orders-api` while ignoring instance/region. A service may have 50 pods and 2 cache tiers; an ACK from 1 pod does not represent all of them.

### 16.4. Periodic reconciliation

An approved read-only reconciliation job can:

1. Select a sample or set of high-risk revoked tokens from AS authoritative state using internal IDs.
2. Verify corresponding durable outbox/audit commit records exist.
3. Verify broker delivery/RS applied versions.
4. Detect gaps, duplicates, out-of-order events, and unknown consumers.
5. In staging, use synthetic tokens to call RSs to verify deny behavior; production probes must go through a separately approved mechanism.
6. Emit `AUDIT_EVIDENCE_GAP` when records do not match; never auto-heal by forging old events.

### 16.5. Query privacy and audit-of-audit

Searching by `tokenRef`/`actorRef`/tenant/grant requires authorization and purpose; log the actor, ticket, query scope, query time, and export recipient. Do not allow customer APIs to test tokens and inspect `token_ref`, as that creates a token/session probing oracle.

### 16.6. Distinguishing deny from missing permissions

A request with token T receiving 403 for missing scope after revocation does not on its own prove the token is inactive. If instrumentation only sits in the authorization filter, the RS may not record token state. Correlate the **token-level authentication decision** at the appropriate layer with the AS event.

## 17. Multi-region, caches, and subtle failure modes

### 17.1. AS has an authoritative store but slow read replicas

~~~text
Region A: AS primary commits T1 REVOKED at 10:00:00.
Region B: AS replica still answers active=true until 10:00:02.
Orders RS Region B introspects T1 at 10:00:01.
Orders RS caches active=true for 10 seconds.
~~~

Even if the event bus is fast, a cache loader may fetch a stale positive from the AS replica and store it for another TTL. Audits must track:

- AS token-state replication lag.
- Fresh introspection outcomes per AS region.
- RS cache generation of the loaded decision.
- Revoke event commit/applied version.
- Positive allows after AS commit.

Do not automatically conclude "RS bug" if an AS replica genuinely returned a stale active; however, the RS still needs an enforcement strategy that meets the security SLO.

### 17.2. Active-active AS and split-brain

If multiple AS writers accept revokes/issuances concurrently during a network partition, an authority/consistency model and monotonic state version (globally or per token) are required. A v42 revoke in region A must not be overwritten by a v41 issue/refresh in B. Audit **conflicting transitions, epochs/fencing, and reconciliation**, not just event-published metrics.

### 17.3. RS failover to another AS region

An RS must only introspect at registered trusted AS endpoints with matching issuer, authorization scope, and appropriate caller credentials. Do not take the AS URL from a request header; do not send raw tokens or RS secrets to unapproved origins. If the fallback region lacks newer revocation state, policy may need to fail closed for high-risk actions.

### 17.4. Service-to-service audience

Orders and Payments have different RS callers and different expected audiences. A token with `aud=Orders` is not automatically valid at Payments. Audits must not infer from `RS_TOKEN_AUTHN_DENIED` at Payments that the token was revoked; it may simply be the wrong audience.

### 17.5. Sender-constrained tokens

For RFC 9449 DPoP or RFC 8705 mTLS:

- The revocation target may be a token, grant family, or binding key/cert.
- A cached positive token state does not replace checking the DPoP proof or certificate on every request.
- Audit binding proof failures by reason class, **without logging private keys, raw DPoP proofs, or certificate private material**.
- Upon key compromise, the AS may need to revoke all tokens tied to that binding ID per contract; record the effective scope clearly.
- Sender constraints do not make revocation propagation instantaneous.

### 17.6. AS outage and cache miss

When the AS times out, the token state is **UNKNOWN**. The RS fails closed unless it has a non-expired verified positive cache entry permitted by policy. The audit outcome should be `VERIFICATION_UNAVAILABLE`, not `TOKEN_REVOKED` or `ACTIVE`.

For AS HTTP 401 caused by an **incorrect RS introspection client secret**, this error does not mean the user's access token was revoked. Record `AS_CALLER_AUTH_FAILED` and alert the appropriate owner; do not trigger a client refresh/login storm.

### 17.7. Grant family and refresh rotation

A rotated refresh token may trigger reuse detection or AS family revocation per policy. Audit:

- `REFRESH_TOKEN_ROTATED` if the AS supports the event.
- `REFRESH_REUSE_DETECTED` per the risk event contract.
- `GRANT_FAMILY_REVOKED` when authority commits family revocation.
- Affected audiences/RS enforcement expectations.
- No raw refresh/access tokens in forensic logs.

Do not apply "one access token revoke = full grant revoke" logic unless the AS guarantees it.

### 17.8. High-risk mutation started before revocation

A payment refund may be authenticated at t0 and committed at t1 after AS revocation. The security team must define whether fresh validation before commit is mandatory. Audits should record the **authn decision point** and **business side-effect commit point** for high risk, but must not declare every late commit a violation if policy does not forbid it.

### 17.9. Policy/issuer migration

When changing the AS issuer or client registration, old and new `tokenRef` namespaces must be distinct. During HMAC key rotation, old events can still be correlated via protected mappings or an incident migration policy. Do not mix token IDs from staging/prod/tenant realms.

### 17.10. Clock synchronization

If the RS clock is +1s off and the AS clock is -0.5s off, directly computed lag can be off by 1.5s. Telemetry should store clock offset/uncertainty; use local monotonic durations and a trusted observer for cross-host comparisons. Alert `CLOCK_SKEW_TOO_HIGH` if SLO measurement becomes unreliable.

## 18. Case study: revoking a leaked token in Orders–Payments–Reports

### 18.1. Context

Illustrative `Commerce Cloud` system:

~~~text
AS:
  issuer: https://auth.example.com
  token/grant state in authoritative DB
  transactional outbox + broker
  two regions with read replicas

Orders RS:
  aud: https://api.example.com/orders
  per-process L1 + Redis L2 positive cache
  scope: orders.read, orders.write

Payments RS:
  aud: https://api.example.com/payments
  high-risk refund, stricter freshness policy

Reports RS:
  aud: https://api.example.com/reports
  asynchronous exports and signed file URLs

Security Audit:
  restricted event store + outbox ingestion
  monitoring by operation and region
~~~

User Alice has access token T1 for Orders. Security discovers T1 may have leaked into a system log (illustrative example). The incident commander requests revoking T1 or the entire grant family based on risk assessment.

### A. AS receives request but token is already inactive

RFC 7009 returns HTTP 200. AS internal audit may record request accepted/noop, **without emitting `TOKEN_STATE_REVOKED` as if a new transition occurred**. Do not reveal to the caller whether the token existed.

### B. AS commits revocation of token T1

An atomic DB transaction transitions state ACTIVE→REVOKED and persists an outbox event. The event includes operation ID, issuer ID, protected `tokenRef`, actor/approval, effective scope, version, and timestamp. Do not include raw T1 in the event.

### C. Publisher crashes immediately after DB commit

The event remains pending in the outbox, and the audit pipeline alerts on oldest age. RSs may continue positive caching up to hard TTL without the event. SRE must not claim propagation is complete.

### D. Broker duplicates event

Publisher retries cause the consumer to receive the same event ID twice. The RS invalidates idempotently without recording fictitious extra state changes; audits may record duplicate delivery metrics.

### E. Orders RS L1 remains positive after L2 invalidation

Redis L2 removed T1, but an Orders pod's L1 did not. An API GET is still allowed after AS commit; the incident correlator detects it. An ACK for Redis alone is insufficient to prove all cache layers.

### F. Late active loader resurrects cached principal

An introspection started before revocation returns a delayed `active:true` after event v42 was applied. The loader writes the positive cache entry again. Version-fencing tests must catch and prevent this; audits showing an allow after commit provide investigative evidence.

### G. Orders pod offline during event broadcast

The pod restarts and missed older events. Startup must sync state/generation or re-introspect; readiness must not turn green if the system could use stale persisted cache. RS inventory must account for pods in rollout across the time window.

### H. Payments does not hold token T1 in cache

Payments receives the T1 event, finds no matching target, and returns `NO_MATCH_CONFIRMED`. Do not claim Payments "revoked token T1" if the token was never meant for that audience. The correct expected target set must be based on issuer/audience policy.

### I. AS Region B read replica stale

Region A returns T1 `active=false`, while region B still returns `active=true` for a period. Fresh introspection in region B can yield a decision with stale freshness. Audits need AS replica consistency lag/region, with security containment if it exceeds SLO.

### J. Security admin revokes entire grant family

One `GRANT_FAMILY`-scoped operation makes multiple access/refresh tokens inactive per AS policy. Audits do not broadcast raw token lists; they use grant generation/target mapping. Specific affected RS audiences must be proven.

### K. User logout is a different signal from token revocation

The application logs `SESSION_ENDED` without calling AS revoke, and the refresh grant remains usable. Audits do not report `TOKEN_STATE_REVOKED`. Product logout contracts must be tested separately.

### L. Token expired naturally before revoke request

AS returns HTTP 200 to the revocation request with no new state transition. Audits record noop if policy permits; do not rewrite the reason to "compromised token revoked" when no commit event occurred.

### M. High-risk payment started before revocation

Payments authenticated T1 before `t_commit`; the refund committed afterward. Investigation relies on `authn_checked_at` vs `business_commit_at` and in-flight transaction policy, not solely on HTTP response timing.

### N. DPoP token leaked but private key did not

Token state revocation is still needed if incident policy requires it; without the DPoP key, an attacker may not be able to exploit the leaked token. Audit binding claim/proof errors without logging raw keys/proofs, and do not casually skip revocation if policy requires it.

### O. Incorrect AS introspection caller secret

Orders RS receives upstream HTTP 401 during an unsynchronized AS credential rotation. That is **`AS_CALLER_AUTH_FAILED`**, not T1 revoked. Alert on secret rollout by RS/region; do not force users into continuous token refreshes.

### P. User from tenant B guesses tenant A's operation ID

Audit APIs must enforce tenant/resource authorization; do not let B view A's `tokenRef`, actor identity, admin ticket, or revoked state. An idempotent operation ID does not replace authorization.

### Q. Audit sink queue outage

AS state commit/outbox remains durable, but remote audit ingestion is slow. Monitor `EVIDENCE_INCOMPLETE`/backlog and replay; do not delete pending audits to free disk space. If compliance imposes a blocking requirement, apply explicit policy.

### R. Probe runs only in Orders Region A

The T1 probe is denied in A, but Payments/Orders region B have not been checked. Dashboards must not show 100% coverage; distinguish all expected RSs from actual sampled probes.

### S. Aggregated p99 metric looks good while 3 pods have not ACKed

If missing pods are excluded from the histogram, a small p99 is misleading. Alert on missing/overdue ACKs and reconcile against inventory. Do not assign 0 lag when no ACK exists.

### T. Raw token accidentally appears in debug logs

An HTTP interceptor logs the introspection form body containing T1. This is a new **credential leakage** incident; redact, rotate/revoke affected credentials, and audit log access. Do not keep storing tokens for forensic "convenience".

### U. Fake audit event published by untrusted producer

An attacker sends a forged `TOKEN_STATE_REVOKED` event to the topic to trigger mass RS invalidation or pollute forensics. Broker producer ACLs/event authenticity must block it; consumers must not trust plain JSON just because the event name looks right.

### V. Revoke success response arrives late or is lost

The client times out after the AS has already committed. A client retry may receive HTTP 200 again; reconcile via operation ID/AS state without emitting a duplicate actual state change. Monitoring still distinguishes request attempts from commits.

### W. Clock drift creates negative lag

The RS clock lags behind the AS; naive `t_apply-t_commit` < 0. Fix via time sync/uncertainty rather than using `max(0, lag)` and assuming the SLO is met.

### X. Reports export job runs after revocation

The HTTP request enqueued the job before revocation, and the worker runs afterward. Depending on domain policy, the worker may need to re-authorize or validate fresh delegation before exporting. Audit queue/job/result ownership and timing, not just HTTP 202.

### Y. Backups restore stale state

Disaster recovery restores an old token store/Redis/audit snapshot, potentially losing revocation commits that had occurred. Version/generation fencing, restore reconciliation, and holding AS/RS out of readiness until authoritative revocation state is assured are required.

### Z. Incident closure after sufficient evidence

Close only when AS commit evidence is accurate, outbox backlog is drained, eligible RS coverage/SLO meets contract, no open unauthorized observed allows remain, high-risk routes have been tested, and audit gaps are resolved or their limits explicitly documented. An HTTP 200 revoke is the **beginning** of the workflow, not a completion certificate.

## 19. Audit revocation testing matrix

Goal: **prove state transitions, evidence, propagation, and deny behavior**, not just assert the revoke endpoint's HTTP status. All tokens, actors, and tenants in tests must be synthetic.

| ID | Surface | Scenario | Expected |
| --- | --- | --- | --- |
| R01 | Protocol | RFC 7009 revoke active token | Success contract, state transition |
| R02 | Protocol | RFC 7009 revoke already invalid token | Success without token existence leak |
| R03 | Protocol | RFC 7009 token_type_hint wrong | AS profile handles it, no blind inference |
| R04 | Protocol | Revoke caller unauthenticated | Deny, no state change |
| R05 | Protocol | Revoke caller lacks token/grant permission | Deny, audit attempt |
| R06 | Protocol | Revoke HTTP request timeout after commit | Outcome UNKNOWN to client; reconcile |
| R07 | Protocol | Same operation retried | Idempotent state, no duplicate change |
| R08 | Protocol | AS HTTP 200 but no actual transition | No fake STATE_REVOKED event |
| R09 | Protocol | Introspection after revoke returns active=false | RS no principal |
| R10 | Protocol | active=false for unknown token | No public unknown/revoked distinction |
| R11 | Protocol | AS HTTP 401 for RS caller | Classify caller credentials, not revoke |
| R12 | Protocol | AS HTTP 503 / timeout | State unknown, fail closed |
| R13 | Protocol | Active token lacks required scope | 403 not revoke event |
| R14 | Protocol | Wrong audience token at RS | Deny, not AS revoke evidence |
| R15 | Protocol | Token expired before revoke | Expiry and noop distinguishable internally |
| R16 | Authority | Conditional ACTIVE→REVOKED update | Exactly one valid transition |
| R17 | Authority | Two admins revoke same token concurrently | One state change, idempotent audits |
| R18 | Authority | Database transaction rollback | No committed revoke/outbox |
| R19 | Authority | DB commit success then HTTP response lost | Durable transition, reconcile |
| R20 | Authority | Revoke token after grant already revoked | No privilege resurrection |
| R21 | Authority | Grant family revoke | Correct effective scope |
| R22 | Authority | Refresh token revoke policy | Accurate grant-family effects |
| R23 | Authority | OAuth client disabled | Separate disable vs revoke semantics |
| R24 | Authority | User logout without AS revoke | No fake TOKEN_STATE_REVOKED |
| R25 | Authority | AS version race | Monotonic state version |
| R26 | Authority | Revoke due compromised DPoP key | Correct target scope/proof behavior |
| R27 | Authority | Revoke due mTLS cert compromise | Correct binding family scope |
| R28 | Authority | Wrong issuer token ID collision | Namespace separation |
| R29 | Authority | Production vs staging token IDs | No mixed audit |
| R30 | Authority | Old state restored from backup | Reconcile before readiness |
| R31 | Outbox | State and outbox same DB transaction | Atomic commit/rollback |
| R32 | Outbox | State committed, publisher crashes | Pending durable event |
| R33 | Outbox | Broker ack lost | Safe duplicate publish |
| R34 | Outbox | Publisher retries event | Same event ID, deduped |
| R35 | Outbox | Publisher outbox age exceeds threshold | Alert |
| R36 | Outbox | Broker partition unavailable | Backlog/monitor; no false success |
| R37 | Outbox | Audit sink unavailable | Durable spool and EVIDENCE_INCOMPLETE |
| R38 | Outbox | Outbox insert fails | High-risk policy transaction outcome consistent |
| R39 | Outbox | Event schema version unknown | Reject/quarantine, alert |
| R40 | Outbox | Event payload has raw token | Security test fails |
| R41 | Event | Same revoke event delivered twice | Idempotent consumer |
| R42 | Event | v44 arrives before v42 | No rollback to older state |
| R43 | Event | Event has mismatched issuer | Reject/ignore safely |
| R44 | Event | Event forged by unauthorized producer | Producer ACL/auth integrity denies |
| R45 | Event | Reason field includes log newline injection | Structured escaping |
| R46 | Event | Missing targetRef but token-specific event | Quarantine/error, not silently applied |
| R47 | Event | Old HMAC key version | Managed migration/correlation |
| R48 | Event | Event says GRANT_FAMILY but consumer only knows token | No false full-apply ACK |
| R49 | Event | Unexpected target_type enum | Fail safe, alert contract drift |
| R50 | Event | One operation revokes many tokens | Distinct scope and evidence |
| R51 | RS cache | L2 Redis invalidated, L1 stale | Test catches cached allow |
| R52 | RS cache | L1 invalidated, L2 stale | Test catches repopulation |
| R53 | RS cache | Cache NO_MATCH for revoked token | Distinct from FAILED |
| R54 | RS cache | Invalidation cache API throws | FAILED ack, alert |
| R55 | RS cache | Old active loader finishes after invalidate | Generation fencing blocks resurrection |
| R56 | RS cache | Entry hard TTL exceeds token exp | Reject unsafe entry |
| R57 | RS cache | Sliding TTL extends verified principal | Test fails |
| R58 | RS cache | Cache positive without issuer/audience context | Reject collision |
| R59 | RS cache | AS outage + new token MISS | Fail closed |
| R60 | RS cache | AS outage + valid positive HIT | Only if risk policy permits |
| R61 | RS cache | Redis unavailable | Safe introspection or deny |
| R62 | RS cache | RS pod restarts after revoke | Sync generation before serving |
| R63 | RS cache | Pod offline during event | Missing ack/replay |
| R64 | RS cache | Broker redelivery after restart | Idempotent apply |
| R65 | RS cache | Cache entry from another RS caller | Reject wrong context |
| R66 | Enforcement | Request with token after fresh active=false | No Authentication |
| R67 | Enforcement | Observed allow after AS commit | Record alert with controlled evidence |
| R68 | Enforcement | In-flight request authn before AS commit | Correct policy classification |
| R69 | Enforcement | High-risk mutation commit after revoke | Freshness contract and side effects tested |
| R70 | Enforcement | Payments token sent to Orders | Wrong audience deny, not revoke |
| R71 | Enforcement | Tenant B access denied to A data | Not mislabeled revoke |
| R72 | Enforcement | DPoP-bound token lacks proof | Deny even on cache HIT |
| R73 | Enforcement | mTLS-bound token wrong cert | Deny even on cache HIT |
| R74 | Enforcement | Role removed but token remains active | Authorization change not fake revoke |
| R75 | Enforcement | Authn denied but queue event emitted | Test fails |
| R76 | Timing | AS/RS clocks synchronized | Lag within measured error |
| R77 | Timing | RS clock ahead/behind AS | Flag unreliable, no clamp to zero |
| R78 | Timing | Outbox publish lag over SLO | Alert |
| R79 | Timing | RS apply lag over SLO | Alert |
| R80 | Timing | One RS has no ack | Mark UNKNOWN/OVERDUE |
| R81 | Timing | Inventory has 10 pods but only 8 ack | Coverage not 100% |
| R82 | Timing | Pod decommissioned legitimately | Denominator adjusts by time |
| R83 | Timing | New pod starts with stale snapshot | Not ready/deny |
| R84 | Timing | AS Region B stale active=true | Detect replica lag |
| R85 | Timing | P99 fine but missing operations | SLO not falsely green |
| R86 | Audit | AS commit event without actor verification | Reject/flag |
| R87 | Audit | Event ID duplicated | Deduped without lost evidence |
| R88 | Audit | Operation ID joined across retries | Correct single workflow |
| R89 | Audit | TokenRef generated from raw token prefix | Test rejects design |
| R90 | Audit | TokenRef uses domain-separated HMAC | Deterministic under authorized key |
| R91 | Audit | HMAC key rotated | Versioned refs and restricted mapping |
| R92 | Audit | TokenRef appears in Prometheus label | Privacy/cardinality test fails |
| R93 | Audit | Raw Authorization header in logs | Redaction test fails |
| R94 | Audit | Introspection form token in traces | Redaction test fails |
| R95 | Audit | Free-text reason contains PII | Sanitized/denied |
| R96 | Audit | Tenant B views tenant A audit | Access denied |
| R97 | Audit | Audit record modified | Integrity verification fails |
| R98 | Audit | Audit pipeline loses sample | Gap/sequence/lag alert |
| R99 | Audit | Auditor exports records | Query/export access audit |
| R100 | Positive | Controlled revoked-token probe across expected RS | Deny with documented coverage |

### 19.1. Priorities for pull requests

At a minimum, include:

1. State and outbox atomic transaction.
2. One real revoke vs idempotent no-op.
3. Correct schema/event ID/operation ID/`tokenRef` without raw token.
4. Duplicate/out-of-order version handling.
5. RS L1/L2 cache invalidation and stale-loader race.
6. Unknown AS outcome/caller auth error classification.
7. Positive allow before revocation and negative deny after revocation with fresh state.
8. SLO coverage accounting and missing ACK.
9. No business side effects when authn has been denied.
10. Redaction, actor authorization, and tenant isolation.

Tests on each PR can be fast using a fake clock, in-memory outbox test DB, and mock AS/RS. Nightly/security pipelines run broker/Redis/Testcontainers multi-region emulation and concurrency chaos.

### 19.2. Positive controls against false PASSes

~~~text
Before revoke:
  valid T1, authorized Orders resource -> 200
After AS authoritative revoke and state observed:
  T1 -> token-level reject according to freshness policy
Always:
  unrelated valid T2 -> still authorized according to policy
  wrong issuer/audience -> denied for independent reasons
~~~

If all API requests return 503 because the mock AS is down, negative tests will falsely pass. **Healthy positive controls** must be checked to ensure the suite measures actual revocation semantics.

### 19.3. Assertions beyond status codes

A 401 after revocation is necessary on endpoints in coverage, but insufficient if:

- An order/refund already committed before the filter denied.
- An event/job/export was still enqueued.
- A cache still holds a positive entry on another pod.
- Audits recorded a fake commit while the AS rolled back.
- An RS region did not receive the event.
- Token/user secrets leaked via logs/traces.

Security acceptance must cover **state, side effects, event delivery, cache generations, privacy, and coverage**.

### 19.4. Testing tiers

| Tier | Scope |
| --- | --- |
| Unit | Event schema, HMAC ref, reason enum, version fence, lag formulas |
| AS DB integration | Transactional revocation state + outbox + idempotency |
| Broker integration | Duplicate/out-of-order/replay/backlog |
| RS cache integration | L1/L2 invalidation, cache loader race, TTL |
| HTTP Spring integration | OpaqueTokenIntrospector → Bearer filter → 401/403, no business mutation |
| Multi-region/simulation | Clock skew, stale AS replica, missing pod, failover |
| Security/privacy | Log redaction, audit ACL, tamper-evidence, HMAC key controls |
| Operations | Dashboard alerts, incident runbook, recovery evidence |

## 20. Incident runbook: suspected use of a revoked token

### 20.1. Triggering an incident

Signals that should open an investigation:

- A controlled probe for a revoked token is still accepted at an in-scope RS.
- Observed `RS_TOKEN_AUTHN_ALLOWED` has a `tokenRef` matching an AS authoritative revoke event, after commit accounting for clock tolerance.
- An RS/region invalidation ACK takes longer than the risk-based SLO.
- AS replicas return conflicting active results after revocation.
- Outbox pending/broker lag exceeds the threshold for a high-risk revocation.
- The security audit pipeline loses data or tokens/secrets leak into logs.
- An admin reports "revoke succeeded" yet the application still allows the session to be used when the contract requires stopping it.

### 20.2. Triage sequence

~~~text
1. Identify incident operation ID, issuer and target scope.
2. Verify authenticated actor/approval and AS authoritative commit.
3. Confirm actual token/grant state and monotonically increasing version.
4. Inspect outbox pending, broker publish ack and consumer lag.
5. Determine expected RS instances and affected regions/audiences.
6. Compare RS acks: applied version, L1/L2 cache result, timestamps.
7. Check AS replicas for stale active=true and trust configuration.
8. Check RS cache hard TTL, stale loader, old pod/startup snapshots.
9. Investigate observed allows and business actions after AS commit.
10. Contain high-risk routes/issuance/credentials according to policy.
11. Repair event delivery, revalidate/reconcile token state and cache.
12. Validate using authorized synthetic probes and positive controls.
13. Restore traffic gradually, verify SLO and audit completeness.
14. Record evidence gaps, impact, root cause, follow-up and notification.
~~~

Do not send raw tokens in incident chat. Use the restricted incident correlation service and references to secure audit records.

### 20.3. Severity classification

| Evidence | Handling direction |
| --- | --- |
| AS request received but not committed | Revoke operation outcome unresolved, investigate DB |
| AS committed but outbox not published | AS publisher/broker bottleneck |
| Event published but an RS has not ACKed | Consumer/pod/region lag |
| ACK applied but allow still observed | Cache/policy race, in-flight classification, or stale AS |
| Deny observed at one RS but missing others | Coverage gap, do not close incident |
| AS active:false but business action still commits | Authentication enforcement ordering/side-effect bug |
| RS AS caller HTTP 401 | Credential/config issue, do not call user token revoked |
| Logger contains raw token | Credential disclosure incident, revoke/rotate per policy |
| Audit record missing after AS commit | Evidence gap/compliance incident, forensic reconciliation |

### 20.4. Containment: what must not be done?

Wrong:

- Disabling `BearerTokenAuthenticationFilter` to avoid AS timeouts.
- Allowing all requests when the cache invalidation bus fails.
- Extending cached principals past `exp`.
- Skipping audience or tenant checks to "restore availability."
- Pasting raw tokens/refresh tokens into Slack/tickets for comparison.
- Modifying past audit events to "DENIED" without evidence.
- Deleting the audit backlog when the broker fills up to make dashboards green.
- Using another RS's credentials to introspect an unauthorized token.

Safer actions, depending on incident policy:

- Temporarily disable high-risk refund/admin export routes.
- Fail closed on cache misses when the AS is unavailable.
- Rotate/repair RS caller credentials and truststores.
- Reduce cache TTL or force a generation bump when sufficient controls/evidence exist.
- Replay verified events with an idempotent consumer.
- Isolate the stale region and repair AS read-replica state.
- Perform additional token/grant-family revocation if required by risk assessment.

### 20.5. Recovery evidence per RS

An investigation table:

| RS / Region | Expected? | Last version applied | L1/L2 status | Last observed allow | First observed deny | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| Orders/A | Yes | 42 | Applied/Applied | 10:00:00.120 | 10:00:00.320 | Observed deny after stale allow |
| Orders/B | Yes | 42 | Applied/Applied | Not observed | 10:00:00.410 | Observed deny, no last allow proof |
| Payments/A | If token aud eligible | 42 or no match | No match | None | Wrong-aud reject | Audience restricted |
| Reports/B | Yes if grant family scope | Missing | Unknown | Unknown | Unknown | Open gap, not complete |

Timestamps/IDs are synthetic. A "First observed deny" record is not proof that all other APIs/requests are denied; if production cannot safely use token probes, state the alternative methodology and its limits clearly.

### 20.6. Incident closure criteria

Required:

1. AS authoritative state, version, and revocation scope confirmed.
2. Outbox pending queue, broker delivery, and audit sink all reconciled per contract.
3. Expected RS/region coverage meets requirements, with no missing high-risk unknown consumers.
4. Cache generations/freshness and AS replica consistency verified.
5. Any observed allow after revocation analyzed against policy/in-flight boundaries.
6. Sensitive business side effects and financial/tenant impact investigated.
7. No unresolved raw token/secret disclosures.
8. Runbook fixes, regression tests, and alerts assigned owners and reviewed.
9. Legal/privacy reporting per policy if data exposure occurred.
10. Incident report documents **evidence limitations** without overstating certainty.

### 20.7. Postmortem questions

- Was revoke HTTP 200 equated with enforcement complete?
- Was there a dual-write gap between DB commit and event publish?
- Was any L1/L2 cache layer un-invalidated? Was there a stale loader race?
- Did any AS replica region continue returning `active=true` after commit?
- Which RS lacked an ACK and why was inventory coverage wrong?
- Did clock skew produce negative lag or false SLO passes?
- Were there per-request allows after commit, from cache or from the AS?
- Did any mutation commit after authn deny or violate a business revalidation requirement?
- Were raw tokens/Basic secrets in logs, traces, or incident tickets?
- What contract/CI test was missing to prevent recurrence?

## 21. Production checklist for auditing revocations

### 21.1. AS and semantics

1. **RFC 7009:** Understood that HTTP 200 does not confirm the token was previously active?
2. **RFC 7662:** `active:false` is a negative result, not automatically a revoked reason?
3. **Caller identity:** Revoke client/admin and RS introspection caller distinguished?
4. **Authorization:** Caller only revokes authorized targets/grants?
5. **Target scope:** Audit records access token/refresh/grant family per policy?
6. **Token state:** Authoritative store is the source of truth, not a UI success toast?
7. **Atomic change:** ACTIVE→REVOKED update has concurrency/idempotency handling?
8. **Noop:** Already inactive/unknown tokens do not emit fake state-changed events?
9. **Grant effects:** Cascade/family revocation rules are explicit?
10. **Issuer:** Token IDs are namespaced by issuer/realm/environment?
11. **Time:** AS committed-at evidence and version exist?
12. **Policy:** Version of revoke/issuance/verification policy recorded?

### 21.2. Event schema and trust

13. **Event IDs:** Unique `event_id` and separate `operation_id`?
14. **TargetRef:** No raw access/refresh token stored in events?
15. **HMAC:** If using fingerprints, keys are protected and domain-separated?
16. **Key rotation:** Versioned token references and migration aligned with retention?
17. **Actor:** Derived from verified identity, never trusting `X-Actor` header?
18. **Reason codes:** Enum/sanitized, no free-text PII?
19. **Approvals:** Admin actions have ticket/MFA provenance per policy?
20. **Versions:** State version monotonic per aggregate?
21. **Schema:** Versioned with backward-compatible rollout?
22. **Producer auth:** Broker ACLs/signatures/trusted publisher?
23. **Scope:** Grant family events are not labeled token-only?
24. **Privacy:** Audit events do not contain full principal claims?

### 21.3. Outbox, broker, and delivery

25. **Transaction:** State change and outbox record in the same DB transaction?
26. **Rollback:** If state rolls back, outbox does not publish a fake commit?
27. **Publisher:** Retry/pending age/ack metrics present?
28. **Duplicate:** Consumer idempotent by event ID?
29. **Out-of-order:** Version fencing cannot restore a token to active?
30. **DLQ:** Event parse/authorization failures are not silently dropped?
31. **Replay:** RS restart has a replay/snapshot contract?
32. **Audit sink:** Durable ingestion/replay when downstream is down?
33. **Delivery lag:** Metrics exist per consumer group/region?
34. **Backpressure:** Broker outage does not cause authn to fail open?
35. **Security event:** Unauthorized producers cannot publish fake revocations?
36. **No exactly-once claim:** Guarantees stated honestly, with reconciliation?

### 21.4. RS enforcement and caching

37. **L1/L2:** Invalidation covers all cache layers?
38. **Cache context:** Issuer/RS caller/audience/policy included in cache keys?
39. **Cache hard TTL:** Does not exceed `exp` or risk TTL?
40. **Revocation freshness:** Different policies for read vs refund/admin?
41. **Stale loader:** Generation fence prevents cache resurrection?
42. **Consumer ack:** Records instance, region, event ID, state version?
43. **Result types:** `NO_MATCH`/`FAILED`/`APPLIED` have clear semantics?
44. **RS inventory:** List of eligible pods/regions accurate for the time window?
45. **New pods:** Startup does not use stale persisted principals?
46. **AS timeout:** Cache miss fails closed, never creates a default principal?
47. **RS Basic error:** AS 401 caller error is not called user-revoked?
48. **Scope/tenant:** Authorization denies are not mislabeled as revocations?
49. **DPoP/mTLS:** Sender binding still checked on every request?
50. **Side effects:** Authn deny does not execute business mutations/queues?

### 21.5. SLOs, logs, and metrics

51. **Start milestone:** Measured from AS commit, not only client HTTP 200?
52. **End milestone:** Apply ACK distinguished from first observed deny?
53. **Clocks:** Synchronized/uncertainty tracked, monotonic duration in local process?
54. **Coverage:** Denominator includes expected RS instances?
55. **Missing ACK:** Marked overdue/unknown, never lag=0?
56. **p99:** Counts and missing coverage displayed alongside percentiles?
57. **Risk SLO:** Admin/high-risk actions have clear freshness policies?
58. **Metric labels:** Do not contain `tokenRef`, user IDs, or tenant IDs?
59. **Introspection:** Active/inactive/unavailable metrics separated?
60. **Revoked allow:** Mechanism exists to detect controlled allow-after-revoke?
61. **Trace:** Does not log raw tokens/secrets/DPoP proofs?
62. **Sampling:** Sampled traces are not used to claim zero unauthorized allows?
63. **Alerts:** Outbox age, broker lag, AS stale, missing RS ACK, audit gaps?
64. **Correlation:** Authorized linking via `operation_id`/`event_id`/`issuer_ref`?

### 21.6. Audit integrity, privacy, and operations

65. **Append-only:** Producer cannot arbitrarily UPDATE/DELETE history?
66. **Integrity:** Tamper-evident verification/anchoring matches risk?
67. **Audit-of-audit:** Investigators' queries/exports are logged?
68. **Access control:** Tenant B cannot read tenant A's audits?
69. **Retention:** Clear data minimization and deletion/hold policy?
70. **Encryption:** At rest/in transit, KMS/key rotation?
71. **AS backup:** Restore does not lose revocation evidence?
72. **Failover:** Stale AS replicas detected and contained?
73. **Incident runbook:** Triage/containment/recovery procedures exist?
74. **Positive controls:** Valid token before revocation is actually allowed per policy?
75. **Negative controls:** Revoked token is denied when state is properly fresh?
76. **Concurrency tests:** Multiple revoke events/duplicates/old loader races?
77. **Mock AS:** RFC 7009/7662 errors distinguished in tests?
78. **Broker tests:** Outbox crash/retry/replay and consumer gaps?
79. **Multi-region:** Coverage/timing/clock skew fault-injected?
80. **Security gate:** Removing version fence, cache invalidation, or redaction causes tests to fail?

### 21.7. Self-assessment maturity levels

| Level | Evidence |
| --- | --- |
| Insufficient | Only logs HTTP 200 revoke and a "revoked" log line |
| Basic | Has AS authoritative state/actor/time and accurate RFC semantics |
| Good | Has outbox, `tokenRef` privacy, RS cache ACK, SLO monitor |
| Strong | Has version fencing, multi-region, missing evidence handling, race/chaos tests |
| Production-ready | Has incident runbook, forensic privacy/retention, audit integrity, and CI gates |

This table is a learning self-assessment framework, not a security certification framework.

## 22. Lab: building end-to-end token revocation evidence

### 22.1. Objective

Use a **test environment with synthetic opaque tokens**: AS token state store, transactional outbox, event broker/test bus, Orders RS with L1/L2 positive cache, and a security audit sink. Revoke a token and measure **AS commit, event publication, RS invalidation, and observed deny**. Do not use production access tokens or real user data.

### 22.2. Synthetic fixtures

~~~text
Issuer: https://auth.test.local
Token T1: ot_synthetic_T1, aud=Orders, initially active
Token T2: ot_synthetic_T2, aud=Orders, remains active
RS: Orders region A and Orders region B
Cache: positive TTL=3s (test-only), no sliding extension
Audit: restricted event store with operation ID and tokenRef
~~~

A 3-second TTL is a lab value, **not a production recommendation**. Use fake clocks/tickers and barriers/latches instead of arbitrary `Thread.sleep`.

### 22.3. Happy path

~~~text
1. GET with T1 -> 200 (authorized object): positive control.
2. AS receives authorized revoke request for T1.
3. Assert exactly one authoritative state transition.
4. Assert outbox record contains tokenRef, not raw T1.
5. Publish event; assert broker event_id/version/issuer.
6. Orders A/B invalidate all applicable cache layers.
7. Assert each RS emits truthful apply ACK.
8. GET with T1 -> 401 after defined freshness conditions.
9. GET with T2 still succeeds: unrelated token positive control.
10. Audit joins AS commit, publish, apply and observed deny.
~~~

Do not treat HTTP 200 revoke or a single broker ACK as proof that the entire workflow is complete.

### 22.4. Crash-before-publish

~~~text
Begin AS transaction: revoke T1 and insert outbox.
Commit succeeds.
Simulate publisher crash before publish.
Expected: DB state REVOKED; outbox PENDING.
Restart publisher.
Expected: event published, RS invalidate and ACK.
~~~

If an event is redelivered due to a lost ack, the consumer must be idempotent by event ID/version. If the token state is revoked but the outbox has no record, the implementation's atomicity must be fixed.

### 22.5. Stale loader race

~~~text
RS starts loading T1; AS old replica will reply active=true slowly.
AS commits revoke T1 v42.
RS receives v42 and invalidates positive cache.
Old active=true reply arrives from in-flight request.
Cache put tries to store old generation.
Expected: rejected by fencing; no token resurrection.
~~~

Control execution using deterministic concurrency primitives. If AS introspection does not carry a version, use RS cache generation/load fencing or authoritative rechecks per design rather than assuming metadata exists automatically.

### 22.6. Missing ACK in multi-region

~~~text
Expected eligible RS pods: A1, A2, B1, B2.
Observed ACKs: A1, A2, B1.
B2 unreachable.
Expected: coverage 3/4, not 100%.
          B2 becomes MISSING/OVERDUE after SLO.
          No fully-propagated status.
~~~

If B2 was genuinely decommissioned before revocation, inventory needs time-window evidence; do not drop it from the denominator solely because the pod did not respond.

### 22.7. Privacy exercise

Intentionally simulate an interceptor logging the form token or Authorization header; tests must detect and fail if logs, traces, or CI artifacts contain raw Bearer T1 or the RS client secret. Implement log redaction across the proxy, HTTP client, AS, RS, and event publisher. An HMAC-hashed `tokenRef` remains pseudonymous sensitive data; do not put it in metric labels.

### 22.8. Lab rubric

| Section | Passes when |
| --- | --- |
| Protocol | RFC 7009 success is not treated as all-RS-ack |
| Authority | State and outbox are atomic; transitions are truthful |
| Delivery | Duplicate/out-of-order safe |
| Enforcement | L1/L2 invalidation and stale-loader fencing |
| SLO | Coverage/missing ACK/clock uncertainty represented |
| Privacy | No raw token/secret/PII logged |
| Positive controls | T2 remains authorized |
| Outage | AS unavailable + cache MISS fails closed |
| Forensics | Protected correlation, auditable and tamper-evident |
| Recovery | Alerts/runbook pinpoint failures without guesswork |

### 22.9. Self-check questions

- Is an AS HTTP 200 revoke sufficient to prove the token was previously active?
- Is RFC 7662 `active:false` sufficient to prove the cause was revocation?
- If an RS receives no requests after revocation, can an observed deny be recorded?
- How should a consumer ACK paired with a still-succeeding in-flight request be interpreted?
- If the audit sink fails to ingest events, how is p99 skewed?
- If an HMAC `tokenRef` is stable across multiple services, who should be allowed to view it?
- What prevents a delayed `active:true` from overwriting the revoked generation?
- Does the suite include positive controls to detect "all requests return 401/503"?

## 23. Conclusion: auditing revocations is an evidence chain, not a single log

With opaque access tokens, the AS verifies validity via introspection and RSs may cache verified decisions for a bounded duration. Revocation is therefore **a problem of authority, propagation, enforcement, and observability**.

Key principles to remember:

1. **Distinguish request, commit, publish, apply, and deny.** HTTP 200 revoke does not prove the token was previously active or that every RS has stopped allowing it.
2. **Understand RFC 7662 accurately:** `active:false` does not by itself state a revoked reason; it may be unknown, expired, or un-introspectable in the caller context.
3. **Audit only real state changes:** `TOKEN_STATE_REVOKED` is based on an AS authoritative commit, not merely a controller log or UI toast.
4. **Never log Bearer tokens:** Use AS internal IDs, operation IDs, or domain-separated keyed HMACs with restricted query permissions and retention.
5. **Transactional outbox and idempotency:** Token state with durable events, at-least-once broker delivery, and consumer version fencing.
6. **Prevent stale caches:** L1/L2 invalidation, hard TTL not exceeding `exp`, and protection against delayed positive loaders.
7. **Measure propagation honestly:** Lag p99 must accompany expected RS coverage, missing ACKs, and clock uncertainty.
8. **Define security SLOs by risk:** Admin, refund, and export operations have different freshness/in-flight contracts than read-only operations.
9. **Do not confuse authorization denies with revocation:** Wrong audience, insufficient scope, tenant/ACL denies, or AS outages are separate outcome classes.
10. **Audits require integrity and privacy:** Event producer authentication, tamper-evidence, RBAC, access auditing, and retention.
11. **Test end-to-end:** AS/DB/outbox/broker/RS/cache/side effects/regions/privacy, accompanied by positive controls.
12. **Incident closure requires evidence:** One region probe deny or one broker ACK does not justify claiming "completed at all enforcement points."

Summary:

~~~text
AUTHORIZED REVOKE REQUEST
   -> AS authoritative token/grant state change
   -> same-transaction audit outbox
   -> trusted, idempotent broker delivery
   -> RS L1/L2 invalidation and generation fencing
   -> RS fresh introspection / bounded cache freshness
   -> token-level deny for affected requests
   -> no unauthorized protected business side effect
   -> protected and correlated audit records
   -> coverage-aware SLO and incident evidence review
~~~

**The question to answer is not just "has the token been revoked?", but "what evidence proves the AS changed state, which enforcement points received that change, within what time window did they stop accepting it, and what limitations remain in the measurement?"**

## Standards and references

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, success responses for invalid tokens, grant effects, and propagation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller permissions, optional metadata, caching, and privacy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access/refresh token lifecycle, and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): credential sensitivity, `invalid_token`, and `insufficient_scope`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, token theft mitigation, and resource restrictions.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource targeting in multi-RS environments.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, replay protection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuring `OpaqueTokenIntrospector` and resource server authentication.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): instrumentation interface.
- [Spring Security — BearerTokenAuthenticationFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): Bearer request authentication boundary.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): testing resource server filters and authorization.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries for outbox.
- [Micrometer — Reference Documentation](https://docs.micrometer.io/micrometer/reference/): counters/timers/histograms and metric tags.
- [OpenTelemetry — Concepts](https://opentelemetry.io/docs/concepts/): traces, spans, links, and sampling.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): sensitive telemetry and collector security.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): log management/access/retention principles.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event logging, sensitive data exclusion, and log injection.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token validation does not replace tenant/object ACL.
