# Ensuring Compatibility Between Regions Running Different Versions

> **Lesson Scope:** Multi-Region Deployment in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides maintaining communication and business serving capability when regions are running different application versions during rollout, failover, or rollback. The focus is on compatibility across APIs, data schemas, events, caches, configuration, replication, and per-region release workflows.

## 1. Why Can Regions Run Different Versions?

A multi-region system usually does not update all regions at the exact same moment. The operations team may deploy sequentially to reduce blast radius, validate one region before expanding, or keep one region on the old version as a fallback. During that time, different versions must participate together in one distributed system.

Example of a checkout service with two regions:

~~~text
                 Global DNS / Traffic Manager
                       /             \
                      /               \
              Region A                 Region B
              app v2                   app v1
              API v2                   API v1
              consumer v2              consumer v1
                  \                       /
                   \                     /
                    Shared event / data platform
~~~

When Region A has upgraded to v2 while Region B remains on v1, the following situations can occur:

- A request processed in Region A calls a service in Region B still running v1.
- Region A emits an event with a new field that a v1 consumer does not understand yet.
- A user is routed to Region B after failover, yet their session/cache was created by v2.
- The database schema has been expanded by the new release while the old application still reads/writes.
- Two regions write data concurrently using different logic.
- One region rolls back to v1 after another region has already written data in the new format.

This is **version skew**: components within the same system are not on the same version at the same point in time. Version skew is not always a bug; it is a normal state during gradual rollout, but it must be designed for and controlled.

The goal is not to force every region to always run the exact same image every second. The goal is to guarantee that every version combination permitted to coexist still communicates properly, handles data safely, and has a recovery path.

## 2. Compatibility Dimensions to Control

Multi-region compatibility is broader than two APIs both returning HTTP 200. You must inspect all contracts and states shared by multiple versions.

| Layer | Example difference between v1 and v2 | Risk when incompatible |
| --- | --- | --- |
| API/request/response | Adding fields, renaming fields, changing enums or status meanings | Old service fails to parse or misinterprets |
| Database schema | Adding columns, changing types, dropping columns | Old version cannot query or write |
| Event/message | v2 producer emits new schema, v1 consumer does not support it | Messages rejected, poisoned, or dropped |
| Cache/session | Changing serialization, key format, or token claims | Cache misses, deserialization errors, logouts, or wrong permissions |
| Configuration/feature flag | Two regions receive configs at different times | Inconsistent behavior |
| Protocol/library | TLS, compression, RPC, or client library changes | Connections between versions fail |
| Business semantics | Same field but changed meaning or calculation rules | Wrong transactions despite valid schema |
| Background jobs | Two versions run schedulers/consumers concurrently | Duplicate side effects, out-of-order processing |
| Replication/consistency | Different write logic, replication lag | Conflicts, stale reads, or split-brain |
| Identity/security | Token claims, key rotation, permission model changes | Other regions fail authentication/authorization |

A change can be structurally compatible yet semantically incompatible. For instance, the `status` field remains a string, but v2 adds `SETTLED_PENDING_RECONCILIATION`; if v1 defaults every unknown value to `FAILED`, the data still parses yet business logic fails.

Therefore, you must evaluate **wire compatibility**, **data compatibility**, and **semantic compatibility**.

## 3. Building an Allowed Version Skew Matrix

Before releasing, list the version combinations that can coexist. You do not need to support every imaginable combination; you need to support the real combinations that can appear during rollout, failover, and rollback.

Example:

| Component | Region A | Region B | Combination to verify |
| --- | --- | --- | --- |
| Checkout API | v2 | v1 | API v2 calling service v1 |
| Order consumer | v2 | v1 | Events emitted by v2 consumed by v1 |
| Database schema | Expanded S2 | Expanded S2 | Both v1 and v2 reading/writing S2 |
| Cache | key v2 | key v1 | No mis-deserialization or lost sessions |
| Feature flag | revision 42 | revision 41 | Are differing values safe |
| Gateway | route policy 2 | route policy 1 | Compatible routing and headers |
| Token | claim set v2 | validator v1 | Is the new token accepted by the old region? |

