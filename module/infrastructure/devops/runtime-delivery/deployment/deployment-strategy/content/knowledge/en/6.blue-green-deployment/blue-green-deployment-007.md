# Evaluating Sharing vs. Separating Databases Between Two Environments

## 1. Blue-Green Is More Than Two Application Groups

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk; practice traffic shifting, health checks, release observability, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms. With Blue-Green, a crucial architectural decision is: **will Blue and Green share a database, or will each environment have its own database?**

Blue is the environment currently serving users. Green is the new environment provisioned in parallel and tested before shifting traffic. HTTP traffic can be switched using a Service, Gateway, Ingress, or load balancer, but that operation does not move data or resolve in-flight writes.

Databases typically outlive any single application release. They store business state, transactions, history, queues, sessions, or data shared by multiple services. Therefore, deciding whether to share or separate databases directly affects consistency, cutover complexity, rollback capability, cost, and blast radius.

After this lesson, you will be able to:

- Distinguish shared-database Blue-Green, separate-database Blue-Green, and hybrid models.
- Analyze each model's impact on consistency, replication lag, write ownership, and rollback.
- Plan data and schema migrations before shifting traffic.
- Design controlled cutovers that prevent unintended concurrent writes by both environments.
- Select a model based on downtime, data requirements, operational capability, and recovery objectives.

## 2. Three Common Data Models

### 2.1. Both Application Environments Share One Database

Blue and Green hold connection strings pointing to the same database or database cluster. Primary traffic still goes to Blue; Green is tested before switching. Once Green begins serving, both versions may read/write the database during the transition or rollback period.

```mermaid
flowchart TD
    U[Users] --> R[Gateway / Load Balancer]
    R --> B[Blue: application v1]
    R -. after cutover .-> G[Green: application v2]
    B --> D[(Shared database)]
    G --> D
```

The advantage is avoiding copying all data to another database. Both environments see the same latest state; traffic switching is usually simpler with fewer data-sync steps. Database costs can be lower than maintaining two independent clusters.

In return, Blue and Green are bound by the same schema, data, and resource limits. A Green migration can break Blue if it drops/renames columns or alters data semantics too early. Green may modify records, cache references, or events that Blue does not understand. A bad query, connection leak, or table-locking migration can also impact both colors.

Critical condition: for the entire time Blue remains a fallback option, schemas and data must remain compatible with Blue. If Green writes values `v1` cannot read, switching routing back to Blue can still break the application.

### 2.2. Each Environment Has Its Own Database

Blue uses the Blue database; Green uses the Green database. Green is typically initialized from a snapshot/backup of Blue, after which data may be kept synced via replication or change data capture (CDC). At cutover, traffic and write ownership shift to the Green database per plan.

```mermaid
flowchart TD
    U[Users] --> R[Gateway / Load Balancer]
    R --> B[Blue: application v1]
    R -. after cutover .-> G[Green: application v2]
    B --> DB[(Blue Database)]
    G --> DG[(Green Database)]
    DB -. snapshot / CDC .-> DG
```

The advantage is isolating data and database load between the two environments. Green can test migrations or schema changes without directly affecting the Blue database. You can validate restores, database engine upgrades, indexes, or configuration changes on Green before switching traffic. While Blue serves, a test-write bug on Green will not corrupt the Blue database if the two systems are truly independent.

In return, the two sides' data is not automatically consistent. A snapshot reflects only a point in time; transactions committed after the snapshot must be synced or handled at cutover. Replication has lag, may need catch-up time, and must handle transaction ordering, conflicts, sequences/identities, large objects, extensions, permissions, and external dependencies. Once Green accepts new writes, reverting to Blue requires reverse sync or reconciliation; you cannot merely swap connection strings and assume data reverts automatically.

This model fits high isolation needs, major database changes, engine upgrade verification, or reducing blast radius. It demands stronger data workflows and operational maturity.

### 2.3. Hybrid Model

Not every data component needs the same shared-or-separate choice. A system may share the primary transactional database while separating caches, search indexes, analytics stores, or queue consumers. Another pattern has Green use a database clone for read-only verification while business writes remain blocked until cutover.

