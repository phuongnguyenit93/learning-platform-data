# Rollback and Roll Forward

## Verifying the System After Rollback Instead of Merely Confirming Command Execution

A rollback command returning exit code 0 only indicates the tool completed its reported operation. It does not prove every instance is running the old version, traffic has returned to the stable backend, data remains consistent, or users can resume normal transactions.

Rollback typically spans multiple layers with differing latencies. The orchestrator may accept the new desired state while Pods are still starting; load balancers may still be draining connections; some workers may continue processing messages under the faulty version; the database still holds data written by the new version. Therefore, after rollback you must inspect actual state and business outcomes across the entire affected scope.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, post-rollback verification is the recovery confirmation step. It bridges the restoration action with evidence that the service has returned to a servable state, data is preserved, and side effects from the faulty release have been addressed.

### 1. Rollback Command Success and System Recovery Success Are Two Separate Things

A deployment tool may report success as soon as the control plane API accepts a revision update request. Afterward, controllers begin creating replicas, waiting for readiness, updating endpoints, and routing traffic. If a later step fails or stalls, the initial command may still have returned success.

Distinguish these states:

- **Command accepted:** tool received the rollback request and returned a result.
- **Desired state updated:** desired config now points to the target revision or artifact.
- **Workload converged:** actual instances match the target revision, config, and replica count.
- **Traffic restored:** live routing directs requests to the stable backend.
- **Service recovered:** essential technical and business flows operate within acceptable thresholds.
- **Incident contained/resolved:** impact contained, data and side effects assessed, and closure criteria met.

Do not collapse all of these into a single "rollback success" state. Pipelines and runbooks should track each layer to pinpoint where the system stands and what remains incomplete.

| Evidence | What It Proves | What It Does Not Prove |
|---|---|---|
| Rollback command exit code 0 | Tool reported operation accepted/completed | Workloads converged and traffic restored |
| Desired revision points to old version | Config source requests old version | All replicas are running the old version |
| Deployment rollout complete | Workload rollout conditions met | Business logic and data are correct |
| Health endpoint returns 200 | Health endpoint responds | Users can complete transactions |
| Traffic weight set to 100% stable | Router declares desired ratio | No legacy connections or in-flight requests hit the faulty version |
| Smoke tests pass | Specific checked flow works | All cohorts, regions, and background tasks are healthy |

### 2. Defining Rollback Scope Before Verification

Before verifying, know exactly which components were affected by the rollback. A release may span multiple services, workers, migrations, configs, feature flags, and routes. Checking only the primary API can miss components still executing new logic.

Record at minimum:

- Release ID, service, and environment.
- Pre-release artifact digest, faulty artifact, and restored artifact.
- Config versions, secret references/versions, and related feature flags.
- Deployment revisions, replica sets, tasks, or instance groups.
- Affected regions, zones, clusters, namespaces, and tenants/cohorts.
- Routing rules, canary weights, ingresses, gateways, and service discovery.
- Migration/schema version and executed data jobs.
- Workers, schedulers, queue consumers, and downstream services.
- Time window during which the faulty release served traffic or processed data.

Verification scope must cover both where errors originated and where side effects landed. If the API rolled back while workers still run the new image, recovery is incomplete.

### 3. Verifying Actual Artifacts and Revisions

First, confirm workloads run the exact artifact selected for rollback:

- Image digest or package checksum matches the stored stable release.
- Release/source revision and build provenance are accurate.
- No replicas, tasks, or instances remain running the faulty digest in scope.
- Workers, cron jobs, consumers, and scheduled tasks also reverted to compatible revisions.
- Artifacts still come from trusted registries with policy-compliant signatures/provenance.

Do not rely solely on mutable tags like `stable` or `previous` if tags can be overwritten. Match immutable digests. During replacement, a deployment may contain mixed replicas; inspect the entire instance set rather than sampling a single representative Pod.

If some instances cannot be replaced immediately due to long-running requests, document their draining status and deadline. Never mark complete while a faulty instance can still receive new requests.

