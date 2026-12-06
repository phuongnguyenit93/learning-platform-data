# Running Two Environments with the Blue-Green Strategy

A release can interrupt application availability while replacing processes, updating configuration, or starting a new version. If a defect is discovered after switching over, reverting to the previous version can take extra time and disrupt users. The **blue-green deployment** strategy mitigates this risk by maintaining two independently servable environments: one currently receiving traffic and one prepared for the next release.

Within **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, blue-green organizes rollouts around preparing the new environment before shifting traffic. The deployment team can verify green while blue continues serving, then shift traffic in a coordinated operation. If the new release has issues, traffic can be routed back to blue as long as data and dependencies remain compatible.

Blue-green does not automatically guarantee safe rollback. Switching traffic may be fast, but database changes, messages, sessions, caches, or business side effects can make reverting to the old version unsafe. Therefore, both environments, the data layer, and the switchover procedure must be designed as a unified system.

## 1. What Is Blue-Green Deployment?

Blue-green deployment maintains two deployment environments with equivalent configuration:

- **Blue:** the environment currently serving users.
- **Green:** the environment prepared for the new version or configuration.

Initially, blue receives all production traffic while green receives no user traffic. The deployment team installs the new artifact onto green, configures dependencies, checks health, and runs smoke tests. Once green meets criteria, the router shifts traffic from blue to green.

After cutover, green becomes the active environment. Blue can be retained for a period to support rollback, and then updated to become the standby environment for the next release.

~~~mermaid
flowchart TD
    U[Users] --> R[Load balancer / Router]
    R -->|100% traffic before cutover| B[Blue: current version]
    R -.->|Not yet receiving production traffic| G[Green: new version]
    B --> D[(Database and dependencies)]
    G --> D
    T[Deployment pipeline] -->|Deploy and verify| G
    T -->|Cutover after passing gates| R
~~~

Both environments often connect to shared dependencies such as a database, message broker, or object storage. This avoids duplicating all data, but makes compatibility between old and new versions a critical requirement.

### Core Characteristics

1. Both environments can run concurrently during the transition phase.
2. Green is prepared and verified before receiving production traffic.
3. Traffic is shifted through a control point such as a load balancer, gateway, service mesh, or router.
4. Blue is kept for a defined rollback window.
5. Once release stability is confirmed, the old environment can be updated or retired.

Blue-green usually shifts most or all traffic at once. Shifting in small increasing percentages resembles canary or progressive delivery, though the two strategies can be combined.

## 2. Required Components

A blue-green deployment requires more than two compute clusters. The team must clearly define which components control traffic and which resources the two environments share or isolate.

| Component | Role in Blue-Green |
|---|---|
| Blue environment | Currently serving version and initial rollback target |
| Green environment | New version deployed and verified before cutover |
| Traffic router | Routes requests to blue or green |
| Artifact registry | Stores immutable artifacts deployed to green |
| Configuration source | Supplies environment-specific configuration |
| Secret manager/identity | Supplies appropriate permissions and credentials |
| Database/storage | Stores business state and data |
| Observability | Tracks health, latency, error rate, and business metrics |
| Deployment pipeline | Orchestrates deploy, verify, cutover, and rollback |

### Do Both Environments Need to Be Identical?

Blue and green must match on factors affecting behavior: runtime, network policies, ingress, identity, resource configuration, health checks, telemetry, and key dependency versions. Intentional differences such as replica counts, endpoints, or secrets must be declared and verified.

If green has smaller capacity or lacks a production dependency, passing smoke tests does not prove green can handle real load. Capacity and failure modes must be verified prior to cutover.

### Do Both Environments Need Separate Databases?

There is no single answer:

- **Shared database:** reduces replication cost and avoids data sync, but requires schemas to be compatible across old and new versions.
- **Separate databases per environment:** increases isolation, but requires data replication or synchronization and a clear cutover plan.
- **Database with dedicated replication or migration:** suits major data-layer changes, but requires managing replication lag, consistency, and cutover points.

For business applications, blue and green commonly share the production database if releases are backward and forward compatible. If the new version requires an incompatible schema, migrations must be split into stages or use a dedicated data cutover workflow.

