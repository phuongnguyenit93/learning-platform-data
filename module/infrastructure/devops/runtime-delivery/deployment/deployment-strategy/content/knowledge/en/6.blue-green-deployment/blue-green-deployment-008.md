# Rolling Back to the Previous Environment and Verifying Data Compatibility

> **Chapter: Blue-Green Deployment.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk; practice traffic shifting, health checks, release observability, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms. This lesson dives into the most critical post-cutover question: **once Green has received traffic and written data, can Blue still safely take over again?**

## 1. What Does Blue-Green Rollback Actually Mean?

Blue-Green maintains two environments capable of running the application:

- **Blue:** the current version already serving users and regarded as the stable environment.
- **Green:** the new version deployed, health-checked, and prepared before receiving traffic.

At cutover, the router switches traffic from Blue to Green. If an error is detected, rollback typically shifts traffic back to Blue. Switching routing can be fast, yet it only restores service if Blue can still run against the **current data state** and dependencies modified by Green.

Example:

```text
Before cutover:
  Users -> Router -> Blue (v2.4.0) -> Database schema v17
                    Green (v2.5.0) -> testing, not receiving traffic

After cutover:
  Users -> Router -> Green (v2.5.0) -> Database schema v18
                    Blue  (v2.4.0) -> still running, not receiving traffic

When rollback is needed:
  Users -> Router -> Blue (v2.4.0) -> Current database schema
                    Green (v2.5.0) -> stopped receiving traffic
```

This diagram is safe only if Blue can read and process data sitting in schema `v18`, including records created or updated by Green after cutover. If Green writes new values Blue does not understand, pointing the router back to Blue may cause ongoing failures or corrupt data.

Therefore, separate three distinct actions:

1. **Traffic rollback:** route new requests back to Blue.
2. **Application rollback:** start or restore the exact Blue artifact and configuration.
3. **Data recovery:** handle schemas, records, or side effects generated after cutover.

These three actions can have different timelines and prerequisites. Traffic rollback does not automatically undo migrations or data.

## 2. Verifying Data Compatibility Before Cutover

Before putting Green into service, verify both versions against the data state during transition.

### 2.1. Four Questions on Reads and Writes

| Check | Question | Risk if failed |
| --- | --- | --- |
| Green reads old data | Can Green read records created by Blue before cutover? | Green fails on missing fields, legacy values, or old schemas |
| Green writes new data | Does data written by Green remain in a format Blue understands? | Rolling back to Blue causes parse errors or wrong business logic |
| Blue reads new data | Can Blue read records created/updated by Green? | Blue cannot take over after cutover |
| Concurrent writes during overlap | If old connections or workers stay active, can both versions write without conflict? | Lost updates, overwrites, invariant violations, or duplicate processing |

Do not check only SQL data types. Check business semantics: orders with new statuses, currencies with different precision, changed tax calculations, events with new required fields, or data encrypted with new keys can all break the old version even when the SQL schema remains valid.

### 2.2. Compatibility Matrix to Build

For example, Blue v2.4 and Green v2.5 share the `orders` table:

| Scenario | Expected outcome | How to test |
| --- | --- | --- |
| Green reads order created by Blue | Succeeds, preserving field semantics | Run contract tests on a Blue data snapshot |
| Green writes new order | Record still contains fields/values Blue needs | Inspect record and test reading with Blue binary |
| Green updates old order | Does not strip information Blue needs | Test updates and round-trips with both versions |
| Blue reads order created by Green | Succeeds or has a safe fallback | Run Blue binary against Green-created fixtures |
| Blue updates record modified by Green | Does not overwrite newer data blindly | Check concurrency/versioning/optimistic locking |
| Event emitted by Green | Blue consumers or old workers understand it | Producer-consumer contract tests |

Outcomes must be recorded as explicit release conditions, not vague remarks like "both versions are compatible." For example: "Blue v2.4 must read all `status` values written by Green v2.5 throughout the rollback window."