### 4. Verifying Desired State and Actual State Convergence

After rollback, compare desired state against actual state:

| Attribute | Desired State Post-Rollback | Actual State to Verify |
|---|---|---|
| Artifact | Stable digest/revision | Running digest on every instance |
| Replicas | Target count or autoscaling policy | Instances exist, Ready, none faulty |
| Config | Selected config version | Workloads actually loaded that version |
| Secrets | Compatible secret reference/version | Credentials loaded and connections succeed |
| Health | Probe policy | Startup/readiness/liveness per instance |
| Network | Stable endpoints and routes | Live endpoints and client connectivity |
| Traffic | Target stable ratio | Actual requests distributed by version |
| Data | Accepted schema/data state | Migration version, invariants, and reconciliation |

In declarative models, controllers take time to reconcile. If actual state fails to converge, inspect events, conditions, controller logs, admission policies, quotas, and dependencies. Avoid repeatedly re-running the same rollback command without knowing what the controller is doing.

With GitOps, update desired state in Git or the authoritative declarative source. Patching the cluster directly risks the controller reverting the system back to the faulty revision on the next reconcile cycle. After emergency patches, verify both Git revision and actual state reflect the chosen state.

### 5. Verifying Rollout and Per-Instance Status

A workload may report overall readiness while a subset of replicas remains unhealthy. Check:

- Desired, available, ready, and updated replica counts.
- Revision/template hash of every replica.
- Startup probes completed.
- Readiness passes before endpoints receive traffic.
- No crash loops, OOM kills, abnormal restart spikes, or image pull failures.
- No faulty instances remain in endpoint sets.
- Post-rollback capacity suffices for current traffic.
- Autoscalers are not thrashing unexpectedly.

Across multi-cluster or multi-region setups, check per region. One region may have rolled back while another still runs the faulty version or lacks updated configs.

### 6. Verifying Actual Routing and Traffic

Traffic rollback must be verified at the live routing layer, not merely in declarative configs. Check:

- Load balancers, ingresses, gateways, or service meshes point to the stable backend.
- Traffic percentages per release/version match targets.
- No leftover routes, header rules, cookie rules, or cohort rules send new requests to the faulty version.
- DNS/service discovery no longer returns unintended old endpoints.
- Endpoint lists contain only eligible instances.
- Sticky sessions, connection reuse, and long-lived connections are handled.
- In-flight requests on old instances completed or drained per policy.
- Stable backend health checks hold under restored load.

A traffic weight of 0 does not guarantee zero requests reach the backend. Pre-routed requests, WebSockets, or connection pools can persist after rule updates. Inspect per-version metrics, access logs, and connection/drain status.

### 7. Verifying Health and Serving Capability

Health checks are the initial verification layer. After rollback, confirm:

- Application starts and loads configurations cleanly.
- Readiness accurately reflects request-serving capability.
- Liveness does not trigger restart loops.
- Mandatory dependencies are reachable.
- Database, thread, and connection pools are stable.
- Error rates, timeouts, and retries do not spike abnormally.
- CPU, memory, disk, queue, and network saturation remain within thresholds.

Do not tie readiness probes to every optional service. Understand the application's health contract: which dependencies are mandatory for core functions vs. which can degrade without pulling instances from traffic.

A 200 response from a health endpoint is insufficient to close a rollback. Pair it with smoke tests and post-shift metrics.

### 8. Running Post-Rollback Smoke Tests and Synthetic Transactions

Smoke tests should verify essential flows with low risk:

- Primary endpoints return expected schemas and basic content.
- Authentication and authorization function.
- Required data can be read.
- A test write succeeds if an isolated test tenant/dataset exists.
- Required events or messages emit properly.
- No responses come from disabled feature branches.

Synthetic transactions validate multi-step journeys but can produce side effects. Use test accounts/tenants, correlation IDs, execution caps, and explicit cleanup. Never trigger real payment, email, SMS, or webhook transactions outside controlled scopes.

Verify content and business outcomes, not just HTTP status codes. For example, if the API returns 200 while shipping fees remain miscalculated, rollback has not restored required behavior.

