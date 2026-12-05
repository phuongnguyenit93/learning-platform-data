# Monitoring the Token Store

## Learning objectives

The **“Monitoring the Token Store”** lesson belongs to the **“Operations”** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module and guides how to operate and monitor the **opaque access token** state store in OAuth 2.0. With an opaque token, the Bearer value presented by the Client is usually just an unguessable identifier; the Resource Server (RS) needs to validate the token per contract with the **Authorization Server (AS)**, typically via **RFC 7662 introspection**. The token store on the AS side is a component with direct impact on availability, revocation, expiration, scope, and audience. Monitoring the store is not just measuring disk usage, but also ensuring the AS returns token state accurately and in a timely manner.

After this lesson, learners can:

- Distinguish the **AS token store**, **RS introspection cache**, **Client token cache**, session/grant store, and audit log; identify the source of truth for each data type.
- Model the token lifecycle and **active** predicate based on expiry, revoked state, grant/client/user/tenant policy, and introspection caller permissions.
- Design metrics for issued, valid/expired/revoked, token-store reads/writes, transactions/locks/connection pool, latency, errors, index/partition, cleanup, replication lag, and revocation propagation.
- Understand why **the count of introspections returning active:true** is not **the count of unique currently active tokens**; know how to design an inventory gauge and reconciliation.
- Estimate capacity, retention, write/read amplification, index/partition growth, and cleanup backlog; forecast limits before the store fills up.
- Monitor **consistency** when the AS has multiple replicas/regions, read replica lag, and token revocation; measure the interval from revoke commit until RSs reject the token.
- Protect opaque tokens from leaking via databases, SQL logs, metrics, APM traces, snapshots, and backups; control ACLs, encryption, secret rotation, and access audits.
- Use PostgreSQL/SQL, Prometheus/PromQL, Micrometer/Spring Boot, and HTTP stubs as **illustrative examples**, combined with runbooks, capacity plans, and security testing.
- Design SLOs/alerts and handle incidents such as token-store saturation, DB read latency, cleanup failures, deadlocks, replication delay, AS introspection outages, and false inactive responses.

> **Scope:** The lesson focuses on **observing/operating the token store on the Authorization Server side**, not only handling Bearer tokens at the Resource Server. Some systems use Redis, SQL, distributed KV, or a token state service; there is no single fixed schema mandated by RFC 7662. The PostgreSQL/Prometheus/Spring examples here are illustrative designs and need to be adapted to the actual AS implementation, privacy/security controls, and SLOs. All tokens, hostnames, Client IDs, subjects, and timestamps in the examples are synthetic.

## 1. What is a token store in an opaque token system?

Opaque tokens usually do not carry claims that the RS can reliably validate just by decoding the string. The AS issues an access token like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "<OPAQUE_ACCESS_TOKEN_GIA_LAP>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The AS must have a way to determine whether this token is still valid. One approach is a **token store** containing token identity, metadata/authorization context, expiry, revocation state, or a reference to a grant/session. When an RS sends the token to the introspection endpoint, the AS checks the store and returns a Boolean `active` per policy.

### 1.1. The source of truth is not necessarily a single table

Valid implementations may include:

- Relational DB as the source of truth for token/grant records.
- Redis or distributed KV with TTL for token state, backed by durable grant records when needed.
- Token handle mapping to an authorization/grant record instead of storing every scope directly on the token row.
- Distributed state service with snapshots and event logs.
- Combination of durable store, in-memory AS cache, and revocation index.

**There is no RFC 7662 requirement that every opaque token must reside in PostgreSQL**. What is required for a Resource Server is receiving a **trustworthy result matching the AS contract**, rather than assuming a token is active just from a random string.

### 1.2. Distinguishing layers named “token cache/store”

| Component | Location | Responsibility | Is it the source of truth for active? |
|---|---|---|---|
| **Token store** | Authorization Server | Stores issuance state, expiry, revoke, and grant binding. | Usually the source of truth or part of authoritative state. |
| **Grant/authorization store** | Authorization Server | State of grant/client/user/session, authorized permissions. | Can participate in the active predicate. |
| **AS local token lookup cache** | Authorization Server | Reduces reads to the state source. | Only a copy; must have freshness/invalidation. |
| **RS introspection cache** | Resource Server | Caches `active:true/false` metadata per TTL. | **Not** the AS's current source of truth. |
| **OAuth Client token acquisition cache** | Client/BFF | Stores access tokens for reuse on matching resource/scope. | Does not confirm the token is still active at the AS. |
| **Audit/event log** | AS/security telemetry | Records issuance, revoke, policy changes, admin access. | Used for investigation/reconciliation, does not replace the state store. |
| **Business session cache** | Web app/IdP | Manages web sessions. | Distinct from access token state; relationship depends on grant policy. |

### 1.3. How does a request involve the store?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Authoritative token store

    C->>AS: OAuth token grant request
    AS->>DB: Create token/grant state
    DB-->>AS: Commit success
    AS-->>C: Opaque access token

    C->>RS: Authorization: Bearer Token O
    RS->>AS: POST /introspect token=O
    AS->>DB: Lookup verified token identity
    DB-->>AS: State and authorization metadata
    AS-->>RS: HTTP 200 active=true/false
    RS->>RS: Audience/scope/tenant/object policy
    RS-->>C: Allow or deny according to policy
~~~

The diagram is only a conceptual path. The AS may cache lookups, use read replicas, or derive permissions from the grant store; the RS may also cache introspection. **There is no new store lookup** on every request when those caches are present.

### 1.4. If the store goes down, which operations are affected?

- Issuing new tokens can fail if state cannot be committed.
- Introspection for uncached tokens may not be verifiable.
- Revocation requests may fail or be delayed if they cannot be committed.
- Cleanup/retention jobs may stop, causing the store to bloat.
- Audit events may be missing if the pipeline does not guarantee transaction/event consistency.
- RS positive introspection cache still within TTL may continue serving per policy, but **has no authority to fail-open when unexpired evidence is lacking**.

Depending on the design, the AS may operate some flows in degraded mode; **do not infer that a down store means every token is inactive**.

## 2. Token lifecycle and the active predicate at the AS

### 2.1. Logical states of a token

An illustrative lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Issuing
    Issuing --> Active: Store commit + grant valid
    Issuing --> Failed: Transaction fails
    Active --> Revoked: Explicit revoke / grant disable
    Active --> Expired: expires_at reached
    Active --> Disabled: Client/user/tenant policy
    Revoked --> Retained: Audit/retention
    Expired --> Retained: Cleanup policy
    Disabled --> Retained: State lifecycle
    Retained --> Deleted: Retention elapsed
    Failed --> [*]
    Deleted --> [*]
~~~

This is a **logical model**; it does not assert that a token table necessarily has identical enum columns. `Expired` may be a state **derived from time**, without a DB update/event at the exact moment of expiration.

### 2.2. A single status column is not enough

A token with `status=ISSUED` in the DB does not mean it is always active. The AS may determine active using a predicate:

~~~text
active(token, caller, now) =
    token_record_exists
    AND token_type_allowed_for_introspection
    AND token_not_revoked
    AND now < token_expires_at
    AND any_not_before_policy_satisfied
    AND grant_is_valid
    AND client_is_enabled
    AND user_or_subject_policy_allows
    AND tenant_is_active
    AND caller_can_introspect_this_token
    AND other_AS_profile_constraints
~~~

This is **AS-dependent pseudocode**, not RFC 7662 mandating each specific condition. The AS may return `active:false` when the caller is not authorized to know about the token, even if the token is active for another caller.

### 2.3. Token expiration does not equal cleanup

An access token that expired at 10:00 may still have a record at 11:00 if retention requires keeping audit data. Therefore:

- `stored_token_rows` may include active + expired + revoked + retained.
- `expired_rows_pending_cleanup` measures physical/logical backlog.
- `active_token_inventory` requires the time/AS state predicate, **not** total row count.
- `cleanup_deleted_rows_total` is not the number of revoked tokens.
- Deleting a record does not by itself prove the token was already rejected by RSs beforehand if caches remain stale.

### 2.4. Token revocation and status visibility

RFC 7009 specifies the token revocation endpoint, but a successful revocation request does not automatically guarantee every RS using cached metadata **has seen the change immediately**. Track two milestones:

1. **Authoritative revocation commit:** the AS/token store has recorded the state.
2. **Effective revocation at resources:** required RSs stop accepting the token, via fresh introspection, cache expiry, or reliable invalidation.

A token store can be correct while the propagation path to AS replicas/RS caches is still too slow relative to the security SLO.

### 2.5. Time and clock semantics

- `expires_at` is an absolute point in time and should use UTC/Instant.
- `now == expires_at` is usually treated as expired per policy.
- Skewed DB clock, AS clock, and RS clock can create active/expired inconsistencies.
- Test seconds vs milliseconds in RFC 7662 `exp` Unix timestamps.
- Monotonic timers are suited for measuring duration/TTL; wall clock UTC is suited for storing expiry timestamps.
- Do not use local timezone conversion to extend token lifetime.

## 3. Illustrative storage model design for monitoring

A minimal SQL model used for illustration:

~~~sql
CREATE TABLE oauth_access_token_state (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token_fingerprint BYTEA NOT NULL UNIQUE,
    issuer_id VARCHAR(80) NOT NULL,
    client_ref BIGINT NOT NULL,
    grant_ref BIGINT,
    subject_ref BIGINT,
    tenant_ref BIGINT,
    audience_ref VARCHAR(80) NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    state_version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

**This is an illustrative schema, not production-ready DDL.** Token hash/HMAC structure, scope mapping, grant state, partition keys, indexes, row-level security, encryption, foreign keys, retention, and transaction boundaries must be designed per the AS. Do not store plaintext raw Bearer tokens unless there is a reviewed requirement and dedicated safeguards.

### 3.1. How to use fingerprints?

One option is storing an HMAC of the **entire raw token** and AS namespace using a secret key:

~~~text
store_key = HMAC_SHA256(
    secret_key_version_N,
    encodeLengthPrefixed(issuer_id, raw_opaque_token)
)
~~~

HMAC helps avoid raw token values appearing in indexes/keys, yet does not turn a short/weak token value into a secure credential, does not encrypt metadata, and does not replace access control. The HMAC secret needs protected KMS/secret management, a rotation plan, and the ability to look up key versions per token profile.

**Do not** attach `token_fingerprint` as a default metric label, trace tag, or incident chat identifier; it can still be a linkable identifier.

### 3.2. Indexes matching lookup paths

Depending on access patterns, the AS needs fast lookups by unique token fingerprint:

~~~sql
CREATE UNIQUE INDEX idx_token_fingerprint
  ON oauth_access_token_state(token_fingerprint);
~~~

**DDL note:** The example table already declared `UNIQUE` on `token_fingerprint`; DBs typically create a corresponding unique index. **Do not recreate a duplicate index** in production; the `CREATE INDEX` snippet only illustrates the access pattern if the real schema does not yet have a unique constraint/index.

Other access paths may need indexes on `expires_at` for cleanup, `grant_ref` for revocation by grant, or `tenant_ref`/`client_ref` when running authorized jobs. Do not add indexes on every column: every index increases write amplification, storage, and vacuum cost.

### 3.3. Do not look up by prefix or subject

Wrong:

~~~sql
SELECT *
FROM oauth_access_token_state
WHERE token_fingerprint_prefix = :first_8_chars;
~~~

Lookup by prefix risks collisions or allows attackers to guess tokens. Also do not look up tokens by `subject_ref`/`client_ref` to authenticate a bearer request: a user may have multiple tokens with different scopes/audiences/exp. Token identity must be verified from **the exact token bytes + issuer namespace**.

### 3.4. State metadata and domain permissions

Token metadata may contain an audience/scope snapshot, yet order/payment permissions per object/tenant are usually checked at the RS/domain on every request. An `active` token store record does not automatically grant permission to cancel an order or read another tenant's data. Monitoring needs to separate **AS token state** and **RS authorization denials**.

### 3.5. Data that should not be stored by default

- Raw access tokens/refresh tokens, Client secrets, or mTLS private keys.
- Plaintext OAuth authorization codes/PKCE verifiers.
- Full user profile/PII in the token row when only stable references are needed.
- Request Authorization headers and introspection form bodies in slow SQL logs/traces.
- Large JSON blobs of all permissions without a retention/index strategy.

If sensitive token metadata is strictly required, apply encryption, minimization, ACLs, and auditing per data classification.

## 4. Map of token store observation points

~~~mermaid
flowchart LR
    Client["OAuth Client"] -->|"Issue / revoke"| AS["AS API"]
    RS["Resource Server"] -->|"RFC 7662"| AS
    AS --> Auth["Client and grant policy"]
    Auth --> Reader["Token lookup service"]
    Reader --> Hot["AS local cache"]
    Reader --> Primary[("Primary token store")]
    Primary --> Replica[("Read replica / remote region")]
    Primary --> Cleanup["Expiry / retention workers"]
    Primary --> Events["Revoke / change events"]
    Events --> RS
    AS -.-> Metrics["Metrics, traces, redacted logs"]
    Reader -.-> Metrics
    Primary -.-> Metrics
    Cleanup -.-> Metrics
    Events -.-> Metrics
~~~

Every arrow is a **possible model**, not a guarantee that every AS deploys local caches/read replicas/event buses.

### 4.1. Measure at each distinct boundary

| Boundary | Measurements to have | Owner |
|---|---|---|
| OAuth token issuance | Requests, outcomes, created token state, commit duration. | AS OAuth flow. |
| RFC 7662 introspection | Valid active/inactive outcomes, caller auth errors, latency. | AS introspection endpoint. |
| Token identity lookup | Query count, found/not found, latency, timeouts, retries. | AS token-state repository. |
| Token/grant mutation | Insert, revoke, grant disable, transaction outcome. | AS token lifecycle. |
| Connection pool | In-use, idle, pending, acquire timeout. | AS DB client/DBA. |
| Primary database | p95 query latency, CPU, IOPS, locks, deadlocks, WAL, disk. | Platform/DBA. |
| Replica/region | Replication lag, stale reads, apply backlog, failover. | AS/DBA/SRE. |
| Expiry cleanup | Due records, processed, failures, backlog age, deletion rate. | Lifecycle worker. |
| Revoke propagation | AS commit, event delay, RS cache invalidation/rejection. | Identity + RS/SRE. |
| Security audit | Admin access, unusual reads, exports, key rotation. | Security/Identity. |

### 4.2. Do not double-count the same outcome

An introspection operation might:

~~~text
AS API received:           +1 request
Token-store read attempted:+1
Token-store query completed:+1
AS introspection active:   +1
RS authentication accepted:+1 if token/policy valid
RS domain authorized:      +1 or +0
~~~

These are **multiple different event types**. Do not increment a single shared metric `token_active_total` at every stage and call it token count.

## 5. Token store metrics: minimum and advanced metric set

### 5.1. Suggested counters/histograms/gauges

| Suggested metric | Type | Unit | Meaning |
|---|---|---|---|
| `oauth_as_token_issuance_total` | Counter | operations | Issue attempts/success/fail by result enum. |
| `oauth_as_token_revocations_total` | Counter | operations | Revoke requests/committed outcomes, clear phase. |
| `oauth_as_introspection_results_total` | Counter | responses | Valid RFC 7662 active/inactive outcomes. |
| `oauth_as_introspection_errors_total` | Counter | operations | Caller auth/transport/store/schema errors, excluding inactive. |
| `oauth_as_token_store_reads_total` | Counter | queries | Store lookups attempted/completed, with outcome classes. |
| `oauth_as_token_store_writes_total` | Counter | transactions | Insert/update/revoke/delete commits/failures. |
| `oauth_as_token_store_read_duration_seconds` | Histogram | seconds | Query duration or repository operation duration, clearly described. |
| `oauth_as_token_store_write_duration_seconds` | Histogram | seconds | Commit duration, lock/transaction latency. |
| `oauth_as_token_store_pool_pending` | Gauge | requests | Threads/requests waiting for DB connection. |
| `oauth_as_token_store_pool_active` | Gauge | connections | DB connections currently in use. |
| `oauth_as_token_store_rows` | Gauge | records | Total stored records, **not** active inventory. |
| `oauth_as_active_tokens` | Gauge | tokens | Unique active token inventory when the AS has an accurate calculation source. |
| `oauth_as_token_expiry_cleanup_backlog` | Gauge | records | Expired/retention-eligible records awaiting processing. |
| `oauth_as_token_cleanup_oldest_age_seconds` | Gauge | seconds | Age of the oldest cleanup backlog item. |
| `oauth_as_token_store_replication_lag_seconds` | Gauge | seconds | Lag of replica/state projection with clear measurement. |
| `oauth_as_revocation_propagation_seconds` | Histogram | seconds | Commit revoke→last relevant RS reject (synthetic/audit). |
| `oauth_as_token_store_disk_bytes` | Gauge | bytes | Physical storage/index/WAL by component. |
| `oauth_as_token_store_deadlocks_total` | Counter | incidents | Transaction deadlocks per DB metrics. |

The names above are **suggested custom conventions**, not an RFC or all provided automatically by Spring Boot. Many DB metrics come from exporters/managed DB services rather than the Java application.

### 5.2. Four metric types that should not be mixed

**Request counters** (AS endpoint requests), **query counters** (DB lookups), **state inventory** (number of token records), and **security correctness** (whether the RS wrongly accepts tokens) must have separate labels/units and SLOs.

For example, 1,000 introspection requests can produce 50 DB reads if the AS cache hits; 50 DB reads can return the state of just one token; token inventory can reach 100,000 active records. Do not perform arithmetic across these unit types without a model.

### 5.3. Accurate denominators for ratios

~~~text
introspection_active_share =
  valid_active_results /
  (valid_active_results + valid_inactive_results)

token_store_read_error_rate =
  failed_store_read_operations / all_store_read_operations

token_store_write_commit_rate =
  successful_commits / attempted_write_transactions

cleanup_backlog_ratio =
  eligible_expired_records_not_cleaned / eligible_expired_records
~~~

Every ratio must include a denominator > 0 guard, a clear window, and must not mix **HTTP retries** with **logical operations**. An `active:false` token is a valid RFC 7662 outcome, **not a token-store technical error**.

### 5.4. Metrics serve both capacity and security

A store can meet its throughput SLO yet still have large **revocation lag**; a store at 80% disk can still return every token state accurately yet lack capacity headroom; a store with growing active inventory may be due to Client abuse of refresh/issuance. Correlate **lifecycle, DB performance, retention, and security propagation** to make decisions.

## 6. Tracking truly active tokens in the store

### 6.1. Inventory gauge differs from introspection counter

Suppose the store has 100,000 token records, 8,000 are active per AS policy, and a single token is introspected 500 times. Then:

- `oauth_as_active_tokens` may be **8,000** unique tokens.
- `oauth_as_introspection_results_total{result="active"}` increases by **500** just because one token was queried repeatedly.
- `oauth_as_token_store_rows` may be **100,000**, including expired/revoked/retained rows.
- RS cache hits from the same token may increase by 10,000 without the AS result counter increasing further.

Do not use "active requests minus inactive requests" to build an inventory gauge.

### 6.2. Inventory predicate depends on grant state

A simple state model might define:

~~~text
active_count_at(now) =
  COUNT distinct access tokens where:
    issued/committed
    expires_at > now
    revoked_at is null
    grant/client/tenant state valid
    allowed token type and local policy
~~~

For tokens with some dynamic metadata (e.g., user disable or tenant offboard), determine whether the AS checks that state **directly on each introspection** or syncs it into a projection; the gauge and RFC 7662 must share the **same semantic contract**. Do not call a count based only on `expires_at` exact if grant disable is not accounted for.

### 6.3. SQL only as an example for a simple state

~~~sql
-- CHỈ MINH HỌA: chưa tính grant/client/tenant policy.
SELECT COUNT(*) AS active_like_rows
FROM oauth_access_token_state
WHERE revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Do not run a full-table `COUNT(*)` scan on a large table **on every Prometheus scrape**; depending on indexes and table distribution, the query can consume I/O/CPU. The AS can use materialized counts, event-driven projections, or sampled snapshots accompanied by timestamp/freshness.

### 6.4. Materialized inventory: events + reconciliation

One approach:

~~~text
token issued and committed -> active count +1
token revoked and committed -> active count -1
token expires              -> active count -1 at expiry boundary
grant/client disabled      -> adjust affected state
reconciliation job         -> compare projection to authoritative state
~~~

**Difficulty:** Expiration happens via time, requiring no DB row update. "Issued minus revoked" **will overcount** expired tokens without expiry processing. Grant disable can invalidate thousands of tokens; idempotency, versioned transitions, and reconciliation are needed so they are not subtracted twice.

### 6.5. Inventory metrics should include freshness

Gauges/supporting metrics:

~~~text
oauth_as_active_tokens{issuer_group="primary"}
oauth_as_inventory_last_refresh_timestamp_seconds{issuer_group="primary"}
oauth_as_inventory_reconciliation_errors_total{issuer_group="primary"}
oauth_as_inventory_projection_lag_seconds{issuer_group="primary"}
~~~

Instrumentation must verify timestamps in the metrics registry and UTC semantics; metric names are illustrative only. If the projection updates 5 minutes late, dashboards should display **snapshot staleness**, not claim the token count is "current" down to the second.

### 6.6. Appropriate inventory labels

Use groups with bounded cardinality such as `issuer_group`, `token_type=access`, `region_role=primary`; do not put token IDs, subjects, or raw tenant/client IDs with tens of thousands of values into labels. Do not sum gauges across read replicas holding duplicate data to conclude total token counts.

## 7. Tracking opaque token issuance and commit durability

### 7.1. Separating “HTTP request succeeded” from “token state committed”

An OAuth token issuance operation may consist of:

~~~text
Validate client/grant
  -> Generate high-entropy token bytes
  -> Persist token identity/state
  -> Commit transaction / guarantee durability
  -> Return access token to Client
~~~

If the AS returns the token to the Client **before the store commit is durable**, the Client can call the RS and get `active:false` because the token is not yet found or an AS replica has not yet seen the commit. Test ordering and consistency per AS design.

### 7.2. Counters should follow phases

| Metric/outcome | Meaning | Should not be understood as |
|---|---|---|
| `issuance_attempted` | OAuth token grant request processed. | A new token was committed. |
| `issuance_rejected_client` | Invalid client/grant, request denied. | DB outage. |
| `issuance_persist_failed` | DB write/transaction failed. | User token inactive due to revocation. |
| `issuance_committed` | Token/grant state committed. | Client definitely received the response. |
| `issuance_response_delivered` | HTTP response successfully sent/observed at AS. | RS definitely accepted the token. |
| `issuance_duration_seconds` | Duration of the logical operation. | Only DB write time. |

Do not force "exactly once token issuance" based only on HTTP status: if a Client times out **after commit**, a retry can create another token per grant semantics. Record safe correlation/audit event IDs; do not use raw tokens as primary metric labels.

### 7.3. Testing transaction timeouts and retries

Timeline:

~~~text
T0: AS begins issue Token O.
T1: DB commit succeeds.
T2: Connection closes before AS sends HTTP response.
T3: Client retries token request.
~~~

Verify idempotency/duplicate issuance policy by grant type, rotation rules, and AS implementation. Do not return an uncommitted token; do not assume retrying issuance is **always** safe, especially with authorization code/refresh token rotation.

### 7.4. Metrics that help detect issuance/introspection consistency gaps

- `issuance_committed_total` increases.
- `introspection_inactive_total` increases **immediately after issuance** for test tokens.
- Read-replica lag increases on the introspection lookup path.
- AS cache misses or HMAC key version drift between issuer replicas.
- API Client immediately receives 401 even though the token was just issued.

This may be read-after-write consistency, token identity key version, replication, or a grant registration error; it is not simply that the Client has not logged in.

### 7.5. What to do when token mint rate spikes abnormally?

- Identify the Client/grant class using **authenticated** metadata, not self-asserted values.
- Check Client token acquisition caches, refresh loops, and retry budgets.
- Check AS token lifetime changes causing Clients to request tokens more frequently.
- Check abuse/rate limiting, keyspace growth, and DB write amplification.
- Correlate with legitimate traffic/AS issuance commits; do not use raw `client_id` as a label when cardinality is high.
- Check failed issuance/DB deadlocks: increased traffic may be due to retries when the store struggles to write.

## 8. Monitoring the introspection path reading the token store

### 8.1. The read path has multiple layers

~~~mermaid
flowchart TD
    R["RS POST /introspect"] --> A{"AS caller authenticated and authorized?"}
    A -->|"No"| F["Caller auth error; no token state conclusion"]
    A -->|"Yes"| K{"AS local cache fresh?"}
    K -->|"Yes"| P["Trusted token state snapshot"]
    K -->|"No"| D["Primary or read-replica lookup"]
    D --> P
    P --> S{"Evaluate exp/revoke/grant/client/tenant policy"}
    S -->|"active true"| T["HTTP 200 active=true"]
    S -->|"inactive / not visible"| U["HTTP 200 active=false"]
    D -->|"DB unavailable"| E["Technical error; fail closed"]
~~~

The AS may return `active:false` for non-existent/expired/revoked tokens or tokens outside the caller's permissions. A DB error is not a Boolean inactive result unless the AS has other **authoritative evidence** to confirm it.

### 8.2. One introspection operation does not equal one DB read

Example:

~~~text
1000 HTTP introspection requests
700 AS local cache hits
300 token-store repository lookups
200 valid active responses
750 valid inactive responses
50 technical errors
~~~

Numbers are illustrative only. Because of 700 cache hits, DB reads are 300; because of technical errors, classified outcomes are only 950. Do not compute DB read hit ratio using HTTP active share.

### 8.3. Measure duration at the right places

Should distinguish:

- `as_introspection_http_duration_seconds`: client authentication + lookup + policy + response.
- `token_store_lookup_duration_seconds`: repository operation, excluding HTTP network from RS.
- `db_query_duration_seconds`: actual DB call (if instrumented).
- `connection_acquire_wait_seconds`: time waiting to acquire a connection.
- `as_introspection_queue_wait_seconds`: time waiting in worker/queue during overload.
- `cache_lookup_duration_seconds`: local/Redis cache tier duration.

If API p99 increases, a single combined histogram does not pinpoint the bottleneck. Do not average per-pod p99s instead of aggregating histogram buckets or exact metric distributions.

### 8.4. Query outcome taxonomy

| Query outcome | Token result | Metrics recorded |
|---|---|---|
| Row found, active per AS policy | Active if caller is permitted. | Store lookup found; AS introspection active. |
| Row found, expired/revoked | Inactive. | Store found; state outcome inactive. |
| No row, unknown token | Inactive per AS contract. | Store not_found; AS inactive. |
| Row exists, caller cannot inspect | AS may mask with inactive. | Do not leak row existence via public metrics. |
| DB timeout/connection error | Unknown state. | Store technical error, **not** automatically inactive. |
| Malformed/corrupt record | Unknown/contract failure. | Store data integrity error, fail closed. |
| Replica stale after revoke | May be incorrectly active. | State consistency incident/replication lag. |

### 8.5. Check AS caller authentication before lookup

The introspection endpoint is protected. If an unauthenticated caller can query the store and measure timing/response differences, an attacker can infer token existence. Test:

- Proper RS caller Basic/mTLS/private_key_jwt auth.
- Unauthenticated/unauthorized callers cannot trigger unrestricted token store queries.
- AS responses do not disclose token metadata beyond policy.
- Rate limiting and request body size bounds.
- No tokens/credentials in access logs, APM, or SQL bindings.

### 8.6. Query failure does not mean token inactive

Anti-pattern:

~~~java
// SAI: DB lookup exception bị ngụy trang thành token inactive.
try {
    return tokenRepository.findByFingerprint(fingerprint);
} catch (Exception ex) {
    return IntrospectionResult.inactive();
}
~~~

When the store goes down, every token is reported inactive, causing Client refresh/login storms and losing diagnostic capability. Better: classify **store_unavailable/caller_auth/timeout/malformed**, RS fails closed when lacking fresh cache evidence, and map API errors per contract (e.g., 503); do not fake `active:false`.

## 9. Monitoring revocation, grant disabling, and propagation

### 9.1. A revocation has multiple milestones

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store Primary
    participant E as Event/Replica Channel
    participant RS as Resource Server

    C->>AS: POST /revoke (authorized caller)
    AS->>DB: Transaction revoke token/grant state
    DB-->>AS: Commit acknowledged
    AS-->>C: Revocation response
    AS->>E: Publish state invalidation (if supported)
    E-->>RS: Cache invalidation
    RS->>AS: Fresh introspection on next use
    AS-->>RS: active=false
    RS-->>C: Reject token
~~~

The event channel is optional, not mandated by RFC 7009/7662. The RS may continue using a positive cache until TTL; a successful revoke endpoint call cannot promise zero-delay across every RS if the system lacks an appropriate mechanism.

### 9.2. Revocation metrics by phase

- `revoke_requests_total`: caller requests; **does not** equal unique newly revoked tokens.
- `revoke_committed_total`: successful authoritative state transitions; mind idempotency.
- `revoke_commit_duration_seconds`: DB transaction latency.
- `revoke_outbox_pending`/`event_delivery_lag_seconds`: if a transactional outbox/event bus exists.
- `revoke_invalidation_applied_total`: consumer processed the event, does not itself prove RS denial.
- `revoke_to_last_rs_reject_seconds`: measured end-to-end via synthetic canaries/audits in a privacy-safe channel.
- `revoked_token_rows_retained`: records retained per retention policy, not itself a backlog failure.

### 9.3. Defining the security revocation SLO

~~~text
T0: DB primary commits revoke.
T1: Relevant AS replicas reflect revoked state.
T2: RS cache invalidation completed or entries expired.
T3: Last relevant RS stops accepting test token.

revocation_latency = T3 - T0
~~~

Measure the **worst-case relevant regions/RSs**, not just "first reject." Test tokens that do not access sensitive production data and controlled audit events may be used. Do not create public metric labels by raw token/fingerprint.

### 9.4. State change event ordering/race

A dangerous race:

~~~text
T0:  AS replica/RS begins reading active Token O.
T1:  Revoke commits, invalidation event emitted.
T2:  RS or AS cache entry for Token O deleted.
T3:  Old active read response arrives and repopulates cache.
~~~

Use state versions, epoch/generation fencing, atomic compare-and-set/invalidation semantics, or AS authoritative revisions per architecture. Test duplicate/out-of-order/delayed/lost events and late responses. **An increasing `event_applied` metric does not prove stale cache entries cannot return.**

### 9.5. Grant/session/client disable

Disabling a Client or revoking a grant can affect **many access tokens**. If the store only updates the grant row without modifying each token row, the token inventory projection must account for grant state; cache invalidation and metrics must not assume the number of revoke events equals the number of invalidated tokens.

Test:

- Disable Client → tokens belonging to that Client are no longer authorized within SLO.
- Revoke refresh family → descendants per AS policy, do not assume automatically.
- Suspend tenant → tenant-bound tokens are rejected per policy.
- Delete user/session → token state visibility per grant contract.
- Rolling policy version → caches do not use cached allows from the wrong version.

## 10. Expiration, cleanup, and retention: metrics easily misinterpreted

### 10.1. Expired does not mean the record is deleted immediately

A token expired at 08:00 may be kept for 15 days for audit, security analytics, or legal retention. To monitor accurately:

- **expired logical state** is derived from `now >= expires_at`.
- **eligible_for_cleanup** depends on the retention cutoff.
- **cleanup backlog** includes only rows **already eligible for deletion but not yet deleted**.
- **retained expired rows** may be completely valid under retention.
- **active inventory** excludes expired tokens even if the DB row still exists.

### 10.2. Illustrative SQL cleanup in small batches

~~~sql
-- CHỈ MINH HỌA; dùng cutoff retention của AS.
-- PostgreSQL dialect, LIMIT nằm trong CTE chứ không trực tiếp DELETE.
WITH candidates AS (
    SELECT id
    FROM oauth_access_token_state
    WHERE expires_at < :retention_cutoff
    ORDER BY expires_at, id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM oauth_access_token_state t
USING candidates c
WHERE t.id = c.id;
~~~

**Warning:** This SQL only looks at `expires_at` and does not handle grant references, audit holds, soft deletes, or token rows with different legal retention. Production cleanup needs safety predicates, foreign key/archival workflows, and transaction budgets. Do not run automated deletions in a user's environment based on an educational snippet.

### 10.3. Monitoring the cleanup job

| Metric | Meaning |
|---|---|
| `cleanup_job_runs_total{outcome=...}` | Success/failure per run. |
| `cleanup_deleted_rows_total` | Number of physical rows deleted. |
| `cleanup_duration_seconds` | Duration of each batch/job. |
| `cleanup_oldest_eligible_age_seconds` | Oldest eligible backlog record. |
| `cleanup_eligible_rows_estimate` | Estimate of current backlog; includes freshness. |
| `cleanup_lock_wait_seconds` | Job blocked due to locks. |
| `cleanup_errors_total{class=...}` | Timeout, deadlock, storage quota, permission. |
| `cleanup_last_success_timestamp_seconds` | Timestamp of most recent successful job. |

An increasing `deleted_rows_total` does not mean revocation succeeded; cleanup is a physical retention operation **after** tokens are no longer permitted by the active predicate.

### 10.4. Batch size is a trade-off

- Batch too large: long locks, increased WAL/replication, DB I/O spikes, expensive transaction rollbacks.
- Batch too small: many round trips, prolonged job, growing backlog.
- Set batch size and schedule per DB capacity/SLO, measurements, and partition design.
- Monitor AS introspection p95/p99 during cleanup; if latency rises, reduce concurrency/batch.
- Using `SKIP LOCKED` requires understanding starvation/races and needing reconciliation; do not assume it guarantees every eligible row is deleted in exact order.

### 10.5. Partition TTL and dropping partitions

Partitioning by `expires_at` or lifecycle bucket can reduce delete cost, but only drop a partition when **all rows are past retention**, no audit/legal holds or active records remain, and indexes/FKs/data lineage permit. Dropping partitions does not solve revocation propagation; backup/restore retention must also be managed.

### 10.6. Test that cleanup does not make active tokens disappear

An important regression test: token O has a future `expires_at`; the retention job must **not** delete it when changing timezones/cutoffs. If a token row is mistakenly deleted, the AS may return `active:false` for a freshly issued token. Test boundaries, daylight saving, time units, negative durations, and cutoff inclusivity.

## 11. Indexes, partitions, and query plans: finding the real bottleneck

### 11.1. Exact-token lookup query path

Opaque tokens typically have an access pattern of **lookup by full token fingerprint**:

~~~sql
-- PostgreSQL illustration; use test fingerprint only.
SELECT id, issuer_id, grant_ref, client_ref, tenant_ref,
       audience_ref, issued_at, expires_at, revoked_at,
       state_version
FROM oauth_access_token_state
WHERE token_fingerprint = :trusted_hmac_fingerprint;
~~~

The AS then evaluates expiry, revoke, and grant/client/tenant policy. Do not look up by raw token prefix, subject, or Client ID to authenticate a bearer request.

### 11.2. EXPLAIN ANALYZE must be used under control

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, expires_at, revoked_at
FROM oauth_access_token_state
WHERE token_fingerprint = :trusted_hmac_fingerprint;
~~~

`EXPLAIN ANALYZE` executes the query. Run on staging with synthetic data or follow DB change-control in production; do not paste real tokens/fingerprints into the SQL console, logs, or monitoring URLs.

### 11.3. Signs of slow lookup queries

- Unexpected sequential scan on a table with many token records.
- Missing index or index bloated by writes/deletes.
- Stale planner statistics, skewed token data distribution.
- Physical I/O, page cache misses, CPU saturation.
- Connection pool acquire wait or transaction lock wait.
- Read replica in a distant region, lag and network RTT.
- Join on grant/client/tenant state missing an index.
- Cost of HMAC calculation or serialization/JSON mapping outside the DB.

Separate HTTP introspection time, repository lookup, DB query, and pool wait to identify the bottleneck.

### 11.4. Too many indexes also hurt

Every token insert, revoke update, and retention delete can create write amplification on indexes/WAL/compaction. Monitor:

~~~text
token inserts/sec and updates/sec
index bytes / table bytes
WAL bytes/sec and replica apply lag
db write commit p95/p99
MVCC dead tuples and autovacuum lag
lock wait and deadlocks
~~~

In PostgreSQL, DELETE does not guarantee returning physical disk space immediately; vacuum/partition/maintenance per workload is needed. Do not create indexes for every dashboard filter if real queries do not need them.

### 11.5. Partition strategy must respect token lookup

Partitioning by expiration month can help cleanup, but a query filtering only by `token_fingerprint` may have to scan multiple partitions without a partition key to prune. Benchmark partitions scanned, cross-partition uniqueness, index maintenance, revoke-by-grant lookup, and migration locks.

Do not assume partitioning improves both token introspection and retention; the **query access pattern** decides.

### 11.6. Schema migration is a source of auth outages

A migration can:

- Drop a unique index, slowing token lookup.
- Convert `expires_at` to a different unit.
- Change token fingerprint derivation/key version.
- Change grant/tenant joins, making the active predicate wrong.
- Hold a schema lock for a long time during peak AS traffic.
- Cause AS V1/V2 pods to read wrong metadata.

Use expand–migrate–contract, canary AS introspection tests, versioned schemas, and a rollback plan. Do not "temporarily open permissions" when a migration makes the AS unreachable.

## 12. Capacity planning: row count differs from active tokens

### 12.1. Input variables

- `r_issue`: new token records per second.
- `TTL_token`: access token lifetime.
- `R_retention`: retention time for records after expiry/revoke.
- `b_row`: row/metadata footprint.
- `b_index`: index footprint per row.
- `replica_factor`: number of physical replicas.
- `write_amplification`: WAL/compaction/update overhead.
- `peak_factor`: max issuance rate / average.
- `r_cleanup`: eligible records deleted per second.

### 12.2. Steady-state estimation

~~~text
N_rows_approx =
    average_tokens_issued_per_second
    * average_record_residence_seconds

N_active_approx =
    average_tokens_issued_per_second
    * average_active_lifetime_seconds
~~~

This is only an approximation, not an exact count: early revocation, disabled grants, retention rules, skewed traffic, and duplicate issuance all alter the result.

### 12.3. Numerical example

~~~text
Token issue rate:               100 records / second
Token lifetime:                 10 minutes (600 seconds)
Retention after expiry:         7 days (604,800 seconds)
Approx row residence:           605,400 seconds
Approx retained rows:           60,540,000
Approx active (before revoke):  60,000
Approx row + index overhead:    600 bytes/record
Logical data + index size:      36.3 GB
~~~

36.3 GB does not yet include WAL, backups, replication, bloat, encryption/compression, or headroom. Active count may be lower than 60,000 due to revocations/grant disables; stored rows may be higher than 60.54 million due to cleanup backlog.

### 12.4. Cleanup throughput must keep up with issuance

Assumption:

~~~text
New token records: 100 / second
Eligible cleanup:    70 / second
Net backlog:         30 / second
Per day growth:      30 * 86,400 = 2,592,000 rows
~~~

Monitor backlog slope, oldest eligible age, days-to-full, query latency, and cleanup rate instead of just looking at disk percentage.

### 12.5. Capacity dashboards should include

- Free disk/headroom, logical rows, index bytes, bloat.
- Peak issue and revoke writes/second.
- Cleanup eligible backlog/count and oldest age.
- IOPS/CPU/connection pool utilization.
- WAL bytes/sec, apply lag, replica storage.
- Read/write p95/p99, deadlocks/lock wait.
- Backup size/duration, restore RTO and RPO.
- Days-to-capacity-estimated based on growth slope.

Do not use a fixed threshold like "80% disk" or "7-day retention" for every AS; risk profile and growth rate decide.

### 12.6. Retention changes require approval

Reducing retention can delete audit evidence; increasing retention grows indexes/storage/backups. Consider legal holds, privacy deletion, breach investigation, AS revoke records, backup TTL, and storage capacity. Do not delete active token rows just to address a full disk.

## 13. DB connection pool, transactions, and lock contention

### 13.1. Pool saturation

Low DB CPU **does not mean** AS queries are not slow: threads may be waiting for connections. Monitor:

~~~text
pool_active_connections
pool_idle_connections
pool_pending_requests
pool_connection_acquire_timeout_total
pool_connection_create_failures
db_max_connections
~~~

Metric names depend on HikariCP/JDBC/DB exporter; do not assume all names above are available.

### 13.2. Connection budget across total AS pods

~~~text
20 AS pods * 30 maximum connections/pod = 600 max connections
Database total connection budget = 400
Result: configuration may cause connection exhaustion
~~~

Must also account for cleanup jobs, migrations, admin tools, and headroom; an oversized pool can worsen DB lock/CPU contention.

### 13.3. Revoke transaction boundaries

- Revoke update succeeds yet the outbox/audit event is not recorded.
- Event published before DB commit and a read replica still shows active.
- DB revoke commit succeeds yet HTTP response times out, caller retries.
- Grant state disabled yet token lookup does not join/read grant state.
- Cleanup holds locks, slowing down revocations.

Use transactional outbox/CDC or another approved consistency design; event consumers must be idempotent and understand state versions. Do not promise exactly-once delivery solely from the message bus.

### 13.4. Deadlocks and retries

Measure DB deadlocks/sec, retries per transaction, aborted logical operations, lock wait p95/p99, unique key conflicts, and cleanup contention. Only retry transient errors with bounded budgets and idempotency; token issuance/refresh rotation must not be replayed arbitrarily and issue multiple tokens.

### 13.5. Cleanup affecting introspection latency

~~~text
Normal introspection p95:       35ms (illustration)
Cleanup batch holds DB resources
Introspection p95:              700ms
RS client read timeout:         500ms
RS sees dependency error, not valid inactive result
~~~

Solutions may include smaller batches, throttling, partition maintenance, separate workload resources, and query tuning, rather than catching timeouts and setting `active:false`.

### 13.6. Transaction isolation does not replace multi-region consistency

A read transaction on an old replica/snapshot can still see a token as active after revocation. Isolation level within one DB instance does not automatically create consistency across caches, replicas, or RSs. Test read-after-revoke visibility and eventual lag per the AS threat model.
## 14. Replication, read replicas, and multi-region consistency

### 14.1. A healthy replica can return stale token state

Suppose there is a Primary P and Read Replica R:

~~~text
T0: Token O active on P and R.
T1: Revoke O commits on Primary P.
T2: Replica R is 5 seconds behind, still shows active.
T3: AS introspection routed to R -> active=true (stale).
T4: Replica R applies revoke state.
~~~

The read replica still returns HTTP 200, the DB is still up, yet **token-state correctness** is affected. Therefore, health checks and replication lag metrics must be supplemented with **end-to-end revoke propagation tests**.

### 14.2. Sequential sources of delay

- Primary WAL/log shipping delay.
- Replica apply/replay delay.
- WAN partition or cross-region RTT.
- AS local token-state cache TTL.
- Grant/session state replication delay.
- Revocation outbox/message bus backlog.
- RS positive introspection cache TTL.
- In-flight introspection responses arriving after invalidation.
- Clock skew making expiry predicates differ.

Do not take "AS up 99.99%" to infer "revoke always takes effect under 1 second."

### 14.3. Replication metrics require understanding vendor semantics

| Metric | Meaning | Cannot infer |
|---|---|---|
| Primary-to-replica apply lag | Delay for token writes/revokes to appear at replica. | RS cache is already invalidated. |
| Pending WAL/log bytes | Data waiting for shipping/apply. | Exact auth delay in seconds without a rate. |
| Read-after-write miss count | Newly issued token not yet seen on replica read. | All AS tokens are inactive. |
| Revoke-state stale read count (canary) | Replica/AS returns active for revoked token. | Number of leaked user tokens without audit reconciliation. |
| Event propagation lag | Outbox/consumer queue slow. | In-flight responses will not repopulate. |
| RS revocation detection latency | AS revoke commit→last RS reject. | Whether cause is DB or cache without supporting spans. |

### 14.4. Primary reads, quorum, and bounded staleness

An AS may use primary/strong reads for sensitive lookups, or bounded-staleness replicas with different policies/invalidation. Trade-offs include latency, throughput, availability, and revoke SLO. Only state "security requirement met" after measuring **end-to-end** under real traffic and topology, not just looking at a replication dashboard.

### 14.5. Mandatory failover tests

1. Promote replica right after primary commits revoke O.
2. Introspect O via the AS in the new region.
3. Do not allow the AS to return stale active beyond the approved SLO.
4. Verify newly issued tokens can be looked up (read-after-write).
5. Verify HMAC key versions/issuer registration/tenant policies are synchronized.
6. Verify GRANT/Client disabled states accompanying token records.
7. Verify cached active responses from the old region are not used past invalidation fences.
8. Verify counts of AS 5xx/timeouts and RS failing closed when state is unverifiable.
9. Measure actual RPO/RTO and compare against security/operational obligations.
10. Check regional dashboards, not just global averages.

### 14.6. Replication health does not replace audit correctness

If the AS has eventual consistency, document the window during which a newly issued/revoked token may not yet be visible on replicas. A successful issuance followed immediately by `active:false` on introspection may be **read lag**, while a revoked token remaining active can be a serious **security issue**. Test both directions separately.

## 15. How does the RS introspection cache affect store metrics?

### 15.1. API request count differs from DB read count

~~~text
10,000 protected RS requests
  1,500 RS cache misses
  1,500 AS introspection HTTP operations
    900 AS local cache hits
    600 token-store DB reads
~~~

These are illustrative numbers: they do not mean the AS only has 600 tokens or 900 active tokens. Correlate across **four stages** rather than adding blindly.

### 15.2. AS cache and RS cache are two separate TTL loops

- RS cache holds RFC 7662 results, so its TTL must not exceed token exp/freshness policy.
- AS local cache can hold verified token state, so it must invalidate on revoke or bound TTL.
- Read replicas can lag, causing the AS cache to hold old state even when a query was just executed.
- Token expiration per UTC is an absolute bound, never extended by cache hits.
- L1→L2/L2→L1 promotion must not reset absolute freshness if policy uses fixed TTL.

### 15.3. Negative caching can lower inactive metrics

An inactive token sent by a Client 100 times may only cause the AS to return `active:false` once if the RS negative-caches briefly. Changing the negative TTL can raise/lower AS inactive counts even when invalid API requests stay unchanged.

### 15.4. AS outage and still-fresh caches

| State | Appropriate handling | What not to do |
|---|---|---|
| RS cache miss, AS store down | Unverifiable; fail closed, dependency error per API contract. | Skip Bearer check. |
| RS cache hit positive within TTL/exp | May continue per approved policy; still check audience/scope/tenant/object. | Authorize every route. |
| RS cache expired, AS unavailable | Fail closed. | Infinite stale-if-error. |
| Trusted AS response active:false | Deny; may negative-cache with short TTL. | Treat as AS outage. |
| AS caller HTTP 401/DB timeout | Dependency/config error. | Cache as inactive token. |
| Request completely lacks Bearer | Protected API returns local 401 Bearer challenge. | Introspect empty token or use last principal. |

### 15.5. Must correlate AS and RS metrics

A shared dashboard includes:

- RS API demand/Bearer presence/403/401 counts.
- RS cache lookup hit/miss/expired/bypass.
- AS introspection active/inactive/caller/technical errors.
- AS token-store read/write p95/p99 and DB pool.
- Primary/replica lag, active inventory, cleanup backlog.
- Revoke commits, event propagation, and RS last-reject SLO.
- Client token acquisition/refresh rates by low-cardinality grant classes.

If AS DB read counts stay flat while RS requests increase, caches may be working well. If DB reads increase while traffic stays flat, check cache eviction, TTLs, key versions, and AS cache configuration.

## 16. Reliability: classifying store errors before returning HTTP

### 16.1. Not every error means an inactive token

| Issue | Does AS know token state yet? | Logical outcome |
|---|---|---|
| Store returns row and token valid | Yes. | AS active:true if caller has permission. |
| Store returns revoked/expired row | Yes. | AS active:false. |
| Store confirms no token | Yes per consistent lookup policy. | AS active:false. |
| Store timeout | No. | Technical dependency error. |
| DB pool exhausted | No. | Technical dependency error. |
| Read replica lag makes state uncertain | Not trustworthy enough. | Fail closed or read stronger source per policy. |
| Token row corrupt/serialization failure | No. | Data integrity error; do not fake inactive. |
| Wrong RS caller Basic secret | Caller not authorized. | AS HTTP 401 caller, no need to query token yet. |
| AS local cache stale | Stale evidence. | Correctness risk; invalidate/revalidate. |

RFC 7662 can return HTTP 200 `active:false` when a token does not exist, is expired, is revoked, or the caller is not permitted to introspect it. That is **different** from the DB being unavailable: inability to know token state does not turn into `active:false` with evidence.

### 16.2. Fail closed does not mean using code 401 for everything

Client→RS HTTP 401 `invalid_token` is appropriate when a token has been verified inactive/invalid; AS introspection HTTP 401 may be due to wrong RS caller credentials. When the RS has a token but AS/DB times out, it should **not create an authenticated principal**. The HTTP returned to the Client may be 503 per dependency error contract and tested exception mapping; Spring Security does not automatically guarantee a custom exception always becomes 503.

### 16.3. Circuit breakers must rely on technical errors

An AS token-store client breaker may count timeouts, connection failures, DB 5xx/transient overload; do not count valid `active:false` responses as dependency errors. If an attacker sends many random tokens and the AS returns inactive, counting inactive as a technical breaker error can cause a DoS.

### 16.4. Must protect against retry storms

If the RS retries AS introspection 3 times, the AS retries the DB 3 times, and the DB client retries connections 3 times, a single request can trigger an explosion of attempts. Design:

- Single or few retry owners, shared budget.
- Overall deadlines.
- Concurrency limits/bulkheads.
- Bounded backoff and jitter for the right error class.
- Single-flight by token + trusted issuer/caller context if cached.
- Cache TTL not exceeding exp/revocation bounds.
- Metrics separating logical operations and physical attempts.

### 16.5. Priority order during an AS store outage

1. Keep authentication/authz gates up and **do not fail open**.
2. Reduce retry amplification, protect DB/AS pools.
3. Check active connections, pending requests, deadlocks, IO, and recent deploys/migrations.
4. Check DB primary/replica failover and token state consistency.
5. May use RS fresh cache within approved TTL, do not use stale beyond bound.
6. Canaries verify valid/expired/revoked/wrong audience behavior.
7. Only restore full traffic when AS/store and revoke SLOs are met; monitor recovery stampede.

## 17. Security and privacy of token store observability

### 17.1. Opaque tokens are replayable Bearer credentials

Not being able to read claims from an opaque token does not make it "harmless." If stolen, the token can be used to call matching Resource Servers while still active, unless sender constraints like DPoP/mTLS are effectively enforced.

### 17.2. Commonly overlooked leak sources

- Plaintext tokens written to DB rows, query bindings, and slow SQL logs.
- ORM debug logs recording raw Authorization headers or token fingerprints.
- APM traces capturing HTTP POST form `token=...` to RFC 7662.
- Heap dumps, crash diagnostics, request/response archives.
- Redis/cache snapshots and backup exports.
- Metric labels by token hash, subject, tenant ID.
- Audit event payloads containing Client secrets/refresh tokens.
- Alert webhooks/SRE tickets pasting raw tokens for investigation.
- Shared dashboards displaying token identities/PII to groups that do not need them.

### 17.3. Layered protection

| Layer | Suggested protection |
|---|---|
| Token generation | High-entropy CSPRNG, sufficient length per threat model. |
| Lookup key | HMAC/full-token fingerprint with protected key and namespace. |
| Database | Least-privilege roles, ACLs, encryption at rest/in transit, access audits. |
| Backup | Encrypted, access-controlled, retention/deletion policy. |
| Metrics | Low-cardinality allowlist labels, no tokens/PII. |
| Tracing | Header/body capture redaction at source, supplementary collector policy. |
| Secrets | KMS/secret manager, key rotation, separate RS caller auth creds. |
| Admin operations | Dual approval/change log for bulk revoke/export/cleanup. |
| Availability | Rate limiting, bounded queries, connection pooling, safe failover. |

### 17.4. HMAC key rotation and store lookups

If fingerprints are computed from HMAC key version N, rotating to N+1 requires a controlled strategy: dual lookup across bounded versions, re-key migration, or version encoded in the token handle/profile if designed. Do not swap keys abruptly and turn all active tokens into "not found." Do not expose HMAC key versions/secrets on public metrics if sensitive; use only reviewed low-cardinality deployment/config aliases.

### 17.5. Do not use token fingerprints as Prometheus labels

Even though a fingerprint is not the plaintext token, it can still be a stable identifier linking users/requests and increases series cardinality when Clients send many tokens. When investigating a specific token, use restricted security audit logs with protected correlation identifiers, not token fingerprints in public metrics.

### 17.6. Ensure DB read audits do not create a token oracle

If a user has permission to view metrics split by `not_found`/`found` and token prefix/tenant, an attacker can infer existence via combined side channels. Aggregate outcomes by AS cluster/route template, limiting sensitive breakdowns. The AS introspection response must also apply RFC 7662 caller authorization/privacy policy.

## 18. Spring Boot, Micrometer, and PostgreSQL: measuring without leaking tokens

### 18.1. Instrument at the repository boundary

If the AS is written in Spring Boot/JDBC, you can wrap the repository:

~~~java
package example.auth.metrics;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;

public final class TokenStoreMetrics {
    private final MeterRegistry metrics;

    public TokenStoreMetrics(MeterRegistry metrics) {
        this.metrics = Objects.requireNonNull(metrics);
    }

    public <T> Optional<T> measureLookup(
            Supplier<Optional<T>> readAction) {
        Timer.Sample timer = Timer.start(metrics);
        String outcome = "technical_error";

        try {
            Optional<T> result = readAction.get();
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } finally {
            metrics.counter("oauth.as.token.store.lookups",
                    "outcome", outcome).increment();

            timer.stop(Timer.builder("oauth.as.token.store.lookup.duration")
                    .tag("outcome", outcome)
                    .register(metrics));
        }
    }
}
~~~

This illustrates **repository lookup metrics**, **not** the exact RFC 7662 active metric. Row found still requires checking exp/revoke/grant/caller; row not found usually leads to inactive yet may be the result of caller-specific visibility logic or wrong fingerprint key version.

**Note:** This snippet classifies any exception as `technical_error` and rethrows the exception as-is; production needs to classify timeout/constraint/connection errors per a bounded taxonomy at the layer with evidence, without logging token fingerprints or SQL bindings.

### 18.2. Do not instrument `active` by measuring `Optional.isPresent()`

Anti-pattern:

~~~java
boolean active = tokenRepository.findByFingerprint(key).isPresent();
metrics.counter("oauth.as.introspection.results",
        "result", active ? "active" : "inactive").increment();
~~~

An existing record whose token is expired/revoked/grant-disabled will be wrongly counted as active. The RFC 7662 `active:true/false` metric must be emitted **after the AS evaluates the active predicate and caller visibility**, not immediately after the DB read.

### 18.3. Metrics in the HTTP introspection handler

Pseudocode:

~~~text
authenticateIntrospectionCaller()
validateFormRequestAndTokenInput()

state = readAuthoritativeTokenState()
result = evaluateTokenStateForCaller(state, now, policy)

if result is valid Boolean active=true:
    increment introspection_results{result="active"}
elif result is valid Boolean active=false:
    increment introspection_results{result="inactive"}
else:
    increment introspection_errors{error_class=boundedEnum}

return RFC7662 response or appropriate HTTP error
~~~

Count **one final outcome per logical operation**; if the HTTP client retries or the handler coalesces, instruments for attempts and operations must have distinct names.

### 18.4. Where do PostgreSQL metrics come from?

- Managed DB/Prometheus postgres exporter for connections, WAL, locks, deadlocks, table/index sizes, replication lag.
- AS application Micrometer for repository-specific token lookups, transaction durations, cache hit/miss, and policy outcomes.
- Spring Boot Actuator can export HikariCP/HTTP/JVM metrics depending on dependencies/config; do not assume database table metrics are built in.
- Collector/OTel can join redacted traces to diagnose per-stage latency.
- Inventory gauges can come from an AS materialized state projection instead of running `COUNT(*)` on every scrape.

### 18.5. Application metric labels should be bounded

Example:

~~~text
oauth_as_token_store_reads_total{
  as_cluster="auth-prod",
  operation="lookup",
  outcome="found"
}

oauth_as_token_store_writes_total{
  as_cluster="auth-prod",
  operation="revoke",
  outcome="committed"
}
~~~

Do not use `token`, `token_hash`, `client_secret`, `sub`, email, raw tenant ID, or full SQL queries as labels. Examples are custom names; Micrometer exporters may normalize names/suffixes differently depending on the registry. Test the actual scrape endpoint.

## 19. PromQL for the token store: reading the right numbers and denominators

The following metric names are **custom instrumentation examples**. Before copying PromQL, verify the names exported by Micrometer/PostgreSQL exporter, `_total`/`_seconds` suffixes, histogram buckets, and actual labels in TSDB.

### 19.1. Token issuance throughput

~~~promql
sum by (as_cluster) (
  rate(oauth_as_token_issuance_total{outcome="committed"}[5m])
)
~~~

This is **token issuance commits/second**, not currently live unique active tokens. Distinguish `committed` from HTTP token endpoint requests and Client retries, because a request timing out after commit can cause the Client to retry per policy.

### 19.2. Store read rate and errors

~~~promql
sum by (as_cluster, operation) (
  rate(oauth_as_token_store_reads_total[5m])
)
~~~

If the metric has `outcome="found"|"not_found"|"technical_error"`, you can compute the error ratio in the same unit of **logical repository reads**:

~~~promql
sum by (as_cluster) (
  rate(oauth_as_token_store_reads_total{outcome="technical_error"}[5m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_as_token_store_reads_total[5m])
  ),
  0.000001
)
~~~

Do not mix failed **SQL attempts** with successful **logical operations** in the same denominator. If retried repository queries are counted multiple times, the metric name must reflect attempts or create a separate operation-level counter.

### 19.3. P95 token lookup latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth_as_token_store_read_duration_seconds_bucket[5m])
  )
)
~~~

