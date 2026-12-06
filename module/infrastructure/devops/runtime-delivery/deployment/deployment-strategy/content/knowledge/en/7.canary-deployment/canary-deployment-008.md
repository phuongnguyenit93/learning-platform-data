# Identifying Shared Database, Cache, or Dependency Impacts

## 1. Canary limits traffic, not every possible impact

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to choose between Recreate, Rolling Update, Blue-Green, and Canary based on downtime, resources, and risk; and practice shifting traffic, verifying health, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud. This lesson focuses on an important limitation of Canary: **shifting only a portion of traffic to the new version does not mean only that portion can be affected**.

Canary typically starts by routing a percentage of requests or a group of users to v2 while the rest stay on v1. For example, 5% of traffic goes to v2 and 95% to v1. This split bounds the number of requests handled directly by new code, yet both versions may share databases, caches, queues, object storage, identity providers, or payment services.

A v2 request can write data that v1 later reads. A v2 worker can emit events that v1 consumers do not understand. A database migration can lock tables used by both versions. A new cache key format can overwrite values read by v1. These effects can spill over to users routed through v1, even though they never sent a single request to v2.

After this lesson, you should be able to:

- Distinguish Canary traffic scope from actual blast radius.
- Identify shared touchpoints between v1 and v2 across databases, caches, queues, and external services.
- Predict how data or side effects from v2 propagate to v1 requests/workers.
- Design write limits, namespaces, quotas, routing, and telemetry to reduce risk.
- Define stop conditions, rollback steps, and data handling for artifacts generated during Canary.

## 2. Three impact scopes to separate

When evaluating Canary, do not merely ask "what percentage of requests hit v2?" Separate impacts into three layers:

1. **Request-layer impact:** requests routed to v2 may hit code bugs, wrong responses, or higher latency. This is the layer most directly described by Canary traffic share.
2. **Shared-state-layer impact:** v2 reads/writes databases, caches, queues, or objects also used by v1. A state change can impact requests on both versions.
3. **Dependency and resource-layer impact:** v1 and v2 share connection pools, database CPU, external API quotas, thread pools, queue throughput, or cluster limits. v2 can overload dependencies and degrade or break v1 as well.

```mermaid
flowchart TD
    U[Users / clients] --> R[Gateway / load balancer]
    R -->|e.g. 95%| V1[Application v1]
    R -->|e.g. 5%| V2[Application v2]
    V1 --> DB[(Shared database)]
    V2 --> DB
    V1 --> C[(Shared cache)]
    V2 --> C
    V1 --> Q[Queue / event stream]
    V2 --> Q
    V1 --> X[Dependent service]
    V2 --> X
    Q --> W[Workers / consumers]
```

This diagram illustrates intersection paths. It does not imply every system shares all components or that queues always deliver events to both consumers. Verify actual topology, competing-consumer vs. pub-sub semantics, and access permissions for each version.

## 3. Why doesn't 5% traffic mean a 5% blast radius?

Canary percentage usually measures routed requests within a time window. Blast radius also depends on what data requests modify, the number of shared components, operation types, indirectly affected users, and time before detection.

For example, an ordering system processes 100,000 requests per hour. 5% equals 5,000 requests to v2. If those 5,000 requests only display a new label in responses without writing shared state, most bugs remain confined to those requests. However, if one v2 request writes a new enum `AWAITING_PAYMENT` into the `orders` table, v1 may read thousands of updated rows and fail on other requests. The blast radius is no longer proportional to 5% traffic.

Typical scenarios:

| v2 change | Direct impact | Can it affect v1? | Why |
| --- | --- | --- | --- |
| v2 response shows wrong label, no data writes | Requests routed to v2 | Usually minimal, if responses aren't cached/shared | Bug stays mostly inside v2's execution path |
| v2 writes new enum into shared table | Records updated by v2 | Yes | v1 may read the record and fail to recognize the enum |
| v2 changes serialization in same cache namespace | Keys written by v2 | Yes | v1 may read new values with old parser and fail |
| v2 runs table-locking migration | DB operations during migration | Yes | Queries from both v1 and v2 can block on locks or timeout |
| v2 doubles calls to payment API | v2 requests and shared quota | Yes | Shared dependency may throttle v1 requests |
| v2 emits new event schema to shared topic | Consumers reading events | Yes | v1 consumers may reject or misprocess new events |