### 9. Verifying Configurations, Secrets, and Identities

Artifact rollback may not roll back all configurations. A release may have changed ConfigMaps, environment variables, secret references, certificates, IAM policies, or feature flags.

Check:

- Config version/checksum matches the stable revision.
- Feature flags and targeting rules match desired states.
- Secret references/versions remain valid for the rolled-back version.
- Old credentials remain valid and were not unexpectedly revoked.
- Workload identities hold correct permissions and audiences.
- Certificates, trust chains, and TLS settings remain compatible.
- Network policies, firewalls, and routes were not altered unexpectedly.
- No secret values printed to logs during rollback.

Never restore an old secret if it was exposed or revoked for security reasons. In such cases, update the stable application version to use the new credential and verify connectivity instead of reverting to an unsafe state.

### 10. Checking Database Schema and Migration State

Application rollback does not automatically reverse schemas. After rollback, verify:

- Which migrations ran and whether any remain incomplete.
- Whether the current schema is compatible with the stable artifact.
- Whether old columns, tables, indexes, and constraints needed by the prior version still exist.
- That migration runners are not still running or retrying unexpectedly.
- Whether backfill/CDC/dual-writes are stopped, continued, or reconciled per plan.
- That old and new writers/readers use the right structures.
- No hung transactions or locks remain from migration operations.

Never automatically run reverse migrations simply because the application rolled back. A migration may be irreversible or reversing it may destroy valid data. If the schema needs changes, follow a separate migration plan with backups, preconditions, postconditions, and compatibility controls.

### 11. Verifying Data Integrity

A rollback achieves true recovery when data is not just accessible, but satisfies business invariants.

Checks may include:

- Row counts or object counts per business status.
- Null, duplicate, and uniqueness constraints.
- Referential integrity and cross-table relationships.
- Totals, quantities, balances, or key aggregates.
- Checksums/hashes across datasets sharing a snapshot or watermark.
- Outbox, inbox, event, and message processing states.
- Records created/updated during the faulty release window.
- Before/after comparisons per business rules.

While data is live and changing, two counts taken at different times may legitimately differ. Use snapshots, watermarks, or sequences to bound reconciled datasets. Inspect changes occurring after the watermark separately.

If bad data is found, do not immediately restore the entire database. Identify affected records, valid transactions to preserve, and correction/compensation plans. Data recovery must account for RPO, transaction logs, and side effects already processed downstream.

### 12. Checking Queues, Workers, and Background Tasks

Rolling back APIs while forgetting workers is a common cause of errors persisting after web traffic stabilizes.

Check:

- Workers/schedulers/cron jobs run the right artifact and config.
- Queue consumers do not keep running faulty logic.
- Messages published during the incident window have schemas compatible with stable consumers.
- Queue lag and retry counts trend back to normal.
- Whether dead-letter queues contain new messages from the faulty release.
- Repeatedly processed messages carry idempotency keys or deduplication.
- In-flight jobs are drained, resumed, or compensated per runbook.
- Periodic tasks do not run twice concurrently after restarts.

Never purge queues or dead-letter messages just to make dashboards look clean. Preserve evidence, classify messages, and determine whether they can be reprocessed, payload-fixed, or compensated.

### 13. Caches, Search Indexes, and Derived Data

A release may update caches, search indexes, materialized views, or derived data. When rolling back code, these states do not automatically revert.

Examples:

- Caches hold values computed by the new algorithm.
- Search indexes ingested documents under a new mapping.
- Materialized views have not refreshed under stable logic.
- CDNs or edge caches serve responses from the faulty version.
- Sessions/state in Redis were written in a new format.

Identify which caches can be safely invalidated, which need rebuilding, and which hold source data. Never flush all caches indiscriminately if doing so triggers a stampede or overloads dependencies. If cache formats changed, the stable version may need a separate namespace/key version or conversion step.

### 14. Checking Side Effects and Transactions During the Incident Window

Code rollback does not recall actions already executed. Identify:

- Which requests were handled by the faulty artifact.
- Which orders, payments, refunds, or business statuses were recorded.
- Which emails, SMS, webhooks, or notifications were sent.
- Which messages were received and processed by consumers.
- Which data synced to external systems.
- Which permissions, credentials, or resources changed.

For each side effect type, choose handling:

- Retain if results are valid.
- Reconcile and fix records if wrong.
- Issue compensating transactions per business workflows.
- Emit compensating messages with idempotency keys.
- Contact downstream system owners if impact spread widely.

Never assume all side effects are reversible. Sent emails cannot be recalled; payments may need refunds; processed messages may need compensating events. Assign owners and track resolution status per affected group.

### 15. Verifying Metrics During the Stability Window

After traffic returns to stable, observe long enough to confirm errors neither persist nor recur:

| Category | Signals | What to Verify |
|---|---|---|
| Availability | Success rate, 5xx, timeouts, resets | Returned to baseline or SLO |
| Latency | p50, p95, p99 per route | Tail latency steady under restored load |
| Saturation | CPU, memory, queues, connection pools | No overload as traffic returns to stable |
| Dependencies | DB errors, broker lag, upstream latency | No cascading failures |
| Runtime | Restarts, OOMs, throttling, GC pauses | Instances stable |
| Business | Order/payment/task success, data invariants | Business outcomes accurate |
| Routing | Traffic share per version/region | Zero new requests hitting faulty backend |

Compare against pre-release baselines while checking whether current load is comparable. Aggregate metrics can mask issues in one region, route, tenant, or client type.

Never rely on a short window to conclude rare bugs are gone. For hourly/daily jobs, wait at least one relevant cycle or run dedicated checks.

### 16. PASS, FAIL, and HOLD/UNKNOWN After Rollback

Verification results need unambiguous semantics:

| Status | Meaning | Action |
|---|---|---|
| PASS | Required conditions verified with evidence and met | Can transition incident to monitoring/closure per policy |
| FAIL | One or more mandatory conditions unmet | Continue containment, investigation, or alternative recovery |
| HOLD/UNKNOWN | Missing telemetry, insufficient sample, or unverified state | Hold status; do not declare recovery |
| WAIVED | Exception accepted by authorized approver | Record owner, reason, scope, risk, and expiry |

Missing data is not a PASS. If metrics collectors fail, route telemetry lags, or it is unknown whether some workers still run the faulty revision, the status must be HOLD/UNKNOWN.

A severe data or authorization bug can FAIL verification even when error rates look low. Conversely, a brief resource spike requires contextual evaluation. Decisions must rest on guardrails and impact, not dashboard colors alone.

### 17. Handling Unknown State After Timeouts

If a rollback command times out or disconnects, do not conclude it failed. The control plane may have partially or fully applied the request.

Safe sequence:

1. Save run ID, operation ID, and request timestamp.
2. Read operation status from the target system if available.
3. Inspect current desired state and actual state.
4. Identify which resources changed and which did not.
5. Check whether another controller or job is still executing operations.
6. Retry only after confirming the operation is safe to re-run.
7. If state remains unclear, hold at HOLD and escalate to the appropriate owner.

Never fire repeated rollback commands simply because a terminal lost connection. For asynchronous operations, track the operation ID or resource status until a terminal state appears.

### 18. Verification by Rollout Strategy

**Rolling deployment**

- Halt faulty rollout and identify altered replicas.
- Confirm all replicas eventually run the stable revision.
- Check endpoint sets, readiness, and capacity.
- Handle long-running requests and draining connections.
- Check workers and consumers if deployed separately.

**Blue-green**

- Confirm stable backend still exists with sufficient capacity.
- Check routes/load balancers point back to blue/stable.
- Verify green receives zero new requests.
- Assess data/sessions/caches created by green.
- Retain green as needed for investigation or decommission per policy.

**Canary/progressive delivery**

- Pause or abort promotion.
- Verify actual traffic weights returned to stable.
- Check targeting by header, cookie, user, tenant, and region.
- Ensure in-flight requests and long-lived connections drain.
- Monitor stable metrics under full restored load.