```mermaid
flowchart TD
    B[Blue v1] --> D[(Shared transactional database)]
    G[Green v2] --> D
    B --> CB[(Blue Cache)]
    G --> CG[(Green Cache)]
    B --> QB[(Blue Queue / consumer)]
    G --> QG[(Green Queue / consumer)]
    D -. snapshot / read replica .-> DG[(Test copy)]
```

The hybrid model reduces risk in components sensitive to new formats, but increases the number of connection paths and configurations to manage. Document explicitly which components are shared, which are separate, who owns writes, and in which direction data flows.

## 3. Comparing Shared vs. Separate Databases

| Criterion | Shared database | Separate databases for Blue and Green |
| --- | --- | --- |
| Source of truth | Single primary state source | Two data copies requiring sync and write-ownership control |
| Data freshness | Both environments see the same committed data | Green may lag behind Blue due to replication lag |
| Preparation complexity | Lower if schemas remain compatible | Higher: snapshots, replication/CDC, consistency checks, and cutover |
| Fault isolation | Low; queries/migrations/load from one color can affect the other | Higher for database and resources; app or external faults can still propagate |
| Migration testing | Must stay compatible with the version sharing the DB | Can test migrations on the Green copy prior to cutover |
| Cutover | Primarily switches app routing, though writes/compatibility must be managed | Must switch routing and write ownership/data source; must catch up final changes |
| Rollback after Green writes | Can switch back to Blue if Blue understands all Green-written data | Requires reverse sync, reconciliation, or controlled recovery |
| Resources/cost | Usually lower DB cost, though load rises while both run | Extra compute/storage/backup/monitoring and replication costs |
| Best fit | Schema-compatible app changes, simple cutovers, DB has headroom | Major migrations, engine upgrades, isolation needs, or independent testing |

Neither model is automatically safer in every scenario. Separate databases provide stronger isolation boundaries but introduce synchronization and data-cutover complexity. Shared databases simplify the data source but demand strict cross-version compatibility.

## 4. Risks When Blue and Green Share a Database

### 4.1. Incompatible Schemas

For example, `v1` reads `customer_name`; `v2` switches to `buyer_name` and drops the old column in the same release. If Green fails after cutover and must revert to Blue, `v1` may fail to start or crash on queries because the column is gone.

The standard solution is **Expand → Migrate → Contract**:

1. **Expand:** add new columns/tables so `v1` still runs; do not drop old structures yet.
2. **Migrate:** deploy `v2` able to read old and new data; backfill data in batches. If using dual-write, define the source of truth and handle cases where only one write succeeds.
3. **Contract:** drop old columns or stop supporting old formats only after Blue is no longer a rollback option and no clients/jobs depend on them.

Expand migrations are usually deployed ahead of or independently from application cutover. Contract migrations belong in a later release after the rollback window closes.

### 4.2. Changing Data Semantics

Column renames are not the only source of failure. For instance, `v2` writes enum value `PAYMENT_AUTHORIZED`, whereas `v1` only recognizes `PENDING`, `PAID`, and `FAILED`. `v1`'s queries or business logic may mishandle the new state even though the SQL schema did not break.

Before cutover, map out the values and behaviors supported by each version. Use compatible intermediate values, feature flags, or defer writing the new format until rolling back to `v1` is no longer needed. Testing data written by `v2` against the actual `v1` binary is essential if keeping fallback capability.

### 4.3. Write Contention and Duplicate Tasks

While both environments run concurrently, both Blue and Green may run workers, schedulers, or CronJobs. If both process the same queue or scan the same job table, a task may execute twice, overwrite results, or send duplicate notifications.

Define ownership for every writer:

- Are Blue and Green APIs allowed to write to transaction tables simultaneously?
- Which workers may consume queues during the overlap period?
- Which CronJobs may run; are leader election, distributed locks, or fencing tokens in place?
- Are retries idempotent; do unique constraints/idempotency keys block duplicate processing?
- Are there long transactions or jobs started before cutover that need to drain?

If Green does not need to process writes before cutover, keep Green in read-only mode or disable workers/schedulers. If write functionality must be tested, use synthetic data or an isolated database clone to avoid production side effects.

### 4.4. Shared Database Resources

Two application environments can nearly double connection counts, queries, cache warm-ups, and migration jobs. A release might have zero logic bugs yet still exhaust connection pools or database CPU. Sum connections across Blue replicas, Green replicas, workers, jobs, and admin tools; monitor query latency, lock waits, IOPS, storage, and replication or cache hit rates if applicable.