You can define a release matrix:

| Producer | Consumer | Supported? | Condition |
| --- | --- | --- | --- |
| v1 | v1 | Yes | Baseline |
| v1 | v2 | Yes | v2 reads old schema |
| v2 | v1 | Conditional | Emit only old fields/events until consumer v1 is upgraded |
| v2 | v2 | Yes | New contract |
| v2 rollback to v1 | Data schema S2 | Conditional | S2 retains structures required by v1 |
| v2 | consumer v1 after failover | Conditional | Backward-compatible message format |

Clearly mark combinations as **supported**, **supported only during transition**, and **prohibited**. If v2 is incompatible with v1, do not deploy v2 in one region while traffic or events can still reach v1 consumers.

## 4. API Compatibility Across Versions

### 4.1. Prefer Additive Changes

Changes that are generally easier to keep compatible:

- Adding optional response fields with sensible defaults.
- Adding new endpoints without replacing old endpoints.
- Adding optional query parameters.
- Expanding handling capability while preserving existing field meanings.
- Letting consumers ignore unknown fields if the contract permits.

High-risk changes:

- Renaming or removing fields currently in use.
- Changing types, formats, units, or nullability.
- Changing meanings of statuses or enums.
- Turning an optional field into a required field.
- Changing ordering or pagination rules.
- Changing authentication/authorization without a transition phase.
- Changing error codes or retry semantics such that old clients misbehave.

### 4.2. Example of a Compatible Response

v1 returns:

~~~json
{
  "orderId": "O-1001",
  "status": "CONFIRMED",
  "totalAmount": 125000
}
~~~

v2 can add optional fields:

~~~json
{
  "orderId": "O-1001",
  "status": "CONFIRMED",
  "totalAmount": 125000,
  "currency": "VND",
  "pricingVersion": "2"
}
~~~

Consumer v1 still works if it ignores unknown fields and lacks strict schema validation requiring an exact field count. Conversely, if v2 changes `totalAmount` from VND dong to cents while keeping the same name and type, that is a semantic change that breaks the contract even though the JSON is valid.

### 4.3. Consumer-Driven Contract Tests

Each service consumer should have contract tests for the requests/responses it depends on. Before release, verify:

- Provider v2 still satisfies contracts required by consumer v1.
- Consumer v2 still handles responses from provider v1 during transition.
- Unknown fields/enums are handled per clear policy.
- Timeouts, retries, pagination, error codes, and auth remain compatible.
- Contract tests run for regions or deployment profiles with differing configs if behavior varies.

Do not test only v2 calling v2. The most critical combination during rollout is v2 ↔ v1.

### 4.4. Version Negotiation

When a single contract cannot be maintained, you can use versioned endpoints, media types, or capability negotiation. However, define clear policies on:

- Default version.
- Deprecation timeline for old versions.
- How clients/services select versions.
- Behavior when a peer does not support a capability.
- Telemetry to see which consumers still use the old contract.

Do not create a new version just to hide a change that could be additive. Versioning increases the number of contracts to operate and test.

## 5. Compatible Database Schemas During Staggered Regional Rollouts

Databases are a high-risk point because multiple regions may share a database, use a replicated database cluster, or have separate synchronized databases per region.

### 5.1. Expand – Migrate – Contract

A safe workflow is typically split into three phases:

1. **Expand:** add new columns/tables/indexes in a way that does not break old code.
2. **Migrate:** deploy new code capable of compatible reads/writes, backfill data, and verify.
3. **Contract:** remove old structures only after all regions, workers, and consumers have stopped using them, the rollback window has expired, and approval is granted.

Example of renaming `customer_name` to `display_name`:

**Expand Phase**

~~~sql
ALTER TABLE customers ADD COLUMN display_name VARCHAR(200);
~~~

Keep the `customer_name` column so v1 continues functioning.

**Transition Phase**