If histograms are recorded per operation, p95 reflects the repository call; if measuring physical DB query attempts, it will differ. Native histograms require a different query. Do not average per-pod p95s.

### 19.4. Active share of introspection results

~~~promql
sum by (as_cluster) (
  rate(oauth_as_introspection_results_total{result="active"}[5m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_as_introspection_results_total{result=~"active|inactive"}[5m])
  ),
  0.000001
)
~~~

Only consider valid Boolean-classified RFC 7662 responses. When the denominator is small, charts need **No data/Insufficient samples**; do not automatically assume 0% means an AS outage. Cache TTL changes introduce selection bias.

### 19.5. Technical introspection errors

~~~promql
sum by (as_cluster, error_class) (
  rate(oauth_as_introspection_errors_total[5m])
)
~~~

An AS DB outage can cause `error_class="store_unavailable"` to rise while inactive results stay flat. AS caller 401 authentication failures must also have their own class.

### 19.6. Cleanup backlog and oldest age

~~~promql
max by (as_cluster) (
  oauth_as_token_expiry_cleanup_backlog
)
~~~

~~~promql
max by (as_cluster) (
  oauth_as_token_cleanup_oldest_age_seconds
)
~~~

Both are **gauges**; do not use `rate()` on instantaneous backlog record counts when only current state is needed. `deriv()`/`delta()` can be used in trend analysis suitable for scrape quality; do not treat backlog=0 when the collector has lost data.