## 3. Lifecycle of a Blue-Green Deployment

A typical workflow includes:

1. **Identify the release:** lock in artifact digest, configuration, schema, and release target.
2. **Prepare green:** provision or update green resources, networking, identity, secrets, and dependencies.
3. **Deploy:** install the new artifact into green without altering production traffic.
4. **Startup and warm-up:** load configuration, open connections, warm caches, and wait for readiness.
5. **Verify:** run health checks, smoke tests, contract tests, and business checks.
6. **Rehearse cutover:** confirm the router can shift traffic and shift it back.
7. **Cutover:** switch production traffic to green.
8. **Observe:** monitor technical and business signals during the verification window.
9. **Rollback or accept:** switch back to blue if error thresholds are breached; otherwise accept the release.
10. **Retire/refresh:** retain or reclaim blue per policy; prepare it for the next release.

~~~mermaid
flowchart TD
    A[Blue currently receiving traffic] --> B[Prepare Green]
    B --> C[Deploy new artifact]
    C --> D[Warm-up and readiness]
    D --> E[Smoke tests and release verification]
    E --> F{Green passes gates?}
    F -->|No| G[Keep Blue serving, fix Green]
    G --> C
    F -->|Yes| H[Cutover traffic to Green]
    H --> I[Monitor SLOs and business metrics]
    I --> J{Errors exceed threshold?}
    J -->|Yes, rollback still safe| K[Switch traffic back to Blue]
    J -->|No| L[Accept release]
    K --> M[Investigate and recover]
    L --> N[Keep Blue during rollback window]
    N --> O[Retire or refresh Blue]
~~~

Each step needs success criteria and timeouts. The pipeline should not shift traffic merely because a deploy command returned zero; green must actually be ready and pass defined checks.

## 4. Preparing the Green Environment

Green must be prepared as a complete production environment. Simply creating new containers or Pods is not enough.

### Infrastructure and Configuration

- Provision required compute, network, storage, and routing.
- Assign identity and permissions following least privilege.
- Fetch environment- and release-appropriate configuration.
- Inject secrets via a secret manager or workload identity.
- Verify DNS, TLS, certificates, and policies.
- Configure logs, metrics, traces, and release-tagged dashboards.

### Artifacts

Deploy the exact verified artifact. Build once, tag with an immutable digest, and promote that same digest through pre-production to production green. Do not rebuild images at the green stage, as a rebuilt artifact may contain different dependencies or contents than what was tested.

The release record should capture:

- Commit/source revision.
- Artifact digest and provenance.
- Config revision.
- Database schema version.
- Feature flag state.
- Environment and region.
- Deployment timestamp and verification results.

### Capacity

While blue and green coexist, infrastructure may require nearly double the compute capacity or part of dependency capacity. Account for:

- CPU and memory for both environments.
- Database connection pools for blue and green.
- Cache capacity and warm-up load.
- Node capacity, quotas, and placement.
- Storage, IOPS, and network throughput.
- Sidecars, agents, and rollout overhead.

If the database can handle only one environment's connections, green may start up fine yet fail to run concurrently with blue. Size capacity prior to deployment, or adjust pools and concurrency in a controlled manner.

## 5. Verifying Green Before Cutover

Green should be tested through an internal endpoint or route so it receives no production traffic before the switchover time.

Common gates include:

### Startup and Readiness

- Required configuration is loaded and validated.
- Essential dependencies are reachable.
- Required connection pools and workers are initialized.
- Mandatory caches/indexes/models are warmed up or have valid fallbacks.
- Readiness probes pass and instances are marked available.

### Smoke Tests

Smoke tests should traverse a path similar to real clients while using authorized test data and accounts. Examples:

- Call health endpoints and key APIs.
- Read test data.
- Execute a sandboxed or side-effect-free business flow.
- Verify authorization and TLS.
- Verify connections to database, cache, and broker.

### Release Verification

Check additionally:

- Correct artifact digest and config revision.
- Schema and message contract compatibility.
- No incomplete migrations.
- No anomalies in green's baseline metrics.
- Logs and traces properly attribute the release.
- Green has enough capacity for expected load.
- Router can reach green and switch as planned.

