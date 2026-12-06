# Replacing the Entire Version with the Recreate Strategy

When releasing a new version, a simple deployment approach is to stop all instances of the running version first and only then create instances of the new version. This approach is called **Recreate deployment**. During the transition period, the application may have no instances ready to accept traffic. Only after the new version starts up and passes checks does the system bring the service back online.

Recreate is suitable for workloads that can tolerate downtime, internal applications with few users, or systems where two versions cannot run concurrently. In return, the team must proactively schedule downtime, prepare recovery, and verify data. Within DEVOPS_DEPLOYMENT_FUNDAMENTALS, understanding this strategy accurately helps select a version replacement method based on availability requirements and application compatibility.

## 1. How Does Recreate Work?

Recreate performs replacement in two main phases:

1. **Stop the current version:** stop sending new requests to old instances, drain in-flight work, then terminate and remove all instances belonging to the old version.
2. **Create the new version:** initialize new instances from the selected artifact and configuration, wait for the application to complete startup and pass readiness, then allow it to receive traffic.

The core point is that old and new instance groups do not serve simultaneously during replacement. As a result, Recreate avoids having two application versions running and accessing data at the same time during the rollout. However, that alone does not guarantee that data migrations or API changes can be rolled back safely.

```mermaid
flowchart TD
    A[Old version currently serving] --> B[Notify and drain traffic]
    B --> C[Stop and delete all old instances]
    C --> D[Service disruption window]
    D --> E[Create new version instances]
    E --> F[Startup and readiness checks]
    F --> G{New version ready?}
    G -- Yes --> H[Reopen traffic and verify]
    G -- No --> I[Investigate or restore old version]
```

In the interim period when old instances have stopped and new instances are not yet ready, the service endpoint may have no healthy backends. Users may receive errors, timeouts, or a maintenance notice depending on how the system handles it.

## 2. Detailed Deployment Sequence

A controlled Recreate deployment should include the following steps:

**Release preparation:** identify the artifact and digest, target configuration, data changes, maintenance window, owner, and verification criteria. Pre-check capacity, permissions, secrets, dependencies, and artifact downloadability.

**Notify and block new work:** if the service has a user interface, enable maintenance mode or display an appropriate notice. For APIs, return agreed status codes and retry guidance per contract. Stop schedulers or consumers so no new work is generated during replacement.

**Drain and stop the old version:** switch readiness to not ready, remove endpoints from the load balancer, wait for in-flight requests and jobs to complete within a time limit, then close connections and terminate processes. Handle sessions, WebSockets, transactions, and message queues according to application policy.

**Replace the version:** after confirming old instances have stopped, create all new replicas from the selected artifact. Load environment-specific configuration and secrets; verify resources are created with the right count and version.

**Wait for startup and readiness:** monitor startup duration, database and dependency connections, health checks, and logs. Do not route traffic to an instance merely because the process has started.

**Reopen traffic and verify:** add new endpoints to the pool, disable maintenance mode if applicable, run smoke tests, and monitor metrics, logs, traces, and business indicators. Mark the release complete only when defined criteria are met.

## 3. Characteristics and Trade-offs of Recreate

| Aspect | Recreate Characteristics |
|---|---|
| Disruption duration | Incurs downtime while no version is ready |
| Concurrent versions | Does not intentionally run old and new instances together |
| Rollout complexity | Replacement workflow is relatively simple |
| Temporary capacity demand | Generally needs no surge for parallel instance groups; still needs enough capacity for the new group and base platform |
| Failure visibility | Startup failures of the new version can keep the service down until fixed or recovered |
| Rollback | Requires redeploying the old artifact; still depends on data and configuration compatibility |
| Suitable scope | Workloads accepting downtime or unable to run two versions at the same time |

The main advantage is avoiding an overlap period where two versions operate concurrently. This can be useful when old and new versions share an exclusive resource, enforce a single-process limit, or are incompatible when run side by side. The workflow is also easy to model because only one version group is instantiated at a time.

The biggest trade-off is availability. Even if stopping the old version is fast, the new version still needs time to provision resources, pull images, initialize runtime, connect to dependencies, and pass readiness. If startup takes long or fails, downtime extends accordingly.

## 4. When Should You Choose Recreate?

Recreate can be a reasonable option in these scenarios:

- **Downtime is acceptable:** internal apps, admin tools, or services used only during specific hours can have a maintenance window.
- **Two versions cannot run concurrently:** applications using exclusive resources, hardware devices, or locking mechanisms that do not support multiple instances.
- **Changes require stopping the entire workload:** certain runtime or deployment-structure changes require a full stop before restarting.
- **Simple environments or constrained resources:** insufficient capacity to keep both old and new versions running simultaneously.
- **Services with discrete operating schedules:** batch tasks or shift-based systems that can stop between processing cycles and restart on schedule.

Recreate is generally unsuitable for user-facing services requiring continuous availability, transaction APIs without a maintenance option, or workloads where every minute of downtime significantly impacts the business. In such cases, the team should consider strategies that keep the old version serving until the new version is ready—such as rolling, blue-green, or canary—if the application and data support it.

## 5. Managing Downtime and User Experience

Recreate downtime is not just the execution time of the replacement command. Total disruption can be broken down into:

- Time to notify, block new requests, and drain.
- Time to stop and release old instances.
- Time to provision resources and pull the new artifact.
- Time for startup, loading configuration, and connecting dependencies.
- Time waiting for readiness, smoke tests, and business verification.
- Recovery time if the new version fails to meet criteria.

Teams should measure these intervals in a production-like environment rather than estimating solely from deploy command runtime. Choose low-traffic windows, notify ahead of time, enable a maintenance page, or provide a status endpoint so clients know the service is under maintenance.

For APIs, define how clients should handle requests during the outage. If returning temporary errors, responses should indicate whether clients can retry and how long to wait. Aggressive retrying should be discouraged because it can trigger a traffic spike as soon as the service reopens. Use exponential backoff, jitter, and idempotency keys for appropriate write operations.

## 6. Capacity and Resources When Using Recreate

Recreate generally avoids keeping all old and new replicas running simultaneously, but that does not eliminate capacity planning. After the old version stops, the new version still must be allocated enough CPU, memory, storage, network, and quota to start up fully.

Factors to check:

- Cluster has enough resources to schedule all new replicas with the desired configuration.
- Image registry and network can serve artifact pulls within the expected timeframe.
- Databases, caches, queues, and dependencies can withstand all new instances connecting nearly simultaneously.
- Cache warm-up, migrations, or initialization tasks do not generate load exceeding system capacity.
- Sufficient system resources and headroom exist for the application to reach readiness.
- If rollback is needed, the environment still has capacity to run the old version again.

A common risk is a **connection storm**: once all new instances start up, they all open connection pools to the database or broker simultaneously. Without concurrency limits, startup jitter, or retry/backoff mechanisms, dependencies can become overloaded right as the new version starts running.

## 7. Data and Migrations in Recreate

Because the old version stops before the new version starts, Recreate reduces the risk of two versions writing data under different conventions during the rollout. However, migrations still need to be managed independently.

Before deploying, determine whether migrations run before or after stopping the application. If a migration requires exclusive data access, stop writers first and run the migration under controlled procedures. If a migration takes a long time, announce the maintenance duration and check resumability if interrupted.

Questions to answer:

- Is a backup or snapshot required before the migration?
- Can the migration be rerun safely?
- If the migration fails midway, what state is the data in?
- Is the new version compatible with the post-migration data?
- If reverting to the old version is necessary, are the schema and data still compatible?
- Can we roll forward to fix an issue without restoring all data?

Do not assume rolling back the artifact will undo a migration. If a migration drops columns, alters formats, or performs irreversible data transformations, the old version may fail to run even if the old artifact is still available. A data recovery or roll-forward plan must be in place before starting.

## 8. Rollback When the New Version Fails to Start

In Recreate, once old instances have been stopped and removed, rollback is essentially another Recreate deployment: stop or delete the new instances, recreate instances from the old artifact, load compatible configuration, and wait for readiness.

A recovery procedure can include:

1. Halt the rollout and keep maintenance mode active if the service cannot serve safely.
2. Collect logs, events, and migration status to determine whether the error affected data.
3. Decide whether to roll back the artifact or roll forward with a fix based on data state.
4. If rollback is permitted, verify the old artifact, configuration, secret references, and dependencies are still available.
5. Recreate the old version and wait for startup/readiness.
6. Run smoke tests, verify data, and reopen traffic.
7. Record the root cause, downtime duration, and follow-up actions.