### 4.5. Caches, Queues, and External Services Are Also Shared State

Checking only the database is insufficient. Blue and Green may share Redis, message brokers, object storage, search indexes, identity providers, or partner APIs. If `v2` changes cache serializers or event schemas, `v1` can still fail even when the database is compatible.

List all stateful components to evaluate alongside the database: cache keys/TTLs/serialization, event schemas, consumer groups, offsets, sessions/tokens, file objects, webhooks, and async jobs. Separating apps and databases alone does not isolate the remaining systems.

## 5. Risks When Blue and Green Use Separate Databases

### 5.1. Snapshots Are Not Continuous Sync

Suppose you snapshot the Blue database at 10:00 and restore Green from it at 10:10. Any transaction committed on Blue between 10:00 and 10:10 is missing from Green unless replicated or replayed. Shifting traffic immediately can cause users to miss recent orders, balances, or payment updates.

Therefore, define the final sync point and allowable lag. If near-zero data loss is required, use proper replication/CDC and a brief quiesce/write-freeze window so Green catches up prior to cutover.

### 5.2. Replication Lag and Consistency

Asynchronous replication incurs lag. A transaction committed on Blue may not yet appear on Green. Measure lag by time or log position (e.g., LSN/GTID depending on the engine), set an acceptance threshold, and confirm Green has applied all changes before cutover.

Synchronous replication lowers the risk of losing committed data, at the expense of write latency and coupling availability to the replication system. Never assume "replication enabled" guarantees identical databases; check status, apply errors, sequences, schemas, objects, and data types not covered automatically by replication.

### 5.3. Bidirectional Writes Cause Conflicts

If both Blue and Green accept writes simultaneously, changes can diverge and conflict. A one-way CDC pipeline from Blue to Green does not sync writes originating on Green; returning to Blue requires a designed, tested reverse-replication mechanism or a dedicated reconciliation/merge workflow.

For transactional databases, the safest approach is typically **one authoritative writer at a time**. When transferring write ownership, include a fencing step: prevent the old writer from continuing writes after ownership transfers. Accomplish this by stopping old apps/workers, revoking write privileges, switching endpoints/credentials, or using architecture-appropriate leases/epochs. Simply switching a load balancer does not guarantee old writers have stopped.

### 5.4. Rollback Is Not Merely Reverting a Connection String

Once Green receives traffic, users create new transactions existing only in the Green database. Switching traffic straight back to Blue can make those transactions vanish from the app's view, causing lost orders, wrong balances, or inconsistent state.

Before cutover, decide how new data will be handled upon rollback:

- Replicate Green changes back to Blue via a pre-verified reverse direction.
- Reconcile/merge using business keys, versions, and conflict rules.
- Keep Green as the primary data source while rolling back only the app binary to a compatible version, if schemas and contracts match.
- Freeze writes, reconcile, and perform a forward-fix instead of reverting the database.
- Restore from backup only when RPO, lost writes, and explicit approvals are clear.

Never trigger ad-hoc reverse replication. If both sides received writes, you may need to resolve conflicts, identity keys, transaction ordering, sequences, and external side effects. Recovery actions must follow a rehearsed runbook.

## 6. Planning Cutover with a Shared Database

With a shared database, the focus is schema/data compatibility, writer ownership, and database load. A reference sequence:

1. Record current schema, migration version, backup status, and performance baseline.
2. Apply **Expand** migrations compatible with `v1`; check locks, execution time, and load impact.
3. Provision Green with right connection settings; prior to cutover, keep unnecessary write features/workers disabled or read-only.
4. Run safe smoke tests on Green. Use test data or read-only endpoints; do not generate unintended production transactions.
5. Verify `v1` can read data that `v2` may write, including enums, nulls/defaults, and new states.
6. Set the traffic switch time; drain long requests and manage sessions and workers per plan.
7. Shift routes to Green, monitor app and database metrics; verify only intended writers operate.
8. Retain Blue during the rollback window. Do not run Contract migrations until deciding to keep Green and no longer needing to revert to `v1`.

If an error occurs, traffic can revert to Blue while schemas and data remain compatible. If Green wrote new data, verify `v1` can read those changes before switching. Never run destructive down-migrations just to fit an old binary.

## 7. Planning Cutover with Separate Databases