## 3. Expand-Contract Strategy for Databases

A common way to preserve rollback capability is splitting schema changes across multiple releases instead of making destructive changes in a single cutover.

### 3.1. Expand — Extend the Schema Compatibly

Initially, add new structures without breaking the old application:

- Add nullable columns or columns with compatible defaults.
- Add new tables/indexes.
- Extend enums or value domains in ways old consumers tolerate.
- Maintain old and new columns side by side.
- Avoid renaming/dropping columns Blue still requires.

Example old schema:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);
```

Green needs to store a currency code:

```sql
ALTER TABLE orders
ADD COLUMN currency_code CHAR(3) NULL;
```

Adding a nullable column usually breaks the old application less than renaming/dropping, yet you must still evaluate locks, migration duration, storage, indexes, and specific DBMS behavior. Even an apparently additive DDL can lock tables or increase replication lag.

### 3.2. Migrate/Backfill — Controlled Data Transition

Once the new schema exists:

1. Deploy code capable of reading both old and new forms.
2. Write new data following compatibility rules.
3. Backfill old data in batches that can resume safely after errors.
4. Reconcile record counts, null counts, checksums, or business invariants.
5. Monitor replication lag, lock contention, and errors during backfill.

Example:

```sql
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;
```

This statement is appropriate only if every record missing a currency is genuinely `VND`. In real systems, values must come from a trustworthy business source; do not assign a default solely to eliminate `NULL`s.

Backfills should be batched, checkpointed, and safely re-runnable. On large tables, avoid giant transactions that hold long locks or pressure the database.

### 3.3. Contract — Remove Old Structures After the Rollback Window Closes

Only when:

- No Blue version or old consumer still needs the old field.
- The rollback window has closed and the decision to keep Green is confirmed.
- New data has been backfilled and reconciled.
- All reports, jobs, ETLs, consumers, and ad-hoc queries have moved to the new structure.

...should you consider dropping old columns or cleaning up temporary compatibility layers. Contract is typically a separate post-cutover release and should not be bundled into Green's migration while returning to Blue remains required.

### 3.4. Illustrative Timeline

```text
Release A — Expand
  DB: add currency_code (nullable)
  App Blue: still uses status/total_amount
  App Green: reads both old and new records

Release B — Migrate
  DB: backfill currency_code, verify data
  App: reads new structure, still populates old field
  Rollback to Blue remains supported

Release C — Blue-Green cutover
  Green takes traffic, writes under compatible contract
  Blue retained during rollback window

Release D — Contract (after confirming no rollback)
  Confirm no old consumers remain
  Drop old field/structure in a separate release
