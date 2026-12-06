# How Multiple Versions of a Service Coexist

In a live operating system, a "new version" rarely replaces the old version at the exact same instant. When releasing an update, the system typically keeps multiple versions of the same service running in parallel for a period of time. Part of the requests continues to be handled by the stable version, while the rest is gradually shifted to the new version. This organization minimizes disruption, limits the blast radius when errors occur, and makes it easier to fall back to the previous version.

This is a core part of the deployment lifecycle in **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Delivering an artifact to the target environment is only one step. The operations team also has to manage configuration, verify health, orchestrate traffic, observe the behavior of each version, and verify post-release outcomes. The multi-version coexistence model connects those tasks into a controlled workflow.

## 1. What Does "Multiple Versions" Mean?

A service is a logical capability provided by the system, such as an order management service. A service version is a specific release of the software implementing that capability, for example `orders-service:1.8.2` and `orders-service:1.9.0`.

When both versions run simultaneously, they can still serve the same service name, the same business domain, and even the same API address. The routing component decides which requests are sent to which version's process group.

It is important to distinguish four concepts commonly lumped together under the term "version":

| Concept | Meaning | Example |
|---|---|---|
| Application version | Release of source code and libraries | `1.9.0` |
| Instance/replica | A process or container running an artifact | 3 replicas of version `1.9.0` |
| API version | Contract used by clients to communicate | `/api/v1/orders`, `/api/v2/orders` |
| Data version | Structure or convention of stored/transmitted data | `OrderCreated v2` event schema |

One application version can have multiple replicas. Conversely, one service can simultaneously run multiple application versions, each with multiple replicas. API versions and data schema versions have their own lifecycles; they do not necessarily increment at the same time as the application version.

For example, while releasing `1.9.0`, the production environment might keep 8 replicas of `1.8.2` and launch 2 replicas of `1.9.0`. The gateway continues to expose a single shared service address, while sending only a small percentage of traffic to the new version. After verification passes, that percentage is gradually increased until the new version handles all traffic.

```mermaid
flowchart LR
    C[Client] --> G[Gateway / Load Balancer]
    G -->|90% traffic| V1[Instance group v1.8.2]
    G -->|10% traffic| V2[Instance group v1.9.0]
    V1 --> D[(Database)]
    V2 --> D
```

The diagram shows two version groups serving the same service. The 90/10 split is just an example; real systems can route by percentage, tenant, region, header, cookie, or another business rule.

## 2. Why Allow Versions to Coexist?

**Maintain availability.** If all old instances are stopped before new ones are started, users may experience a window with no serving instances. Overlapping two versions during the transition allows the system to keep accepting requests.

**Limit release risk.** A new change may contain bugs that only surface under real load or with a specific subset of data. Shifting a small fraction of traffic first helps uncover issues with a smaller blast radius.

**Keep a fallback path.** When the new version fails, the router can shift traffic back to the previous version if it is still running and compatible with current data. Keeping the old version around therefore creates a useful rollback window.

**Support diverse client groups.** Mobile apps, integration partners, and internal services do not always upgrade at the same time. A service may need to keep an old API available while newer clients start using the new API.

**Scoped rollouts.** Releases can be targeted first to a test environment, a geographic region, a tenant group, or internal users. Only when sufficient evidence is gathered is the scope expanded.

## 3. Components Enabling Concurrent Multi-Version Operation

A multi-version deployment model typically includes the following components:

1. **Immutable artifacts:** each release is packaged into an image, package, or artifact with a clear identifier. Both the human-readable tag and digest/checksum should be recorded to know the exact code running. The contents of a published tag should never be overwritten.
2. **Execution environments:** each version can run in a separate Deployment, process group, task set, or host group. Environment configuration must be provisioned specifically for that version.
3. **Service discovery:** provides the list of instances eligible to receive requests. Instances that are not yet ready or have been removed from service must not be treated as valid routing targets.
4. **Traffic orchestrator:** load balancer, ingress, API gateway, or service mesh that selects which version group receives each request.
5. **Observability:** logs, metrics, and traces must indicate which version handled each request. Looking only at aggregate service-wide metrics can mask errors isolated to the new version.
6. **Release workflow:** CI/CD pipeline that deploys artifacts, checks health, updates routing policies, monitors thresholds, and decides whether to proceed or roll back.