With separate databases, the focus is data synchronization and write-ownership transfer. The workflow below is a conceptual template; implementation depends on the DBMS, replication engine, cloud database, and RPO/RTO requirements.

### Phase A: Prepare and Seed Data

1. Create the Green database with matching engine version, extensions, collation, timezone, encoding, parameters, and permissions.
2. Apply compatible schemas or migrations already tested on a copy.
3. Take a consistent snapshot/backup from Blue and restore into Green, or use an appropriate seeding mechanism.
4. Establish one-way replication/CDC from Blue to Green if continuous writes must be tracked.
5. Verify all tables, indexes, sequences/identities, constraints, large objects, stored procedures, and privileges transferred completely.

### Phase B: Verify While Blue Remains Write Source

1. Monitor replication lag and apply errors; set a maximum threshold required before cutover.
2. Compare record counts, batch checksums/hashes, or relevant business aggregates. Account for continuously changing tables where simple counts will not match statically.
3. Run verification queries, contract tests, and read-only smoke tests on Green.
4. Check Green performance, connection pools, indexes, query plans, and capacity.
5. Confirm whether replication covers DDL, sequences, large objects, and all required data types.

### Phase C: Transfer Write Ownership and Traffic

1. Announce the cutover window and prepare coordination.
2. Stop or quiesce writers on Blue: APIs, workers, CronJobs, consumers, and related batch jobs.
3. Wait for open transactions to finish or handle per procedure; confirm no old writers remain.
4. Wait for replication to catch up to the final sync point; verify lag meets thresholds and critical data matches.
5. Fence Blue so it cannot keep writing; record the data ownership transfer timestamp.
6. Enable write permissions for Green, confirm app connections point to the right database, and run controlled business checks.
7. Shift traffic to Green; monitor errors, latency, data, and queues.

### Phase D: Post-Cutover

1. Monitor the Green database as the authoritative write source.
2. Keep the Blue database read-only or write-isolated throughout the defined rollback period.
3. Track new transactions generated on Green and recovery mechanisms if fallback is needed.
4. Disable replication / retire Blue only after the rollback window closes and data is confirmed.

In many systems, the quiesce and catch-up step creates a brief period with no writes accepted or queued requests. Measure and communicate this window. If near-zero downtime is required, more complex replication, routing, and write-ownership architectures are needed; this cannot be solved simply by creating two databases and flipping DNS.

## 8. Verifying Data Consistency

Do not compare only record counts. Choose checks based on business invariants and database characteristics.

| Scope | Suggested check | Notes |
| --- | --- | --- |
| Record counts | Count by table or partition | Active writes can cause transient count mismatches |
| Content | Checksums/hashes by key or batch | Normalize serialization and exclude irrelevant volatile columns |
| Relationships | Foreign keys, orphan records, constraint violations | Confirm constraints are both created and validated |
| Transactions | Total amounts, order counts, payment states, ledger balances | Comparing business invariants matters more than raw counts |
| Change ordering | LSN/GTID/offsets or CDC watermarks | Confirm Green applied up to the final required mark |
| Sequences/identities | Next sequence values and used keys | Prevent ID collisions when Green begins writing |
| Out-of-table data | Large objects, file/object storage, extensions, procedures | May require separate copy mechanisms |
| Permissions & security | Roles, grants, encryption, network access, audits | Do not copy overly broad privileges |

For large tables, compare by batch or partition to avoid load spikes. If data changes continuously, use watermarks or set a quiesce timestamp for final comparison. Archive queries, scope, timestamps, outcomes, discrepancies, and sign-offs.

## 9. Choosing a Model Based on Requirements

| Condition | Typically suitable model | Must prove |
| --- | --- | --- |
| Code-only changes, unchanged or backward-compatible schema | Shared database | `v1`/`v2` read/write safely together; DB load covers overlap |
| Adding fields/columns via Expand → Migrate → Contract | Shared database | `v1` tolerates expanded schema; `v2` handles old data; no Contract during rollback window |
| Major migrations, engine upgrades, or deep structural changes | Separate Green database | Snapshot/CDC, consistency, cutover, writer fencing, and rollback rehearsed |
| Need to test Green without touching production data | Separate database clone, read-only or synthetic data | No writes/side effects hit real source; data protected per policy |
| Need to isolate database load or blast radius | Separate database | Independent capacity, backups, monitoring, and operations for both |
| Very fast cutover required with zero tolerance for lost writes | Shared DB or separate with synchronous/tight catch-up replication | Must prove write ownership, commit point, fencing, and actual RPO |
| No team experienced in operating replication/CDC | Usually prefer shared DB if schema is compatible | Avoid separate DB designs beyond operational capability; simplify cutover or use well-understood managed capabilities |