### 19.7. Connection pool pending

If the application exports a custom gauge:

~~~promql
sum by (as_cluster) (
  oauth_as_token_store_pool_pending
)
~~~

In practice, HikariCP may export a different name such as `hikaricp_connections_pending`; verify the exporter and label mapping. Prolonged elevated pending alongside rising AS introspection latency can indicate pool saturation even when DB CPU is low.

### 19.8. Replica lag and write commit duration

~~~promql
max by (as_cluster, replica_role) (
  oauth_as_token_store_replication_lag_seconds
)
~~~

The lag gauge needs a clear time source/reference; do not interpret "0" when a replica is disconnected and the exporter is stale. Monitor scrape health and last update.

### 19.9. Days-to-capacity approximation

An operational estimate can be based on disk bytes and growth rate (units must be consistent):

~~~text
days_to_full =
    free_bytes /
    max(positive_growth_bytes_per_day, minimum_stable_growth)
~~~

Do not build alerts from a short query when writes/vacuum/partition drops create sawtooth patterns. Use a sufficiently long window, peak factors, and safety headroom, and check backups/WAL separately.

### 19.10. Counter resets and failover

Prometheus counters can reset when AS pods restart. Use `rate`/`increase`, not arbitrary start/end raw counter subtraction. When the active AS region switches, group dashboards by **trusted AS cluster/role** to avoid double-counting multiple replicas. Do not use an untrusted issuer URI from the Client as a label.

