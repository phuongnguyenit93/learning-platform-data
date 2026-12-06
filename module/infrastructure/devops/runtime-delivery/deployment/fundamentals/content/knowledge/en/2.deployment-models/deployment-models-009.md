# Why a Deployment Is Not a System-Wide Atomic Transaction

When deploying a new version, many components must change together to form a working service: artifacts are downloaded to runtime environments, new instances start, routers update endpoint lists, configurations and secrets load, databases may run migrations, queues and caches continue processing data, and external systems keep receiving live requests. These changes do not occur in a single operation and are usually driven by multiple independent components.

Therefore, a deployment is not atomic across the entire system. For a period of time, old and new versions may coexist; some components may be updated while others remain in their prior state; one step may succeed while the next fails. Operations teams must design processes so systems continue operating through these transitional states, detect errors early, and recover in a controlled manner.

This topic belongs to the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, where learners study the application deployment lifecycle from artifacts, configuration, and target environments to health checks, traffic orchestration, and post-release verification. Understanding the limits of atomicity helps guide rollout strategy selection, data change management, CI/CD automation, and rollback planning.

## 1. What Does Atomicity Mean in a Transaction?

In a database transaction, atomicity means operations within the transaction are treated as a single unit: either the entire transaction commits, or all changes in the transaction roll back. Users never observe a state where only part of the transaction's operations took effect within that transaction boundary.

For example, transferring 100,000 VND from account A to account B requires subtracting from A and adding to B together. If the credit fails, the transaction must cancel the debit so the total balance does not become inconsistent.

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 'B';

COMMIT;
~~~

The example above illustrates a transaction inside the boundary of a single database management system. The database can manage locks, transaction logs, and commit/rollback rules to ensure changes apply as one unit.

An application deployment spans a much broader boundary. It can involve multiple servers, containers, cloud services, databases, message brokers, routers, secret managers, and third-party services. No single transaction manager can lock and commit all of these components as one ordinary database transaction.

Therefore, "deployment" should not be thought of as a single version-switch command. It is a multi-step process with intermediate states that can take anywhere from seconds to hours.

## 2. What Does a Deployment Change?

Depending on the architecture, a release may affect many types of resources:

| Component | Possible Changes | Common Transitional States |
|---|---|---|
| Artifacts and images | Pull new version, verify digest, store in registry or node | Artifact exists, but workloads are not yet running |
| Instances or containers | Create new instances, wait for startup, stop old instances | Old and new versions coexist |
| Routers and load balancers | Update endpoints or traffic weights | Some requests go to the new version while others still hit the old version |
| Configuration and secrets | Change environment variables, secret references, or runtime config | New instances use new config while old instances retain prior config |
| Databases | Add columns, create tables, transform data, or modify indexes | New schema exists, but data is not yet fully migrated |
| Caches and sessions | Change keys, data formats, or expiration policies | Cache contains data from multiple versions |
| Message brokers and consumers | Change message schemas, consumer counts, or processing logic | Producers and consumers run different versions |
| External services | Send payment requests, emails, webhooks, or other actions | Side effects already occurred and cannot be auto-reverted by swapping images |

Each component has its own update mechanism, completion time, and failure reporting. A container orchestrator may confirm a Pod is ready, yet that does not prove database migrations, queue consumers, and payment integrations have all completed.

What must be observed is the state of the entire business flow. One healthy instance is not enough to conclude the whole release succeeded.

## 3. Why Deployment Steps Cannot Commit Together

Several technical and operational reasons prevent deployments from acting as system-wide atomic transactions.

### 3.1. Components Have Different Management Boundaries

An application may run on Kubernetes, the database in an independently managed service, artifacts in a container registry, and traffic through a load balancer or CDN. Each system has its own APIs, permissions, state, and recovery mechanisms.

The pipeline calls those APIs sequentially. A deployment update command may succeed while a database migration times out. The pipeline may observe partial outcomes, yet there is no global rollback command to restore every system to its exact prior state.

### 3.2. Steps Have Different Execution Durations

Pulling an image may take seconds; starting an application takes tens of seconds; backfilling millions of rows can take minutes or hours. Meanwhile, the service may still accept requests and data keeps changing.

Holding the entire system inside an open transaction for that duration would lock or pin resources for too long, degrading availability and increasing cascading failure risk. Deployment platforms typically proceed step-by-step, verify results, and advance.

### 3.3. Distributed Operations Can Fail Partially

A remote control action may execute while its response is lost. For example, the pipeline requests a new instance; the platform creates it successfully, but the response connection times out. The pipeline cannot be sure whether the action occurred.

Retrying blindly can create duplicate resources or apply effects twice. Not retrying can leave the system stalled in an incomplete state. Operations therefore need status querying, request identification, and safe repeatability.

### 3.4. Some Side Effects Are Irreversible