Do not rely on a single trivial check to declare green ready. Health checks confirm instances can serve; smoke tests validate a few flows; load/performance tests and canary steps further confirm behavior under load.

## 6. Cutover: Shifting Traffic from Blue to Green

Cutover is the moment the production traffic target changes. The mechanism depends on architecture:

- **Load balancer target group:** swap the active backend target.
- **Ingress/Gateway:** update routes or backend services.
- **Service mesh:** change destination cluster or routing rules.
- **Reverse proxy:** switch upstream targets.
- **DNS:** update records to point to the new endpoint.
- **Platform slot:** swap the active slot between two deployment slots.

Prefer mechanisms with well-understood propagation times, connection behavior, and rollback characteristics.

### Cutover via Load Balancer

With a load balancer, blue and green can be registered as two target groups. Before cutover, the listener sends traffic to blue. Once green passes gates, the pipeline updates the listener or weights to shift to green.

The advantage is centralizing the change in one place without modifying clients. However, check propagation delay, connection draining, sticky sessions, health checks, and how blue targets are kept ready.

### Cutover via DNS

DNS can point a hostname to the blue or green endpoint. However, clients and resolvers may cache records per TTL, and long-lived connections may stay attached to the old endpoint after DNS updates.

Thus, DNS cutover is rarely instantaneous. Lower TTLs ahead of time where appropriate, keep blue running long enough, and verify clients have actually shifted. Do not assume all users switch endpoints right after updating a record.

### Controlled Cutover

A cutover sequence should:

1. Confirm green is still Ready immediately before switching.
2. Confirm database and dependencies have no breaking changes.
3. Record router state and traffic baseline.
4. Update routing via the chosen mechanism.
5. Wait for propagation and connection draining.
6. Run smoke tests through the production endpoint.
7. Confirm new requests land on green.
8. Monitor errors, latency, and business metrics.
9. Retain blue during the rollback window.

If the router supports weighted routing, you can shift a small percentage first before moving all traffic to green. This combines blue-green with canary/progressive delivery, helping catch problems prior to full cutover.

## 7. Rolling Back from Green to Blue

A key benefit of blue-green is keeping the previous version ready. When green causes failures after cutover, the team can route traffic back to blue.

Traffic rollback is usually simpler than rolling back an entire system, but it is only safe if blue can handle the current data state.

### Rollback Prerequisites

Determine before release:

- Is blue still running with enough capacity to take traffic back?
- Is blue compatible with the current database schema?
- Can blue understand new messages or events?
- Are sessions and tokens compatible between versions?
- Did green create data or side effects that blue cannot handle?
- Are migrations reversible, or is a forward fix needed?
- Does blue still have valid secrets, certificates, and access permissions?

If green wrote data in a new format that blue cannot parse, switching traffic back to blue can worsen the outage. Rollback plans must include data compatibility, not just the routing command.

### Rollback Window

Keep blue for a defined period after cutover. This window must be long enough to observe business flows, batch jobs, and periodic tasks that may not run immediately. Once the window ends, if the release is stable and fast rollback is no longer required, blue can be retired or refreshed.

Do not delete blue immediately after a successful traffic switch. Conversely, do not keep it indefinitely without purpose, as idle environments incur cost, security exposure, and configuration drift.

### Rollback Procedure

1. Trigger defined rollback criteria, such as error rate or business failures exceeding thresholds.
2. Verify blue is still Ready and able to take load.
3. Switch routing back to blue.
4. Wait for propagation and drain connections from green.
5. Run smoke tests through the production endpoint.
6. Confirm user metrics recover.
7. Retain green to collect logs and investigate if safe.
8. Handle data or side effects created by green before retrying.

## 8. Database Migrations and Data Compatibility

The database is one of the hardest parts of blue-green. Both versions run during a transition period, so the schema must be compatible with both old and new versions.

### Expand–Migrate–Contract

A common pattern splits schema changes into three phases:

1. **Expand:** add new columns/tables/indexes in a way that keeps the old version working.
2. **Migrate:** deploy code able to read/write both old and new structures; backfill data; transition logic gradually.
3. **Contract:** drop old structures only after no version or consumer uses them anymore.