## 20. Token store dashboards for SRE/Identity/Security

### 20.1. Recommended layout

| Section | Panels | Question |
|---|---|---|
| **OAuth demand** | Issuance attempts/commits, introspection requests, revokes. | What traffic is causing load? |
| **Token-state correctness** | Active/inactive responses, malformed/caller errors, AS inventory age. | Is the AS verifying state accurately? |
| **Repository reads/writes** | Query rates, p95/p99, errors, timeouts, write commits. | Can the store handle the traffic? |
| **Database pool** | Active/pending connections, acquire waits, deadlocks. | Are threads waiting on the DB? |
| **Storage health** | Disk, row count, index sizes, bloat, WAL/compaction. | Is growth exceeding capacity? |
| **Cleanup/retention** | Eligible backlog, oldest age, rows deleted/sec, job failures. | Is retention being enforced? |
| **Consistency** | Replica lag, failover, stale-read canaries, AS cache freshness. | Is token state consistent? |
| **Revocation** | Commits, event backlog, propagation p95/p99/max. | Are revoked tokens rejected by RS within SLO? |
| **RS integration** | RS cache hit/miss/AS dependency errors, authorization denials. | Is the RS using stale metadata? |
| **Telemetry** | Scrape up, dropped samples, series cardinality, export lag. | Is the dashboard trustworthy? |

### 20.2. Three layers to place side by side

~~~text
Traffic demand:
    Client token issuance, RS bearer requests, AS introspection calls

AS/store performance:
    DB read/write latency, connections, rows, cleanup, replica lag

Security outcomes:
    AS active/inactive, revoke freshness, RS authz denies, fail-closed tests
~~~

A spike in AS DB reads may come from RS cache eviction, not an attack on the AS. A spike in AS inactive may come from Clients retrying expired tokens, not a token store outage. Placing all three layers on one dashboard reduces misdiagnosis.

### 20.3. Deploy/config annotations

- AS code/repository schema migrations.
- Index changes, partition maintenance, vacuum/compaction tuning.
- Positive/negative cache TTL, HMAC key version changes.
- DB primary failover and read replica topology changes.
- OAuth Client SDK/token acquisition releases.
- RS introspection caller/secret/cert rotations.
- Token lifetime, retention, and grant policy changes.
- Cleanup job batch size/schedule changes.
- AS/RS region expansion and message bus reconfiguration.

### 20.4. “Active tokens” dashboard must clearly state units

Should display:

~~~text
AS active token inventory: 60,000 tokens
  snapshot refreshed: 12s ago
  includes: access-token records only
  excludes: expired/revoked/grant-disabled under configured model

AS active introspection results: 12,000 operations / 5 min
  includes: valid RFC7662 active=true outcomes only
  excludes: RS cache hits and technical errors
~~~

These two lines **must not be compared directly** or added together. Inventory can change due to issuance/revocation/expiry without generating introspection requests.

### 20.5. Dashboards for investigating specific tenants

If there are tens of thousands of tenants, **do not** attach raw tenant IDs to every Prometheus series. Use low-cardinality tier/region/issuer groups, and restricted audit logs/queries with ACLs on tenant ID when drill-down is needed. Query logs must redact tokens and enforce investigator access permissions.

## 21. Alerting, error budgets, and SLOs

### 21.1. Security invariants more important than uptime

| SLO / invariant | How to measure | On violation |
|---|---|---|
| Store lookup availability | % store operations completed within deadline. | Protect fail-closed, investigate DB/pool. |
| Introspection correctness | Do not return active:true for expired/revoked/wrong-caller tokens within approved consistency policy. | Security escalation. |
| Issuance durability | Committed token state is introspectable per read-after-write contract. | Investigate primary/replica lag and transactions. |
| Revocation freshness | Commit revoke→last relevant RS reject. | Incident per data sensitivity if over bound. |
| Cleanup retention | Eligible backlog oldest age within SLO. | Data/storage operations alert. |
| DB capacity headroom | Days-to-full per forecast. | Scaling/retention/partition plan. |
| Restore readiness | Backup recoverable within RTO/RPO. | DR escalation. |
| Observability freshness | Scrapes/reconciliation updated within SLA. | Do not treat no data as healthy. |

### 21.2. Technical store error ratio

If every read operation emits exactly one final outcome:

~~~promql
sum by (as_cluster) (
  rate(oauth_as_token_store_reads_total{outcome="technical_error"}[10m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_as_token_store_reads_total[10m])
  ), 0.000001
)
~~~

Include a minimum volume and `for` duration. A threshold like 1%/10 minutes is illustrative only, not an RFC value or default SLO.

### 21.3. Pool pending spike

A sustained high pending-connection gauge can warn before HTTP 503s. Alerts should correlate with connection acquire timeout counts, introspection latency, and DB max connections. Do not blindly increase pool size when the DB is already overloaded; the sum across all AS pods can exceed the DB budget.

### 21.4. Cleanup oldest age exceeds retention SLO

Suppose policy requires eligible rows to be cleaned up within 24 hours. Alert if oldest eligible age exceeds the budget **and** the last successful job is too old. However, rows on legal hold or retained-by-policy must **not be counted as eligible**, avoiding alerts that push for wrongful data deletion.

### 21.5. Issuance commit failure

If the AS starts returning `invalid_grant` for all issuances due to DB commit timeouts, distinguish:

- Legitimate `invalid_grant` due to reused/expired OAuth authorization codes.
- DB `persist_failed/timeout` technical failures.
- Rate-limit overload or Client secret rotation.
- Refresh token family reuse detection policy.

Do not mix "Client grant denied" and "AS storage failure" in one generic failure counter.

### 21.6. Revoke SLO violation

Alert based on synthetic canaries/audits measuring from commit to **last relevant RS reject**. If event bus lag or replica lag is high yet RSs already reject the token via fresh introspection, that is a risk signal; actual security effect still must be measured. Do not put token IDs into public histogram labels.

### 21.7. Stale inventory gauge

If the AS active token inventory gauge has not refreshed in 10 minutes, report **stale inventory** rather than suddenly reporting zero active tokens. Use last-refresh timestamp and collector health; if the projection fails/reconcile mismatches, do not present old numbers as real-time.

### 21.8. No-data vs zero errors

An error count=0 chart may happen because:

- The system is idle.
- AS caches reduce DB calls.
- Metrics exporter/collector is dead.
- Query label rename/new deployment.
- AS region failed over to an unscraped cluster.

Monitor endpoint health, ingestion lag, sample volume, and expected traffic correlation; do not use a metric with no samples as proof the system is healthy.

## 22. Backup, restore, and disaster recovery for the token store

### 22.1. Restoring a DB can “resurrect” revoked tokens

A scenario:

~~~text
T0: Backup captures Token O as active.
T1: AS commits revoke Token O.
T2: Primary DB corrupted.
T3: Restore from backup at T0 without replay revoke log.
T4: AS introspects Token O -> active again.
~~~

This is a very serious **security regression**. The backup/restore plan must protect revocation state and key/grant consistency per RPO, with the ability to replay authoritative logs or invalidate/reissue tokens when state cannot be guaranteed.

### 22.2. RPO/RTO does not by itself prove revoke correctness

- **RPO**: maximum acceptable data loss after restore.
- **RTO**: service recovery time.
- Separate security requirement: do not accept revoked tokens or tokens of uncertain state per policy.
- AS token issuance/revoke event logs must have appropriate durability/retention.
- HMAC key versions/secret manager state must be restored properly to look up tokens issued before the disaster.

If revoke log completeness cannot be guaranteed, a conservative invalidation/re-authentication strategy may be needed per AS design, **not** simply letting all backed-up token rows be active.

### 22.3. What do DR drills verify?

1. Restore from encrypted backup with access control.
2. Verify schema/indexes and token fingerprint key versions.
3. Reconcile issuance/revoke/expiry/grant state to an authoritative checkpoint.
4. Introspect active test fixture token: result matches aud/scope/exp.
5. Introspect token revoked before the disaster: still `active:false`.
6. Introspect expired token: `active:false`.
7. Disabled Client/tenant fixture: tokens are not authorized.
8. Verify replica consistency/failover state.
9. Verify RS caches do not use stale pre-disaster metadata beyond approved TTL.
10. Measure RTO/RPO, restore checksums, audit access, and traffic ramp.
11. Test AS unable to verify: RS fails closed.
12. Confirm backup copy deletion/retention, no raw token leaks.

### 22.4. Encryption and key recovery

If the token store or HMAC fingerprints depend on KMS keys, backup restore must ensure key recovery/rotation policy. Losing an HMAC key can render active tokens unlookupable; restoring an old key without control can allow stale tokens to be accepted. Key lineage and versioning must have audits, RBAC, security review, and cross-region testing.

### 22.5. Testing restoration without taking production bearers

Use synthetic test tokens, staging AS/DB, and fake/anonymized data for testing. If a production DR drill is required, follow change control and do not extract raw user tokens into test fixtures or reports.

## 23. Case study A: cleanup backlog nearly filling the token store

### 23.1. Context

The AS issues opaque access tokens to multiple Clients, with seven-day retention after expiry, and a cleanup worker deletes eligible rows. A deploy alters an index, making cleanup slow.

~~~text
Ngày 1: issue rate = 150 tokens/sec
        cleanup rate = 145 records/sec
Ngày 3: issue rate = 150 tokens/sec
        cleanup rate = 75 records/sec
Ngày 5: disk utilization = 85%
        expired eligible backlog = 30 million rows
        oldest eligible age = 48 hours
~~~

These are illustrative numbers. Tens of millions of stored records **do not mean** tens of millions of active tokens.

### 23.2. Dashboard with wrong semantics

~~~text
Stored token rows: 120,000,000
Active tokens:     120,000,000 (incorrect label)
~~~

The operations team thinks 120 million access tokens are still alive, whereas most are expired/retained. At the same time, the alert "deleted rows count is increasing" stays green, even though **cleanup throughput is lower than the eligible arrival rate** and the backlog continues growing.

### 23.3. Root cause investigation

1. Check `cleanup_eligible_rows_estimate` and oldest eligible age, not just deleted total.
2. Compare token issue rate with cleanup rate.
3. Check query plan/index health/statistics for the retention cutoff.
4. Measure lock wait, batch duration, WAL, and vacuum lag.
5. Check AS introspection p95/p99 during cleanup.
6. Check UTC/timezone/cutoff boundaries and legal hold exclusions.
7. Check deployment partition/index/worker concurrency.
8. Forecast table/index growth and days-to-full.

### 23.4. Backlog growth