Switching traffic back to an old version can happen quickly, yet it cannot make a sent email vanish from a recipient's inbox. A payment accepted by a payment gateway does not automatically refund when a container rolls back. Likewise, deleted data or lossy data transformations cannot always be restored by a reverse command.

Code rollback only restores state controlled and replaceable by application code. It does not automatically undo external side effects that occurred during the release window.

## 4. How Intermediate States Emerge

Consider an order service running four instances of version `2.3.0`. The team wants to deploy version `2.4.0` via rolling update. The orchestrator creates new instances sequentially, waits for readiness, and removes old instances.

During this process, the system passes through intermediate states:

| Stage | Running Instances | Traffic | Database |
|---|---|---|---|
| Before release | 4 instances of `2.3.0` | 100% to `2.3.0` | Old schema |
| Rollout starts | 4 instances of `2.3.0`, 1 of `2.4.0` starting | Still to `2.3.0` | New schema expanded |
| New instance ready | 4 instances of `2.3.0`, 1 of `2.4.0` | Part of traffic may hit `2.4.0` | New schema, old data not fully backfilled |
| Rollout continues | Mix of `2.3.0` and `2.4.0` instances | Both versions serve requests | Both versions must stay schema-compatible |
| Completed | 4 instances of `2.4.0` | 100% to `2.4.0` | New schema, migration as planned |

This mixed state is not inherently an error. It is a normal part of a rolling update. The release is safe only if old and new versions can operate together during transition and the database accepts operations from both versions.

If a new instance starts cleanly yet fails on real requests, the pipeline may halt the rollout. At that point, part of the resources have updated while the system must keep serving with remaining healthy instances. The workflow needs to know precisely what completed in order to decide the next step.

## 5. Example of a Mid-Release Failure

Suppose version `2.4.0` adds a delivery-note field and changes payment confirmation logic. The pipeline executes:

1. Build and publish image `2.4.0`.
2. Add the new column to the database.
3. Backfill legacy data.
4. Deploy a canary instance group.
5. Shift 5% of traffic to the canary.
6. Monitor error rates and payment success rates.
7. Increase traffic if metrics meet thresholds.

Suppose step 5 succeeds, but step 6 detects rising payment errors. Some requests were processed by the new version, while others were handled by the old version. The database now has the new column and may contain records written by the new version.

At this moment, "canceling the entire release" is not simply deleting image `2.4.0` and restoring the database. Doing so could cause errors if the old version cannot parse new records or if migrations altered data.

A safe recovery workflow might be:

- Stop increasing traffic and prevent creating more new instances.
- Shift traffic back to the stable version group if the old version remains schema-compatible.
- Keep the expanded schema so the old version continues operating.
- Turn off the faulty feature flag if the feature can be disabled independently.
- Collect per-version logs, traces, and metrics to find the root cause.
- Fix the bug and deploy the next version, or execute a verified recovery migration if required.
- Rerun smoke tests and verify business metrics before reopening traffic.

The key is determining the actual state of every component before acting. A hasty rollback can turn an application bug into a data failure or take down the entire service.

## 6. Why Not Use a Distributed Transaction for the Whole Release?

In distributed systems, protocols like two-phase commit (2PC) coordinate commits across multiple transaction-capable resource managers. In principle, a coordinator asks participants to prepare to commit, then decides to commit or abort per protocol.

However, a real deployment workflow generally lacks the preconditions to apply 2PC across all components:

- Not every load balancer, registry, secret store, orchestrator, or third-party service participates in a shared transaction protocol.
- Some steps take a long time, requiring health checks or extended metric observation.
- User requests continuously generate new data and side effects during a rollout.
- Holding resources or prepared locks for long durations harms availability.
- Some external side effects offer no corresponding rollback operation.

Even when a component supports transactions, that guarantee covers only the resources participating in it. For instance, a migration may commit atomically inside a database, yet that does not turn updating the database, deploying containers, and shifting traffic into one atomic transaction.

Consequently, deployment designs rely on orchestrated workflows, explicit state, idempotent steps, and component-appropriate recovery actions.

## 7. Distinguishing Local Atomicity from System-Wide Atomicity

Some operations within a release can still be atomic within a small scope. Distinguishing exact boundaries avoids overgeneralization.

| Scope | Achievable Guarantee | Limitation |
|---|---|---|
| A database transaction | Multiple data changes commit or roll back together | Does not cover containers, traffic, or external services |
| Swapping a symlink or version pointer on an atomic-capable filesystem | Readers see either the old or new pointer | Does not guarantee all running processes loaded the same version |
| Updating a route configuration | The router may apply a new config as a single unit | Open connections and downstream backends keep independent lifecycles |
| Rolling out a workload | The orchestrator manages replica counts, readiness, and replacement | Does not auto-sync databases, queues, caches, or other workloads |
| A multi-service release | The pipeline orchestrates ordering, checks, and recovery | No global atomicity unless components share a transaction |