For example, green wants to replace `customer_name` with `first_name` and `last_name`. You can add the two new columns, backfill from the old column, deploy code compatible with both forms, gradually switch writes/reads, and drop the old column only after the rollback window.

### Avoiding Rollback-Breaking Migrations

A migration that drops a column or alters a data type right before cutover can break blue. Migrations should be designed to be backward and forward compatible while both versions coexist.

Check:

- Does the migration lock tables or cause downtime?
- Does backfilling overload the database?
- Can it be rerun safely?
- Do concurrent writes from blue and green conflict?
- Does rollback require reversing data changes?
- Is there a point of no return once data is transformed?

Not every migration can be rolled back with a down-migration. For lossy data transformations, a forward fix or restoring from backup may be the only option.

## 9. Sessions, Caches, and Shared State

Two environments running concurrently must handle runtime and user state.

### Sessions

If sessions live only in blue's memory, switching traffic to green may log users out or lose their state. Ways to handle this:

- Store sessions in a shared store like Redis or a database.
- Use stateless tokens with compatible lifetimes and signing keys.
- Sync sessions before cutover if supported by the platform.
- Maintain sticky sessions during transition if appropriate, though do not treat it as a universal state solution.

Verify session format versions, encryption keys, cookie names, token claims, and expiration handling. Blue and green must understand sessions created by each other during the rollback window.

### Caches

Environment-local caches can differ. Green needs warm-up before cutover if cache misses could overload the database. Shared caches need versioned namespaces or compatible formats so old and new code do not overwrite entries with conflicting structures.

### Files and Object Storage

If both environments write files, standardize object keys, versions, and ownership. Avoid letting green overwrite files blue is still serving or use incompatible file formats. If file migration is needed, define sync, checksums, and cutover timing.

## 10. Background Workers, Schedulers, and Message Brokers

Web traffic is not the only thing switching over. Workers and schedulers may also run in both blue and green.

If both environments consume the same queue, consumer count doubles and can alter throughput, ordering, or side effects. If both schedulers trigger a periodic job, work can run twice.

Choose explicitly:

- Green runs only web/API during verification while workers do not consume.
- Green workers register as paused until cutover.
- Blue stops picking up new tasks, drains in-flight work, and then green takes over.
- Use shared consumer groups with proper rebalancing and idempotency.
- Equip schedulers with leader election, distributed locks, or unique execution IDs.

Message schemas must be compatible between versions during the transition. If green emits messages blue cannot read, rollback can fail even after shifting traffic back. Use versioned topics/queues or backward-compatible schema evolution.

## 11. Security and Access Permissions Across Both Environments

Green needs sufficient permissions to serve, but should not arbitrarily share blue's credentials or broad admin permissions.

Points to check:

- Separate or tightly scoped workload identities and service accounts.
- Environment-specific secret references.
- Least-privilege database roles compatible with migrations.
- Valid certificates, hostnames, and TLS policies.
- Network policies permitting green to reach required dependencies.
- Audit logs recording deploys, config changes, and cutovers.
- Traffic-control permissions restricted to authorized pipelines/roles.

If blue and green share a secret, plan rotation and revocation so the other environment does not lose service capability. During the rollback window, old credentials may need to remain valid for both versions.

## 12. Post-Cutover Observability

Immediately after cutover, monitor signals by release and environment. Do not merely check whether Pods or instances are Healthy.

### Technical Signals

- Request rate and actual traffic share reaching green.
- HTTP/gRPC error rates and timeouts.
- p50, p95, and p99 latencies.
- CPU, memory, throttling, and restarts.
- Connection pool waits, database latency, and lock waits.
- Cache hit ratio and evictions.
- Queue lag, retries, and dead-letter queues.
- Network errors, TLS handshakes, and gateway 5xx responses.

### Business Signals

- Order creation / payment success rate.
- Unexpectedly rejected transactions.
- Job completion rate and processing time.
- Duplicate or missing records.
- Webhook/message processing rate.
- Impact on users and integrated systems.

### Accept or Rollback Criteria

Thresholds must be defined prior to release. For example, if error rate exceeds a threshold over a continuous window, p95 latency spikes sharply, or business metrics drop, the pipeline halts the rollout and triggers rollback.