~~~text
Issue = 150 rows/sec
Cleanup = 75 eligible rows/sec
Net steady backlog growth ≈ 75 rows/sec
Per day ≈ 75 * 86,400 = 6,480,000 rows
~~~

If each row + index is about 600 bytes, the backlog grows ≈3.89 GB/day logical excluding WAL/replication/bloat.

### 23.5. Remediation

- Optimize query/index/partition for the workload, measuring before/after.
- Batch throttling/concurrency so AS introspection does not time out.
- Plan storage/DB resource scaling if needed.
- Verify data retention; do not delete active tokens or legal holds to free disk quickly.
- Maintain AS/RS fail closed when the store genuinely cannot verify a token.
- Monitor backlog slope, oldest age, and headroom after changes.

### 23.6. Regression tests

- Eligible rows are deleted; active/legal-hold rows remain intact.
- At `expires_at == retention_cutoff`, behavior matches boundary policy.
- Cleanup job is idempotent and does not hold long locks beyond budget.
- AS introspection stays healthy while cleanup runs.
- Backlog decreases and disk/index growth returns to expected levels.

**Lesson:** Token store row count differs from active token inventory. Must measure retention eligibility, cleanup throughput, oldest backlog age, and physical storage overhead.

## 24. Case study B: lagging read replica returns active after revoke

### 24.1. Timeline

The AS has Primary P and Replica R2; to reduce latency, AS region R2 serves introspection from a read replica:

~~~text
10:00:00  Token O active on P and replicas.
10:00:05  P commits revoke Token O.
10:00:06  Replica R1 applied revoke.
10:00:07  Replica R2 still 15 seconds behind.
10:00:08  AS R2 introspects O -> active:true (stale).
10:00:09  RS caches metadata active for 20 seconds.
10:00:22  R2 receives revoke update.
10:00:29  RS cache expires, AS returns active:false.
~~~

The AS/DB still returns HTTP 200 with good latency, yet **security freshness may be violated** if the SLO only permits 10 seconds.

### 24.2. Why DB health is not enough

- R2 is still online, CPU/disk/queries are normal.
- `replication_lag_seconds` clearly rises on R2.
- The revoke commit occurred on P, yet AS R2 can still return `active:true`.
- RS positive cache hits continue until expiry/invalidation.
- Revocation commit→last RS reject exceeds the approved bound.

### 24.3. Reducing RS TTL alone does not fix the root cause

Reducing RS cache TTL from 20s to 2s can make the RS query AS R2 multiple times during the 15s lag and still receive `active:true`. You must fix **source consistency/routing policy, AS cache, event invalidation, or replica SLO**, not just the RS cache TTL.

### 24.4. Reproduction tests

1. Primary stub returns `active:false` after revoke.
2. Replica stub intentionally returns `active:true` for 15s of fake time.
3. RS introspects by region and caches metadata, measuring revoke SLO.
4. When replica lag exceeds threshold, test policy fallback to strong read or fail closed.
5. Send invalidate event, ensuring an in-flight active response does not repopulate a stale cache.
6. Test wrong audience/scope/tenant still denies even when metadata is cached active.
7. Fail over primary, verify revoked tokens do not revive.
8. Do not log real Token O; use synthetic tokens/correlation in restricted audit.

**Lesson:** Revocation freshness includes AS token store consistency and RS cache TTL. Measure end-to-end, not just database uptime.

## 25. Case study C: backup restore resurrects a revoked token

### 25.1. Timeline

~~~text
09:00  Backup chứa Token O active.
09:10  AS commits revoke Token O.
09:30  Token-store primary failure.
09:40  Restore backup 09:00 mà không replay revoke log.
09:45  AS introspects Token O -> active:true (WRONG).
~~~

If the token has not reached `exp`, a Client/attacker holding the token can replay it. If the token has reached `exp`, expiration may protect, yet you cannot rely on that to skip restoring revoke state.

### 25.2. Health metrics can be green while security is broken

DB is up; query p95 and connection pool return to normal; AS HTTP introspection returns 200. However, a **revoked token is returned as active**. Health checks measuring only availability do not detect data correctness regressions.

### 25.3. Root cause

- Backup RPO allowed losing the revoke commit.
- Outbox/WAL/CDC was not replayed up to the authoritative checkpoint.
- AS routed traffic before verifying token/grant state.
- HMAC keys/issuer registry may be stale after restore.
- RS caches may hold pre-disaster metadata.

### 25.4. Safe recovery

1. Restrict opening AS traffic until state is verified.
2. Verify backup integrity/schema/key versions.
3. Replay authoritative revoke/issuance/grant logs if available.
4. Reconcile expiry/client/tenant state to the checkpoint.
5. Test tokens revoked before the disaster still return `active:false`.
6. Test tokens issued before the disaster match the AS contract.
7. Test disabled client/tenant/grant does not produce active.
8. Invalidate/limit RS caches per policy.
9. If revoke evidence is insufficient, choose conservative recovery such as invalidating impacted token families/re-authenticating per the security incident plan.
10. Ramp traffic once both correctness and availability SLOs are met.

### 25.5. DR acceptance tests

| Token fixture | Expected after restore |
|---|---|
| Issued before backup, not revoked, before exp | Active if grant/client/tenant policies remain valid. |
| Revoked after backup, before disaster | **Inactive**, no resurrection. |
| Expired before restore | **Inactive** even if row remains. |
| Tenant disabled after backup | Do not grant tenant permissions. |
| Client registration disabled | Per AS active predicate, not default active. |
| Token from another issuer | Not accepted as a token of the current issuer. |
| Old HMAC key version | Look up per rotation plan, do not return wrong token. |
| Store state unknown/incomplete | Fail closed per conservative recovery contract. |

**Lesson:** A DR meeting RTO that makes a revoked token active again is a failed recovery from a security standpoint. Reconciling authoritative token state matters as much as uptime.

## 26. Test matrix for token store operations

**How to read:** Test cases use synthetic AS/RS/DB fixtures and thresholds from the project's threat model/SLO, without requiring execution on a production token store. AS `active:true/false` is recorded only when there is a valid RFC 7662 response. A security acceptance test passes when **it does not grant permissions violating issuer/audience/scope/tenant/exp/revoke policy**, even under dependency failures.

### 26.1. Issuance and token identity

| ID | Scenario | Expected outcome |
|---|---|---|
| **TS001** | Generate token with sufficient entropy per generator policy. | Unique/unpredictable; no raw token in logs. |
| **TS002** | Client Credentials issuance succeeds. | Token state committed before response per AS durability contract. |
| **TS003** | Valid Authorization Code grant. | Grant/client binding, scope/audience correct. |
| **TS004** | OAuth token issuance invalid client. | Rejected grant, do not record store technical error. |
| **TS005** | DB insert timeout before commit. | Do not return uncommitted token; technical failure. |
| **TS006** | DB commit succeeds yet HTTP response lost. | Retry/idempotency policy right, no unauthorized token created. |
| **TS007** | Simulated unique token identity collision. | Constraint/error path safe, does not overwrite another token. |
| **TS008** | HMAC fingerprint full-token lookup. | Stable key matching issuer/key version; no raw token stored. |
| **TS009** | Token bytes differ in case. | Do not lowercase/trim, do not map wrongly. |
| **TS010** | Token prefixes collide. | No prefix lookup/collision acceptance. |
| **TS011** | Two issuers issue same opaque bytes. | Namespaced state lookup, no cross-issuer match. |
| **TS012** | HMAC key rotates N→N+1. | Existing active tokens remain lookupable per plan or intentionally revoked. |
| **TS013** | HMAC key lost on AS restart. | No default accept/fail-open, alert key recovery issue. |
| **TS014** | Client disabled after issuance. | Active predicate per AS policy, test immediate/bounded effect. |
| **TS015** | Grant revoked affecting multiple tokens. | Do not ignore grant policy when row is still ISSUED. |
| **TS016** | Tenant offboarding. | Tokens denied per tenant policy. |
| **TS017** | Refresh token sent as Bearer to RS. | Token type policy rejects; not treated as access token. |
| **TS018** | AS token record missing exp though AS contract requires it. | Reject malformed/unknown, no infinite lifetime. |
| **TS019** | Exp Unix seconds vs milliseconds. | Timestamp parsed with right unit and boundary. |
| **TS020** | AS caller lacks permission to introspect token. | Appropriate response privacy policy; no token state leak. |

### 26.2. Introspection and outcome classification

| ID | Scenario | Expected outcome |
|---|---|---|
| **TS021** | Store record active, valid aud/scope. | AS HTTP 200 active:true, RS still checks policy. |
| **TS022** | Store record revoked. | AS HTTP 200 active:false. |
| **TS023** | Store record expired. | AS HTTP 200 active:false. |
| **TS024** | Token does not exist in consistent lookup. | AS active:false, do not expose existence details. |
| **TS025** | Caller authenticated yet cannot view token. | Active:false or AS policy response, no metadata leak. |
| **TS026** | AS HTTP 200 active:"true" String. | Malformed contract, do not cache/count active. |
| **TS027** | AS HTTP 200 missing active. | Malformed response, do not treat as inactive. |
| **TS028** | AS HTTP 401 due to wrong RS caller secret. | Caller auth error, not token inactive. |
| **TS029** | AS HTTP 429. | Rate limiting, bounded retry/backoff. |
| **TS030** | AS HTTP 503 when store down. | Technical failure; RS fails closed without fresh cache. |
| **TS031** | DB pool exhausted during introspection. | Technical store error, do not return fake active:false. |
| **TS032** | Token lookup timeout. | Error class timeout, no principal created. |
| **TS033** | Token row corrupted. | Data integrity error, fail closed. |
| **TS034** | RS request missing Bearer. | Local 401 challenge; zero AS/store calls. |
| **TS035** | RS token active yet wrong audience. | RS denies; AS active counter may increment. |
| **TS036** | RS token active yet missing scope. | RS 403 insufficient_scope per Bearer contract. |
| **TS037** | RS token active yet wrong object/tenant. | Domain deny, do not turn into active:false. |
| **TS038** | AS valid inactive response under token guessing flood. | Do not count as breaker technical error. |
| **TS039** | AS local cache hit. | Store read count does not rise; AS response count per operation. |
| **TS040** | AS cache expired and store timeout. | Technical error; do not reuse stale indefinitely. |

### 26.3. Expiration, cleanup, indexes, and capacity

| ID | Scenario | Expected outcome |
|---|---|---|
| **TS041** | now < expires_at. | Temporal policy can be active if other conditions pass. |
| **TS042** | now == expires_at. | Expired per contract. |
| **TS043** | now > expires_at. | Inactive even if row remains retained. |
| **TS044** | Clock jumps backward. | Do not resurrect tokens or violate expiry policy. |
| **TS045** | Cleanup cutoff at UTC boundary. | Do not delete active/within-retention rows. |
| **TS046** | Cleanup job runs repeatedly on same eligible set. | Idempotent, no crash/state corruption. |
| **TS047** | Legal hold records in cleanup batch. | Not deleted before hold release. |
| **TS048** | Cleanup worker crashes mid-transaction. | Clear commit/rollback, safe retry. |
| **TS049** | Cleanup batch locks lookup rows for long time. | Lock/latency alert, throttling policy. |
| **TS050** | Cleanup backlog grows > issuance delta. | Capacity alert before days-to-full. |
| **TS051** | Cleanup deleted rows metric rises yet oldest age grows. | Monitoring detects backlog still worsening. |
| **TS052** | Stored rows include expired/revoked. | Active inventory does not equal row count. |
| **TS053** | Active inventory projection misses expiration events. | Reconciliation detects overcount. |
| **TS054** | Inventory snapshot stale. | Last-refresh gauge/alert, do not show fake real-time. |
| **TS055** | Token-store lookup does not use unique index. | Query plan regression test/capacity alert. |
| **TS056** | Index created duplicating unique constraint. | Migration review avoids write overhead. |
| **TS057** | Partition cleanup drop with an active/legal-hold row. | Reject unsafe partition drop. |
| **TS058** | Partition pruning not used in fingerprint lookup. | Performance test detects multi-partition scans. |
| **TS059** | Index/table bloat rises after retention deletes. | Maintenance/capacity alert. |
| **TS060** | Insert 100/s, cleanup 70/s over several days. | Forecast backlog +30/s/days-to-full. |

### 26.4. Pool, transactions, and replication

| ID | Scenario | Expected outcome |
|---|---|---|
| **TS061** | 20 pods × 30 connections > DB budget. | Capacity validation and pool throttle. |
| **TS062** | DB CPU low yet acquire wait rises. | Pool saturation detected. |
| **TS063** | Deadlock in revoke transaction. | Bounded retry/idempotency; no false success. |
| **TS064** | AS emits revoke event before commit. | Test detects ordering inconsistency. |
| **TS065** | DB commits revoke yet event publish fails. | Outbox retry/invalidation lag alert. |
| **TS066** | Duplicate/out-of-order revoke events. | Idempotent/versioned processing. |
| **TS067** | In-flight active read arrives after revoke event. | Generation/CAS fencing prevents stale repopulation. |
| **TS068** | Read replica lag 15s after revoke. | Security SLO test detects stale active. |
| **TS069** | AS routes sensitive read to stale replica. | Strong read/fail-closed/bounded stale policy. |
| **TS070** | AS primary fails over after revoke. | Revoked token does not revive. |
| **TS071** | Newly issued token not yet visible on read replica. | Read-after-write contract and monitoring. |
| **TS072** | Multiple AS regions have different HMAC key versions. | No wrong-token mapping, rotation alert. |
| **TS073** | RS cache remains active after AS revoke. | Bounded lag, measure last-reject SLO. |
| **TS074** | RS L1/L2 cache promotion resets TTL. | Test detects extended active beyond approved bound. |
| **TS075** | AS replica healthy HTTP 200 yet state stale. | Consistency alert, do not treat healthy=correct. |
| **TS076** | AS outage + cache miss at RS. | Fail closed, technical error classification. |
| **TS077** | AS outage + fresh RS cache hit. | Use only within approved TTL/exp and policy checks. |
| **TS078** | AS caller HTTP 401 due to secret rotation. | Separate caller error, do not negative-cache token. |
| **TS079** | Mass token issuance after failover. | Bounded retries, duplicate prevention per grant. |
| **TS080** | Recovery stampede after AS/pool outage. | Backpressure/coalescing, AS capacity protected. |

### 26.5. Security, observability, and DR