v2 can read `display_name` if present, falling back to `customer_name`; on write, maintain data according to designed compatibility rules. Backfills run in batches with checkpoints and retry support.

**Contract Phase**

Drop `customer_name` only after verifying all regions run versions no longer depending on the old column, old consumers/jobs are gone, data is reconciled, and rolling back to v1 is no longer within policy.

Do not run destructive migrations simply because one region has moved to v2. Other regions may still run v1 or need to roll back to v1 after an incident.

### 5.2. Do Not Assume DDL Replicates Identically Across All Platforms

With database replication, understand how DDL is applied:

- Some systems replicate schema changes automatically.
- Some systems require running migrations separately on each cluster/region.
- Some systems support online DDL yet still incur locks or replication lag.
- Some systems have a primary writer and read replicas; migrations must follow platform ordering rules.

Verify migration state in each database/region. Do not run independent migrations in parallel across multiple regions if the platform requires a single migration owner or single primary writer.

### 5.3. Avoid Uncontrolled Dual-Writes

When needing to write both old and new columns, dual-writes can create inconsistency if one operation succeeds and the other fails. Ensure:

- Transactions if both updates live inside one transactional database.
- Outbox/CDC or workflows with retries and reconciliation if writing across different systems.
- Idempotency and checkpoints for backfills.
- Metrics measuring record mismatch rates.
- Rules defining the authoritative data source in each phase.

Do not enable dual-write in one region and assume every other region has the new data immediately.

## 6. Event and Message Compatibility Across Regions

In event-driven systems, one region may publish events while another region consumes them. Producers and consumers are frequently upgraded at different times.

### 6.1. Event Schema Change Rules

Prefer:

- Adding optional fields with clear defaults.
- Consumers ignoring unknown fields where appropriate.
- Preserving existing field types and meanings.
- Adding enum values only when all consumers handle unknown values safely.
- Using schema registry/compatibility checks if supported by the platform.
- Versioning events when additive changes are not possible.

Avoid:

- Renaming/removing fields currently used by consumers.
- Changing data types or units.
- Changing the meaning of an event type.
- Making a new field required before consumers are upgraded.
- Publishing v2 events that v1 consumers strictly parse and reject.

### 6.2. Consumer-First Rollout

A generally safe sequence:

1. Upgrade consumers to read both old and new events.
2. Verify new consumers in every processing region.
3. Upgrade producers to emit new events behind a feature flag or capability check.
4. Monitor lag, retries, and parse errors.
5. Once the compatibility window ends, stop emitting old events and clean up old code after approval.

If a v2 producer emits a schema that a v1 consumer does not understand, rollout can fail even when synchronous APIs appear healthy.

### 6.3. Event Replay and Retention

After failover, a region may need to replay messages from an older offset or checkpoint. Ensure:

- New consumers can process historical messages.
- Event schemas remain compatible across the entire retention window.
- Replay does not cause duplicate side effects.
- Idempotency keys and deduplication work across regions.
- Ordering per partition/aggregate is preserved per contract.
- Poison messages have dead-letter queues and handling procedures.

Do not remove old schemas from the registry or decoder code while old events can still be replayed.

## 7. Concurrent Data Writes and Multi-Region Consistency

Version compatibility is not enough if two regions write data concurrently under different rules.

### 7.1. Single-Writer and Multi-Writer

**Single-writer:** one region or database primary handles writes for a data scope. Other regions read or take over failover per procedure. This simplifies conflicts, but requires designing failover, fencing, and replication.

**Multi-writer:** multiple regions can write concurrently. This requires conflict resolution rules, version vectors/sequences, partition ownership, or appropriate synchronization mechanisms. If v1 and v2 apply different business rules, the same input can yield different states in two regions.

Do not enable multi-writer just to achieve active-active. Define which data can be written in multiple locations and how conflicts are resolved.

### 7.2. Version Skew in Business Logic

For example, v1 calculates delivery fees by straight-line distance; v2 uses travel time. When two regions both write orders, a request routed to A may store a v2 fee, while a retried request routed to B recalculates using v1.

