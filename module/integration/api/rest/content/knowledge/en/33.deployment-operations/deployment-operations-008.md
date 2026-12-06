# Rolling Deployments, Canaries, and Multi-Version Data Compatibility

Deploying a new REST API version is rarely an instantaneous swap of every server. For minutes or hours, the same system can simultaneously run **V1 pods**, **V2 pods**, **background jobs running old code**, **un-upgraded clients**, and a **shared database**. If V2 alters table access or writes state that V1 cannot understand, requests crossing versions can fail even though each version passed isolated testing.

This lesson belongs to the **Deployment and Operations** chapter of the **INTEGRATION_API_REST** module. Learners design REST APIs with explicit data contracts, deploy safely via **rolling deployments**, validate **canaries**, execute **expand–migrate–contract** for data, and verify rollback using Java/Spring, PostgreSQL, and Kubernetes or equivalent technologies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish rolling deployments, canaries, and blue–green deployments, and recognize when two versions run concurrently.
2. Configure readiness, liveness, graceful shutdown, and rollout strategies to minimize errors during pod replacement.
3. Evaluate compatibility across HTTP requests/responses, OpenAPI, database schemas, events, caches, and configs between V1 and V2.
4. Plan database changes in **expand → migrate → contract** phases with cross-version read/write verification.
5. Define canary percentage step-ups, rollout halt criteria, and the limits of rollback.
6. Write contract tests and integration tests using data created by another version; author actionable deployment and recovery runbooks.

## 2. Understanding Compatibility During a Rollout

Consider an order management system:

```text
Client / Mobile / Partner
          |
          v
      API Gateway
          |
       /-----\
      v       v
  Orders V1  Orders V2
      \       /
       \     /
      PostgreSQL
          |
     Workers V1/V2
```

A `POST /orders` may hit V2, persist data to PostgreSQL, and the follow-up `GET /orders/{id}` may be routed by the gateway to V1. Users do not care which pod handled which call; they expect a unified contract and consistent state.

Evaluate each **compatibility direction** independently:

| Surface | Question while multiple versions coexist |
|---|---|
| Old client → V2 API | Does V2 still accept old requests, old headers, and old enums? |
| New client → V1 API | Can a new client hit an endpoint or send a field V1 does not understand? |
| V1 reads V2 writes | Does V2 write values/formats rejected by V1 parsers, entities, or constraints? |
| V2 reads V1 writes | Does V2 assume a new column is always populated even when V1 never writes it? |
| Concurrent V1/V2 writes | Is there protection against lost updates or broken business invariants? |
| Old worker ↔ new events | Are event schemas, topics, enums, and idempotency compatible? |
| Cache/session/jobs | Are keys and serialized payloads readable across both versions? |
| Rollback | Once V2 has written real data, can V1 still operate accurately if traffic returns? |

**Green builds and passing application health do not prove compatibility.** A deployment can pass readiness probes yet fail on a rare endpoint or crash when V1 reads a new row written by V2.

## 3. How Do Rolling, Canary, and Blue–Green Deployments Differ?

### 3.1. Rolling Deployment

Rolling deployment gradually replaces old instances with new ones. For example, with four replicas:

```mermaid
flowchart LR
    S1["4 V1"] --> S2["3 V1 + 1 V2"]
    S2 --> S3["2 V1 + 2 V2"]
    S3 --> S4["1 V1 + 3 V2"]
    S4 --> S5["4 V2"]
```

Kubernetes checks new pod readiness before scaling down old pods per the configured strategy. During the overlap, every `Ready` pod selected by the Service can receive traffic. Rolling deployment **does not natively send exactly 5% of requests to the new version**, nor does it isolate evaluation to a chosen user cohort.

Its strength is operational simplicity within a single Deployment. The trade-off is that V1/V2 must stay compatible throughout the entire overlap window, and rolling back via the old image is safe only if data, caches, jobs, and schemas remain compatible.

### 3.2. Canary Deployment

Canary sends a small slice of real traffic to the new version before widening exposure. For example:

```mermaid
flowchart LR
    U["Client"] --> G["Ingress / Gateway"]
    G -->|"95% requests"| V1["Orders V1 — baseline"]
    G -->|"5% requests"| V2["Orders V2 — canary"]
    V1 --> DB["Shared DB"]
    V2 --> DB
```

The 95/5 split holds only according to routing implementation and traffic patterns; at low request volumes, observed splits can drift. Traffic can be routed by request weights, tenant allowlists, cookies, internal headers, or beta cohorts, each carrying its own sampling bias.

Canary works well to measure error rates, latencies, correctness, and business KPIs under real traffic before ramping 5% → 25% → 50% → 100% across gates. Yet because both share **the same database and dependencies**, bad writes from the 5% canary can still break the 95% V1 traffic. A canary is not an isolated data sandbox.

### 3.3. Blue–Green and Feature Flags

**Blue–green** maintains two serving environments (live blue, new green), switching routing from blue to green once green passes verification. This allows rapid traffic switches and routing reversal, though the **shared database** still requires compatibility and can complicate rollbacks.

**Feature flags** decouple code deployment from behavior activation. For instance, V2 may support a new response field while holding off new business states until every consumer upgrades. Flags need owners, targeted audiences, monitoring, and fast kill switches; never use flags to disable authentication or authorization.