For fast rollback, retain old artifacts, manifests, metadata, required configuration, and recovery instructions. Test this procedure periodically; an artifact sitting in a registry without compatible configuration or downloadability is not a reliable rollback plan.

## 9. Example: Updating an Internal Admin Application

Suppose an internal admin application is used only during business hours and can tolerate a 10-minute evening maintenance window. The application runs a single instance and holds sessions in memory. Version `2.1.0` needs to be replaced with `2.2.0`; both versions cannot share a local state file because its format changed.

The team chooses Recreate because short downtime is acceptable and running two instances is unnecessary. Before the maintenance window, the team verifies the `2.2.0` artifact, configuration, local state file backup, and recovery capability. At deployment time, the gateway displays a maintenance notice, the old instance stops accepting requests, active sessions are closed with notice, and the process exits cleanly.

Next, the pipeline replaces the artifact, updates configuration, and starts the new instance. The application validates the state file format, connects to the database, and passes readiness. The team runs smoke tests for login and lookup flows, confirms error-free logs, and reopens traffic.

If the new version fails to read the state file or fails readiness within the defined deadline, the team keeps maintenance mode active and evaluates rollback. If the state file was already converted incompatibly, restoring the old artifact must accompany restoring the corresponding data backup. This example shows that the downtime window must include verification and recovery time.

## 10. Common Mistakes When Using Recreate

**Stopping the old version before verifying the new artifact:** if the image does not exist or is runtime-incompatible, the service immediately loses availability. Complete preflight checks before stopping instances.

**Not draining requests and jobs:** in-flight operations are interrupted, messages may be processed repeatedly, or transactions may be left in an ambiguous state. Implement graceful shutdown and retry/idempotency policies.

**Opening traffic as soon as the process starts:** the application has not finished loading configuration or connecting to dependencies. Advertise readiness only when serving conditions are met.

**Ignoring startup time:** actual downtime runs longer than expected due to image pulls, warm-up, or migrations. Measure it and set deadlines with buffer.

**Not preparing rollback:** old artifacts were deleted, configuration changed, or schemas are no longer compatible. Retain complete release metadata and test recovery.

**Unplanned migration recovery:** old code is rolled back while data has already changed irreversibly. Assess compatibility and prepare backups/roll-forward before deploying.

**Simultaneous retries when reopening the service:** many clients or instances reconnect at once, causing a connection storm. Use backoff, jitter, and concurrency limits.

## 11. Observability and Completion Criteria

Throughout Recreate, monitor both outage duration and application state:

- Timestamps when maintenance starts, draining begins, old instances stop, and new instances become ready.
- Count of rejected, timed-out, or retried requests during the maintenance window.
- Count of remaining old instances and newly created instances.
- Startup time, readiness status, and dependency connections.
- Migration status, processed record counts, and any data errors.
- CPU, memory, disk, network, and connection counts during startup.
- Smoke test results and business metrics after reopening traffic.

A deployment should only be marked complete when the new version matches the expected artifact, has full replica count, passes readiness, critical business flows work, data is consistent, and operational metrics are within acceptable thresholds. Otherwise, keep the service in a protected state and execute the chosen recovery plan.

## 12. Checklist Before Choosing Recreate

Before using this strategy, confirm:

- [ ] Downtime is approved by the business and scheduled in an appropriate window.
- [ ] Users or dependent systems are notified of the disruption window.
- [ ] New artifact, digest, configuration, and secrets have passed preflight checks.
- [ ] Procedures exist to drain requests, long-lived connections, and running jobs.
- [ ] Dependent services and databases are ready for the restart process.
- [ ] Capacity is sufficient to create all new replicas while retaining the option to run the old version again.
- [ ] Migrations have backups, compatibility checks, and a mid-failure plan.
- [ ] Readiness checks and smoke tests clearly define criteria to reopen traffic.
- [ ] Old artifacts and corresponding configurations are retained during the rollback window.
- [ ] Owner, deadline, stop criteria, and recovery procedure are established.
- [ ] Metrics and logs are sufficient to measure downtime, startup, and post-release outcomes.

Recreate is a clear and straightforward version replacement strategy: stop the entire old version before creating the new one. It fits when downtime is acceptable or when two versions cannot run concurrently. When the team thoroughly prepares artifacts, data, capacity, graceful shutdown, readiness, and rollback, disruption duration can be predicted and well controlled.