To prevent inconsistent results:

- Attach the pricing/ruleset version to the transaction.
- Keep calculated results immutable across retries.
- Use idempotency keys to avoid recalculating side effects.
- Define which region or service has pricing authority.
- Do not recalculate already-committed data using current-version logic if business rules require preserving historical values.

### 7.3. Replication Lag and Read-After-Write

After a write in Region A, Region B may not yet see the new data due to replication lag. If the next request routes to B, the user may observe stale data.

Handle this using:

- Region-level session affinity for an appropriate duration.
- Read-your-writes tokens or consistency tokens.
- Reading from the primary when strong consistency is required.
- Retrying with backoff until a watermark/replication position is reached.
- Routing operations dependent on recently written data back to the owner region.
- Displaying a pending status if the business allows eventual consistency.

Do not assume shifting traffic to another region is transparent for all transactions. Check RPO, replication lag, and consistency models.

### 7.4. Split-Brain and Fencing

During failover, if both regions believe they are primary, split-brain can occur. You need leader election, leases, or fencing tokens to stop the old writer from continuing writes after ownership transfers.

A new version may interpret fencing tokens or lease formats differently from the old version; this is also a contract that must remain compatible during staggered regional rollouts.

## 8. Cache, Session, and Token Compatibility

Caches and sessions are often overlooked in version skew planning because they sit outside the primary database schema. Yet they can cause cross-region failover or routing to fail.

### 8.1. Cache Keys and Serialization

If v2 changes cache object structure, v1 may fail deserialization or misinterpret data. You can:

- Version cache keys, e.g., `checkout:v1:` and `checkout:v2:`.
- Use serialization formats with backward compatibility.
- Have v2 read both old and new formats during transition.
- Avoid writing new formats into namespaces still read by v1 if incompatible.
- Set clear TTLs and invalidation plans.

### 8.2. Sessions and Sticky Routing

If sessions are kept in local memory in one region, failover can lose sessions. If sessions are shared, verify both versions read/write the same schema. Sticky routing can reduce abrupt cross-region switches, but does not replace failover capability.

### 8.3. Tokens and Key Rotation

If v2 adds new claims to a token, v1 validators must ignore unknown claims or be upgraded beforehand. If v2 rotates signing keys, all regions must trust the new key before new tokens are issued.

A safe sequence:

1. Distribute the new public key to all regions.
2. Verify old validators accept the new key.
3. Begin issuing tokens signed with the new key.
4. Retain the old key while old tokens remain valid.
5. Revoke the old key only after token lifetimes and required retention expire.

Do not rotate signing keys concurrently with a version rollout without a compatibility plan and failover check.

## 9. Synchronizing Configuration and Feature Flags Across Regions

Identical images do not mean regions behave identically. Differing configurations or flags can create an untested combination.

Manage:

- Config revisions and application timestamps per region.
- Flag defaults and fallbacks when the control plane disconnects.
- Region targeting and stable cohort assignment.
- Secret/certificate versions.
- Routing weights and maintenance states.
- Rollout ordering of configs relative to application code.

For instance, v2 only works when the `checkout.newPricing` flag has propagated to the region. If Region A enables the flag first while Region B stays on v1, failover can send users to code that does not understand the new data or behavior.

A safe policy is to deploy compatible code first, sync configs/flags next, and only then turn on behavior by cohort or region. When rolling back, know which flags must go OFF, which config revision to revert to, and whether already-written data remains compatible.

Do not let individual regions modify production flags ad hoc without auditing and a canonical configuration source. If regional overrides exist, record owner, expiration, and precedence.

## 10. Multi-Region Rollout Strategy

### 10.1. Per-Region Rollout

A reference workflow:

1. Expand schemas or contracts in a compatible way.
2. Upgrade required consumers and dependencies across all regions.
3. Pick a low-risk region as the canary region.
4. Deploy v2 while keeping new behavior OFF if feature-flagged.
5. Run smoke tests, contract tests, and synthetic transactions in that region.
6. Shift a portion of traffic within the region; monitor SLIs and business metrics.
7. Expand to the next region once gates pass.
8. Keep old regions within the defined compatibility window.
9. After all regions and consumers have transitioned, enable the new feature or contract.
10. Contract/drop old structures only when the rollback window closes and all consumers are confirmed.