Therefore, do not calculate risk with naive multiplication like `5% × error rate`. Traffic share is only one factor. Evaluate **the full path from requests to shared state and dependencies**.

## 4. Shared database: where impacts cross traffic boundaries

### 4.1. v2 writes data that v1 cannot understand

Suppose v1 only supports order statuses `PENDING`, `PAID`, and `FAILED`. v2 adds `AWAITING_PAYMENT` and starts writing the new value into the `orders` table.

```text
Canary request -> v2 -> UPDATE orders.status = 'AWAITING_PAYMENT'
                                      |
                                      v
                              Shared database
                                      |
Normal request -> v1 <- SELECT orders.status
```

A subsequent request routed to v1 may read a record written by v2. If v1 code uses a `switch/case` without a fallback branch, responses may error, orders may disappear from UIs, or business state transitions may break. Even 5% of requests writing new data can break v1 requests that later read those records.

Before opening Canary, verify both directions:

- Can v2 read old records, null/default fields, and un-backfilled data?
- Can v1 read records written by v2, including enums, statuses, constraints, and field semantics?
- Do older clients accept new API/response payloads?
- Is rolling v2 back to v1 safe on the current schema and data?

### 4.2. Migrations can affect all versions

An `ALTER TABLE`, index creation, backfill, or constraint change can affect every application touching that table. Canary routing does not constrain the blast radius of DDL or locks. If a migration holds locks too long, both v1 and v2 experience latency spikes or timeouts. If a migration drops an old column, v1 can break even when 0% of new traffic reaches v2.

Prefer the **Expand → Migrate → Contract** workflow:

1. **Expand:** add columns/tables/fields so v1 keeps working; avoid deleting or altering the meaning of existing data.
2. **Migrate:** deploy v2 reading both old and new formats; backfill in bounded batches; monitor locks, replication lag, and query errors.
3. **Contract:** drop old structures only after no v1 instances, old clients, old workers, or rollback plans depend on them.

Do not bundle destructive migrations into a Canary release without a tested recovery plan. For large tables, evaluate online/low-lock index creation methods appropriate for your DBMS and version.

### 4.3. Dual-writes and side effects

If v2 writes both old and new fields simultaneously, define the source of truth. Partial failures—where one write succeeds and the other fails—can corrupt state. Use transactions, outbox patterns, idempotent retries, or reconciliation mechanisms; never assume two separate writes always succeed together.

For payments, emails, or webhooks, Canary requests create real side effects. Dropping v2 traffic to 0 does not cancel already-created transactions. Record idempotency keys, transaction IDs, event IDs, and compensation/reconciliation steps if new logic misfires.

## 5. Shared cache: format errors can break the old version

Caches are often treated as ephemeral, yet cached values frequently store sessions, carts, permissions, workflow states, or serialized objects. If v1 and v2 share keys with differing formats, they can corrupt each other's reads.

Example:

- v1 writes `cart:123` as JSON where `items` is an array.
- v2 writes the same key but changes `items` into an object keyed by `bySku`.
- The next request hits v1, reads `cart:123`, fails to parse the new format, and errors out.

Ways to mitigate risk:

- **Version cache keys:** use namespaces like `cart:v1:123` and `cart:v2:123` when formats are incompatible.
- **Compatible reads:** v2 can read both old and new formats; v1 must never receive the new format until it supports it.
- **Avoid overwriting shared keys:** do not swap serializers within the same namespace while two versions coexist.
- **Control TTL and warm-up:** know when keys expire, how database fallbacks behave, and the load surge from cache misses.
- **Verify sessions/tokens:** cached sessions may hold users on v1 while v2 updates values. Ensure both versions share a compatible format or conversion mechanism.