If fast post-cutover rollback is required, evaluate data generated during the rollback window as well. A shared database lets both colors see the same writes, but only when the old binary understands the format. Separate databases isolate better before cutover, yet falling back to Blue after Green takes writes is harder. Record this trade-off explicitly in the change plan.

## 10. Blue-Green Practice on Kubernetes or Cloud

Suppose the `orders` service has two Deployments: `orders-blue` and `orders-green`. The `orders` Service routes to Blue before cutover. The database is a managed service outside the cluster; the app receives connection details from securely managed configuration and Secrets.

### 10.1. Shared Database Model

```mermaid
flowchart LR
    R[Service / Gateway] -->|before cutover| B[orders-blue v1]
    R -. after cutover .-> G[orders-green v2]
    B --> D[(orders-db)]
    G --> D
```

Before cutover, confirm Blue and Green point to the right database endpoint. Never print connection strings or passwords to terminals/logs. Verify `v2` is compatible with the current schema and `v1` can read data `v2` might write. Disable Green workers/schedulers before allowing real job processing until ownership transfer.

A simple Service manifest can select Blue by label:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: demo
spec:
  selector:
    app: orders
    color: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Once Green is verified and data is compatible, update the selector to `color: green` per the approved workflow. Switching the selector only routes traffic to the matching Pods; it does not change databases, stop Blue workers, or ensure open transactions finish. Those steps require separate runbook items.

### 10.2. Separate Database Model

```mermaid
flowchart LR
    R[Service / Gateway] -->|before cutover| B[orders-blue v1]
    R -. after cutover .-> G[orders-green v2]
    B --> DB[(orders-db-blue)]
    G --> DG[(orders-db-green)]
    DB -->|snapshot + CDC| DG
```

In this model, Blue and Green have separate database endpoints configured in each Deployment's Secret/connection settings. Before shifting traffic, verify Green has caught up on data and holds planned write privileges. Do not change only the Service selector: the Service picks Pods, whereas the connection string lives in app config. When switching database endpoints, deploy config for the right color and verify via non-sensitive identifiers (such as database name / cluster ID) rather than printing credentials.

### 10.3. Verification Steps

```bash
# Confirm cluster and workloads before cutover.
kubectl config current-context
kubectl -n demo get deployments,pods -l app=orders -L color

# View which color the Service selects and current EndpointSlices.
kubectl -n demo get service orders -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders

# Monitor Green rollout.
kubectl -n demo rollout status deployment/orders-green --timeout=180s
kubectl -n demo describe deployment orders-green
```

For the database, use the DBMS or cloud provider's dashboard/CLI to inspect replication lag, connections, transactions, backups, and read-only/read-write status. Archive redacted evidence. Never record passwords, tokens, Secret manifests, or personal data in reports.

## 11. Planning Rollback for Both Models

### 11.1. Shared Database

Rollback typically involves:

1. Stopping traffic increase to Green or switching routes back to Blue.
2. Confirming Blue remains healthy and current schema/data are compatible.
3. Disabling Green workers or tasks if they could keep causing side effects.
4. Monitoring business, DB, cache, and queue errors after returning.
5. Retaining the expanded schema; avoid destructive rollback migrations just to revert the database unless required.

The prerequisite is that Blue can read all data written by Green. If not, perform a forward-fix or process data before switching.

### 11.2. Separate Databases

Rollback requires an explicit data decision:

1. Stop or quiesce writes on Green to freeze the set of post-cutover transactions.
2. Identify which changes synced back to Blue and which did not.
3. Run designed, tested reverse replication or reconciliation; resolve conflicts by business key and transaction order.
4. Verify invariants, sequences/identities, ledgers, and external side effects.
5. Fence Green to prevent further writes; return write ownership to Blue at a verified mark.
6. Shift traffic back to Blue and monitor full business flows.

If no safe reverse-sync path exists, you may need to keep Green as the primary data source and roll back only the app binary/logic to a compatible version, or perform a forward-fix. Never declare rollback complete simply because the Service points back to Blue.