### 10.2. Why Not Upgrade All Regions Simultaneously?

Simultaneous upgrades enlarge blast radius. If v2 has a schema, routing, or dependency bug, all regions can fail together with no stable region left to absorb traffic.

However, sequential rollout also creates a longer version skew period. Therefore, changes must stay compatible throughout the entire transition and have a deadline to finish upgrading old regions.

### 10.3. Choosing a Canary Region

The first region should have:

- Enough traffic to produce representative signals.
- Strong observability and rollback capability.
- Spare capacity to handle failures.
- Minimal untested special dependencies.
- Controllable failover procedures.
- Ready on-call personnel and owners.

Do not necessarily pick the lowest-traffic region if it has significantly different data, configs, or dependencies. The canary region must sufficiently represent the risks the team aims to validate.

### 10.4. Region Rollout Matrix

| Stage | Region A | Region B | Region C | Condition to proceed |
| --- | --- | --- | --- | --- |
| Baseline | v1 | v1 | v1 | Baseline SLIs stable |
| Canary | v2, flag OFF | v1 | v1 | Smoke/contract pass |
| Expand 1 | v2, small traffic | v2, flag OFF | v1 | A stable, B compatible |
| Expand 2 | v2 | v2 | v2, flag OFF | All regions Ready |
| Enable | v2 + flag ON by cohort | v2 + flag ON | v2 + flag ON | Business guardrails pass |
| Contract | v2 | v2 | v2 | Rollback window ended, no old consumers left |

This is a sample progression. You may keep the flag OFF longer or enable by region/cohort if product requirements dictate. Do not move to contract simply because every Deployment reports Available.

## 11. Failover While Regions Run Different Versions

Failover can occur right in the middle of an incomplete rollout. That is the real-world test of the compatibility matrix.

### 11.1. Before Failover

- Identify which region is taking traffic and which regions can receive failover.
- Check versions, config revisions, schemas, and event consumers in each region.
- Determine current replication lag and RPO.
- Verify capacity of the standby region.
- Verify routes, DNS, certificates, tokens, and sessions are compatible.
- Ensure the standby region is not running jobs/workers causing duplicate side effects.

### 11.2. During Failover

- Shift traffic following the rehearsed procedure.
- Confirm health checks in the target region.
- Monitor errors caused by version skew, stale data, and dependencies.
- Maintain idempotency for retries and potentially replayed requests.
- Block the old writer from continuing writes if primary authority moved.
- Do not continue rolling out simultaneously while failover is unstable unless authorized by the incident commander.

### 11.3. After Failover

- Confirm traffic is actually reaching the target region.
- Verify read-after-write and visibility of newest data.
- Reconcile events, queues, and transactions during the region switch.
- Inspect SLIs, saturation, and business metrics.
- Decide to keep the current version, roll back, or forward-fix.
- Fail back only after the original region is healthy and data is synchronized.

### 11.4. Example: Failover From A v2 to B v1

If A runs v2 and B still runs v1, failover to B is only safe when:

- B understands client API requests and data already written by A.
- The shared database schema remains v1-compatible.
- Events emitted by A do not break v1 consumers.
- New tokens/sessions can still be validated by B.
- B has the required capacity and configuration.
- Retries do not create duplicate transactions.

If any condition fails, it may be necessary to hold maintenance, route to another compatible region, or deploy v2 to B before opening traffic. Do not shift routes simply because B's health check is green.

## 12. Kubernetes: Organizing Deployments and Checking Versions per Cluster

A Kubernetes Deployment manages Pods inside one cluster. Multi-region typically has separate clusters per region or a platform managing multiple clusters; each cluster must be updated and observed independently.

### 12.1. Applying Version and Region Labels

Example Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
        region: region-a
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