Never flush the entire cache to "clean up" if doing so triggers a cache stampede or overwhelms the database. When invalidation is needed, invalidate by namespace/batch while measuring cache misses and backend load.

## 6. Shared dependencies and resource limits

Even when databases and caches are compatible, v2 can still break v1 through shared dependencies or resources.

| Shared component | How v2 can impact it | Signals to monitor | Mitigation |
| --- | --- | --- | --- |
| Database connection pool | Opens too many connections or runs slow queries | Active connections, pool wait, query latency | Cap pool per version, control concurrency |
| Payment/partner API | Increases retries or call volume | 429, timeouts, quotas, business errors | Rate limits, backoff/jitter retries, idempotency |
| Queue/message broker | Publishes new events or spikes publish rate | Queue lag, consumer errors, DLQ | Versioned schemas, separate topics/consumers, producer limits |
| Object storage | Alters file formats or metadata | 4xx/5xx, access denied, object versions | Separate prefixes, metadata versioning, permission tests |
| Search index | Changes mappings or document schemas | Indexing errors, query latency, missing fields | Separate index versions, alias switching, planned reindexing |
| Identity/sessions | Alters token claims or serialization | Login failures, token validation errors | Compatible claims, staged key rotation |
| CPU/memory/nodes | v2 increases cluster resource usage | CPU throttling, OOM, Pending, saturation | Resource requests/limits, quotas, capacity headroom |

For example, v2 calls a partner API three times instead of once due to new retry logic. If the partner enforces a shared quota, v1 requests can start receiving HTTP 429 too. A Canary taking only 5% of traffic with unbounded retries can generate far more outbound requests than anticipated.

For critical dependencies, enforce timeouts, retry budgets, circuit breakers, concurrency limits, and per-service/version rate limits if supported. Retries must use backoff and jitter; never infinitely retry non-idempotent operations.

## 7. Mapping shared touchpoints before Canary

Before releasing, trace paths from clients to every component used by v1/v2. For each component, document:

- Shared or isolated?
- Read-only or read/write?
- Which version is writer/consumer?
- Is data or contract compatibility bidirectional?
- Can impact spill onto v1 requests or other tenants?
- Are metrics and limits in place to detect/prevent spillover?

Matrix template:

| Component | v1 | v2 | Shared? | Overlap risk | Required evidence |
| --- | --- | --- | --- | --- | --- |
| `orders` database | Read/write | Read/write | Yes | v1 reads new enum | Contract test of v1 reading v2-created records |
| Redis cart | Old serializer | New serializer | Yes | Deserialization failure | Versioned cache keys or compatibility tests |
| Payment API | One call | Up to 3 retries | Shared quota | Quota exhaustion affecting v1 | 429 metrics, retry budget, rate limits |
| Event topic | v1 consumer | v2 producer | Yes | Consumer fails to parse schema | Schema compatibility, DLQ, queue lag |
| Search index | v1 mapping | v2 mapping | Shared or split | Query errors or missing fields | Versioned index/alias, query tests |

If you do not know whether a dependency is shared, check runtime configuration, networking, IAM, endpoints, and telemetry. Never assume isolation simply because two Deployments or two namespaces are separate.

## 8. Isolation levels to reduce blast radius

Not every system needs full isolation of every dependency. Pick an isolation level suited to the change type and operational cost.

### 8.1. Cohort and routing limits

Canary by tenant, user, region, or header keeps test groups stable. For instance, an internal tenant always routes to v2 while others stay on v1. This aids group comparison, though it does not isolate databases if tenants share tables or resources.

Cap both percentages and absolute counts when appropriate. At high traffic, 1% can mean thousands of requests per minute. At low traffic, 10% may yield too few samples. Predefine maximum requests, users/tenants, route types, and test duration.

### 8.2. Separating data namespaces or schemas