For example, flipping a route pointer from blue to green may be near-instant. Yet in-flight requests, WebSocket connections, stale caches, and written data still persist. The route switch can be atomic at the routing-config boundary while the overall release remains non-atomic.

## 8. Designing Safe Releases Under Partial State

Instead of assuming every step succeeds together, design deployment workflows so transitional states remain safe.

### 8.1. Keep Old and New Versions Compatible

During rolling updates or canaries, two versions may serve requests simultaneously. APIs, database schemas, messages, and shared configurations must support the transition period.

A safe change can typically be broken into steps:

1. Expand structures so the old version continues working.
2. Deploy new code capable of reading both old and new data.
3. Gradually switch writes or reads to the new structure.
4. Remove old structures only after no version or consumer depends on them.

This is the expand–migrate–contract approach. It creates a compatibility window wide enough for a release to proceed incrementally.

### 8.2. Design Operations to Be Safely Repeatable

In distributed systems, a timeout does not always mean failure. Pipelines must query state before deciding to resend.

An idempotent operation produces the same final outcome whether executed once or multiple times with the same input. For instance, setting a deployment's desired state to version `2.4.0` can be re-applied without creating a duplicate logical release, if the API and workflow are designed accordingly.

For actions that are not naturally idempotent, use request IDs, idempotency keys, or state tracking tables to detect already-processed requests. Never blindly retry operations like creating payments, sending notifications, or provisioning costly resources.

### 8.3. Persist Pipeline State and Checkpoints

The pipeline should record whether each step was requested, completed, pending, or failed. When a pipeline is interrupted or a runner restarts, saved state allows resuming from the right checkpoint and avoids repeating completed side effects.

A release record may capture:

- Release ID and start timestamp.
- Source commit, artifact digest, and environment-specific configuration.
- Status of each deployment and migration step.
- Replicas or traffic cohorts updated.
- Health check, smoke test, and monitoring gate results.
- Approving person or policy for the next step.
- Recovery actions executed and verification outcomes.

Checkpoints do not turn the workflow into an atomic transaction. They reveal where the system stands and provide evidence for the next orchestration decision.

### 8.4. Use Health Gates Before Expanding Scope

After a new instance group is created, wait for readiness and run required checks before shifting more traffic. After each rollout batch, the pipeline evaluates error rates, latency, resources, and business metrics.

A health gate should specify:

- Metrics to watch and the version scope to measure.
- Acceptable thresholds and evaluation window.
- Rules to advance, pause, or recover.
- Action to take when reliable telemetry cannot be collected.

Do not increase traffic merely because instances are `Running`. `Running` indicates the process started; readiness and business checks provide stronger evidence of serving capability.

### 8.5. Split Rollouts into Small Batches

Canaries and rolling updates bound the number of users or instances impacted when bugs appear. In multi-region systems, deploy to one region first, evaluate, and only then expand. This reduces blast radius and surfaces issues before the entire system is affected.

However, a small batch is meaningful only if test traffic and data represent real behavior. Teams must also watch rare yet critical flows like refunds, order cancellations, or retry handling.

### 8.6. Prepare Recovery Actions per Change Type

Not every failure demands a full rollback. Options include:

- Halting the rollout and keeping the stable instance group.
- Shifting traffic away from the new version.
- Toggling off a feature flag to disable a faulty capability.
- Restoring prior configuration.
- Shipping a forward fix while maintaining a compatible schema.
- Running a recovery migration or data reconciliation per runbook.

For side effects like payments, emails, or emitted messages, dedicated business mechanisms are needed such as idempotency, transaction cancellation, refunds, or compensating actions. These compensations are part of workflow design, not automatic rollback of a global transaction.

## 9. Sagas and Compensating Actions in Release Workflows

A saga organizes a distributed workflow into multiple local steps. Each step completes a change within its own scope; if a later step fails, the system executes corresponding compensating actions for preceding steps.

In a deployment workflow, one can think of:

| Step | Primary Action | Possible Compensating or Recovery Action |
|---|---|---|
| Prepare artifact | Publish new image | Mark artifact unused or revoke release permission per policy |
| Expand schema | Add compatible column | Keep expanded schema; remove later if safe once zero dependencies remain |
| Deploy canary | Create new instance group | Stop canary group and retain stable group |
| Shift traffic | Route partial requests to new version | Shift traffic back to stable group |
| Enable feature | Turn on feature flag | Turn off flag or switch feature to safe mode |

Not every step has a symmetric compensating action. Published artifacts can usually remain; expanded schemas can stay in place; transformed data may require forward-fix tasks rather than reversal. A sound saga defines realistic recovery actions for each step, including cases where the only safe option is halting and requiring manual handling.