The `region` label in this example is team-assigned metadata; if clusters already have standard topology labels, prefer platform-provided node/cluster labels. Do not use self-declared labels as a substitute for verifying physical infrastructure placement.

### 12.2. Inspecting Each Context

~~~bash
kubectl config get-contexts

kubectl --context region-a -n production get deployment checkout
kubectl --context region-a -n production get pods -l app=checkout -L version
kubectl --context region-a -n production rollout status deployment/checkout --timeout=300s

kubectl --context region-b -n production get deployment checkout
kubectl --context region-b -n production get pods -l app=checkout -L version
~~~

Context names are examples; use contexts configured by your organization. Before mutating commands, verify context/cluster to avoid deploying to the wrong region.

### 12.3. Consistent Manifests and Image Digests

- Use immutable image digests rather than mutable tags.
- Store manifests by release ID and commit.
- Separate configs per region while keeping versions/revisions.
- Inspect differing policies, secret references, and resource profiles.
- Use GitOps or pipelines with per-cluster state to know which regions have synced.

Do not assume `kubectl apply` in one context updates all clusters. Each region has its own progress, errors, and rollout state.

### 12.4. Readiness Checks Are Not Enough to Confirm Compatibility

Readiness only confirms a Pod can serve according to probe logic. Supplement with:

- Contract tests between v1/v2 services.
- Cross-region synthetic transactions.
- Event publish/consume tests.
- Schema migration state verification.
- Cache/session/token verification.
- Replication lag and business consistency checks.
- Controlled failover drills.

## 13. API/Event/Schema Example During Transition

Suppose v2 adds a `pricingVersion` field to responses and `OrderCreated` events.

**Phase 1 — Consumer-first**

- Deploy new consumers in all regions; consumers read both old and new events.
- No producer is required to emit the new field yet.
- Contract tests confirm v1/v2 consumers understand old schemas.

**Phase 2 — Expand schema**

- Add a nullable/safe-default `pricing_version` column.
- All regions confirm the schema has been applied.
- v1 continues running without needing this field.

**Phase 3 — Deploy new producer**

- Deploy API v2 in Region A, keeping the flag OFF.
- Verify API v2 calling v1 services and v2 events with v1/v2 consumers against the compatibility matrix.
- Deploy v2 to remaining regions.

**Phase 4 — Enable behavior**

- Enable the flag by cohort/region.
- Monitor event parse errors, queue lag, data mismatches, and business metrics.
- If rollback is needed, disable the flag and revert to the old artifact only if schema/data remain compatible.

**Phase 5 — Contract**

- Confirm no v1 producers/consumers remain.
- Rollback retention window has expired.
- Reconcile data and event replay windows.
- Drop old columns or remove old decoders only after approval.

## 14. Pre-Release Version Compatibility Testing

A multi-region test suite should cover:

| Test | How to run | What must be proven |
| --- | --- | --- |
| API contract | Consumer v1 calls provider v2 and vice versa if supported | Request/response compatibility |
| Schema compatibility | Run expand migrations alongside old/new code | Does not break v1 |
| Event compatibility | Producer v2 emits events to consumer v1 | Consumer does not reject or misinterpret |
| Cache/session | Create state on v2 then read on v1 | Serialization/token compatibility |
| Config skew | Simulate differing config revisions | Safe fallback behavior |
| Replication lag | Increase lag in test environment | Correct retry/read consistency |
| Failover | Route traffic to old-version region | Requests and data remain valid |
| Rollback | Roll back one region after another region wrote new data | Old version reads state or forward plan exists |
| Event replay | Replay historical events into new consumer | Correct decoder and idempotency |
| Load | Increase traffic in failover-receiving region | Capacity and SLOs pass |

### 14.1. Minimum Test Matrix

For v1 and v2, test at least these combinations:

- API v1 ↔ API v2.
- Producer v1 → Consumer v2.
- Producer v2 → Consumer v1 if this combination can exist.
- App v1 ↔ expanded schema.
- App v2 ↔ expanded schema.
- Tokens/sessions/caches created by v2 read by v1 if failover requires it.
- Region A v2 writes data, Region B v1 reads data after replication.
- Region A v2 fails, traffic shifts to Region B v1.
- Rolling back one region while another continues on v2.

