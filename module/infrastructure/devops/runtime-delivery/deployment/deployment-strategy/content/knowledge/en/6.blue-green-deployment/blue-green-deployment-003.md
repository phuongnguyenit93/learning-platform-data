# Verifying the New Environment Before Receiving User Traffic

Blue-Green is a deployment strategy that maintains two environments or two workload groups capable of serving the same service. The **Blue** environment currently receives user traffic; the **Green** environment is provisioned with the new version and verified beforehand. When Green meets the defined criteria, the system switches the traffic entry point to Green. Blue is retained for a period of time so traffic can be shifted back if an issue is detected.

The core of Blue-Green is separating **deploying a new version** from **when users begin using that version**. The operations team can prepare, start up, verify configuration, run smoke tests, and evaluate Green's health before executing cutover. This approach typically reduces transition time and makes routing-layer rollback faster, but it requires resources to keep two environments coexisting and must ensure data compatibility when switching back and forth.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of Blue, Green, the router, and the cutover point.
2. Design verification steps for Green before exposing users to its traffic.
3. Create two Deployments and corresponding Services on Kubernetes to demonstrate Blue-Green.
4. Switch routing to Green, verify endpoints, and return to Blue when needed.
5. Evaluate capacity, sessions, open connections, background workers, and data compatibility.
6. Establish criteria for promotion, rollback, and retaining the old environment after cutover.

## 1. The Blue-Green Model

### 1.1. Two Environments and One Traffic Entry Point

Blue and Green are two deployment slots of the same service:

- **Blue:** the version currently serving production, e.g., `v1`.
- **Green:** the environment provisioned for the upcoming release, e.g., `v2`.
- **Traffic router:** the request routing point, which can be a Kubernetes Service, Ingress/Gateway, load balancer, or cloud platform routing mechanism.
- **Cutover:** the action of changing the routing target from Blue to Green after Green meets criteria.

```mermaid
flowchart TD
    U[Users] --> R[Router / Load Balancer]
    R --> B[Blue - v1 serving]
    R -. after cutover .-> G[Green - v2 verified]
    T[Smoke tests / Synthetic tests] --> P[Preview endpoint]
    P --> G
    M[Metrics and health checks] --> D{Ready to promote?}
    D -- Yes --> C[Switch router to Green]
    D -- No --> X[Keep Blue, fix or tear down Green]
    C --> G
```

Before cutover, production requests continue going to Blue; Green receives test traffic through a dedicated access path, such as an internal preview Service or a restricted staging hostname. After cutover, the router sends new requests to Green. Blue is retained for rollback for a defined duration.

### 1.2. Why Verify Green Independently?

A successful image build or a Pod in the `Ready` state does not sufficiently prove the new version can serve users. Green must be tested under conditions as close to production as possible:

- Correct image digest, environment variables, secrets, config, and access permissions.
- Pods are Ready, Service has endpoints, and required dependencies are reachable.
- Critical business flows operate through the right network path and production configuration.
- Migrations and data contracts are compatible with Blue during the period where both versions may coexist.
- Resources, connection pools, cache warm-up, and load capacity are adequate for expected traffic.
- Logs, metrics, traces, and alerts record the Green version distinctly.

The preview endpoint must be protected. If Green has not been approved for public traffic, do not let an Ingress or load balancer accidentally route production users to Green during testing.

### 1.3. Typical Deployment Flow

1. Blue is serving production traffic.
2. Provision Green with the new version, configuration, and defined capacity.
3. Wait for Green startup and readiness; inspect Service endpoints.
4. Run smoke tests, synthetic tests, integration tests, and business checks on the preview route.
5. Monitor metrics, logs, traces, resources, and dependencies for the defined observation period.
6. If criteria pass and approval is granted, switch production traffic to Green.
7. Continue observing after cutover; retain Blue long enough to roll back.
8. Once the rollback window expires and data is verified, decommission Blue per plan.

## 2. Verifying Green Before Cutover

### 2.1. Verifying Artifacts and Configuration

Before functional testing, confirm Green is running the exact release intended:

- Image digest or artifact ID matches the built, scanned, and approved artifact.
- ConfigMap, Secret, feature flags, and environment variables match the production environment.
- ServiceAccount, RBAC, network policies, and access permissions are appropriately scoped.
- Connections to databases, queues, caches, object storage, and external APIs use the correct endpoints.
- Schema version, migrations, and API contracts have been verified.
- Resource requests/limits and replica counts are sufficient for expected load.

Do not check only the image tag. Tags can be mutated; use an immutable digest or your organization's artifact verification mechanism to guarantee the verified Green is the promoted Green.

### 2.2. Verifying Pod and Service Health

Kubernetes probes serve distinct roles:

- **Startup probe:** gives the application time to boot and finish initialization.
- **Readiness probe:** determines whether the Pod can receive requests via a Service.
- **Liveness probe:** detects stuck processes that require a restart.

Once Pods are Ready, check that Green's Service has corresponding endpoints. If Pods are Ready but the Service selector is wrong, Green may fail to receive preview requests. Conversely, an overly broad selector may mistakenly select Blue Pods and invalidate verification results.

Readiness is only one signal. Send actual requests through the preview Service or preview route, verifying status codes, response bodies, access permissions, dependencies, and critical business flows.

### 2.3. Smoke Tests and Synthetic Tests

Smoke tests should be short, stable, and focused on essential flows. For `orders-api`, you might check:

1. Health endpoint returns the expected response.
2. Reading a test order succeeds.
3. Creating or updating a test record in a way that can be safely cleaned up.
4. Database and queue integrations function properly.
5. Access permissions, authentication, and authorization have not changed unexpectedly.
6. Critical responses remain compatible with existing clients.

Synthetic tests can run on a schedule while Green awaits cutover to catch delayed failures. Do not use real customer data or create irreversible transactions solely for testing; prepare dedicated test tenants, accounts, and test data.

### 2.4. Load and Warm-Up Checks

Green may pass readiness yet still be unready for high-volume production traffic. Before cutover, evaluate:

- Replica count and scaling capability under rising load.
- CPU, memory, throttling, connection pools, and file descriptor limits.
- p95/p99 response times, error rates, and timeouts.
- Whether caches are warmed up or will cause a load spike on the database when traffic shifts.
- Whether databases, queues, and external APIs have enough capacity for Blue and Green coexisting.
- Whether background jobs might run concurrently across both environments.

If Green starts with an empty cache, the first post-cutover requests can spike database load. You can warm up via test requests or safe data prefetching, but control it so no business side effects are triggered.

### 2.5. Observability and Version Comparison

Attach version/slot labels to metrics, logs, and traces to distinguish Blue from Green. Before cutover, confirm dashboards can answer:

- How many Green Pods are Ready and endpoints healthy?
- How do Green's error rate and latency compare to Blue?
- Does Green have restarts, OOMs, Pending Pods, or dependency errors?
- Have database, queue, and cache loads increased abnormally due to Green?
- Are there enough requests and observation time to trust the results?

Do not conclude Green is healthy just because the dashboard has no alerts. If telemetry is unconfigured, test requests are absent, or metrics are missing, that is a lack of evidence and must be fixed before promotion.

## 3. Traffic Switching (Cutover)

### 3.1. What Changes During Cutover?

Cutover changes where new requests are routed. With a Kubernetes Service, a simple approach is switching the selector from the Blue label to the Green label. With a cloud load balancer or Gateway, the operation may involve switching target groups, backend pools, routes, or listener configurations.

Changing a selector does not instantaneously move all open connections to Green. TCP keep-alive connections, WebSockets, gRPC streams, or in-flight sessions may stay pinned to the old backend until they finish or are drained. Controllers and proxies also need time to pick up the new configuration. Therefore, plan for connection draining, graceful shutdown, and post-cutover verification of live traffic.

### 3.2. Cutover Needs Clear Decision Gates

Before shifting traffic, confirm:

- Green has passed all defined gates.
- Exact verified Green version/digest is running.
- Green capacity suffices for production load; autoscaling and quotas are working.
- Databases and dependencies can tolerate both environments running simultaneously.
- The cutover operator is on duty and authorized to execute.
- Rollback commands/procedures to Blue are ready, Blue is healthy, and data is compatible.
- Dashboards, alerts, and a post-cutover observation window are in place.