General flow:

```mermaid
flowchart TD
    A[Build and test artifact] --> B[Deploy new version group]
    B --> C[Readiness and smoke tests]
    C --> D{Checks passed?}
    D -->|No| E[Hold or remove new version, investigate]
    D -->|Yes| F[Shift a portion of traffic]
    F --> G[Monitor metrics, logs, traces]
    G --> H{Release thresholds met?}
    H -->|No| I[Roll back traffic to stable version]
    H -->|Yes| J[Gradually increase traffic share]
    J --> K[Shift all traffic and drain old version]
    K --> L[Post-release verification]
```

Deploying new instances and admitting those instances to receive traffic should be separately controllable actions. An instance may already be running while still prohibited from receiving traffic until it passes readiness checks and smoke tests.

## 4. Common Deployment Strategies

| Strategy | How Two Versions Coexist | Strengths | Things to Watch Out For |
|---|---|---|---|
| Rolling update | Replaces old instances in batches; during transition, both old and new instances exist | Easy to automate, minimal need to double all resources | Must ensure both versions are compatible while serving concurrently |
| Blue-green | Maintains two nearly complete environments; one serves while the other prepares the new version | Fast cutover, easy to shift traffic back to the old environment | More resource-intensive; data and background jobs still require compatibility |
| Canary release | Routes a small percentage of traffic to the new version and increases gradually | Limits blast radius, validates with real traffic | Requires per-version metrics and clear stop rules |
| Conditional traffic splitting | Selects version by tenant, header, cookie, region, or user group | Ideal for targeted testing and supporting multiple client cohorts | Complex routing rules can lead to unpredictable behavior |
| Shadow traffic | Duplicates requests to the new version for observation without returning its responses to clients | Tests load and behavior with near-real data | Must prevent side effects like writing data, sending emails, or double-charging |

### Rolling Update

In a rolling update, the system replaces a portion of old instances with new instances in batches. Because each batch only replaces a subset, two versions run concurrently at a given time. The orchestrator must keep enough ready instances to handle the current load.

For example: a service has 6 replicas. The orchestrator starts 2 new replicas, waits for them to become ready, and then terminates 2 old replicas. The process repeats until all replicas run the new version. During the transition, clients may receive responses from either version across consecutive requests; therefore, both versions must understand the same API and data contracts.

### Blue-Green Deployment

Blue is the currently serving environment; green is the environment where the new version is deployed. After validating green, the orchestrator switches traffic from blue to green. Blue is usually kept running for a period of time so traffic can be switched back if errors are discovered.

Traffic cutover may be fast, but that does not automatically make rollback safe. If green has written data in a structure that blue cannot read, switching traffic back to blue can worsen the outage. Data compatibility must be prepared before switching the serving environment.

### Canary Release

Canary routes a small slice of traffic to the new version. It might start at 1%, 5%, or 10%, depending on scale and risk level. After each observation window, the system compares error rates, latency, and business metrics between the new version and the stable version. If thresholds are met, the percentage is raised; if not, traffic is routed back to the stable version.

Percentages are only meaningful when the sample is representative. If 5% of traffic comes exclusively from a single client type or a special tenant, the results may not reflect the behavior of the broader user base.

### Shadow Traffic

With shadow traffic, live requests are mirrored to the new version. The new version processes the requests to measure performance or compare outputs, but its responses are discarded. Side effects must be controlled: the shadow version must not send real notifications, create real transactions, or overwrite production data. When side effects cannot be disabled, anonymized data or an equivalent staging environment should be used instead.

## 5. The Critical Requirement: Versions Must Be Compatible