You do not need to test every pair if the architecture proves there is no shared communication path or data. However, clearly document why such combinations cannot occur.

## 15. Multi-Region Compatibility Incident Runbook

### Before Release

- Build compatibility matrix for apps, APIs, schemas, events, caches, tokens, and configs.
- Identify the canary region and deployment order.
- Run consumer/provider contract tests.
- Check expand migrations and event schemas.
- Define RPO/RTO, replication lag, and writer ownership.
- Verify feature flags, routing, and rollback.
- Rehearse failover while a region runs the old version.

### During Rollout

- Monitor versions and config revisions per region.
- Do not enable new producers/schemas before compatible consumers.
- Do not drop old fields/columns/events while any region still uses them.
- Check cross-region synthetic transactions.
- Monitor errors, latency, queue lag, replication lag, and business metrics.
- Preserve rollback window and stable-region capacity.

### When Incompatibility Is Detected

1. Halt rollout expansion.
2. Identify affected regions and version combinations.
3. Keep traffic on verified compatible regions/backends.
4. Disable flags or halt new producers if they are the source.
5. Do not delete schemas/events/caches needed for rollback.
6. Inspect already-written data and side effects.
7. Choose rollback, forward fix, or data repair per the compatibility matrix.
8. Verify requests, events, replication, and business logic after recovery.

### Before Closing

- Confirm all regions are at desired version/config states.
- No unexpected traffic or events reaching old consumers.
- Replication lag and queue backlogs within thresholds.
- Schema/event compatibility window has expired.
- Owners approve contract/decommission.
- Archive release matrix, test results, timeline, and decisions.

## 16. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Testing only v2 ↔ v2 | Missing v2 calling v1 services during rollout | Test actual version-skew combinations |
| Dropping columns right after one region hits v2 | Remaining v1 regions fail queries | Expand first, contract after all old consumers are gone |
| v2 producer emitting new events before v1 consumers are ready | Messages rejected or poisoned | Consumer-first rollout |
| Same field with changed meaning | JSON parses yet business logic fails | Semantic contract tests and versioned rulesets |
| Sharing cache keys for incompatible formats | Deserialization errors or corrupted state | Version keys/serialization |
| Enabling flags out of sync across regions | Failover causes differing behavior | Config revisions, propagation metrics, and fallbacks |
| Letting two regions write without conflict rules | Lost updates or split-brain | Single-writer/fencing or explicit multi-writer design |
| Ignoring replication lag | Inconsistent read-after-write | Watermarks, consistency tokens, and routing |
| Failing over based only on health checks | Process-healthy region does not understand new data | Verify versions/schemas/events/sessions before routing |
| Rolling back code while keeping destructive migrations | Old code cannot run | Check data compatibility before rollback |
| Rolling out all regions simultaneously | System-wide blast radius | Canary region and stepped rollout |
| No deadline on version skew | System maintains multiple contracts indefinitely | Set sunset dates and owners for each old version |

## 17. Practice: Rolling Out v2 While Region B Still Runs v1

### Objectives

- Deploy v2 in Region A while Region B continues running v1.
- Verify API/event/schema compatibility.
- Simulate failover from A to B.
- Verify data after replication.
- Perform a single-region rollback without breaking the remaining region.

### Lab Prerequisites

- Two test Kubernetes clusters or two namespaces/contexts simulating two regions.
- Checkout v1/v2 application with version endpoint and synthetic transactions.
- Sandbox database with an expanded schema.
- Message broker or event fixtures with v1/v2 producers/consumers.
- Simulated global routing or service gateway capable of switching backends.
- Dashboard with metrics by region/version.
- Do not perform destructive migrations on production data.

### Practice A — API Compatibility