Avoid rolling back on a brief unverified spike, yet do not wait too long when signs of data loss or irreversible side effects appear. For severe incidents, prioritize restoring service and preserving data.

## 13. Automating Blue-Green in CI/CD

Pipelines should manage blue/green as two slots with explicit state. Active state should be read from the traffic router or release metadata, not assumed from fixed color names.

A reference pipeline:

| Stage | Tasks | Completion Criteria |
|---|---|---|
| Build | Build, test, scan, and sign artifact | Artifact digest recorded |
| Prepare | Identify inactive slot, provision capacity and config | Target environment ready |
| Deploy | Install artifact into inactive slot | Workload deployed |
| Warm-up | Warm caches, connections, and required data | Warm-up complete |
| Verify | Health, smoke, contract, and integration tests | Gates passed |
| Pre-cutover | Check schema, sessions, workers, and router | Valid rollback/cutover plan |
| Cutover | Switch traffic | Router confirms new state |
| Observe | Monitor SLOs and business metrics | Observation window passed |
| Accept | Record active release | Release accepted |
| Retain/Retire | Hold old slot, then refresh/reclaim | Rollback window expired |

Pipelines need locking or concurrency control so two releases cannot alter the active slot simultaneously. If two pipelines both read blue as active and deploy to green, the second cutover can overwrite the first's decision.

### Idempotency and Pipeline State

Prepare/deploy/verify steps should be safely rerunnable. Cutover should log release ID and before/after state. If the pipeline loses connection right after the router switched traffic, a retry must read actual state before executing cutover again.

Store:

- Before and after active slot.
- Artifact digest and config revision.
- Database schema version.
- Cutover timestamp.
- Approving person or pipeline.
- Smoke test results and observation window.
- Rollback decision and rationale, if any.

## 14. Example: Deploying orders-api with Blue-Green

Suppose `orders-api` runs on Kubernetes, sits behind a gateway, and uses PostgreSQL, Redis, and a message broker.

**Before release:** blue is running version 2.3.0 and receiving all traffic. The pipeline builds version 2.4.0 once, records its image digest, and runs pre-production tests.

**Preparing green:** the pipeline deploys 2.4.0 into the green namespace or workload group, supplying production config, secret references, and workload identity. Green runs three replicas and receives no production traffic from the gateway. The database remains shared.

**Compatibility check:** the migration only adds a new column and retains the old one. Both 2.3.0 and 2.4.0 work with the expanded schema. Green passes readiness, runs read/write smoke tests on authorized test data, and verifies message contracts.

**Warm-up:** green initializes bounded connection pools, preloads priority cache keys, and runs sample pricing requests. The pipeline confirms readiness and capacity.

**Cutover:** the gateway switches the active backend from blue to green. The pipeline waits for propagation, executes smoke tests via the production hostname, and monitors order creation rate, p95 latency, database connections, and queue lag.

**Hypothetical rollback:** if green pushes failed order rates above threshold, the pipeline checks that blue is still Ready and the schema remains compatible, then switches the gateway back to blue. Green is retained for investigation. Because the migration only expanded the schema without dropping old fields, blue keeps operating.

**Accept:** if green stays stable throughout the rollback window, the release is accepted. The team continues data migration and drops the old column only in a later release after confirming 2.3.0 code is no longer in use.

This example illustrates that traffic cutover and data changes must be decoupled. Application versions can switch rapidly, while schema contraction should occur after rollback no longer depends on the old version.

## 15. Advantages, Costs, and Limitations

| Aspect | Benefit | Cost or Limitation |
|---|---|---|
| Downtime | Fast cutover once green is ready | Router and connection propagation still take time |
| Rollback | Can shift traffic back to old environment | Safe only if data and dependencies remain compatible |
| Testing | Green is verified before serving | Smoke tests do not fully replicate real traffic |
| Isolation | Two separate slots aid release control | Shared dependencies still create coupling |
| Capacity | Can be fully prepared prior to cutover | Requires resources for two concurrent environments |
| Operations | Clear switchover workflow | Requires managing active slot, config, and pipeline concurrency |
| Data migration | Time to verify compatibility | Breaking migrations make rollback difficult |
| Session/state | New environment can be prepared first | Local sessions and stateful workloads require dedicated strategies |