| ID | Scenario | Expected outcome |
|---|---|---|
| **TS081** | Raw Bearer token logged in SQL bindings. | Security test FAILS, source redaction. |
| **TS082** | Raw token appears in APM span. | Security test FAILS, collector/source remediation. |
| **TS083** | HMAC fingerprint as per-token metric label. | Cardinality/privacy test FAILS. |
| **TS084** | Client secret in AS caller auth log. | Security leak escalation, rotate per policy. |
| **TS085** | Untrusted admin has permission to export token store. | RBAC/audit test FAILS. |
| **TS086** | Backup lacks encryption/ACL. | DR security test FAILS. |
| **TS087** | Alert webhook contains token value. | Privacy regression; no credential exports. |
| **TS088** | Tracing baggage carries access token. | Reject, do not propagate credential. |
| **TS089** | 10,000 random fake tokens create per-token series. | Metrics cardinality bounded. |
| **TS090** | Collector down, token-store metrics equal zero. | Telemetry-health alert, do not report "AS healthy." |
| **TS091** | SQL slow log contains sensitive query param fingerprint. | Secure access/redaction/retention review. |
| **TS092** | Admin bulk revoke lacks audit. | Security governance test FAILS. |
| **TS093** | Restore backup before revoke without log replay. | Revoked token remains inactive; otherwise DR FAILS. |
| **TS094** | Restore schema HMAC key version mismatch. | Safe lookup/fail closed per rotation contract. |
| **TS095** | Restore expired token row. | AS returns active:false. |
| **TS096** | Restore client/tenant disable state out of sync. | Tokens must not default to active. |
| **TS097** | RPO/RTO met yet revoked token accepted. | Security recovery FAILS. |
| **TS098** | Synthetic revoke canary across 2 regions. | Last relevant RS rejects within approved SLO. |
| **TS099** | Spring observed repository returns Optional row found yet revoked. | Do not record AS active solely from found. |
| **TS100** | Prometheus counter resets after AS restart. | Rate/increase and label handling correct. |
| **TS101** | SQL store error yet code returns active:false. | Regression test FAILS; classify technical. |
| **TS102** | Cache TTL changes and AS active results drop. | Dashboard annotation/cross-stage interpretation. |
| **TS103** | AS active-token inventory gauge from replicas summed twice. | Dedup/ownership/freshness validation. |
| **TS104** | Missing Bearer on protected route during DB outage. | RS returns local 401; store is not called. |

### 26.6. Overall acceptance criteria

A test suite is considered passing when:

- **Active predicate and expiry/revoke/grant/client/tenant/caller visibility** are enforced per the AS contract.
- DB failures, AS caller errors, and malformed outcomes are **not** measured/interpreted as inactive tokens.
- Token-store growth, query plans, cleanup, pools/locks, and replica lag have quantitative signals sufficient to detect before an incident.
- Revocation freshness SLO is measured end-to-end; failover/restore does not resurrect revoked tokens.
- Caches at the AS/RS do not use stale evidence beyond approved TTL/exp/policy.
- No raw Bearers, RS caller secrets, user PII, or per-token high-cardinality metric labels.
- Tested using fake tokens/test environments; cleanup/migration/DR changes are controlled.
- Security correctness is proved by testing actual token/RS outcomes, **not just** nice-looking metrics.

## 27. Token store incident runbook

### 27.1. Triage before acting

| Symptom | Possible cause | First check |
|---|---|---|
| AS introspection p99 rises, DB CPU low. | Pool acquire wait, network, locks. | Pool pending and DB connection use. |
| Token issuance HTTP 5xx rises. | Write timeout, disk full, deadlock. | Commit errors, disk/WAL, retry budgets. |
| Newly issued token reported inactive by AS. | Read replica lag, HMAC key drift, commit ordering. | Read-after-write canary/replica lag. |
| Revoked token still accepted by RS. | Replica stale, AS/RS cache TTL, lost event, or restore. | Revoke commit→last RS reject. |
| Stored rows grow, active inventory steady. | Cleanup backlog/retention increased. | Eligible rows, oldest age, cleanup throughput. |
| Disk full despite cleanup deleting rows. | WAL, index bloat, vacuum/compaction. | Physical storage breakdown. |
| AS caller 401 rises. | Wrong RS introspection secret/cert rotation. | Caller auth config per region. |
| RS reports invalid_token when DB down. | Code conflates dependency into inactive. | Outcome classifier/negative cache. |
| One region active:true, another inactive. | AS replica lag, issuer/policy drift. | State version and replica apply lag. |
| Metric active=0, AS still serving. | Exporter/collector/query label bug. | Scrape health and ingestion freshness. |
| Role/tenant disabled yet tokens stay active. | AS predicate skips grant/tenant state or stale cache. | Policy evaluator/invalidation. |
| After restore, revoked token revives. | Backup rollback/revoke log not replayed. | Immediate security escalation. |

### 27.2. 18-step investigation procedure

1. **Scope:** AS cluster/issuer, RS/Client, regions, start time, and related releases.
2. **Check telemetry:** Prometheus scrape/exporter/collector freshness; avoid treating no data as zero errors.
3. **Classify fault:** Issuance, introspection, revoke, cleanup, replica, key/secret, cache, or domain authorization.
4. **Distinguish HTTP semantics:** 200 active/false differs from AS caller 401/429/5xx/timeout, and differs from RS 401.
5. **Check DB pool:** Active/idle/pending connections and acquire timeouts; sum of connections across all AS pods.
6. **Check queries:** Exact fingerprint lookup plan, p95/p99, index bloat, slow joins, pool wait.
7. **Check writes:** Issuance/revoke commits, locks, deadlocks, WAL, and retry amplification.
8. **Check capacity:** Table/index/backup/WAL bytes, cleanup backlog, days-to-full.
9. **Check retention:** UTC cutoff, legal holds, oldest eligible age, batch schedule/last success.
10. **Check HMAC key versions:** Is there drift across AS pods/regions causing false `not_found` token lookups?
11. **Check replicas:** Primary/replay lag, read-after-write/revoke visibility, failover topology.
12. **Check AS/RS caches:** TTL/exp, negative caching of errors, invalidation/fencing.
13. **Check policy:** Grant/client/subject/tenant state, scope/audience, and token type.
14. **Run canaries:** Valid, expired, revoked, wrong aud, wrong scope, AS outage, and no-Bearer.
15. **Confirm fail closed:** No default principal/permitAll when authoritative evidence is missing.
16. **Remediate:** DB scaling, query/index fix, cleanup tuning, key rotation, routing, event replay per root cause.
17. **Observe after fix:** Latency, commits, revoke freshness, AS errors, Client retry volume.
18. **Post-incident:** Security impact, RPO/RTO, regression tests, dashboard annotations, and owners.

### 27.3. When the DB is nearly full

- Forecast days-to-full from growth trend, not just free bytes.
- Separate table/index bloat, WAL, temporary backups, and replica slots.
- Check **cleanup-eligible** rows; do not delete active/legal-hold rows.
- Increase batch throughput in a controlled way, measuring AS latency and replica lag while cleaning.
- Scale storage/IO or optimize partition strategy after review.
- Do not increase token lifetime or skip introspection just to reduce DB load.

### 27.4. When introspection times out en masse

1. Check requests actually carrying Bearer; no-header requests do not need the AS.
2. Check AS caller auth, HTTP errors, pool waits, locks, and network.
3. Check RS cache miss waves, retries, and recent deploys.
4. Bounded retries/bulkheads; do not cache timeouts as inactive.
5. Fresh RS cache may be used within approved TTL/exp/policy, not stale indefinitely.
6. Cache misses/expired entries must fail closed when the AS cannot verify.
7. After fixing, canaries for expired/revoked/wrong audience must not be accepted.

### 27.5. When revokes have not propagated to RS

- Obtain the AS authoritative revoke commit timestamp.
- Check AS replica stale reads/local cache, outbox/event lag.
- Check RS cache TTL and invalidation generation.
- Check in-flight active response repopulation races.
- Measure **last relevant RS reject**, not just first deny.
- If exceeding SLO, escalate security per sensitivity; consider cache bypass/targeted invalidation per change control.
- Do not paste raw tokens into incident tickets.

### 27.6. When HMAC rotation causes false inactive

- Compare HMAC key versions across AS pods, regions, KMS, and backups.
- Check whether tokens issued with key N remain lookupable after rolling out key N+1.
- Do not fall back to raw-token prefix lookup or default active.
- Canary tokens before and after rotation.
- Verify migration, dual-read if designed, rollback, and key revocation.
- Measure store `not_found` vs real expired/revoked via restricted diagnostics.

### 27.7. When cleanup risks deleting the wrong rows

Stop or throttle the job per on-call procedure if you observe:

- Active/within-retention rows or legal holds being selected.
- Cutoff UTC/time unit bugs.
- Partition drops containing active tokens.
- Grant/audit references deleted outside policy.
- AS introspection false inactive after cleanup rollout.

Recovery from backups must **reconcile revoke state**, avoiding resurrecting revoked tokens.

### 27.8. When tokens/Client secrets leak in telemetry

1. Stop new capture in ORM/SQL logs, HTTP instrumentation, and metric labels.
2. Identify copies in queues, collectors, TSDBs, snapshots, backups, and alert webhooks.
3. Assess token audience/lifetime/replay risk; check caller secret exposure.
4. Revoke/rotate impacted credentials per incident policy.
5. Measure revoke propagation; do not treat DB commit as RS already denying.
6. Preserve evidence with ACLs; do not paste raw tokens into chat/tickets.
7. Source minimization/redaction and regression tests.
8. Assess privacy/legal notification requirements based on evidence.

### 27.9. After the AS recovers

~~~text
New issued test token -> introspection active:true đúng grant/aud/scope
Revoked test token -> active:false
Expired test token -> active:false
Wrong issuer token -> no cross-issuer acceptance
Bad AS caller credential -> caller auth failure
AS store unavailable -> technical error, no default active
RS missing Bearer -> local 401, zero AS token lookup
~~~

Open traffic gradually only when DB/AS latency, replica consistency, cache invalidation, and security canaries pass; monitor recovery stampede, cleanup, and Client retries.

## 28. Token store implementation and operations checklist

### 28.1. Source of truth and active predicate

- [ ] AS authoritative store or state service is clearly identified.
- [ ] Token store, grant/session store, RS introspection cache, and Client cache are not confused.
- [ ] `active` predicate includes expiry/revocation and grant/client/tenant policies per AS contract.
- [ ] RFC 7662 introspection caller authentication/authorization is checked before token lookup.
- [ ] Token type and issuer namespace are bound properly.
- [ ] Token lookup uses full fingerprint/HMAC; no prefix, no subject-only.
- [ ] Generation uses a high-entropy CSPRNG; tokens carry scope/audience/expiry matching grant.
- [ ] Store commit/durability occurs before token issuance response per contract.
- [ ] AS HTTP 200 active:false is distinct from AS technical failures and RS errors.
- [ ] No-Bearer requests do not trigger token-store lookups.
- [ ] Metadata `exp`, `aud`, `scope` are issued per trusted profile for RS validation.
- [ ] RS token-active introspection does not skip object/sender/tenant authorization.

### 28.2. Capacity and physical storage

- [ ] Total rows, active inventory, and retention-eligible cleanup backlog are measured separately.
- [ ] Active inventory is not derived directly from introspection response counters.
- [ ] Expired rows retained per policy are not included in active counts.
- [ ] Inventory snapshot has last-refresh timestamp, reconciliation, and lag.
- [ ] Table/index bytes, bloat, WAL, and disk headroom are measured.
- [ ] Lookup queries match index/partition strategy; query plans are benchmarked.
- [ ] DB read/write p95/p99, pool acquire, lock wait, and deadlocks are monitored.
- [ ] Sum of pool sizes across all AS pods/workers stays within DB connection budget.
- [ ] Cleanup eligible throughput keeps up with lifecycle arrivals in steady state.
- [ ] Retention cutoff, legal holds, foreign keys, and privacy deletion are respected.
- [ ] Days-to-full forecast accounts for peak traffic/replication/backups/headroom.
- [ ] Migration/partition maintenance has canary/rollback and does not create long locks.

### 28.3. Revocation and state consistency

- [ ] Revoke HTTP requests and authoritative revoke commits are measured separately.
- [ ] Event/outbox/CDC delivery is idempotent, versioned, and has backlog metrics.
- [ ] Read replica apply lag and read-after-write/revoke consistency are measured.
- [ ] AS local cache and RS positive cache have TTL/exp/invalidation bounds.
- [ ] In-flight stale active responses do not repopulate caches after revoke.
- [ ] Revoke commit→last relevant RS reject SLO is measured, not just AS commit.
- [ ] Disabling grant/client/tenant handles tokens properly per AS predicate.
- [ ] AS failover does not resurrect revoked tokens.
- [ ] Newly issued tokens are introspectable per read-after-write contract.
- [ ] Multi-region/issuer routing does not mix token state namespaces.
- [ ] UTC clock/time units/exp equality boundaries are tested.

### 28.4. Reliability and dependency errors

- [ ] Store lookup timeouts/pool exhaustion are classified as technical, not `active:false`.
- [ ] AS caller 401 due to wrong RS secret does not negative-cache tokens.
- [ ] Rate limiting/backoff/circuit breakers do not treat valid inactive as technical failure.
- [ ] Retries/DB transaction replays have bounded budgets and idempotency.
- [ ] RS cache miss/expired + AS unavailable must fail closed.
- [ ] RS fresh cached metadata still checks aud/scope/tenant/exp/object.
- [ ] AS cache staleness/RS cache TTL resets do not extend revocation beyond SLO.
- [ ] Endpoint/metric telemetry health exists to distinguish no data from zero errors.
- [ ] Security canaries include active, expired, revoked, wrong audience, missing scope, caller auth error, AS outage.
- [ ] `permitAll` or default principals are never used as fallback when the store is down.

### 28.5. Security and privacy

- [ ] Raw access/refresh tokens are not recorded in SQL/ORM/HTTP/traces/metrics.
- [ ] Token fingerprints/HMAC secrets are not placed in public metric labels.
- [ ] DB users have least privilege, TLS/encryption, and backup ACLs per policy.
- [ ] AS introspection caller secrets/certs are managed via secret manager/KMS and rotatable.
- [ ] OAuth introspection request body logging is redacted at source.
- [ ] Full user PII/permissions JSON is not stored unnecessarily.
- [ ] Metric labels come from trusted configured enums, not dynamic token/tenant values.
- [ ] Separate security audit for admin exports, bulk revocations, and key rotations.
- [ ] Alert webhooks/incident tickets do not contain secrets.
- [ ] HMAC key rotation/migration tests both old and new tokens.
- [ ] Backups are encrypted, versioned, with retention/deletion/audit controls applied.
- [ ] High-cardinality token guessing floods do not blow TSDB/cache resource budgets.