1. Deploy API v1 in Region B.
2. Deploy API v2 in Region A.
3. Have v2 call v1 dependencies and run consumer-driven contract tests.
4. Add an optional field to v2 responses.
5. Confirm consumer v1 still parses and handles properly.
6. Try changing a field's unit/meaning in the lab; confirm semantic contract tests catch the error.

### Practice B — Schema and Event Compatibility

1. Apply the expand migration in the sandbox database.
2. Confirm both v1 and v2 apps run against the expanded schema.
3. Deploy new consumers in both regions.
4. Emit a v2 event from Region A.
5. Confirm consumer v1 can process it if that combination is supported.
6. Increase simulated replication lag and observe watermarks/read-after-write.
7. Do not perform contract/drop fields while v1 is still running.

### Practice C — Failover

1. Route primary traffic to Region A v2.
2. Create a test transaction and record its transaction ID/version.
3. Block Region A in the lab environment.
4. Shift traffic to Region B v1.
5. Confirm B can read the transaction's data and token/session.
6. Verify retries do not create duplicate transactions.
7. Reconcile events, queues, and replication lag after failover.

### Practice D — Single-Region Rollback

1. Run v2 in both regions after a successful rollout.
2. Keep the expanded schema and compatible event consumers.
3. Roll back Region A to v1 while Region B stays on v2.
4. Confirm both versions read/write state correctly.
5. Inspect configs/flags and traffic routing.
6. Document final conditions to contract the old schema after the rollback window ends.

### Lab Log

| Milestone | Region A | Region B | Schema | Event consumer | Route | Result |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | v1 | v1 | S1 | v1 | A | PASS |
| Expand | v1 | v1 | S2 | v1 | A | v1 still runs |
| Consumer-first | v1 | v1 | S2 | v2 | A | Consumer reads old events |
| Canary | v2 | v1 | S2 | v2/v1 per matrix | A | Contract pass |
| Failover | failed/closed | v1 | S2 | v2 | B | Reads data correctly |
| Expand all | v2 | v2 | S2 | v2 | A/B | SLI pass |
| Rollback drill | v1 | v2 | S2 | v2 | A/B | Mixed version remains valid |
| Contract | v2 | v2 | S3 | v2 | A/B | Only after approval |

The states and versions in the table are examples. In a real lab, record region, image digest, schema version, event schema ID, config revision, and timestamp.

## 18. Knowledge Self-Check

1. Why is version skew a normal state in multi-region rollouts yet still requires control?
2. What errors can the v2 producer → v1 consumer combination cause?
3. Why is adding an optional field usually safer than changing an existing field's meaning?
4. When is it permitted to contract/drop an old database column?
5. Why must consumers be upgraded before producers in event-driven systems?
6. If Region A writes data and then fails over to Region B with replication lag, what issues might users encounter?
7. What must be verified for caches/sessions/tokens created by v2 before routing to a v1 region?
8. Why is a green health check insufficient to confirm a region is ready to receive traffic after failover?
9. What mechanisms prevent two regions from writing concurrently when only one is allowed to be primary?
10. When is rolling back one region to v1 still safe even if another region continues running v2?

**Reference answers:** (1) sequential rollouts and failovers create coexisting versions; (2) parse errors, poison messages, or misinterpreting events; (3) old consumers can typically ignore new fields, whereas changing meaning breaks contracts; (4) all old regions/consumers have stopped using it, the rollback window has ended, data is reconciled, and approval is granted; (5) consumers must understand new schemas before producers emit them; (6) stale reads, missing recently written transactions, or duplicate retries; (7) serialization, keys, claims, signing keys, and TTLs; (8) health only checks the process, not API/schema/data/event/capacity compatibility; (9) leader election, leases, and fencing tokens; (10) schemas/events/caches remain compatible and all v2-written data is readable by v1 or a forward recovery plan exists.

---

**Operational principle:** multi-region rollouts must treat version skew as a design condition. Keep APIs, schemas, events, caches, tokens, and business semantics compatible throughout the transition; upgrade consumers before producers, expand before contracting, verify failover, and remove old versions only after all regions and dependencies have passed their gates.