Two versions running concurrently means they may read and write the same data, receive the same types of requests, or process the same messages over a period of time. Compatibility is therefore a design requirement of the release process.

### API Compatibility

During a rollout, the same client may be routed to the old version on one request and the new version on the next. Thus, API changes should favor compatible extensions:

- Add new response fields that old clients can ignore.
- Add optional request fields with sensible defaults.
- Preserve the meaning of existing fields and status codes.
- Do not rename or delete fields in the same release as the new version.
- Do not change units, time zones, rounding rules, or data interpretation without a migration plan.

If a breaking change is necessary, create a new API contract such as `/api/v2`, or use an explicit version negotiation mechanism. Maintain the old API while clients migrate, monitor usage, and only then schedule deprecation.

### Database Compatibility: Expand–Migrate–Contract

The database is often the hardest part to roll back. Application code can be swapped quickly, whereas written data cannot easily be reverted to a prior state.

A safe workflow typically consists of three phases:

1. **Expand:** extend the schema in a way that the old version still works. For example, add a new nullable column or a new table without dropping the old column.
2. **Migrate:** deploy code capable of reading both old and new structures; write data compatibly; backfill old data if needed; gradually switch read logic to the new structure.
3. **Contract:** only after all old instances have stopped and no old consumers remain, remove the unused column or structure.

For example, the `orders` table currently has a `delivery_date` column. The new version wants to use `delivery_window`. Do not drop `delivery_date` in the same release. You can add `delivery_window`, update the application to read the new data with a fallback to the old field, synchronize data during the transition period, and only drop the old field once confirmed that no version depends on it.

### Message and Event Compatibility

In asynchronous systems, producer and consumer versions may be deployed at different times. A new producer may emit messages that an old consumer does not yet understand; a new consumer may receive old messages still sitting in the queue.

Prefer extensible schemas, preserve the ability to read old messages, define clear rules for handling unknown fields, and validate schema compatibility before releasing. Consumers also need idempotency: if a message is redelivered or processed by multiple instances during the transition, business side effects must not be duplicated unintentionally.

### Configuration, Session, and Cache Compatibility

Old and new versions may read configuration concurrently during a rollout. New configuration keys should have safe defaults so the old version does not fail when encountering missing keys, and vice versa. Secrets need an appropriate rotation window if both versions share credentials.

If sessions are stored in local instance memory, a subsequent request routed to a different version will lose state. Store sessions in a shared store or design services to be stateless. Sticky sessions can help in some scenarios, but should not be used to mask an incompatible session protocol.

Caches also require rules for keys and value formats. Two versions writing different formats to the same key can corrupt data read by the other version. You can namespace keys by schema/version or roll out compatible transitions.

## 6. Traffic Orchestration and Instance Lifecycle

The router should only send requests to ready instances. Common states include:

- **Starting:** process is initializing, not yet receiving traffic.
- **Ready:** initialization complete, passed readiness checks, eligible to receive traffic.
- **Draining:** not accepting new requests while completing in-flight requests.
- **Stopped/Unhealthy:** no longer selected as a serving target.

A readiness check answers "can this instance serve requests right now?". A liveness check answers "is the process still alive or deadlocked?". These two checks serve different purposes. A process can be alive yet not ready because it is loading data or connecting to dependencies.

When retiring an old version, drain connections: stop sending new requests, let in-flight requests finish, handle long-lived connections like WebSockets according to policy, and only then stop the process. Terminating immediately can cause mid-flight errors for clients.

An illustrative routing configuration example:

```yaml
service: orders
routes:
  - release: "1.8.2"
    weight: 90
  - release: "1.9.0"
    weight: 10
policy:
  require_ready: true
  preserve_existing_connections: true
```

This is illustrative pseudocode YAML demonstrating traffic distribution; actual field names and syntax depend on the gateway, ingress, or service mesh in use. What matters is that the policy can be read, validated, updated, and reverted.