You can create separate cache namespaces, topics, search indices, or schemas/databases for v2. This reduces format conflicts and write impacts, though data sync or conversion pipelines are needed if v2 must operate on production state. Separating Kubernetes namespaces does not create a data boundary; two namespaces can still connect to the same database/cache.

### 8.3. Shadow traffic and read-only validation

Shadow traffic sends copied requests to v2 to compare responses without returning v2 responses to users. Use this only on safe endpoints with writes and side effects blocked. If v2 sends payments, emails, or writes production data on shadow requests, duplicate transactions will occur.

You can run v2 in read-only mode, against database clones, or with mocked dependencies to validate queries/responses. Remember cloned data must be secured and may be stale; test outcomes do not fully prove production-data behavior.

### 8.4. Resource and permission limits

- Apply resource requests/limits, quotas, and controlled autoscaling for Canary workloads.
- Cap v2 connections and concurrency to avoid exhausting shared pools.
- Grant v2 least-privilege database/API permissions; disable migration or unnecessary write permissions during testing.
- Use dedicated rate limits and retry budgets if supported by your gateway/service mesh.
- Separate workers or consumer groups when testing new schemas; avoid having two versions process the same message unless semantics support it.

### 8.5. Separating writes from reads when needed

One option lets Canary read real data without committing business state, or write to an isolated test store. When real writes are enabled, require idempotency, cohort limits, auditing, and reconciliation. Avoid ad-hoc dual-writes between old/new schemas that can create data drift.

## 9. Phased Canary design

A sound Canary needs clear exposure steps, observation windows, and stop conditions. The following shares are examples only; select based on traffic, risk, and sampling speed.

| Stage | Example v2 traffic | Checks required before ramping |
| --- | ---: | --- |
| Internal | Internal staff / pilot tenants | Smoke tests, auth, logs, safe write paths |
| Small Canary | 1% | 5xx, latency, business bugs; no bad DB/cache/queue signals |
| Expansion 1 | 5% | Sufficient requests; no data bugs spilling to v1 |
| Expansion 2 | 20% | Dependencies and capacity stable; retries/connections within budget |
| Expansion 3 | 50% | Cohort outcomes match baseline; rollback remains viable |
| Completion | 100% | Observation window passed; overlap retirement and contract plan approved |

Each stage must record start/end timestamps, request counts, user/tenant counts, actual ratios, versioned metrics, and the release owner's decision. Do not ramp simply because a fixed timer expired if samples are short or background tasks remain unfinished.

## 10. Canary routing on Kubernetes

A Kubernetes Deployment manages replicas and a Service selects matching endpoints. Standard Services do not provide general weighted HTTP routing between two Deployments. Splitting traffic by percentage or cohort requires a Gateway API implementation, Ingress controller, service mesh, or cloud load balancer with support.

Conceptual example with Gateway API `HTTPRoute`, assuming the cluster has Gateway API and a weighted-backend Gateway controller installed:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-canary
  namespace: demo
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - backendRefs:
        - name: checkout-v1
          port: 80
          weight: 95
        - name: checkout-v2
          port: 80
          weight: 5