Traffic rollback does not reverse data created by the new backend. Every strategy needs separate data verification.

### 19. GitOps: Verifying Rollback Is Not Reconciled Back

In GitOps, controllers continuously compare actual state to desired state. After rollback:

1. Identify the selected Git revision or config source.
2. Verify manifests point to the stable artifact/config.
3. Check sync/reconcile status and apply errors.
4. Verify actual resources converged.
5. Confirm no manual patches or secondary controllers override attributes.
6. Observe at least one full reconcile cycle to catch returning drift.

If emergency containment ran directly against the cluster, update the authoritative desired state once the final state is chosen. If Git still holds the faulty version, the controller may redeploy it.

### 20. End-to-End Post-Rollback Verification Workflow

An ordered workflow:

1. **Freeze rollout:** stop increasing traffic and block new releases from overwriting during recovery.
2. **Identify scope:** record affected services, releases, artifacts, configs, regions, workers, and data.
3. **Verify desired state:** confirm config sources request the stable revision.
4. **Verify workloads:** check digests, replicas, readiness, restarts, and straggling instances.
5. **Verify routing:** check endpoints, traffic shares, connection drains, and cohorts.
6. **Verify dependencies:** confirm databases, networks, identities, secrets, TLS, and external services.
7. **Run smoke tests:** test basic flows and controlled synthetic transactions.
8. **Verify data/side effects:** reconcile schemas, data, queues, caches, and executed transactions.
9. **Observe guardrails:** monitor technical and business metrics through the stability window.
10. **Record result:** save evidence, open items, owners, and incident closure decisions.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Rollback command completed"] --> B["Check desired state"]
    B --> C["Verify artifact and all instances"]
    C --> D["Verify routing and connections"]
    D --> E["Check dependencies and configuration"]
    E --> F["Run smoke / synthetic checks"]
    F --> G["Verify schema, data, queues and side effects"]
    G --> H["Observe SLO and business metrics"]
    H --> I{"All required evidence passes?"}
    I -->|No / unknown| J["Hold, contain and investigate"]
    J --> B
    I -->|Yes| K["Record recovery evidence"]
    K --> L["Close or continue incident follow-up"]
~~~

Independent steps can run in parallel, but never bypass dependency prerequisites. For example, write-generating synthetic transactions should run only after schemas and routes are verified.

### 21. Example: Rolling Back orders-api After Fee Calculation Errors

Suppose `orders-api 9.1.0` ran as a 10% canary. Metrics show shipping fees higher than expected for a group of tenants. The team decides to roll back to `9.0.4`.

**Verify artifacts:** match Pod digests against stable digest `9.0.4`. Check that order-event workers also reverted to compatible revisions.

**Verify routing:** check gateways, service meshes, and targeting rules no longer send new requests to the canary. Cross-check traffic metrics by release and tenant.

**Verify health:** readiness passes across all replicas, database connection pools stabilize, and error rates drop back to baseline.

**Verify business logic:** place a test order in a test tenant, confirming shipping fees and totals match rules. Verify events emit once and consumers update statuses accurately.

**Reconcile data:** identify orders created during the canary window, compare charged fees against standard rules, and list transactions needing adjustment. Rollback does not fix those orders automatically.

**Observe:** monitor order success, average fee by route type, p95 latency, and database errors through the stability window. Declare recovery only when both technical and business evidence pass.

### 22. Example: API Rolled Back While Workers Still Run the Faulty Version

A release comprises `billing-api 5.0` and `billing-worker 5.0`. The API rolls back to 4.9, yet workers remain un-updated because the worker deployment pipeline is a separate workflow.

Users stop seeing API errors, but queues continue being processed by worker 5.0, generating bad ledger entries. The API health endpoint returns 200, making high-level dashboards look normal.

Post-rollback verification must:

- Check revisions of both API and workers.
- Identify messages processed by worker 5.0 during the incident window.
- Pause consumers if needed to prevent further side effects.
- Inspect dead-letter queues and retries.
- Reconcile ledger entries and issue financial corrections.
- Deploy stable workers or a compatible fix.
- Verify queue lag, processing outputs, and business invariants.