| Criterion | Rolling | Canary | Blue–green |
|---|---|---|---|
| Primary goal | Gradually replace replicas | Control risk using small traffic slices and metrics | Switch traffic between two environments |
| V1/V2 overlap required? | Yes during rollout | Yes during evaluation | Yes during prep/cutover |
| %/cohort traffic control | Not built into standard Deployment | Yes, requires gateway/service mesh/rollout tool | Typically switches most or all traffic |
| Fast reversal | Swap image/revision if still compatible | Drop canary to 0 if data remains safe | Shift routing back to blue if dependencies match |
| Shared database risk? | Yes | Yes | Yes |

In practice these combine: rolling updates inside a canary Deployment, canary weights to ramp traffic, and feature flags to defer activating new business behavior.

## 4. Rolling Updates with Kubernetes and Spring Boot

### 4.1. Illustrative Deployment Configuration

Assume Spring Boot includes Actuator and health probe endpoints. Example YAML:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.invalid/orders-api:2.3.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: "250m"
              memory: "384Mi"
            limits:
              memory: "768Mi"
```

This is an illustrative config, not a universal manifest for every cluster. `maxSurge: 1` permits at most one extra pod above desired replicas during rollout; `maxUnavailable: 0` aims to preserve available replicas throughout. The cluster must have capacity for the extra pod; lacking CPU, quotas, or capacity stalls the rollout even when unavailability is set to zero.

Validate resource limits, startup durations, and graceful termination using real measurements. When traffic flows through a single Service, Kubernetes load balancing does not guarantee exact percentage splits to replace a proper canary controller.

### 4.2. Separate Responsibilities for Health Probes

| Probe | Question | What not to do |
|---|---|---|
| `startupProbe` | Has the app started enough to begin regular checks? | Kill slow-starting apps before reasonable warmup |
| `readinessProbe` | Can this instance **accept new traffic** right now? | Report ready before essential resources initialize |
| `livenessProbe` | Is the process stuck needing a restart, or still recoverable? | Couple liveness to DB/HTTP providers, causing cluster-wide restarts on downstream outages |

With Spring Boot Actuator, example config:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Spring Boot exposes `/actuator/health/liveness` and `/actuator/health/readiness` when configured accordingly. Exact paths and management ports depend on deployment config; adjust probes if Actuator runs on another port or base path. Never expose sensitive Actuator management endpoints to the Internet.

Readiness should reflect conditions **truly required to handle requests**, yet pulling every flaky dependency into readiness can eject all pods from the Service simultaneously and worsen outages. Liveness should check local process progress, not PostgreSQL or payment provider availability.

### 4.3. Graceful Shutdown and In-Flight Requests

When a pod is deleted, Kubernetes starts termination; the app must stop taking new requests, give active requests time to finish, and close resources cleanly. `server.shutdown=graceful` supports this in Spring Boot depending on embedded server and version.

Verify under real load:

1. Pod is marked terminating and gradually removed from routing as endpoints/Services update.
2. New requests route to other ready pods; status propagation across proxies/ingresses/meshes still has lag.
3. Active requests get time to complete within termination limits; long-running work needs deadlines or async designs.
4. Background workers and queue consumers stop claiming new jobs, finish or return incomplete work using retries/idempotency.
5. Once `terminationGracePeriodSeconds` expires, the process can be force-killed; never assume every request finishes.

If a payment committed at the provider while the client lost the response due to a killed pod, the client will retry; the API needs **idempotency**, status lookup, and audit logs—not merely a longer grace period.

## 5. REST API Compatibility Under the HTTP Contract

Most rollout failures come not from deployment manifests, but from **contract divergence across versions**.

### 5.1. Changes Usually Safe for Incremental Rollout

| Change | Compatibility condition |
|---|---|
| Add a new endpoint | Old clients are unaffected; new clients call only once V2 covers traffic or routes explicitly to V2 |
| Add an **optional** response field | Old clients must ignore unknown fields; test strict mobile/SDK parsers |
| Add an optional request field | V2 applies a default when old clients omit it; V1 must handle new clients if traffic can hit V1 |
| Add a structured error code | Clients still honor HTTP status codes rather than expecting only one error code |
| Add a new header | Proxies and clients do not alter behavior unexpectedly |
| Internal refactor keeping contract intact | Still test behavior, latency, errors, and state side effects |

Never claim "adding a JSON field is always backward-compatible". Some clients configure JSON decoders to fail on unknown properties, enforce strict schema validation, or switch on enums without a default branch. Verify compatibility with **real consumers**, not just because JSON allows extra keys syntactically.

### 5.2. Changes Likely to Break Older Clients

- Renaming or removing fields, changing data types (`amount` from number to string), changing field semantics.
- Turning an optional request field into **required**.
- Adding enum values when older clients use exhaustive switches without an unknown fallback.
- Changing HTTP `200` to `202` when clients expect synchronous completion.
- Altering response bodies, content types, pagination/cursor semantics, or `400/409/422` errors.
- Changing paths, HTTP methods, auth scopes, or authorization policies before upgrading clients.
- Altering idempotency key semantics, retention windows, or retry behavior.

Suppose V2 adds `deliveryNote` to orders:

```json
{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "PAID",
  "amount": 150000,
  "deliveryNote": "Call before delivery"
}
```

If V1 clients expect `id/status/amount` and ignore unknown fields, this response is compatible. If clients validate with strict schemas banning extra properties, update clients first, use flexible deserializers, or version the API appropriately.

**Bidirectional traffic:** During a rolling rollout, a V2 client may send `deliveryNote` to a V1 server. If V1 rejects or silently drops the field, requests fail or lose intent. Never let clients rely on new features until routing/rollout ensures requests reach servers supporting them; feature flags or versioned routing are options.

### 5.3. API Versioning Does Not Eliminate Overlap

You can expose `/v1/orders` and `/v2/orders`, or version via media types/headers per contract. That separates client contracts, yet **databases, events, caches, and background workers remain shared** unless explicitly split. Keeping `/v1` stable does not mean V2 can drop a database column still read by old binaries.

Publish clear OpenAPI contracts per version. Run diff checks to catch removed/retyped fields, new required request fields, new enums, or changed response statuses; follow with **consumer-driven contract tests** for key clients/SDKs. OpenAPI diffs help yet cannot verify business semantics or concurrency rules.

## 6. Data Compatibility: The Expand–Migrate–Contract Principle

The database schema is where V1 and V2 collide directly. A schema change is rollout-safe only when **every active version can read and write data under the schema at that point in time** while business invariants hold.

```mermaid
flowchart LR
    E["EXPAND<br/>Add compatible schema"] --> M["MIGRATE<br/>Update code, backfill, observe"]
    M --> C["CONTRACT<br/>Drop old schema once zero consumers remain"]