```

This is a routing configuration example, not a complete manifest for every cluster. Confirm Gateway/HTTPRoute CRDs are installed, the parent Gateway exists, both Services have Ready endpoints, the listener allows the route, and the controller enforces weights as expected. Weights reflect distribution ratios per the implementation's algorithm; actual request counts can fluctuate due to low volume, retries, connection reuse, session affinity, or load-balancing algorithms.

Before ramping up, measure actual requests by release. If Canary requires tenant-level routing, configure appropriate match/header rules or cohorting and verify users do not flip groups across requests.

## 11. Observability: monitor both v2 and impact on v1

Canary needs more than a dashboard for the new version. Compare v1 and v2, and watch shared dependencies to catch cascading impacts.

| Signal group | Metrics/logs to watch | Warning signs |
| --- | --- | --- |
| Routing | Request counts, actual ratios by version/cohort/route | v2 traffic deviates sharply from weight or cohorts drift |
| v2 application | 5xx, timeouts, p95/p99 latency, crashes/restarts | New errors or rising latency vs. baseline |
| v1 application | Identical metrics to v2, segmented by release | v1 errors after v2 writes data or starves dependencies |
| Database | Connection pools, query latency, lock waits, deadlocks, CPU, storage | Both v1 and v2 slow down, locks or connections spike |
| Cache | Hit/miss, evictions, deserialization errors, key versions | Sudden cache-miss spike, old parser failing |
| Queue/events | Publish rate, consumer lag, retries, DLQ, schema errors | v1 consumer rejects v2 events or backlog grows |
| External dependencies | 429s, timeouts, quotas, circuit breakers, retry counts | v2 causes throttling affecting v1 |
| Business | Payment success, accurate order creation, duplicates, refunds, reconciliation | HTTP 2xx yet corrupted business state |

Attach `release`, `version`, `route`, and `tenant/cohort` to metrics/logs/traces per your cardinality policy. Never blindly add user IDs or sensitive data as metric labels. For tenant-level diagnosis, use access-controlled traces/logs under data-protection rules.

Define stop conditions before release. Examples:

- v2 5xx rate exceeds the agreed threshold.
- v1 error rate rises after v2 starts writing new state.
- Query latency, lock waits, or connection pools breach safety limits.
- Cache deserialization errors, misses, or evictions spike abnormally.
- Queue lag, dead-letters, or consumer errors rise steadily.
- Payment/order success drops or duplicates appear.

Thresholds must derive from baselines, SLOs, request volume, and business latency. Never apply one generic 5xx or p95 cutoff across all services.

## 12. When Canary must stop: responding by impact type

When anomalies appear, classify the failure before choosing an action:

| Issue type | Immediate action | Next verification |
| --- | --- | --- |
| Bug isolated to v2 requests, no side effects | Drop v2 traffic to 0 or pause rollout | v2 logs/traces, config, image, and metrics |
| v2 writes data unreadable by v1 | Stop v2 writes/traffic; identify mutated records | v1 compatibility, affected rows, fix or backward-migration plan |
| Cache format conflict | Stop writing new key format; preserve data for forensics | Namespaces, serializers, TTL, and fallback to source of truth |
| Shared dependency overloaded | Cut v2 concurrency/retries or traffic; protect v1 | Quotas, pools, timeouts, circuit breakers, background load |
| Event consumer failures | Pause producer or route events appropriately; preserve messages | Schemas, DLQ, ordering, idempotent replayability |
| Migration/lock impacting whole system | Halt next migration steps if safe; follow DB runbook | Transactions, lock owners, DDL state, recovery plan |

Dropping v2 traffic to 0 only stops new routed requests from entering v2. It does not undo written records, published events, mutated cache keys, executed jobs, or external service transactions. After halting traffic, inspect and remediate lingering side effects.

## 13. Rolling back Canary with shared data

A complete rollback has at least two parts:

**Restoring request flow:** drop v2 weight to 0, remove Canary cohorts, or revert routes to v1; pause rollout if workloads are updating. Verify new requests stop hitting v2 and v1 endpoints have enough capacity.

**Restoring state and side effects:** identify records written by v2, executed migrations, modified cache keys, emitted events, queue backlogs, processed jobs, and external transactions. Decide whether to retain, fix, reconcile, or compensate per business rules.

Reference sequence:

1. **Halt expansion:** drop v2 traffic to 0 or a safe group; stop v2 producers/workers if they continue mutating state.
2. **Preserve evidence:** save release ID, timestamps, route configs, traces, migration versions, event IDs, and relevant metrics.
3. **Scope affected data:** query impacted records/events/cache entries by timestamp and release markers; avoid bulk edits before understanding relationships.
4. **Verify v1 viability:** confirm v1 handles the current schema and every value written by v2.
5. **Controlled recovery:** forward-fix, convert data, flush versioned cache namespaces, idempotently replay events, or compensate transactions as needed.
6. **Restore traffic:** reopen full v1 operations only when dependencies stabilize and business invariants pass.
7. **Post-rollback watch:** monitor v1/v2 errors, DB, cache, queues, and delayed side effects.

Never blindly roll back a database by restoring an old snapshot if doing so erases valid transactions committed after the snapshot. For critical data, prioritize data preservation and approved code/format fixes.

## 14. Practice: 5% Canary for the checkout service

A `checkout` service has two Deployments: v1 and v2. The Gateway routes 95% of requests to v1 and 5% to v2. Both versions share PostgreSQL, Redis, and an `orders` queue. v2 introduces three changes:

1. Writes a new enum `AWAITING_PAYMENT` into the orders table.
2. Changes the cart cache format while keeping the `cart:` prefix.
3. Calls the payment provider with up to three retries on timeout.

After 10 minutes, dashboards show v2 5xx remains low, yet v1 5xx spikes, cache deserialization errors surge, and the payment provider returns more 429s.

Answer:

1. Why does looking only at v2 5xx miss the true severity of the incident?
2. Through what path can v1 requests fail due to the new enum?
3. What risk arises from sharing a cache prefix between two different serializers?
4. Why can v2 retries cause throttling on v1 requests?
5. In what order would you stop Canary to minimize impact?
6. How would you locate orders written with `AWAITING_PAYMENT` and check whether v1 can handle them?
7. What must change before retrying: schema, cache namespace, retry budget, dashboards, and stop thresholds?

### Reference analysis guide

5% describes only the share of requests entering v2. v2 writes the new enum into the shared database; v1 requests reading those rows can fail. v2 also writes a new cache format under the same prefix, breaking v1 deserialization. Three retries amplify calls to the payment provider; the shared quota depletes and the provider returns 429s to both versions.

Initial action is setting v2 traffic to 0 or immediately shrinking the Canary cohort while stopping v2 workers/producers if any. Cap retries/concurrency to protect the payment provider. Next, query records modified by v2, test the v1 binary against those rows, and decide whether data can remain or needs conversion. Do not flush the entire cache; separate namespaces or invalidate by version after assessing DB load. Update v2 to use versioned cache keys, keep enums backward-compatible or refrain from writing new values until v1 supports them, and enforce retry budgets with backoff/jitter. Add version-segmented dashboards for both v1 and v2 alongside DB, cache, and provider metrics.

Reopen Canary only after tests prove v1/v2 compatibility with shared state, dependencies stabilize, and stop conditions are preconfigured. If v1 cannot be proven to read new data safely, deploy compatibility fixes before returning traffic.

## 15. Pre-Canary checklist

- [ ] Defined ratio/cohort and verified how actual routing behaves.
- [ ] Mapped intersections between v1/v2 and databases, caches, queues, object storage, and external dependencies.
- [ ] Tested v1 reading v2-written data and v2 reading legacy data.
- [ ] Migrations do not break the serving version; Contract step is properly deferred.
- [ ] Cache keys/serializers are compatible or versioned; warm-up/invalidation planned.
- [ ] Event schemas, producers/consumers, retries, DLQs, and idempotency checked.
- [ ] Shared dependencies have appropriate quotas, timeouts, retry budgets, concurrency limits, and circuit breakers.
- [ ] Release-segmented dashboards exist for both v1 and v2 plus shared dependency metrics.
- [ ] Stop thresholds, observation windows, sample targets, and stop authority established.
- [ ] Mechanism ready to drop v2 traffic to 0 and halt necessary workers/side effects.
- [ ] Plan in place for records, caches, events, and transactions created if rollback occurs.
- [ ] Rehearsed rollback in an appropriate environment and saved evidence.

Canary reduces direct exposure to new code by bounding traffic or cohorts. Actual impact also hinges on data and resources shared across versions. Before expanding Canary, check whether v2 can mutate state read by v1, overload dependencies needed by v1, or generate side effects escaping the test group. Only when shared touchpoints are understood, observed, and controlled does a Canary percentage become a meaningful risk boundary.