If any mandatory condition is unmet, keep traffic on Blue. Cutover is a high-impact operation; execute it under an approved Change ID, scope, and time window.

### 3.3. Full Traffic Switch or Percentage Splitting?

Classic Blue-Green typically switches nearly all traffic from Blue to Green at a single point in time. Shifting 5%, 25%, then 100% is progressive delivery / weighted routing combined with two slots; it requires a router supporting weights and an evaluation controller/workflow. Standard Kubernetes Services do not provide percentage-based request splitting across two selectors.

Do not attempt percentage splitting merely by adjusting Blue and Green Pod counts to the desired ratio. Requests do not necessarily distribute evenly across Pods due to connection reuse, session affinity, varying processing loads, and proxy behavior. If traffic weighting is required, configure it at a supporting Ingress/Gateway, service mesh, or load balancer.

## 4. Implementing Blue-Green on Kubernetes

The following example uses two separate Deployments and two Services:

- `orders-blue`: currently serving version.
- `orders-green`: new version to be verified.
- `orders-api`: production Service, initially selecting Blue.
- `orders-preview`: internal Service for testing Green before cutover.

### 4.1. Blue and Green Deployments

Abbreviated manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-blue
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      slot: blue
  template:
    metadata:
      labels:
        app: orders-api
        slot: blue
        version: "2.3.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      slot: green
  template:
    metadata:
      labels:
        app: orders-api
        slot: green
        version: "2.4.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Image and version values are examples. Replace them with approved digests or artifacts. The two Deployments must have non-overlapping selectors; if selectors overlap, controllers may manage the wrong Pods and cause unpredictable rollout behavior.

### 4.2. Production and Preview Services

The production Service initially points to Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
    slot: blue
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-preview
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
    slot: green
  ports:
    - name: http
      port: 80
      targetPort: http