### 28.6. Backup/restore and release gates

- [ ] Backups restore with matching schema/index/key versions.
- [ ] Approved RPO/RTO exist and are verified via DR drills.
- [ ] Post-snapshot revoke/grant/tenant state is safely replayed/reconciled.
- [ ] Tokens revoked before disaster remain inactive after restore.
- [ ] Expired tokens do not revive when old backups are mounted.
- [ ] Uncertain store state leads to conservative/fail-closed recovery.
- [ ] AS/RS caches are invalidated or TTL-bounded during restore/failover.
- [ ] Canary traffic ramps after restores and schema migrations.
- [ ] Token-store incidents have runbooks, on-call owners, and security escalation.
- [ ] Metrics/capacity/replica/backlog/AS caller error dashboards have deployment annotations.
- [ ] Regression tests run with synthetic tokens in authorized environments.
- [ ] Cleanup, DB schema migrations, or DR are never run in production solely from documentation examples.

## 29. Common misconceptions when monitoring a token store

| Misconception | Correct understanding |
|---|---|
| “Opaque tokens are random strings, so no store is needed.” | The AS needs authoritative validation state or an equivalent reference/service per architecture. |
| “RFC 7662 mandates using PostgreSQL.” | The RFC defines the introspection protocol, not the storage engine/schema. |
| “Token store = RS introspection cache.” | The AS store is the state source; the RS cache only holds verified metadata within TTL. |
| “Having a row in the DB means the token is active.” | It may be expired/revoked/grant/client/tenant disabled. |
| “Status=ISSUED means active forever until the row is deleted.” | The active predicate must evaluate time/revocation and AS policy. |
| “Expired tokens must be deleted right at exp.” | Retention/audit may keep records long after a token becomes inactive. |
| “Stored rows count is the active token inventory.” | Rows include active, expired, revoked, and retained records. |
| “AS active introspection responses are the token inventory.” | That is a response count; one token can appear many times. |
| “AS returning active:false always means revoked.” | It can be unknown/expired/not visible to the caller. |
| “DB timeout means the token is inactive.” | Timeout is an unverifiable technical error; do not fake active:false. |
| “AS HTTP 401 is due to a bad Client access token.” | It may be wrong RS introspection caller credentials. |
| “AS HTTP 200 always means active.” | RFC 7662 uses HTTP 200 even when active:false. |
| “Client ID/subject can be used to look up a Bearer token.” | A subject can have many tokens; must identify exact full token identity. |
| “Hashing just the first 8 characters of the token is enough.” | Prefixes collide and create token confusion. |
| “HMAC token fingerprint makes the token harmless.” | HMAC does not protect store metadata or RS replay if the raw Bearer leaks. |
| “Instant HMAC key rotation does not affect live tokens.” | Lookup key versions/migration must be designed; otherwise false inactive occurs. |
| “Raw opaque tokens are safe in logs since claims cannot be read.” | Bearers can still be replayed within valid audience/lifetime. |
| “More indexes always make the AS faster.” | Indexes add heavy write/WAL/cleanup overhead; benchmark query plans. |
| “Partitioning by expiry automatically speeds up fingerprint lookups.” | Queries may scan multiple partitions if pruning is impossible. |
| “DELETE of 1 million rows immediately returns 1 million row bytes to the filesystem.” | MVCC/vacuum/compaction/WAL govern physical space reclamation. |
| “Cleaning up rows is the same as revoking tokens.” | Cleanup removes physical records meeting retention; revoke changes active state. |
| “Increasing deleted rows/sec means cleanup is keeping up.” | Must compare arrival rate, eligible backlog, and oldest age. |
| “Expired retention rows must count as cleanup backlog.” | Only rows already eligible for deletion belong to the backlog. |
| “Legal holds can be ignored if disk is nearly full.” | Retention/legal obligations and security audits must be respected. |
| “80% disk is always an incident.” | Thresholds depend on growth slope, headroom, WAL, backups, and SLOs. |
| “Low DB CPU means there is no bottleneck.” | Pool acquire wait, locks, and network I/O can be the bottleneck. |
| “Increasing DB pool size is always better.” | Total across AS pods may exceed the DB connection budget. |
| “Revoke API 200 means every RS already denies immediately.” | AS state commits and RS caches/replicas have propagation delays. |
| “Receiving an invalidation event means no stale cache remains.” | In-flight active responses can repopulate without version fencing. |
| “Read replica HTTP 200 means latest state.” | Replica lag can return active for a revoked token. |
| “Lowering RS cache TTL always fixes stale revocations.” | AS replicas can still be stale; source consistency must be fixed. |
| “Primary failover only needs the DB up.” | Must check revoke/issuance state, issuer/HMAC keys, and security RPO. |
| “Backup restore meeting RTO means security is fully restored.” | Old snapshots can revive revoked tokens; event replay/verification is needed. |
| “Issued minus revoked equals active token count.” | Still ignores expiry, grant/client/tenant disables, and duplicate transitions. |
| “An inventory gauge does not need a freshness timestamp.” | Stale projections produce misleading numbers; last-refresh/reconcile are needed. |
| “Token store access metrics can be labeled per token.” | Cardinality, correlation/privacy, and TSDB DoS risks. |
| “Logging full SQL parameters is safe for debugging if TLS is used.” | SQL logs/queries also leak Bearer tokens/secrets. |
| “An AS outage just needs to return 401 invalid_token.” | Technical unavailability differs from verified invalid tokens; RS fails closed while keeping semantics. |
| “Fail closed means all errors become active:false.” | Fail closed means not granting access when evidence is missing, not fabricating token state. |
| “Breakers should treat every active:false as an AS failure.” | Valid inactive is verification success; token guessing could trip the breaker wrongly. |
| “RS cache hit active allows skipping scope/audience checks.” | Authorization policy still runs on every request per token/resource context. |
| “If health endpoint returns 200, the token store is healthy.” | Security state, revoke lag, DB pool, and cleanup/backups can still be broken. |
| “Zero error metrics means no incidents.” | Exporters/collectors may be down or dashboard queries stale. |
| “You can restore from any snapshot and open traffic.” | Must reconcile revoke/grant/client/tenant state and test expired/revoked tokens. |
| “Revoking one token automatically makes all exchanged descendants inactive.” | Depends on the AS's grant/token family lineage policy. |
| “Redis cache down means using the last authenticated principal.” | Cross-request authentication bypass; missing trusted evidence must fail closed. |
| “Production tokens can be used in SQL EXPLAIN to reproduce issues.” | Creates secret exposure in queries/logs/history; use synthetic fixtures. |
| “All AS deployments have identical error/status metrics.” | Custom instrumentation, vendors/schemas/versions differ; verify the exporter. |
| “Monitoring the token store is only the DBA's job.” | Requires coordination across Identity, SRE, Security, and Resource Server teams. |

## 30. Review questions and practical exercises

### 30.1. Overview, lifecycle, and correctness

1. How do opaque access tokens differ from JWTs in the Resource Server's ability to validate tokens on its own?
2. How does the Authorization Server token store differ from the RS introspection cache?
3. Why is the Client token cache not a source for determining whether a token is active?
4. Describe the flow: issuance → store commit → RFC 7662 introspection.
5. In the AS, is the existence of a token record sufficient to return `active:true`?
6. List at least four conditions that can make a token inactive even before `exp`.
7. Why might the AS return `active:false` for a token the introspection caller is not authorized to see?
8. How does HTTP 200 `active:false` differ from HTTP 401 for the introspection caller?
9. Why should a DB timeout not be converted into `active:false`?
10. When a request lacks a Bearer token, does the RS need to query the token store?
11. Why must HMAC token fingerprints be namespaced by issuer?
12. How does HMAC token identity differ from encrypting metadata?
13. If the HMAC key is changed without migrating, what can happen to active tokens?
14. Why should tokens not be looked up by subject or Client ID?
15. Distinguish expired logical state, revoked state, retained record, and deleted row.

### 30.2. Metrics, capacity, and cleanup

16. How do the token issuance committed counter and token endpoint HTTP success differ?
17. Why is an active introspection response counter not an active inventory gauge?
18. Which policy conditions must an active inventory gauge consider?
19. If the AS lacks expiry transition events, how is issued minus revoked wrong?
20. Why does an inventory snapshot need a last-refresh timestamp and reconciliation?
21. How does 7-day record retention after `exp` increase stored rows compared to active token lifetime?
22. With 100 tokens issued/s and 1-day residence, estimate the steady-state row count.
23. If cleanup lags behind issue arrival by 30 rows/s, by how many rows/day does the backlog grow?
24. Why does an increasing `deleted_rows_total` not prove cleanup is keeping up?
25. How does cleanup backlog differ from expired rows still within retention?
26. Which metrics help forecast days-to-full of the token store?
27. Why can too many indexes slow down issuance/revocations?
28. In what scenario can partitioning by expiry slow down fingerprint lookups?
29. Why does PostgreSQL DELETE not immediately return filesystem disk space?
30. How can a long cleanup batch affect AS introspection latency?

### 30.3. Concurrency, replication, revocation, and DR

31. Can DB connection pool saturation happen when DB CPU is still low?
32. Calculate total max DB connections for 30 AS pods × 20 connections/pod.
33. If the DB only allows 400 connections, what risk does the above configuration carry?
34. How does a revoke token transaction relate to an outbox event?
35. Why can publishing a revoke event before DB commit cause inconsistency?
36. Explain the in-flight active response repopulation race after invalidation.
37. How is generation/epoch CAS used to prevent stale cache repopulation?
38. What wrong result can a 15-second lagging read replica cause the AS to return?
39. Why does lowering RS cache TTL not always solve stale AS replicas?
40. From what point in time to what point in time should the revocation SLO be measured?
41. Why must the last relevant RS reject be measured instead of the first reject?
42. The AS just issued a token, yet RS/AS read replica returns inactive: what are the possible causes?
43. What risk can restoring a pre-revoke backup after an incident cause?
44. How do RPO/RTO differ from security state correctness?
45. When the entire revoke log cannot be replayed, what is the conservative recovery option?
46. Why must an old HMAC key not be restored unconditionally when the AS topology differs?
47. What property must an outbox consumer handling duplicate events guarantee?
48. Why can disabling a grant/client make many tokens inactive without updating every token row?
49. If the RS cache is still fresh when the AS is down, which policies must the RS still enforce?
50. When cache misses and the AS is unavailable, why is failing closed mandatory?

### 30.4. Observability, security, and operations

51. Name three metrics that distinguish a DB store bottleneck from an RS cache miss storm.
52. When AS caller HTTP 401 rises, what should be checked before asking users to log in again?
53. How must an AS PromQL rate counter handle restarts/resets?
54. Why must token fingerprints not be used as Prometheus labels?
55. What are common Bearer token leak paths when HTTP/SQL tracing is enabled?
56. Describe the procedure for investigating a cleanup backlog per the runbook.
57. Describe the procedure for investigating revoke lag between two AS regions.
58. Which three metric groups should a token store dashboard have?
59. Which acceptance tests prove a restore does not revive revoked tokens?
60. Create a token store deployment checklist for a new AS: issuance durability, read-after-write, expired/revoked correctness, cleanup, pool, replica lag, key rotation, RPO/RTO, and no-secret telemetry.

### 30.5. Exercise A — distinguishing inventory and read traffic

~~~text
AS token records:                  50,000,000
AS active token inventory gauge:   75,000
AS valid active introspections:   100,000 / hour
RS positive cache hits:         2,000,000 / hour
~~~

Explain why you cannot infer 100,000 active tokens from the introspection count alone; identify the metric used to measure unique active token records per AS policy. Present one way to reduce inventory computation cost and verify projection freshness.

### 30.6. Exercise B — cleanup capacity

~~~text
Issue rate:    120 records/sec
Cleanup rate:  80 eligible rows/sec
Average row + index: 500 bytes
Retention:     14 days after exp
~~~

Estimate the net backlog/day after cleanup-eligible arrivals stabilize, logical storage growth, and metrics requiring alerts. Reference answer: backlog ≈40×86,400=3,456,000 rows/day; logical growth ≈1.728 GB/day, excluding WAL/bloat/backups.

### 30.7. Exercise C — revocation with replication lag

~~~text
T0: Primary commits revoke Token O
T0+4s: Replica A applies revoke
T0+15s: Replica B applies revoke
T0+16s: RS B caches a stale active response from in-flight read
T0+30s: RS B eventually rejects O
~~~

Identify the potential failure points, what revoke detection lag is, why AS availability does not prove correctness, and how to test cache generation fencing.

### 30.8. Exercise D — AS outage and error semantics

The AS pool is exhausted; all token-store reads time out. Write the expected results for:

- RS protected request without a Bearer token.
- RS request with an opaque token, cache miss.
- RS request with a token and fresh introspection cache hit.
- AS endpoint receiving an unauthenticated introspection caller.
- Client sending a token already confirmed `active:false` by the AS before the outage.

For each case, state which AS/store/RS metrics will increment, which errors must not be marked as inactive, and the fail-closed conditions.

### 30.9. Exercise E — DR security canary

Create synthetic tokens A (active), R (revoked after backup), E (expired), and T (tenant disabled after backup). Restore the backup into an isolated environment, replay the event log, and inspect the RFC 7662 output. Explain when traffic can be reopened and why DB health/HTTP 200 are not enough.

**Remember:** **Monitoring the token store** means monitoring the **source of truth for opaque access tokens at the AS** and the entire path from issuance, introspection, and revocation to retention/DR. Do not confuse **stored rows**, **active inventory**, **AS active introspection responses**, and **RS authenticated requests**. Key metrics must cover read/write latency, commits, pools/locks, indexes/partitions, disk growth, cleanup-eligible backlog, replica lag, cache freshness, and revocation propagation. An AS/DB technical error **is not an inactive token**; when state is unverifiable, the Resource Server must **fail closed** if it lacks unexpired evidence. Do not place raw Bearer tokens/Client secrets into SQL logs, metrics, traces, or unprotected backups; restoring the store must prove revoked tokens do not resurrect.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html)
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)
- [PostgreSQL — Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html)
- [PostgreSQL — VACUUM](https://www.postgresql.org/docs/current/sql-vacuum.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)