Random traffic splitting is not always appropriate. If a user session involves multiple stateful requests, the system must ensure related requests are handled consistently or that shared data is sufficiently compatible. Routing can be scoped by tenant or session, provided that the rule is clearly documented to avoid a user unexpectedly bouncing between versions.

## 7. Observing Each Version and Deciding to Proceed or Roll Back

When multiple versions run concurrently, aggregate service metrics are insufficient to evaluate the new version. The old version may still handle most traffic cleanly, making the overall error rate look normal while the new version fails on every request it receives.

Every log, metric, and trace should carry labels such as service, release/version, environment, region, and instance. At a minimum, monitor:

- Request success and error rates per version.
- Latency p50, p95, p99 per version.
- CPU, memory, connection counts, and queue depths.
- Connection errors to databases or dependent services.
- Timeout, retry, and circuit breaker rates.
- Business metrics such as orders created successfully, payments completed, or tasks processed on time.

Define rollout stop thresholds in advance. For example: if the new version's error rate exceeds an agreed threshold within an observation window, or if p95 latency rises beyond an acceptable margin compared to the stable version, the pipeline stops increasing traffic and triggers the rollback procedure. Threshold values must be based on the system's SLOs, baseline, and traffic profile; there is no universal number for all services.

Rollback should be treated as a verifiable operation:

1. Stop increasing traffic to the new version.
2. Shift traffic back to the stable version if it remains compatible with current data.
3. Confirm readiness and serving metrics have recovered.
4. Preserve logs, traces, routing configs, and artifacts from the release for investigation.
5. Decide whether to keep the new version isolated or remove it once evidence is preserved.

Code rollback does not equal data rollback. If the new version already executed a breaking migration or created irreversible side effects, simply switching traffic back may not restore the system. Therefore, a rollback plan must cover schemas, data, messages, configuration, and background tasks.

## 8. Example: Releasing a New Version of the Orders Service

Suppose `orders-service` is running version `1.8.2`. The development team prepares version `1.9.0`, which adds a `deliveryWindow` field to the order response.

A release workflow can proceed as follows:

**Step 1 — Package and identify the artifact.** CI builds the `orders-service:1.9.0` image, runs unit tests, integration tests, security scans, and records the digest. Deployment environments reference the exact digest to prevent a tag from pointing to different content.

**Step 2 — Verify compatibility.** The new version still returns legacy fields. The `deliveryWindow` field is added so old clients can ignore it. If data comes from a new schema, the migration is applied using an expand-first approach so `1.8.2` can still read and write.

**Step 3 — Deploy without opening traffic.** Create the `1.9.0` instance group, inject configuration and secrets, run startup/readiness checks, and execute smoke tests with safe data. If instances are not Ready, the gateway keeps them out of the pool.

**Step 4 — Canary.** Route 5% of eligible traffic to `1.9.0`, keeping 95% on `1.8.2`. Monitor errors, latency, resources, and order creation success rates per release. Inspect logs and traces of failed requests.

**Step 5 — Scale up.** If thresholds are met, increase the share in steps, such as 10%, 25%, 50%, and then 100%. Keep the old version ready during the defined observation window.

**Step 6 — Drain and finalize.** Once the new version handles all traffic, stop sending new requests to the old version, wait for in-flight requests to complete, and then terminate old instances. Remove old data structures only after confirming no remaining application, consumer, or background job needs them.

**Step 7 — Post-release verification.** Run client-perspective smoke tests, inspect dashboards, logs, traces, queues, and business metrics. Record the active release, verification outcomes, and the decision to close the rollback window.

If an elevated error rate is detected during the canary step, the system halts the rollout and shifts traffic back to `1.8.2`. Because the new version has not removed old fields or altered data incompatibly, the stable version can continue serving. This is the practical benefit of preparing compatibility before deployment.

## 9. Automating the Workflow in CI/CD

A good pipeline should represent deployment and traffic shifting as observable, repeatable, and auditable steps:

| Phase | Tasks | Gate to Proceed |
|---|---|---|
| Build | Create immutable artifact, attach release ID/digest | Build and quality checks pass |
| Pre-deploy | Validate config, secrets, schema, dependencies | No required configuration missing |
| Deploy | Start the new version | Instances created successfully |
| Verify | Readiness, smoke tests, connectivity checks | New version is ready |
| Shift traffic | Route a fraction of traffic | Routing policy verified via readback |
| Observe | Compare metrics and business KPIs | No stop threshold breached |
| Promote | Gradually increase or shift all traffic | Each step passes observation window |
| Drain | Remove old version from service | In-flight requests completed |
| Post-release | Smoke tests, dashboard checks, archive evidence | Post-release outcomes satisfactory |

The pipeline should record the artifact ID, before/after configuration, traffic split at each phase, health check outcomes, approving person or system, and final decision. This enables the operations team to answer: which version is running, where, receiving how much traffic, and why the rollout proceeded or stopped.

Routing changes should be reversible. Before applying a new policy, save the active configuration; after writing, read back the actual state from the gateway or control plane. A successful update command alone should not be treated as proof that traffic shifted properly.

## 10. Common Design Mistakes

- **Releasing two incompatible versions:** the new version removes fields or changes the schema while the old version still reads that data. The result can be intermittent errors depending on which instance serves the request.
- **Monitoring only aggregate metrics:** canary failures are masked by the large volume of requests still going to the stable version.
- **Rolling back after a breaking migration:** old code starts up but cannot understand newly written data.
- **Using mutable artifact tags:** the same tag runs different content across environments, making investigation and redeployment unreliable.
- **Not draining old instances:** in-flight requests are dropped, especially for long-lived connections or long-running tasks.
- **Not controlling shadow traffic side effects:** mirrored requests can create duplicate transactions or send duplicate notifications.
- **Keeping multiple versions indefinitely:** expands attack surface, resource costs, configuration overhead, and on-call complexity.
- **Lacking deprecation criteria for old APIs:** legacy clients keep relying on old contracts without the service team's awareness.

To avoid these pitfalls, every release should have an inventory of active versions, a compatibility policy, rollout thresholds, rollback criteria, and a retirement timeline for the old version. The coexistence window should be long enough for verification and client migration, yet have a clear end plan.

## 11. Checklist Before, During, and After Rollout

**Before release**

- [ ] Artifact has an immutable release ID and digest.
- [ ] Configuration, secrets, and access permissions have been verified.
- [ ] APIs, database schemas, and messages are compatible with the currently running version.
- [ ] Migrations follow expand–migrate–contract order and have a recovery plan.
- [ ] Health checks, smoke tests, and per-version dashboards are ready.
- [ ] Stop thresholds, canary percentages, and rollback procedures are defined.

**During release**

- [ ] New instances receive traffic only after becoming Ready.
- [ ] Traffic share is increased in controlled increments.
- [ ] Metrics, logs, traces, and business indicators are checked per release.
- [ ] When thresholds are breached, the pipeline halts traffic increases and executes the defined rollback.
- [ ] Old instances are drained before termination.

**After release**

- [ ] Client-perspective smoke tests pass.
- [ ] No abnormal errors in latency, error rate, dependencies, or business KPIs.
- [ ] Actual traffic reaches the intended version according to policy.
- [ ] Consumers, background jobs, and clients still using old contracts are inventoried.
- [ ] Readback evidence of version, configuration, and release results is recorded.
- [ ] Old schemas/APIs are removed only after confirming zero remaining dependencies.

## Conclusion

Coexistence of multiple versions is a normal state in a controlled deployment process. It allows systems to transition gradually between releases, validate new versions with live traffic, support asynchronous client upgrades, and preserve a rollback path as needed. To make this model safe, versions must be compatible across APIs, data, messages, and configuration; routers must select only healthy instances; observability must distinguish each release; and pipelines must have clear criteria to proceed, pause, or roll back.

A release is only truly complete when the new version is serving the intended traffic, post-release outcomes are verified, and the old version is retired on schedule without disrupting remaining dependencies.