### 11.3. Mandatory Runbook Questions

- Who is authorized to freeze writes and confirm no transactions remain in flight?
- How do you prevent Blue and Green from writing concurrently when only one may act as primary?
- What is the acceptable RPO; are any transactions permitted to be lost?
- Does replication/CDC run one-way or two-way; have failover and conflict scenarios been tested?
- Can schema and data return to a compatible state; which operations are irreversible?
- How will emitted events, emails, payments, webhooks, and running jobs be reconciled?
- What conditions permit reopening traffic and closing the incident?

## 12. Scenario Exercise

An e-commerce platform is preparing to release `orders` v2. Blue runs on three replicas using a managed PostgreSQL database. Green is provisioned in a separate node pool. `v2` needs a new `delivery_window` column, changes a delivery-status enum, and adds a large index. Operations wants to retain the ability to roll back to `v1` for the first 30 minutes after cutover. The service takes continuous orders; zero confirmed transactions may be lost. The system currently supports snapshots and one-way CDC from Blue to Green.

Analyze and answer:

1. If Blue and Green share a database, in what order must schema changes be deployed so `v1` keeps running?
2. If using separate databases, why is a snapshot at time T0 insufficient? Which transactions must CDC carry to Green?
3. Before cutover, which tables/invariants must be checked for replication lag and consistency?
4. How do you guarantee only one environment holds write privileges after switching? State the quiesce, catch-up, and fencing steps.
5. If Green accepts 200 new orders and an error is then found, what conditions must be met before reverting to the Blue database?
6. Without tested reverse CDC, what rollback option is safer than immediately swapping the connection string?
7. Choose a model and state the trade-offs in downtime, resources, isolation level, and rollback capability.

### Reference Analysis Guide

With a shared database, add `delivery_window` as nullable or with a compatible default, deploy `v2` code able to read both old and new data, and defer dropping/altering old enum values until rollback is no longer needed. For the large index, evaluate low-lock or online creation depending on PostgreSQL capabilities and version. Blue must remain operational throughout the entire 30-minute window.

With separate databases, the snapshot only captures data up to T0. CDC must replicate all transactions committed after T0 to Green, including order changes, payment/delivery statuses, and related tables. Before cutover, stop Blue writers, wait for in-flight transactions to finish, wait for CDC to apply up to the final watermark, verify invariants and sequences, and fence Blue before enabling Green writers.

If Green accepted 200 new orders, you cannot revert to Blue solely using an old snapshot. You need tested reverse CDC or reconciliation to transfer valid orders and side effects back to Blue; otherwise, keep Green as the primary data source and roll back the app to a compatible binary or forward-fix. Choose separate databases when isolation/major migration requirements justify CDC and rollback complexity; choose a shared database when changes can expand compatibly and simple cutover is prioritized.

## 13. Pre-Decision Checklist: Sharing vs. Separating Databases

- [ ] Listed all stateful components: databases, caches, queues, object storage, search, sessions, and workers.
- [ ] Identified the authoritative data source for each phase.
- [ ] Evaluated schemas, enums, nulls/defaults, constraints, and data semantics between `v1` and `v2`.
- [ ] Determined whether Blue and Green can write concurrently or require a single writer.
- [ ] If sharing a DB, proved Blue can read data produced by Green during the rollback window.
- [ ] If separating DBs, verified snapshots, CDC/replication lag, DDL, sequences, objects, and consistency.
- [ ] Planned quiesce, catch-up, fencing, and write-ownership transfer.
- [ ] Defined how post-cutover data will be handled upon rollback.
- [ ] Evaluated capacity, connection pools, backups, monitoring, and cost for both models.
- [ ] Tested cutover/rollback runbooks in an appropriate environment.
- [ ] Archived evidence, approvers, RPO/RTO, and residual risks.

Blue-Green separates two application environments for controlled testing and traffic shifting. Deciding between a shared or separate database determines how the two environments observe, mutate, and recover business state. Sharing a database simplifies synchronization but requires cross-version compatibility. Separating databases increases isolation but demands disciplined snapshots/replication, write-ownership transfer, and data rollback planning. Choose based on consistency needs, downtime tolerance, operational capacity, and the impact of reverting after Green has processed real transactions.