This shows verification must cover the entire release unit and downstream side effects, not merely HTTP-serving services.

### 23. Evidence to Retain After Rollback

Recovery records should contain:

- Incident ID, release ID, and coordinator.
- Before/after artifact digests and config versions.
- Rollback start time, command/operation ID, and status.
- Desired state and actual state post-convergence.
- Verified replicas, regions, workers, and routing.
- Smoke/synthetic test results and correlation IDs.
- Metric baselines, observation window, and guardrail results.
- Migration/schema version and data reconciliation results.
- Side effects, affected transactions, and compensation statuses.
- Remaining gaps, owners, and due dates.
- PASS, FAIL, HOLD, or WAIVED decision and confirming owner.

Never store secrets, tokens, or sensitive payloads in recovery records. Link to access-controlled logs/reports and maintain authorized traceability.

### 24. Common Mistakes

**Looking only at the rollback command exit code.** The command may be accepted before workloads or traffic converge. Verify every state layer.

**Checking only one replica.** Other instances may still run the faulty digest or lack readiness. Check all replicas, regions, and workers.

**Checking only health endpoints.** Endpoints can stay green while business logic or data breaks. Add smoke tests and business invariants.

**Assuming a 0 traffic weight means zero requests.** Long-lived connections, sessions, and in-flight requests can persist. Check routing, draining, and per-version telemetry.

**Rolling back APIs while forgetting workers/crons/consumers.** Background tasks can continue creating side effects. Verify the full release unit.

**Automatically reversing migrations alongside application rollback.** Risks data loss or breaking stable compatibility. Evaluate schema/data separately.

**Restoring the database to erase traces of a faulty release.** Restoring can lose valid transactions written post-backup. Prefer scoped reconciliation and correction.

**Treating missing metric data as healthy metrics.** Collectors or labels may be broken. Hold at HOLD/UNKNOWN until evidence arrives.

**Retrying rollback repeatedly after timeouts.** Commands may have executed asynchronously. Check operation status and actual state before retrying.

**Closing incidents as soon as traffic returns to stable.** Data, queues, caches, and side effects may still require handling. Use recovery checklists and follow-up owners.

### 25. Post-Rollback Verification Checklist

Before declaring recovery, the team should confirm:

- [ ] Release scope and all related components identified.
- [ ] Desired state points to verified stable artifacts/configs.
- [ ] All replicas, regions, workers, and consumers run compatible revisions.
- [ ] No faulty instances continue receiving new requests.
- [ ] Replicas pass readiness with sufficient capacity for current load.
- [ ] Routing, traffic weights, endpoints, and connection drains are accurate.
- [ ] GitOps/controllers converged and will not reconcile back to the faulty revision.
- [ ] Secrets, identities, certificates, networks, and dependencies work.
- [ ] Smoke tests verify responses and basic behavior.
- [ ] Controlled synthetic transactions verify business flows.
- [ ] Schema/migration state is compatible with the stable artifact.
- [ ] Data, queues, caches, search indexes, and side effects evaluated.
- [ ] Transactions in the incident window reconciled or assigned owners.
- [ ] Error rates, latency, saturation, and business metrics meet guardrails.
- [ ] Telemetry is complete; missing evidence held at HOLD/UNKNOWN.
- [ ] Appropriate stability window completed.
- [ ] Recovery evidence, decisions, and follow-up owners documented.

### Conclusion

Post-rollback verification must prove actual state has recovered rather than merely confirming a tool reported success. Verify artifacts and all instances, desired/actual state, routing, health, configs, secrets, dependencies, schemas, data, queues, caches, and side effects. Then run safe smoke/synthetic tests and monitor both technical and business metrics over an adequate stability window. When telemetry is missing or components running the faulty version remain unverified, hold at HOLD/UNKNOWN. Declare recovery only when evidence spans the entire release scope and incurred transactions have been handled or assigned clear follow-up owners.