A saga also does not guarantee overall workflow success by itself. It provides an orchestration and recovery model for partial failures. Teams still must monitor state, handle timeouts, avoid duplicate execution, and verify results after each compensating action.

## 10. Observing Release State Across the System

Because there is no single global commit, operators must combine signals across components to know where a release stands.

**Metrics** show error rates, latency, throughput, ready replicas, resource usage, queue depths, and business KPIs. Whenever possible, segment by release ID or version to compare the new group against the stable group.

**Logs** provide event detail such as migration starts, configuration updates, instance startups, connection failures, or recovery actions. Logs should include timestamps, service, version, and appropriate correlation IDs.

**Traces** follow a single request across multiple services. When a request fails during a rollout, traces reveal which version it hit, which dependencies it called, and where it timed out.

**Release records** tie commits, artifact digests, configurations, environments, rollout timestamps, gate results, and recovery actions together. This forms the basis for investigation and verifying that the expected state was truly achieved.

Signals must be evaluated together. An instance passing readiness while payment failure rates climb indicates the release has not met business objectives. A single CPU alert may not warrant halting a rollout if latency, errors, and critical indicators remain stable.

## 11. End-to-End Example: Staged Deployment of an Order Service

A team releases version `3.1.0` of the order service. The new version adds a shipping status and emits a new message to the inventory system. The service has three components: order API, message worker, and database.

**Preparation phase:** CI builds artifacts for the API and worker, records digests, runs tests, and publishes both images. The pipeline verifies artifacts can be pulled back cleanly.

**Data expansion phase:** migrations add the shipping status field and an auxiliary info table. Version `3.0.0` keeps working because new fields are optional and the old message format remains supported.

**Worker deployment phase:** worker `3.1.0` deploys first while remaining able to consume old-schema messages. The team monitors queues, throughput, retries, and dead-letter queues.

**API deployment phase:** a small `3.1.0` API group enters canary. Readiness passes, smoke tests pass, and traffic starts shifting incrementally. Old and new APIs write data concurrently during the transition.

**Failure detection phase:** metrics reveal a new message type is being processed repeatedly by workers. The pipeline halts traffic expansion. The team shifts API traffic back to the stable version, keeps the expanded schema, and pauses producers from emitting the new message. Messages already in the queue are handled through reconciliation and deduplication runbooks.

**Recovery phase:** the team fixes worker idempotency logic, builds a new artifact, and tests against captured messages. Once the canary passes thresholds, the rollout resumes. Only after all APIs and workers adopt the new schema and zero old consumers remain does the team plan to drop legacy compatibility in a separate release.

In this example, the API, worker, and database changed at different moments. The release remained safely manageable because each phase had explicit compatibility conditions, checkpoints, and recovery paths.

## 12. Common Misconceptions

| Statement | Accurate Understanding |
|---|---|
| Pipeline reporting success means the whole system switched versions at once | The pipeline must verify the state of each component and business flow |
| A running container can immediately receive traffic | Readiness and appropriate checks are required before admitting into the pool |
| Rolling back the image restores the system to pre-release state | Databases, messages, caches, and external side effects may have already changed |
| Blue-Green makes releases atomic | Route cutover may be fast, yet data, open connections, and dependencies retain separate states |
| Successful migration means a safe rollout | Old and new versions must still remain compatible during coexistence |
| Retrying a step is always safe | You must know whether the operation already executed and ensure idempotency or deduplication |
| A 5% canary always limits failures to 5% of users | A bug in a shared dependency or migration can affect the entire system |

## 13. Checklist for Designing a Partially Fault-Tolerant Release

Before releasing, teams can review:

- [ ] Changed components are listed: artifacts, workloads, configuration, databases, caches, queues, traffic, and external services.
- [ ] Dependency order and potential intermediate states are identified.
- [ ] Old and new versions remain compatible throughout the rollout window.
- [ ] Migrations follow an expand–migrate–contract plan with mid-flight stop handling.
- [ ] Retryable operations are designed to be idempotent or use request IDs to avoid duplicate processing.
- [ ] The pipeline persists state, checkpoints, and step-by-step results.
- [ ] Health gates check readiness, smoke tests, and business metrics before expanding traffic.
- [ ] Canaries or batched rollouts limit blast radius.
- [ ] Separate recovery plans exist for traffic, configuration, data, and external side effects.
- [ ] Cases requiring rollback, forward fix, compensating actions, or manual intervention are defined.
- [ ] Metrics, logs, traces, and release records correlate with the deployed version.
- [ ] After recovery or rollout completion, the team verifies the actual state of the entire business flow.

A reliable release does not rely on assuming every component changes simultaneously. It is designed so versions and transitional states can safely coexist, each step has clear completion criteria, and when one step fails, the team knows precisely which part of the system to halt, continue, or recover.