```

`orders-preview` is a `ClusterIP` Service, so it is only reachable within the cluster or via a specifically designed internal access path. Do not create a public Ingress for preview without access control. The production Service continues selecting Blue throughout Green's provisioning and verification.

### 4.3. Deploying and Testing Green

Apply the Green Deployment and monitor status:

```bash
kubectl -n production apply -f orders-green.yaml
kubectl -n production rollout status deployment/orders-green --timeout=300s
kubectl -n production get pods -l app=orders-api,slot=green -o wide
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-preview
```

Run smoke tests against `orders-preview` from an internal test Pod or an authorized runner with cluster access. Example health request:

```bash
curl -fsS http://orders-preview/ready
```

Then run business tests, integration tests, auth checks, metrics checks, and load tests. Verify the preview endpoints contain only Green Pods. Do not test via `orders-api` at this stage because that Service still serves Blue.

### 4.4. Cutover to Green

Once gates pass and approval is given, update the production Service selector:

```bash
kubectl -n production patch service orders-api --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"green"}}}'
```

Inspect the production Service EndpointSlice and run smoke tests via the production hostname:

```bash
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-api
kubectl -n production describe service orders-api
```

Monitor metrics, logs, and traces to confirm new requests go to Green. EndpointSlice reflects selected backends, but does not by itself prove all connections or proxy caches have switched; check at both the load balancer/ingress layer and the application layer.

### 4.5. Rollback to Blue

If Green shows a regression and Blue remains compatible with current data state, switch the selector back to Blue:

```bash
kubectl -n production patch service orders-api --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"blue"}}}'
kubectl -n production get endpointslice -l kubernetes.io/service-name=orders-api
```

Then verify traffic, smoke tests, and metrics on Blue. Do not delete Green immediately if logs, diagnostics, or investigation data need to be retained. If Blue is incompatible with data written by Green, changing the selector can break the service; a forward-fix or data recovery plan is needed.

## 5. Managing Resources and Parallel Environments

### 5.1. Estimating Capacity

Blue-Green typically requires enough resources for two environments operating simultaneously. If each environment has 4 Pods, each requesting 500m CPU and 1 GiB memory, total resource requests for the two slots are approximately:

\[
CPU = 4 \times 0.5 \times 2 = 4\ \text{vCPU}
\]

\[
Memory = 4 \times 1 \times 2 = 8\ \text{GiB}
\]

This is the total request for the illustrative workload alone, excluding system overhead, sidecars, daemons, surge during Green updates, cache warm-up, and peak-load headroom. If the cluster lacks capacity, Green Pods may remain `Pending` and cannot be verified prior to cutover.

### 5.2. Account for More Than Pod Resources

Two environments can simultaneously generate load on:

- Database connections and queries.
- Queue consumers, scheduled jobs, or cron tasks.
- Caches, object storage, and external APIs.
- Licenses, quotas, or provider connection limits.
- Logging, tracing, and metrics systems.

If Blue and Green both run workers reading the same queue, they may process messages concurrently. If both run CronJobs or schedulers, a task may execute twice. Separate workers from web workloads, disable schedulers on the inactive slot, and use leader election or appropriate idempotency/locking mechanisms.

### 5.3. When Resources Are Insufficient for Two Environments

Options include:

- Temporarily expanding the node pool or quota during the release window.
- Reducing Green replicas during verification, provided you prove it can scale up before cutover.
- Using a separate cluster or node pool for Green if routing and data patterns allow.
- Choosing Rolling Update if the application is dual-version compatible and two independent environments are unnecessary.

Do not scale Green down to a single Pod and cut over full traffic without verifying capacity and autoscaling. A small test environment may perform well under low load yet collapse immediately upon receiving production traffic.

## 6. Shared Data and State

### 6.1. Both Versions Accessing One Database

Many Blue-Green deployments share a database to avoid copying and synchronizing data. In this setup, Blue and Green coexist during preparation and cutover. The database must support a schema contract usable by both versions.

For example, if Green renames `customer_name` to `display_name` and immediately drops the old column, Blue may fail while still running or upon rollback. Follow an **expand → migrate → contract** path:

1. **Expand:** add new columns or structures while Blue continues operating.
2. **Migrate:** deploy Green capable of reading/writing the compatible contract; backfill and reconcile data.
3. **Contract:** drop old structures only when Blue is no longer a rollback option and all consumers have migrated.

If Green has written data in a format Blue does not understand, routing rollback to Blue can fail even if the Service selector change succeeds. Check data compatibility before cutover and throughout Blue's retention period.

### 6.2. Separate Databases for Blue and Green

Some systems use dedicated databases or data copies per environment. This provides stronger isolation but introduces synchronization challenges:

- Is new data written on Blue while Green is provisioned synced to Green?
- At cutover, will any transactions be lost or duplicated?
- Upon rollback, how are writes generated on Green brought back to Blue?
- Is replication lag sufficiently low and verified before switching?

Without a clear sync strategy and write-ownership transfer, two separate databases can diverge into two distinct sources of truth. Do not assume a pre-release database clone is enough to guarantee rollback.

### 6.3. Sessions, Caches, and Files

Check state outside the database:

- Sessions stored in Blue Pod memory will not automatically appear in Green.
- Caches may differ between slots; warm-up must not cause side effects.
- Uploaded files or temp files on local disk may not exist in Green.
- Tokens, cookies, and session formats must remain compatible across cutover.
- WebSockets, gRPC streams, and long-lived connections must be drained or allowed to reconnect safely.

Stateless applications with shared or externalized sessions/caches are generally easier to switch with Blue-Green. If state is bound to instances, plan state transfer or accept client reconnection.

## 7. Rollback and Blue Retention Period

### 7.1. Why Can Blue-Green Rollback Be Fast?

If Blue remains running and config and data remain compatible, rollback often requires only switching routing back to Blue. There is no need to rebuild images or boot the entire old workload since it is kept ready. However, actual recovery time still depends on router propagation, connection draining, sessions, caches, and post-switch verification.

Fast rollback at the routing layer does not mean all system state rolls back. Requests already processed by Green, messages sent, emails delivered, transactions recorded, or external service side effects persist.

### 7.2. Defining Rollback Criteria

Before cutover, define measurable stop conditions, such as:

- 5xx error rates or timeouts exceeding approved thresholds.
- p95/p99 latency rising beyond acceptable limits.
- Transaction success rates or business KPIs dropping.
- Green restarts/OOMs, loss of readiness, or dependency failures.
- Database connections, replication lag, or queue backlog exceeding limits.
- Security, authorization, or data-leakage defects.

Thresholds must be compared against Blue's baseline and actual SLOs; do not use one universal number for every service. If telemetry is insufficient to conclude, keep the safe state, pause promotion, and investigate.

### 7.3. How Long Should Blue Be Retained?

Do not delete Blue immediately after traffic shifts to Green. Blue's retention window must be long enough to:

- Observe critical load cycles and related batch jobs.
- Verify transactions, data, queues, and business KPIs.
- Catch delayed failures that only appear under load or over time.
- Make a rollback decision within the committed window.

Retention can range from a few hours to several days depending on the system, balanced against risk and resource cost. When the period expires, the service owner confirms fast rollback is no longer needed, data is stable, and backups/restores or an alternative recovery plan are in place before decommissioning Blue.

## 8. Operational Scenarios

### Scenario A — API with Explicit Cutover Requirements

The `orders` API runs Blue `v1`. Green `v2` is provisioned with the same replica count. The team wants to verify endpoints, permissions, and order creation before switching production traffic.

**Resolution:** create an internal preview Service, run smoke tests with test data, and verify metrics and schema compatibility. Once gates pass, approve cutover, switch the production Service selector to Green, inspect EndpointSlices, and smoke-test via the production hostname. Retain Blue for rollback during the observation window.

### Scenario B — Green Is Ready but Has No Endpoints

Green Pods are all Ready, yet `orders-preview` has no EndpointSlice.

**Resolution:** check the Service selector, Pod labels, namespace, and port/targetPort. Do not cut over until the preview Service selects the right Green Pods. Pod readiness cannot fix a mismatched selector.

### Scenario C — Green Passes Smoke Tests but Overloads After Cutover

Green had 1 replica during testing and every sample request succeeded. After cutover, traffic surges cause high latency and Pod OOMs.

**Resolution:** verify capacity and autoscaling before cutover; if regression exceeds thresholds, switch traffic back to Blue while data remains compatible. Then scale up replicas/resources, run load tests, and re-verify Green before the next promotion attempt.

### Scenario D — Rollback Breaks the Old Version Due to Schema Changes

Green ran a migration dropping a column that Blue still uses. After cutover, an error is found and the Service is switched back to Blue.

**Resolution:** routing can switch back, but Blue cannot read the new schema. Perform a forward-fix or restore data/schema per the runbook. The lesson is to verify backward compatibility and never run a contract migration while Blue remains a rollback option.

### Scenario E — Both Slots Process Background Jobs

Blue and Green both run a CronJob sending periodic notifications. When Green is provisioned, both slots send notifications to the same customer.

**Resolution:** separate workers/schedulers from the web Deployment or ensure only the active slot runs jobs. Use leader election, leases, or appropriate distributed locks, and design idempotent jobs to prevent duplicate sends during slot transitions.

## 9. Sample Blue-Green Runbook

| Phase | Actions | Completion criteria |
| --- | --- | --- |
| Preparation | Verify Change ID, image digest, capacity, schema, and rollback plan | Artifact and plan approved |
| Provision Green | Create new Deployment/instances, config, and preview route | Green has required replicas, Ready |
| Verification | Smoke tests, integration tests, load check, auth, metrics | All mandatory gates pass |
| Decision | Approver reviews evidence and authorizes cutover | Explicit promote decision recorded |
| Cutover | Switch selector/target group/Gateway route to Green | New requests routed to Green |
| Observation | Monitor errors, latency, KPIs, dependencies, and traffic | Stable across observation window |
| Rollback if needed | Switch route back to Blue, verify data and traffic | Blue serving stably or alternative recovery active |
| Closure | Retain Blue long enough, then decommission per plan | Fast rollback no longer needed; records archived |

Pre-cutover decision template:

```text
Change ID:
Service / environment:
Blue version + digest:
Green version + digest:
Green replica Ready:
Preview smoke test:
Integration / security checks:
Database and schema compatibility:
Capacity and dependency headroom:
Rollback route and owner:
Observation window:
Approver / decision time:
Decision: PROMOTE / HOLD
```

## 10. Pre-, During-, and Post-Cutover Checklists

### Before provisioning Green

- [ ] Confirmed Blue is healthy with baseline metrics available.
- [ ] Identified exact image digest, config, secrets, and access permissions for Green.
- [ ] Checked capacity for both environments and shared dependencies.
- [ ] Evaluated migrations, schemas, sessions, caches, files, and background jobs.
- [ ] Secured preview route exists and does not receive unintended production traffic.

### Before cutover

- [ ] Green has required Ready replicas and preview Service has exact endpoints.
- [ ] Smoke tests, integration tests, security checks, and load/warm-up pass.
- [ ] Metrics/logs/traces distinguish Blue from Green.
- [ ] Database and side effects are compatible with returning to Blue.
- [ ] On-call operators, approvers, and rollback commands are ready.

### After cutover

- [ ] Service/router points to Green; new production requests reach the intended version.
- [ ] Connection draining and sessions behave properly.
- [ ] 5xx, timeouts, latency, resources, dependencies, and KPIs remain within thresholds.
- [ ] Blue remains ready throughout the agreed rollback window.
- [ ] Recorded cutover timestamp, digest, verification results, and final decision.

### Before deleting Blue

- [ ] Fast rollback window has expired and the service owner accepts the outcome.
- [ ] Data, queues, batch jobs, and side effects have been reconciled.
- [ ] Valid backups/restores or recovery plans exist.
- [ ] No remaining traffic, connections, or workloads depend on Blue.
- [ ] Decommission Blue per change record and archive evidence.

## 11. Practice Exercises

### Exercise 1 — Designing a Preview Path

A service has Blue `v1` serving through `orders-api`. Design a way to test Green `v2` before cutover so production users do not accidentally access Green.

**Hint:** create a separate Service such as `orders-preview` selecting only Green labels, keep the production Service selecting Blue, restrict the preview route inside the cluster or require authentication. Verify EndpointSlices of both Services before running tests.

### Exercise 2 — Evaluating Capacity

Blue has 6 Pods, and Green needs 6 Pods. Each Pod requests 750m CPU and 1.5 GiB memory. Calculate the total requests when both slots run together. If the cluster only has 6 vCPU and 12 GiB memory free, what else must be considered before provisioning Green?

**Hint:** workload requests total 9 vCPU and 18 GiB memory for 12 Pods, excluding system/sidecars, surge, headroom, and dependencies. Available capacity is insufficient for the assumed requests; increase capacity or select another strategy.

### Exercise 3 — Cutover Decision

Green is Ready and smoke tests pass, but p95 latency is 40% higher than Blue in preview load tests. The release manager wants to cut over because the maintenance window is ending soon. How do you decide?

**Hint:** do not promote when regression exceeds approved criteria. Keep Blue, investigate root cause, tune Green, or reschedule. An ending window does not override performance and risk gates.

### Exercise 4 — Rollback After Migration

Green has received traffic for 15 minutes and written data under a new schema. Blue is still running but cannot read a new field. If routing is switched back to Blue, what is the risk and what should be prepared before the next release?

**Hint:** Blue may fail when reading data written by Green. Use expand-contract, ensure the old version can read the intermediate schema, verify backfills, and have a forward-fix/restore plan before cutover.

### Exercise 5 — Duplicate Background Jobs

Blue and Green both have a scheduler sending periodic emails. Propose a way to prevent duplicate sends while both slots coexist.

**Hint:** separate the scheduler from the web workload, enable the scheduler only on the active slot, or use leader election/leases. Design idempotent jobs and record processing state to recover across slot switches.

## Key Takeaways

- Blue serves live traffic; Green is provisioned and verified before receiving production traffic.
- A preview route enables independent Green testing; protect it so users do not reach it prematurely before cutover.
- Cutover changes the routing destination for new requests; open connections and proxy propagation may require draining time.
- Blue-Green requires capacity for two environments plus shared dependencies.
- Both versions may access shared data; schemas, sessions, caches, files, and background jobs must be evaluated.
- Rollback is usually fast at the routing layer if Blue remains healthy and compatible with current data; switching selectors does not automatically undo side effects.
- Retain Blue during the defined observation and rollback windows; decommission only after data, traffic, and release outcomes are verified.