### When Is It Suitable?

Blue-green is typically appropriate when:

- Release disruption must be minimized.
- Two environments or slots can be maintained in parallel.
- Traffic can be shifted via a centralized router.
- The application is stateless or state is stored externally in shared stores.
- Database and message schemas remain compatible during the transition.
- Fast rollback to the previous version is required.

### When to Reconsider?

- Infrastructure is too expensive to run two environments simultaneously.
- Stateful workloads are difficult to duplicate or switch over.
- Migrations cannot maintain compatibility with the old version.
- Clients hold long-lived connections that are hard to reroute.
- Dependencies lack capacity for two environments.
- Background jobs or schedulers have hard-to-coordinate side effects.
- Traffic routing is distributed without a reliable cutover point.

Blue-green can be applied to a single service or subsystem. You do not necessarily have to duplicate the entire platform if dependencies can be safely shared with compatible contracts.

## 16. Common Mistakes

- **Deploying green without verifying it:** cutover exposes configuration or dependency errors directly to users.
- **Building different artifacts between staging and green:** test results do not validate what actually runs.
- **Ignoring capacity for two environments:** starting green overloads the database or cluster.
- **Switching DNS and expecting instant cutover:** DNS caches and long-lived connections keep hitting blue.
- **Deleting blue immediately after cutover:** eliminates fast rollback capability.
- **Rolling back without checking schemas:** blue cannot parse data created by green.
- **Both environments consuming messages:** causes unexpected throughput spikes or duplicate side effects.
- **Both schedulers running:** periodic jobs trigger twice.
- **In-memory sessions only:** users lose sessions after cutover.
- **Incompatible cache formats:** old and new versions read/write incompatible cache payloads.
- **No pipeline concurrency lock:** multiple releases modify the active slot concurrently.
- **Ignoring business metrics:** health checks look green while real transactions fail.
- **Keeping the old slot indefinitely:** increases cost and security exposure.
- **Contracting migrations too early:** effectively ends the rollback window before the team confirms stability.

## 17. Pre-Production Blue-Green Checklist

### Preparation

- [ ] Clearly identify active blue and inactive green.
- [ ] Artifact has an immutable digest and release record.
- [ ] Both environments match in runtime, networking, identity, and telemetry.
- [ ] Environment-specific configuration and secrets are applied.
- [ ] Capacity is sized for two environments and shared dependencies.
- [ ] Database, messages, and sessions are compatible during transition.

### Verify Green

- [ ] Startup, readiness, and warm-up are complete.
- [ ] Smoke tests and contract tests pass.
- [ ] Green has adequate capacity and ready dependencies.
- [ ] Router can reach green without sending production traffic yet.
- [ ] Workers/schedulers have not caused unintended side effects.
- [ ] Release-tagged metrics and dashboards are working.

### Cutover

- [ ] An owner or pipeline is designated for the cutover decision.
- [ ] Active slot and router state are re-read immediately prior to switching.
- [ ] Propagation and connection draining behavior are accounted for.
- [ ] Post-cutover smoke tests are ready.
- [ ] Accept/rollback thresholds based on SLOs and business metrics are defined.
- [ ] Blue remains ready throughout the rollback window.

### Post-Cutover

- [ ] Production traffic actually routes to green.
- [ ] Error rate, latency, saturation, and business metrics are within thresholds.
- [ ] No messages/jobs are duplicated or dropped.
- [ ] Old connections have drained per policy.
- [ ] Schema and data remain compatible with the rollback plan.
- [ ] Complete release record is saved.
- [ ] Blue is retired only after the rollback window ends and confirmation is given.

## Conclusion

Blue-green deployment prepares the new version in a green environment parallel to the serving blue environment, verifies green first, and then shifts traffic through a single control point. This reduces cutover disruption and preserves a path back to the previous version for a defined period.

To deploy safely, size capacity for two environments, run readiness and smoke tests, manage sessions/caches/workers, maintain database and message compatibility, monitor post-cutover metrics, and establish rollback criteria before release. When traffic routing and data lifecycles are aligned, blue-green becomes a repeatable, controllable, and recoverable release strategy.