```

These three phases are **not three consecutive SQL statements in one deployment**. They typically span multiple releases, especially when rollback capability must be preserved.

### 6.1. Additive Change: Adding an Optional Column

V1 has table:

```sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
```

V2 needs delivery notes. Expand step:

```sql
ALTER TABLE orders
    ADD COLUMN delivery_note text;
```

The new column is nullable; V1 ignores it. V2 must handle `delivery_note IS NULL` gracefully without a note. Never immediately add `NOT NULL` without a safe default, or break V1 `INSERT` statements.

Migrate step: run V1 and V2 together, verify V1 reads rows written by V2, and verify V2 behaves properly on V1 rows lacking `delivery_note`. If historical defaults are needed, run monitored batch backfills.

Contract step: tighten constraints or remove fallback code only after confirming all writers and historical rows satisfy invariants. Adding a column is simple; **renaming or changing a column's semantics** takes more releases.

### 6.2. Never Rename a Column in One Statement While V1 Runs

Suppose V1 uses `customers.name` and V3 wants `customers.display_name`. This direct statement immediately breaks V1:

```sql
ALTER TABLE customers
    RENAME COLUMN name TO display_name;
```

V1 queries referencing `name` fail with `column does not exist`. A safer progression:

| Phase/release | Database | Code running in phase | Invariant to preserve |
|---|---|---|---|
| **E1 — Expand** | Add `display_name nullable`, keep `name NOT NULL` | V1 only or V1+V2 | V1 continues operating normally |
| **E2 — V2** | Both columns | V2 **reads `name` as source of truth**, writes **both `name` and `display_name`** in the same transaction | V1 still reads/writes `name`; V2 does not depend on the new value yet |
| **M1 — Backfill** | Sync `display_name` from `name` in batches | Only after **all V1 writers** stopped or strict column sync exists | Prevent V1 updates to `name` from leaving `display_name` stale post-backfill |
| **M2 — V3** | Both columns hold valid data | V3 reads `display_name` (fallback if policy allows), still dual-writes both columns | Rollback to V2 still reads accurate `name` |
| **C1 — V4** | Before dropping writes to `name`, drop `NOT NULL` on old column and confirm new column is backfilled | Only once V1/V2 and all `name` readers are gone, V4 writes `display_name` only | No rollback needed to versions reading `name`; any concurrent V3 tolerates `name IS NULL` |
| **C2 — Contract** | Verify before dropping `name`; add needed constraints/indexes | Only V4+ knows `display_name` | Zero binaries, jobs, migrations, reports, or consumers reference `name` |

If backfill runs while V1 still updates `name`, V2 reads the accurate old name yet `display_name` drifts out of sync. **Never switch V3 to read the new column without synchronization guarantees.** Carefully engineered database triggers, CDC, or deferring cutover until V1 stops writing are options; the table above defers cutover for simpler verification.

Before V4 stops writing `name`, relax the old column's `NOT NULL` constraint (e.g., `ALTER TABLE customers ALTER COLUMN name DROP NOT NULL;`), otherwise V4 `INSERT`s omitting `name` fail. Ensure any remaining V3 safely reads `name = NULL` (including mappers/validators), and verify V4 → V3 rollback on V4-created rows. If you cannot guarantee that, keep **dual-writing** in V4 and delay the switch; never roll back to V1/V2 reading `name` once V4 creates rows missing the old column.

Run backfill in bounded batches rather than a single table-wide `UPDATE` holding long locks:

```sql
-- PostgreSQL: example updating one primary-key-ordered batch.
WITH batch AS (
    SELECT id
    FROM customers
    WHERE display_name IS DISTINCT FROM name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE customers AS c
SET display_name = c.name
FROM batch
WHERE c.id = batch.id;
```

Loop with pacing/load caps until zero rows differ; verify completion and detect lingering old writers. `SKIP LOCKED` only prevents workers from blocking on each other's rows—it does not replace consistency checks or guard against competing writers. Execute in short transactions while monitoring lock waits, WAL, and replication lag.

### 6.3. Illustrative V2 Java/Spring Dual-Write

V2 still reads the old column while V1 writers may remain:

```java
@Service
public class CustomerNameService {
    private final CustomerRepository customers;

    public CustomerNameService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional
    public void rename(UUID customerId, String newName) {
        Customer customer = customers.findById(customerId)
            .orElseThrow(() -> new EntityNotFoundException(
                "Customer not found"));

        // V2 phase: name stays authoritative while V1 still runs.
        customer.setName(newName);
        customer.setDisplayName(newName);

        // Single DB transaction updates both fields.
        // Add @Version or conditional update to prevent lost updates.
    }

    @Transactional(readOnly = true)
    public String readName(UUID customerId) {
        return customers.findById(customerId)
            .orElseThrow()
            .getName();
    }
}
```

This snippet assumes the entity maps both columns and the repository supports JPA. The core requirement is **reading the source still updated by V1** and dual-writing within the same transaction; never assume `save()` equals `commit`. Under concurrent writes, add optimistic locking or proper locks to protect data.

Audit every writer: REST controllers, scheduled jobs, message consumers, import tools, batch scripts, and admin SQL. Checking that zero V1 HTTP pods remain is not enough if V1 workers or old cron jobs still modify `name`.

### 6.4. Other Risky Data Changes

| Change | Risk during mixed-version | Compatible path |
|---|---|---|
| Drop/rename column | V1 queries fail immediately | Expand with new column; migrate all consumers; contract later |
| Add `NOT NULL`/unique constraint | V1 writers omit field or legacy data violates rule | Backfill + update writers, verify zero violations before enforcing |
| Change field type | Old JDBC/JPA mappers fail to parse or overflow | Add new column/version, convert with verification |
| Add new enum/status | V1 `switch` rejects `RETURNING`/`REFUNDED` | Deploy unknown-tolerant readers first; enable producers later |
| Change keys/identifiers | Old caches, FKs, idempotency, client references break | Use mapping/double-read and multi-phase cutover |
| Remove values or merge states | V1 still depends on old semantics | Design shared state machine and mapping rules |
| Add index | Raises I/O, WAL, and migration time | Measure size, build off-peak; PostgreSQL `CONCURRENTLY` where appropriate |

In particular, migrations that delete or lose data usually **cannot be rolled back** simply by swapping app images. Reversible loss-risk operations require verified backups/snapshots, tested restores, and approved recovery procedures; never assume a `down` script recreates deleted data.

## 7. Migrations Must Be Ordered Around Rolling/Canary

Never deploy a new version requiring `display_name` before the expand migration adds it. Conversely, never drop `name` while V1 still runs.

A safe deployment order:

```mermaid
sequenceDiagram
    autonumber
    participant P as Pipeline
    participant D as PostgreSQL
    participant V1 as Orders/Jobs V1
    participant V2 as Orders/Jobs V2
    P->>D: Expand schema (compatible)
    D-->>P: Migration succeeded
    P->>V2: Deploy V2 pods, readiness check
    Note over V1,V2: Both versions use compatible schema
    P->>P: Canary metrics + contract checks
    P->>V2: Increase traffic / rolling to 100%
    P->>P: Verify no V1 API/worker consumers
    P->>D: Backfill / verify invariants
    P->>V2: Deploy readers/writers for new shape
    P->>D: Contract only after rollback window
```

Key rules:

- Run schema migrations **once via orchestration**, never letting every pod race on destructive migrations at startup. Flyway/Liquibase provide locking and history, yet still need clear execution ownership, failure monitoring, and handling for long DDL.
- DDL can acquire locks or disrupt production queries. Benchmark against representative data, set lock timeouts, and avoid unscheduled massive table rewrites.
- After each phase, enforce **measurable acceptance criteria**: column exists, old writers still succeed, backfill percentage, zero old consumers, working rollback path.
- Pausing or rolling back **application traffic** does not revert the schema. Compatible expand migrations normally **stay in place** during an app rollback.
- Run contract/drop only after the required rollback window expires and every dependency has upgraded.

### 7.1. Build a Compatibility Matrix Before Pressing Deploy

Example:

| App version | DB S0 (`name` only) | DB S1 (`name` + `display_name`) | DB S2 (`display_name` only) |
|---|---|---|---|
| V1 reads/writes `name` | Works | Works | **Broken** |
| V2 reads `name`, dual-writes | Broken (missing new column) | Works | **Broken** |
| V3 reads new, dual-writes | Broken | Works after backfill/sync | **Broken** |
| V4 reads/writes `display_name` only | Broken | Works **after** dropping `name NOT NULL` and zero old readers | Works |

Because V2 requires DB S1 before deploy, the pipeline must run expand before bumping the app. Because V1 breaks on DB S2, dropping `name` is valid only after V1/V2/V3 are gone and rollback to them is no longer needed.

The matrix must cover **app binaries, workers, migration jobs, reporting queries, and external consumers**. If an external SQL report still SELECTs `name`, contracting remains dangerous even when 100% of HTTP APIs run V4.

## 8. Canary: Traffic Design and Step-Up Gates

Illustrative flow with a gateway/service mesh supporting weighted routing:

```text
S0: V1 100%, V2 0%  → expand schema + readiness
S1: V1 99%, V2 1%   → smoke tests and internal cohort
S2: V1 95%, V2 5%   → evaluate core latency/error behavior
S3: V1 75%, V2 25%  → check capacity and endpoint/tenant diversity
S4: V1 50%, V2 50%  → compare under substantial load
S5: V1 0%, V2 100%  → post-rollout monitoring, maintain rollback window
```

This is an **illustrative schedule**, not universal percentages/durations for every system. Each step needs adequate observation time and sample size to detect critical regressions. A 1% canary at 20 requests/min might never touch rare endpoints or large-data tenants.

### 8.1. Mandatory Per-Version Metrics

| Group | Compare V2 canary against V1 baseline |
|---|---|
| HTTP | Request rate by route/method/status; unexpected `5xx`, `429`, `4xx` rates |
| Latency | p50/p95/p99 per key endpoint/flow; never look only at averages |
| Resources | CPU, memory, GC, thread pools, connection pools, pod restarts, saturation |
| Database | Query durations, lock waits, deadlocks, schema/SQL errors, replication lag, WAL |
| Business | Order success rate, payment success, duplicate operations, invalid state transitions |
| Dependencies | Timeouts, open circuit breakers, retry attempts, queue/outbox backlogs |
| Data | Parse errors, unknown enums, deserialization failures, unbackfilled row counts |
| Security | Unusual `401/403`, cross-tenant access denials, JWT/JWKS validation errors |

Tag metrics/logs/traces with **service version/build** using bounded-cardinality labels. Avoid high-cardinality metric labels like raw user IDs, request IDs, order IDs, or hundreds of thousands of tenant IDs. Use access-controlled traces/logs to investigate individual cases.

Never conclude V2 is worse solely from a higher canary error rate if route/tenant distributions differ from V1. **Stratify by route, load tier, tenant group, and release cohort**. Under thin samples, explicitly note uncertainty; use synthetic smoke tests or hold the canary longer before expanding.

### 8.2. Step-Up, Pause, and Rollback Gates

Illustrative SLO-aligned operational policy:

- **Proceed:** stable readiness, zero data/authorization errors, error rate and latency within bounds, sufficient sample coverage across core workflows.
- **Pause:** insufficient traffic to decide, missing metrics, minor unclassified anomalies, migration/backfill invariants incomplete.
- **Reduce traffic or roll back:** `5xx`/p95 exceeds thresholds, pod crash loops, rising DB deadlocks/lock waits, cross-tenant leaks, duplicate charges, schema incompatibilities, or other severe incidents.

Exact thresholds come from SLOs and business sensitivity. **Data correctness and security failures** deserve dedicated hard-stop gates rather than waiting for statistical sample thresholds like latency alerts.

Promotion/rollback can be automated via a rollout controller, yet **bad metric queries or checking HTTP 2xx alone can promote a broken release**. Runbooks must state who holds abort authority and how rollback is verified.

### 8.3. Sticky Routing, Sessions, and Hard-to-Measure Canaries

If clients hold stateful sessions or a new version changes cookie/session formats, random routing between V1 and V2 can let request 1 pass and request 2 fail. Sticky sessions reduce some errors yet make 5% of requests unequal to 5% of users, skewing metrics; they also fail to protect workers and shared DB data from mixed-version writes.

Prefer stateless services or compatible shared session storage, uniform token/JWT validation, and shared contracts. When routing cohorts by tenant/user, ensure public client-supplied headers cannot bypass authorization or access unreleased features.

## 9. Events, Caches, and Async Tasks

REST apps rarely stop at HTTP + database. Under mixed versions, **old consumers can receive messages emitted by new producers**.

### 9.1. Events and Queues

Suppose V2 emits:

```json
{
  "eventId": "f10c37d9-5051-4db3-a8f2-613fed665106",
  "type": "OrderStatusChanged",
  "schemaVersion": 2,
  "orderId": "11111111-1111-4111-8111-111111111111",
  "status": "RETURNING",
  "deliveryNote": "Call before delivery"
}
```

If V1 consumers only accept `PAID`, `PENDING`, and `CANCELLED`, receiving `RETURNING` can break parsers or enum switches. Adding `schemaVersion` **does not teach old consumers new schemas**. The safe order is usually:

1. Deploy readers/consumers capable of handling unknown fields and expanded statuses first.
2. Verify old consumers have drained or route versioned events separately.
3. Only after compatibility is confirmed, allow V2 producers to emit new fields/values.
4. Ensure retries/DLQs never duplicate effects: use event IDs, idempotency, and clear transaction boundaries.

When event semantics fundamentally change or old processing differs sharply, consider explicit versioned events/topics instead of forcing conflicting meanings into one schema.

### 9.2. Caches, Serialized Data, and Sessions

During rolling/canary deployments, both versions may share Redis/HTTP caches. Typical pitfalls:

- V2 writes a new cached shape that V1's deserializer cannot parse.
- Unversioned keys when semantics change; V1 receives values computed under V2 rules.
- Cached responses for tenant A served to tenant B due to missing partition keys or authorization checks.
- V2 stores only new fields in cache; after rollback, V1 hits `null` or parse failures.

Use compatible schemas or versioned key namespaces on semantic changes, bounded TTLs, invalidation plans, and cross-read tests. Cache key versioning must account for V1/V2 coexistence, warmup, and memory footprint. Caches must never override authorization if permissions were revoked; enforce authorization per request.

### 9.3. Background Jobs and Schedulers

V1 pods may keep running schedulers after V2 takes HTTP traffic. If both versions run independent schedulers, jobs can execute twice or old code can write legacy formats.

Enforce explicit job ownership: dedicated worker deployments, distributed locks/leases, queue claims, idempotency keys, and fencing tokens where needed. During draining, finish active jobs or make them safely retryable. Inventory all crons, outbox publishers, CDC consumers, batch imports, and admin scripts before contract migrations.

## 10. Correctness Under Concurrent V1 and V2 Writes

Suppose two APIs update the same order:

```text
T0: V1 reads Order(id=O1, status=PAID, version=7)
T1: V2 reads same Order version=7
T2: V2 updates deliveryNote, version=8
T3: V1 writes full stale entity, version=7 → risk overwriting new note
```

Using optimistic locking on `version`, V1's write at T3 must be rejected or resolved via conflict handling. If an ORM updates every column from a stale snapshot without concurrency control, V1 silently overwrites V2's new value even without breaking schema.

Conditional SQL update example:

```sql
UPDATE orders
SET status = :newStatus,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
```

The application checks the updated row count; `0` can indicate missing record, wrong tenant/permission, or stale version, handled per contract rather than retried blindly. Hibernate supports `@Version`, yet you must audit every update path including native SQL, batch updates, and jobs.

**Caution:** optimistic locking alone does not protect against V1 **ignoring a new field** and overwriting full rows via separate SQL or unversioned records. Test cross-version updates and standardize partial updates, null semantics, and state transitions.

### 10.1. Cross-Version Idempotency

For `POST /payments` or `POST /orders`, a client may time out on V2 and retry onto V1. If idempotency keys reside in pod memory, the retry creates a duplicate transaction.

Design:

- Store idempotency records in a shared durable backend, scoped by tenant/actor, endpoint, and payload fingerprint.
- V1 and V2 share identical namespaces, key semantics, TTLs, in-progress states, and replay results.
- Persisting idempotency records and business state must have atomicity guarantees or designed recovery workflows.
- Never auto-retry non-idempotent calls after timeouts when external providers may have executed them; query status or use stable provider idempotency keys.
- Audit records one committed business event per operation across multiple HTTP attempts and pods.

Even a 5% canary causes double charges if idempotency policies diverge incompatibly. Always test **V2 → V1** retry paths before widening traffic.

## 11. Security and Authorization Across Coordinating Versions

Rolling deployments are not merely binary swaps. Treat security changes as contract changes:

| Change | Overlap risk | Verification |
|---|---|---|
| JWT/JWKS key rotation | V1 lacks new `kid`, causing sporadic client failures | Both V1/V2 trust required public keys before IdP signs with new key |
| New scope/action | V1 lacks policy or V2 demands scope clients lack | Test `401/403` and route/tenant permissions |
| New tenant data model | V1 queries omit tenant column/scope | Cross-tenant integration tests across list/detail/write |
| New admin features | V1 exposes mismatched route or skips auth check | Feature flag + server authorization tested per version |
| Token/session serialization | V1 cannot decode V2 tokens/cookies | Test login and alternating V1↔V2 requests |
| Secret/config rotation | Old and new pods hold disjoint secrets | Overlap acceptance period, monitor, then revoke |

Never allow client-supplied canary cohort/route headers to bypass authorization. Routing headers must be normalized by trusted gateways or restricted to internal test flows. On rollback, never revert to a version carrying a severe security vulnerability just to restore traffic; use load shedding or a compatible hotfix instead.

## 12. Testing Before Deploying Multiple Versions

Testing one version in isolation misses critical overlap cases. Run at least a **version matrix** test suite:

| Test | System under test | What must hold |
|---|---|---|
| V1 + expanded DB | V1 on new schema | Old queries still read/write normally |
| V2 + expanded DB | V2 on new schema | V2 handles legacy rows lacking new fields |
| V2 write → V1 read | V1/V2 + shared DB | V1 parses V2-written data cleanly |
| V1 write → V2 read | V1/V2 + shared DB | V2 does not assume new fields are always populated |
| Concurrent V1/V2 writes | Both versions update same resource | Zero lost updates, invariants intact |
| V2 canary → rollback V1 | V2 writes data, traffic reverts to V1 | V1 still reads/writes/reconciles cleanly |
| Cross-version retry | Attempt 1 hits V2, attempt 2 hits V1 | Idempotency causes zero duplicate effects |
| JWT/scope/tenant | Multi-tenant tokens and data | Zero unexpected `401/403` spikes or data leaks |
| Async consumers | V2 publishes, V1 consumes | Never crashes on unknown fields/statuses |
| Cache/session | V2 writes, V1 reads and vice versa | Zero deserialization errors or tenant leaks |
| Pod draining | Kill pod mid-request/job | Zero lost work, safe retries, errors within SLO |
| Migration fail halfway | Mid-flight DDL/backfill error | Checkpointed, safely resumable, never breaks V1 |

Seed fixtures with multiple tenants, `NULL` in new columns, V1-created rows, V2-created rows, boundary enums/statuses, duplicate requests, and incomplete jobs. For PostgreSQL, use Testcontainers or production-like staging DBs to validate DDL/transactions/locking.

### 12.1. REST Contract Testing with Java/Spring

Example verifying V2 still accepts V1 requests omitting the new field:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersBackwardCompatibilityIT {

    @Autowired MockMvc mvc;

    @Test
    void oldClientCanCreateOrderWithoutDeliveryNote()
            throws Exception {
        mvc.perform(post("/api/orders")
                .with(jwt().jwt(jwt -> jwt.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "compat-order-01")
                .content("""
                    {
                      "customerId": "11111111-1111-4111-8111-111111111111",
                      "items": [
                        {"sku":"SKU-01","quantity":1}
                      ]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").exists());
    }
}
```

This example assumes `POST /api/orders` returns `201 Created`, customer and product fixtures are seeded, and Spring Security is configured; it is a skeleton needing fixtures and imports. Spring Security Test's `jwt()` mocks a principal to test authorization, **without verifying real JWT signatures/issuers/audiences**; separate auth tests remain required.

The test above verifies only **one direction**: V1 client → V2 API. To prove V2 writes → V1 reads, run both V1 and V2 binaries (e.g., two containers pointing to the same test DB), send calls to each container's URL, and assert data integrity. Unit tests on V2 classes alone cannot emulate V1 consumers/parsers.

### 12.2. Testing PostgreSQL Migrations

Required scenario:

```text
1. Start database at schema S0 and app V1.
2. Seed historical rows via V1 API; verify V1 contract.
3. Apply expand migration S1; V1 keeps working.
4. Start V2 against same DB; create/update rows via V2.
5. Read/update those rows via V1; verify zero data corruption.
6. Stop V1 writers/workers; run monitored backfill.
7. Start new-reader V3; verify it reads both old and new data.
8. Test V3 → V2 rollback within rollback window.
9. Test contract only after zero consumers of the old column remain.
```

With Flyway/Liquibase, test migrating from the **previous production schema**, not solely initializing fresh schemas from scratch. Test that migrations are safely rerunnable or have clear failure checkpoints; never arbitrarily edit released migrations.

### 12.3. Load Testing and Fault Injection

Simulate production-like load during rolling updates:

- Configure `maxSurge/maxUnavailable`, terminate old pods while HTTP requests are in flight.
- Inject slow V2 startup, failing readiness, or external provider timeouts.
- Compare p95/p99 latency, `5xx`, pool saturation, CPU, GC, and timed-out requests.
- Verify minimum available capacity while V2 pods warm up with cold caches.
- Send write requests with idempotency keys, drop connections right after DB commit, and retry against pods of the other version.
- Inject bad schemas or incompatible events; confirm canary gates block traffic step-up.

Never run fault tests risking real charges or exposing sensitive production data without proper isolation; use sandboxes/fixtures for heavy side effects.

## 13. Deployment and Rollback Runbook

A solid runbook states **exact action sequences, evidence, and decision gates**, instead of merely "if broken, roll back".

### Before Rollout

1. Lock immutable image version, configs, and schema migration list.
2. Review OpenAPI diffs, consumer contracts, and the V1/V2 version matrix; verify compatibility handling for any breaking changes.
3. Confirm expand schema is V1-compatible and tested on production-like data; prepare backup/restore plans for risky migrations.
4. Check extra pod capacity, readiness/liveness/startup/graceful shutdown, timeouts, resource limits, and release-labeled dashboards.
5. Confirm monitoring owner, promotion gates, abort criteria, rollback authority, and incident contacts.

### During Rollout

1. Run **expand migration** first; verify V1 queries and health.
2. Start V2, wait for readiness; run synthetic smoke tests across critical endpoints.
3. Route a small canary, compare metrics against V1, and test cross-version data reads.
4. Step up traffic at gates only with evidence, watching DB, queues, auth, latency, and business KPIs.
5. Inventory V1 workers, schedulers, and consumers before disabling legacy read/write paths.
6. Even at 100% V2, maintain the defined monitoring and rollback window.

### When Halting or Rolling Back

1. Halt promotion and drop canary traffic to 0% or roll back image/revision per system strategy.
2. Verify V1 can read **data written by V2**, with zero incompatible enums/statuses/column formats.
3. **Never auto-run down-migrations** dropping columns or restoring data without impact verification. Safe expand schemas should normally stay.
4. Disable feature flags that turned on new behavior if they create V1-unreadable data.
5. Inspect backlogs, in-flight jobs, payment/outbox/idempotency tables, and reconcile requests with ambiguous outcomes.
6. Record the incident, isolate bugs via versioned metrics/traces, and re-rollout only after fixing and adding regression tests.

### After Rollout

Verify zero legacy dependencies remain, complete backfill/consistency validation, re-measure SLOs, and clean up expired flags. Schedule contract migrations only after retiring every legacy schema consumer and passing the incompatible-rollback window.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rename/drop column in same release as V2 rollout | V1 queries fail while still serving | Expand–migrate–contract across releases |
| V2 reads new field assuming `NOT NULL` | Old rows written by V1 crash | Nullable/default/fallback, backfill before enforcing |
| Treating 5% canary as system isolation | V2 writes into shared DB, breaking V1 | Test cross-version data and control producer behavior |
| Ramping traffic purely on green `/health` | Business/authorization errors go unnoticed | Canary metrics + contract + business checks |
| Rolling back image and assuming state reverted | V2 data/schema/events persist | Verify rollback compatibility, decouple DB contracts |
| New clients send new fields while V1 still serves | Requests ignored/rejected or corrupted | Version routing, flags, staged client rollout |
| Emit new enums/statuses as soon as V2 deploys | V1 readers/workers fail deserialization | Reader-first, producer-later |
| Counting only V1 HTTP pods | Old jobs/consumers still mutate data | Inventory all writers/consumers |
| Coupling liveness to the database | DB blip causes restart storm | Keep liveness independent, tune readiness carefully |
| Skipping worker drain on scale-down | Lost jobs or uncontrolled duplicate work | Leases, idempotency, retries, graceful shutdown |
| Controlling canary via unauthenticated client headers | Unauthorized access to unreleased features | Gateway trust boundary and independent authorization |
| Keeping fallbacks/dual-writes forever | Growing complexity and drift risk | Track owners, deadlines, and explicit contract gates |

## 15. Hands-On Exercises

### Exercise 1 — Distinguish Rolling and Canary

A REST API has 6 V1 replicas preparing for V2. You set `maxSurge=2` and `maxUnavailable=1`. Describe capacity bounds and intermediate states during rollout. What component is needed if the goal is sending exactly 5% of requests to V2 for 30 minutes before stepping up on metrics? Why does pod replica ratio not guarantee an exact 5% request split?

*Hint:* rolling strategies control pod replica availability; weighted request splitting requires a gateway/service mesh or rollout controller. Pod ratios diverge from traffic splits due to sticky sessions, connection reuse, and routing behavior.

### Exercise 2 — Author a Three-Phase Migration

V1 uses `users.full_name NOT NULL`; V2 wants `users.display_name`. Design the releases to add the column, dual-write, pick the authoritative read source, backfill, drain old writers, switch readers, and finally drop the old column. State clearly during which phases rollback to V1/V2 works and when it no longer does.

*Self-evaluation criteria:* V1 never queries a dropped column, readers never switch to `display_name` while stale, old column writes never stop before readers/rollbacks retire, and backfills bound load and errors.

### Exercise 3 — Verify JSON/API Contracts

V2 adds `deliveryNote` and order status `RETURNING`. Suppose V1 clients tolerate unknown response fields yet break on the `RETURNING` enum. Propose a staged reader-first/producer-later rollout using feature flags, contract tests, and producer activation criteria. Write at least 5 HTTP/JSON tests covering old requests, new requests, new responses, and retries.

### Exercise 4 — Canary with Elevated Latency

V2 receives 5% traffic, and p95 latency on `GET /orders` is 40% higher than V1, yet canary request count is small and comes mostly from one large-data tenant. Do you ramp to 25%? Specify extra data to collect, tenant/endpoint stratification, pause gates, and experiments to determine whether V2 has a query/index bug or traffic skew.

*Hint:* never ramp before understanding the cause; gather adequate samples comparing matched workload distributions while checking correctness and DB metrics.

### Exercise 5 — Rollback After Writing Data

V2 emitted `OrderStatusChanged(status=RETURNING)`, which V1 workers cannot parse. After 10 minutes, the canary rolls back. Design recovery procedures for event backlogs, consumer routing/schema compatibility, idempotency, and duplicate side-effect prevention. Contrast application traffic rollback against recovering already-emitted business state.

## 16. Safe Release Checklist

- [ ] Built V1/V2 coexistence matrix across schema, REST contracts, events, caches, and workers.
- [ ] Expand DDL runs before code needing the new schema; new columns/constraints stay compatible with old writers.
- [ ] Read/write rules and backfills defined; never switch to new data sources while V1 can still update old ones out of sync.
- [ ] Contract/drop runs only after zero old consumers remain and the rollback window closes.
- [ ] REST/OpenAPI diffs and consumer contract tests verify requests/responses/statuses/enums across versions.
- [ ] Readiness, liveness, startup, graceful termination, and `maxSurge` headroom verified.
- [ ] Canary defines explicit routing strategy, stratified metrics, and promotion/rollback gates.
- [ ] Feature flags for new behavior have activation rules, owners, and cleanup deadlines.
- [ ] HTTP writes, outboxes, jobs, and payments preserve idempotency across pods/versions.
- [ ] Caches, queues, sessions, JWT/JWKS, background workers, and tenant authorization have compatibility tests.
- [ ] Tested V1 → V2 and V2 → V1, concurrent updates, timeouts, retries, and rollback after V2 wrote data.
- [ ] Runbook specifies halting new traffic, preserving expanded schemas, reconciling backlogs, and rollback recovery.
- [ ] Post-rollout observation runs long enough with evidence before executing contract migrations.

**Principle to remember:** During rolling deployments or canaries, **old and new versions are active actors concurrently reading and writing a live system**. Safe deployment demands *compatible contracts first*, *expanded schemas first*, *evidence-gated traffic ramps*, and *narrowing/removing legacy interfaces only once zero callers remain*. Application rollback is genuinely safe only when data and side effects already created by the newer version continue to be handled accurately.