```

## 4. Types of Changes That Make Data Rollback Dangerous

| Change | Why Blue may be incompatible | How to handle |
| --- | --- | --- |
| Dropping/renaming a column Blue reads | Blue queries or ORM fail | Keep old column through rollback window; contract later |
| Adding a new enum value | Blue may reject it or enter a wrong code path | Use compatible intermediate values, test old consumers |
| Changing field units/semantics | Data matches type but carries wrong meaning for Blue | Version fields, apply verified conversions |
| Green writes a new JSON format | Blue parser may fail or drop critical data | Preserve old format or version payloads |
| Changing event/message schema | Old consumers fail to parse or misprocess | Schema registry, backward/forward compatibility, and contract tests |
| Rotating/changing encryption keys | Blue cannot decrypt new data | Keep old keys as long as needed, support multi-key/versioning |
| Changing unique constraints or invariants | New data may violate Blue's assumptions | Verify invariants, migrate in phases |
| Green deletes or merges records | Blue expects old records to remain | Soft-deletes/tombstones, audits, and recovery procedures |
| Changing state ordering or semantics | Blue misinterprets business lifecycle | Version state machines and maintain compatible mappings |

Key takeaway: data compatibility covers **schema, values, semantics, and write behavior**, not merely the ability to connect to the same database.

## 5. Choosing How to Handle Data During Rollback

Not every post-cutover issue requires restoring the database. Classify the situation:

### 5.1. Traffic Switch Back to Blue Alone Suffices

Traffic rollback alone may work when:

- Green has not altered the schema in a way that breaks Blue.
- Data written by Green can still be read and processed accurately by Blue.
- No irreversible external side effects occurred.
- Blue still has adequate capacity and dependencies for full traffic.

Example: Green changed only UI/API logic, the database contract stayed unchanged, and contract tests prove Blue reads Green-created records. Switching routing may suffice to restore service.

### 5.2. Freezing Writes or Switching to Read-Only Mode

If it is unclear whether newly written Green data is safe for Blue, you may need to:

1. Pause incoming write operations.
2. Wait for in-flight requests/transactions to finish.
3. Snapshot state and save required logs/audits.
4. Reconcile affected schemas and records.
5. Shift traffic back to Blue in read-only or restricted-feature mode.
6. Reopen writes once invariants are verified.

A write freeze limits churn during transition, yet impacts business operations and must be counted in RTO. If Blue cannot read data Green wrote, a write freeze alone does not fix the issue; transform/repair or forward-fix is still needed.

### 5.3. Reverse Migration or Data Transformation

Reverse migration is safe only when it is reversible without data loss and has been tested. Transformations such as unit conversion, rounding, record merging, or field dropping can lose information and cannot be undone by a simple SQL statement.

If transformation is required:

- Build an explicit mapping from Green's format back to Blue's format.
- Test on a data copy or staging with representative data.
- Verify counts, checksums, and invariants.
- Define handling for concurrently updated records.
- Maintain audit trails and safe re-runnability.
- Re-enable write traffic only after data is verified.

### 5.4. Forward-Fix Instead of Rollback

If Green wrote data that cannot be converted to Blue's format without losing information, the safer path may be fixing forward:

- Keep Green or a compatible hotfix version.
- Disable the faulty feature via a feature flag if possible.
- Fix the bug and release a new build through the verified deployment path.
- Do not reintroduce Blue if Blue will misread current data.

Rolling back to an old binary is not always the right recovery action. Decisions must rest on data compatibility and business safety.

### 5.5. Backup/PITR Restore — An Option That Risks Losing Recent Data

Restoring a snapshot or point-in-time recovery (PITR) can return the database to its pre-cutover state, but valid transactions committed after the recovery point risk being lost. Evaluate:

- How much data loss the RPO tolerates.
- Whether transactions/events after the backup point can be replayed.
- Impact on other services sharing the database.
- How to avoid re-triggering side effects such as payments, emails, or webhooks.
- Whether restore and verification time meet RTO.

Do not restore an entire database solely to roll back one app if multiple services share that database without assessing impact. Backups are a data-recovery mechanism, not a harmless undo button.

## 6. Non-Database State Areas to Verify

Blue-Green often shares or interacts with many systems outside the application. A cutover and rollback review must check:

| Component | Compatibility question |
| --- | --- |
| Message queue/event bus | Has Green emitted a new message schema? Can Blue consumers read it? |
| Workers/background jobs | Are Blue and Green running schedulers/consumers concurrently, duplicating work, or contending for leases? |
| Cache | Are key formats, serialization, and invalidation compatible across both versions? |
| Sessions | Can sessions created by Green be read by Blue? Are sessions stored in one environment's memory? |
| File/object storage | Did Green change paths, metadata, formats, or encryption? |
| Search index | Are new mappings/indexes compatible with Blue's queries? |
| External APIs | Did Green change contracts, token scopes, webhooks, or side effects? |
| Feature flags | Is flag state kept consistent when shifting traffic? |
| Schedulers/cron | Could both environments run jobs causing duplicate sends or writes? |
| Encryption/key management | Does Blue still have permissions and keys to read new data? |

If both Blue and Green start workers, ensure only one side holds exclusive job execution rights or jobs have idempotency/fencing. Shifting HTTP traffic does not automatically transfer queue consumer and scheduler ownership.

## 7. Dual-Write and Data Sync: When to Use Them?

Some migrations require writing to both old and new structures simultaneously so Blue and Green can run together. Dual-write can help, yet adds complexity:

- A write may succeed on the old database and fail on the new one.
- Retries may write duplicates without idempotency.
- The two writes can arrive out of order or overwrite each other.
- Distributed transactions across two systems are not automatically atomic.
- Backfills can overwrite a newer update without versioning/checkpoints.

If using dual-write, design explicitly:

1. Authoritative source of truth in each phase.
2. Outbox/CDC or durable change-emission mechanism.
3. Idempotency keys and versions/sequences to detect duplicates or out-of-order writes.
4. Retry, dead-letter, and discrepancy reconciliation strategies.
5. Sync lag metrics and cutover stop thresholds.
6. Procedure to turn off dual-write after the rollback window closes.

Do not turn on dual-write just "to be safe." If a single transaction must update two places, clearly explain recovery when one side fails and which side is the source of truth.

## 8. Blue-Green Cutover and Rollback Workflow

### Phase A — Before Creating Green

1. Record release ID, artifact digest, config revision, and Blue status.
2. Verify Green can read existing data.
3. Apply compatible Expand migrations; do not drop/rename structures Blue needs.
4. Confirm workers, queues, schedulers, and side effects will not duplicate.
5. Define the rollback window, RTO/RPO, stop conditions, and decision-makers.
6. Confirm Blue remains runnable, has enough capacity, and retains database/secret access.

### Phase B — Start and Verify Green

1. Deploy Green using digest-pinned artifacts and reviewed configurations.
2. Verify startup/readiness, dependencies, database connectivity, and schema compatibility.
3. Run smoke tests and synthetic transactions.
4. If needed, run shadow/read-only traffic to observe without causing side effects.
5. Confirm no Green jobs/consumers write unplanned data.

### Phase C — Cutover

1. Decide to shift traffic per release gates.
2. Switch the router/Ingress/load balancer to Green.
3. Handle existing Blue connections per draining policy.
4. Monitor per-version metrics: error rate, latency, saturation, and business errors.
5. Monitor write volume, schema errors, queue lag, replication lag, and data invariants.
6. Keep Blue ready throughout the rollback window; do not delete needed images, configs, or permissions.

### Phase D — Decide to Keep Green or Roll Back

Define thresholds before cutover, for example:

| Signal | Action |
| --- | --- |
| 5xx or business errors exceed release threshold | Halt traffic increase / evaluate rollback |
| Sustained p95/p99 latency spike | Check saturation and dependencies; roll back if breaching SLO |
| Increasing schema or event read/write errors | Pause related writes/features; evaluate compatibility |
| Records violating invariants or data loss detected | Halt related writes, trigger data incident workflow |
| Increasing queue lag or duplicate consumer processing | Pause faulty workers/consumers and reconcile |
| No errors, metrics stable over window | Keep Green, close rollback window per approval |

### Phase E — Rollback

1. Halt or limit writes if needed to prevent further incompatible data.
2. Confirm Blue can read and write the current state.
3. Switch the router back to Blue.
4. Drain Green connections and prevent duplicate workers/schedulers.
5. Run smoke tests on Blue, verify transactions, and check data invariants.
6. If data requires transformation, execute the approved workflow before reopening writes.
7. Record release ID, timestamps, affected transactions, and recovery actions.

### Phase F — Close Rollback Window and Contract

Once Green has been stable long enough and is accepted:

- Decommission Blue via a controlled procedure.
- Move workers, schedulers, and job ownership to target state.
- Only then run Contract migrations to remove old structures.
- Archive release records and compatibility evidence.

## 9. Kubernetes Example: Switching Service Selector and Reverting

A straightforward way to implement Blue-Green on Kubernetes maintains two separate Deployments and one active Service pointing to one color at a time. The example below illustrates the three resources:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-blue
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
      track: blue
  template:
    metadata:
      labels:
        app: orders-api
        track: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-green
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
      track: green
  template:
    metadata:
      labels:
        app: orders-api
        track: green
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api-active
  namespace: production
spec:
  selector:
    app: orders-api
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

In this example, Blue and Green have distinct `track` labels. The active Service initially selects Blue. Once Green is Ready and passes verification, switch the selector:

```bash
kubectl patch service orders-api-active -n production \
  -p '{"spec":{"selector":{"app":"orders-api","track":"green"}}}'
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api-active -o wide
```

If traffic must roll back to Blue and data compatibility has been verified:

```bash
kubectl patch service orders-api-active -n production \
  -p '{"spec":{"selector":{"app":"orders-api","track":"blue"}}}'
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api-active -o wide
```

These commands only alter the Service selector. EndpointSlices and proxies need time to update; open connections may keep going to Green Pods until drained/timed out. If an external Ingress, service mesh, or cloud load balancer sits in front, verify the actual routing path across those layers.

The example also omits resource requests/limits, PodDisruptionBudgets, security contexts, secrets, migrations, and policies. In real environments, use reviewed manifests/Helm/GitOps and pin images by digest. Do not scale Blue to 0 right after cutover while Blue remains a rollback option.

### 9.1. Verification Before and After Changing the Selector

Before cutover:

```bash
kubectl get deployment orders-api-blue orders-api-green -n production
kubectl get pods -n production -l app=orders-api -o wide --show-labels
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=orders-api-active -o yaml
```

Verify:

- Enough Green Pods are Ready with no startup errors.
- Smoke tests directly against Green or via a dedicated test Service succeed.
- Green reads existing data and does not write unplanned data during testing.
- Blue remains Ready with enough capacity to receive traffic on rollback.
- Configs, secrets, and database permissions for both environments remain valid.

After cutover, inspect the selector, EndpointSlice, LB target health, release annotations, per-color metrics, and business transactions. Never conclude success solely because `patch` returned success.

## 10. Real-World Scenarios

### Scenario A — Adding an Optional Field

Green adds a nullable `delivery_note` field. Blue is unaware of this field but neither deletes nor overwrites data outside the columns it manages. Green reads old records and Blue reads records created by Green.

**Assessment:** Traffic-switch rollback is possible if contract tests prove both versions are compatible and no other consumers break. Keep the new column during the rollback window; do not run a contract migration yet.

### Scenario B — Adding a New Order Status

Green writes `status = 'AWAITING_PICKUP'`, whereas Blue only understands `PENDING`, `PAID`, and `CANCELLED`.

**Assessment:** You cannot default to switching traffic back to Blue. Blue may reject records, render incorrectly, or take wrong actions. Either update Blue to recognize the new value first, use a compatible mapping, or prevent Green from writing the new status during the rollback window.

### Scenario C — Changing JSON Event Structure

Green emits an event with a new required field and changes the semantics of an existing field. An old Blue consumer still reads from the topic.

**Assessment:** Verify backward/forward compatibility of the schema and all consumers. Emit a new versioned event or dual-publish in phases. Switching HTTP traffic alone does not address background consumers.

### Scenario D — Migration Drops an Old Column

Green's migration drops the `legacy_code` column while Blue still queries it. Green has served transactions for 10 minutes.

**Assessment:** Switching the router back to Blue will cause query errors. Do not treat a traffic switch as a complete rollback. Perform a forward-fix or restore the schema/data per a tested plan; the contract migration should have waited until the rollback window closed.

## 11. Practice Lab: Deciding Whether You Can Return to Blue

### Scenario

An ordering system transitions from Blue v2.4 to Green v2.5. Both environments share a database. Green adds a `fulfillment_state` column, updates some orders, and emits an `OrderFulfillmentUpdated` event. Blue v2.4 does not know the new column, and Blue consumers only accept version 1 events.

Known facts:

- The migration added the new column without dropping old columns.
- Green wrote `fulfillment_state = 'PICKING'` for several orders.
- The new event adds a `warehouse_id` field.
- An old Blue worker still consumes from the same queue.
- Blue is still running and passes health checks.

### Tasks

1. Explain why passing health checks is insufficient proof that rolling back to Blue is safe.
2. Build a read/write matrix between Blue and Green for order records and events.
3. Choose how to handle the `PICKING` state so Blue does not misinterpret it.
4. Identify which workers may consume during cutover/rollback.
5. Propose the sequence for freezing writes, switching traffic, verifying data, and reopening traffic.
6. Define the conditions allowing simple traffic rollback versus forcing a forward-fix.

### Suggested Solution Hints

Blue health checks only confirm the process and dependencies per probe criteria; they do not confirm Blue understands every record Green wrote. Before rolling back, verify whether Blue supports the new `fulfillment_state`, or ensure Green does not write values Blue cannot understand during the rollback window. Old Blue workers may reject events or misprocess them; stop/upgrade consumers or emit compatible event versions.

If Blue does not understand `PICKING`, do not reopen writes on Blue simply by changing the Service selector. Either keep Green and fix forward, or run a tested data mapping before bringing Blue back. Check queue lag, event redeliveries, duplicates, and order invariants before closing the incident.

## 12. Data Compatibility Checklist Before Keeping Green

| Area | Required check |
| --- | --- |
| Schema | Do not drop/rename structures Blue needs during the rollback window |
| Read compatibility | Blue and Green read records created by the other version |
| Write compatibility | Data written by Green stays within values Blue handles correctly |
| Semantics | States, units, enums, and business rules keep compatible meaning |
| Migrations | Expand/backfill/contract separated in phases; duration and lock estimates ready |
| Concurrency | Overlapping versions do not lose updates or create duplicate writes |
| Events/queues | Producers and all consumers schema-compatible; ack/retry/idempotency clear |
| Workers/schedulers | No exclusive jobs running in both environments without fencing |
| Cache/sessions | Keys, serialization, and sessions appropriately shared/versioned |
| External side effects | Payments, emails, webhooks, and external APIs are not replayed erroneously |
| Security/keys | Blue retains permissions and keys to read new data |
| Recovery | RTO/RPO, forward-fix, transforms, backup/PITR, and write-reopen conditions tested |

## 13. Blue-Green Rollback Checklist

Before switching traffic back to Blue:

- Identify whether the fault is application, configuration, dependency, or data.
- Confirm Blue can read the current database state.
- Check events, queues, caches, sessions, and side effects generated by Green.
- Decide whether a write freeze or feature restriction is required.
- Confirm Blue's image/config/secrets still exist and are permitted for use.
- Check Blue's capacity, readiness, and dependencies.
- Confirm the rollback decision-maker and completion criteria.

After switching:

- Verify router, EndpointSlice/target group, and new connections point to Blue.
- Drain Green; stop workers/schedulers to prevent duplicate execution.
- Run smoke tests and safe business transactions.
- Reconcile data, queue lag, schema errors, and duplicates.
- Reopen writes only once data is confirmed compatible.
- Record RTO, affected transactions, data decisions, and release IDs.

## Key Takeaways

Blue-Green enables fast traffic switching between two environments, yet rollback is safe only when the old environment understands **the entire data state created by the new environment**. Verify read compatibility, write compatibility, semantics, events, workers, caches, and side effects before cutover.

Follow expand-contract migrations: add compatible structures, migrate/backfill and reconcile data, keep old structures through the rollback window, and only contract after deciding not to revert. If Green wrote data Blue cannot understand, switching traffic is not enough; use a write freeze, verified transformation, forward-fix, or data recovery according to agreed RPO/RTO.
