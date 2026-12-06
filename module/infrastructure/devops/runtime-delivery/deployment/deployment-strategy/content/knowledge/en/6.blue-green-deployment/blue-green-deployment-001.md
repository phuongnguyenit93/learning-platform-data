# Understanding Blue and Green Environments and Their Active or Standby Roles

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, Blue-Green is a deployment strategy that maintains two environments capable of running the same service. At any given time, one environment receives production traffic (active), while the other is prepared for a new version or kept in a standby state. Once the new version has been deployed and verified, the team shifts traffic to that environment. The two environments swap roles after the switch: the new environment becomes active, and the previous one becomes standby.

The core idea of Blue-Green is to decouple preparing a new version from exposing that version to users. The team can deploy, verify configuration, and run smoke tests on the Green environment while Blue continues serving. When conditions are met, a traffic control point such as a Service, ingress, load balancer, or router shifts users to Green. If an error is detected, the team can switch traffic back to Blue quickly, provided that Blue is still healthy and shared data remains compatible.

Blue-Green typically reduces service disruption during version transitions and provides a clear rollback path. In return, the team must maintain resources for two environments for a period of time, strictly control shared databases and stateful services, and verify that the standby environment is genuinely ready before it is needed.

Among the four strategies in the module, Recreate replaces versions by stopping and recreating them, so a period of disruption usually has to be accepted; Rolling Update replaces instances in batches and is typically more resource-efficient, though two versions serve concurrently during the transition; Canary routes a portion of traffic to the new version to limit blast radius; Blue-Green keeps two separate environments and shifts production traffic between them. Blue-Green is suitable when a new version must be verified independently before switching and the previous environment should be retained for fast rollback, provided sufficient resources and data compatibility are available.

## 1. Two Environments and Two Roles

The names Blue and Green are labels identifying two functionally equivalent environments. They do not permanently represent the old or new version. The active and standby roles swap after each traffic switch.

- **Active environment:** the environment currently receiving production traffic. This is where requests, transactions, and jobs are processed according to the current operational configuration.
- **Standby environment:** the remaining environment, prepared to receive traffic during a switch or kept as a fallback path. Standby may already be running the full application and passing health checks, but it does not receive regular production traffic.

For example, initially Blue is running `v1` and receiving 100% of traffic. Green is provisioned with `v2`, verified, but not yet receiving production traffic. After switching the route to Green, Green becomes active and Blue becomes standby. In the next release, Blue can be updated to `v3` while Green continues serving; after the subsequent switch, Blue becomes active again.

```mermaid
flowchart LR
    U[Users] --> R{Router / Load Balancer}
    R -->|Production traffic| B[Blue - ACTIVE\nv1]
    R -.->|Standby - not receiving traffic| G[Green - STANDBY\nv2]
    B --> D[(Database / Shared services)]
    G --> D
```

The diagram illustrates both environments accessing a set of shared services. In real architectures, databases, caches, queues, or supporting services may be shared or separated. This decision directly affects the safety of cutover and rollback.

### 1.1. Standby Is Not Necessarily Powered Off

There are several levels of standby readiness:

| Standby state | Characteristics | Impact on switchover |
|---|---|---|
| Warm standby | Application is running, configuration and dependencies are connected, health checks pass; not receiving production traffic | Can switch quickly after smoke tests and load checks |
| Cold standby | Some resources are not running or are only provisioned when needed | More cost-effective, but requires time for startup, provisioning, and verification |
| Fully provisioned standby | Nearly equivalent to active in instance count, resources, and configuration, differing only in traffic-receiving role | Faster switchover, but higher ongoing maintenance cost |

For services requiring short recovery times, standby usually must be warm or fully provisioned. If the standby environment has not started, lacks secrets, cannot connect to the database, or has not passed health checks, it is not yet a ready cutover path.

### 1.2. Alternating Active and Standby Roles

Blue-Green typically has one active environment and one standby environment. You should not assume Blue is always production and Green is always a test environment. After a switchover, role labels must be updated in operational documentation, dashboards, alerts, and configuration management systems.

Each successful production traffic switch swaps the roles: the environment that just started receiving traffic becomes active, and the previous one becomes standby. For example, after switching from Blue to Green, Green is active and Blue is standby; on the next release, Blue can be updated and then receive traffic so the two roles swap back.

If keeping the old environment for rollback, define the retention period, criteria for deleting or updating it, and conditions under which the old environment is no longer safe to fall back to. An environment whose data or configuration has become incompatible may no longer be a valid standby.

## 2. Blue-Green Deployment Flow

A release typically goes through the following steps:

1. **Identify the current active:** check which environment is receiving production traffic, its version, route configuration, and health status.
2. **Prepare standby:** deploy the new version to the other environment; update images, configs, secrets, policies, and required dependencies.
3. **Verify the new environment:** wait for startup and readiness, inspect logs, run smoke tests, run integration tests, and confirm resource capacity.
4. **Verify data and contracts:** confirm the new version is compatible with databases, APIs, messages, caches, and shared components; identify what data might be written while standby is running.
5. **Approve the switchover:** compare metrics, evaluate Go/No-Go criteria, and confirm who is responsible for switching routes and who is authorized to roll back.
6. **Switch traffic:** update the selector or route so production traffic flows to the new environment. Monitor convergence time, open connections, and the request ratio to each environment.
7. **Post-switch observation:** monitor errors, latency, resources, and business metrics for the defined observation window.
8. **Keep the previous environment as standby:** only update or decommission it after the rollback window closes and data compatibility has been confirmed.

```mermaid
flowchart TD
    A[Blue active serving v1] --> B[Deploy v2 to Green standby]
    B --> C[Green health checks and smoke tests]
    C --> D{Release criteria met?}
    D -- No --> E[Keep Blue serving, fix or tear down Green]
    E --> B
    D -- Yes --> F[Approve traffic switch]
    F --> G[Router shifts production to Green]
    G --> H[Observe errors and business metrics]
    H --> I{Is Green stable?}
    I -- No --> J[Switch traffic back to Blue if data is compatible]
    I -- Yes --> K[Green active, Blue standby]
```

Switching routes can be fast, but not all connections change targets instantaneously. DNS caching, connection pooling, keep-alive, session affinity, and in-flight requests can cause some traffic to continue reaching the old environment for a period of time. The plan must account for convergence time and graceful draining.

## 3. Traffic Switching Control Points

Blue-Green requires a clear control point to select which environment receives production traffic. Common options include:

| Mechanism | How it switches | Key considerations |
|---|---|---|
| Kubernetes Service selector | Change label selector from Blue Pods to Green Pods | EndpointSlice and dataplane need time to update; open connections may persist |
| Ingress controller | Change target backend service or route | Verify ingress configuration, TLS, session affinity, and reload time |
| Cloud load balancer | Change target group or backend pool receiving traffic | Health checks, deregistration delay, and connection draining must be aligned |
| Reverse proxy / API gateway | Change upstream or route configuration | Must control config caching, retries, timeouts, and ability to restore prior config |
| DNS | Change record pointing to the new environment | DNS caching and TTL prevent simultaneous switchover; rollback also incurs cache delay |

When fast, verifiable switching is required, shifting backends at the load balancer, ingress, or proxy is usually easier to control than DNS alone. Regardless of the mechanism chosen, establish a single source of truth for the active state so operators know where the current route points.

## 4. Blue-Green Example on Kubernetes

A straightforward way to implement this is to maintain two Deployments with the same application label but different environment track labels. The production Service selects only one track at a time.

Blue Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
spec:
  replicas: 6
  selector:
    matchLabels:
      app: checkout
      track: blue
  template:
    metadata:
      labels:
        app: checkout
        track: blue
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v1
          ports:
            - containerPort: 8080
```

Green Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
spec:
  replicas: 6
  selector:
    matchLabels:
      app: checkout
      track: green
  template:
    metadata:
      labels:
        app: checkout
        track: green
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
```

Service initially selecting Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Once Green passes verification and is approved, the Service selector can be changed to `track: green`. Example command:

```bash
kubectl patch service checkout \
  -p '{"spec":{"selector":{"app":"checkout","track":"green"}}}'
```

Verify the Service and endpoints after switching:

```bash
kubectl get service checkout -o yaml
kubectl get endpointslice -l kubernetes.io/service-name=checkout
kubectl get pods -l app=checkout -L track
```

If falling back to Blue is needed and Blue is still eligible to serve, switch the selector back to `track: blue` per the runbook:

```bash
kubectl patch service checkout \
  -p '{"spec":{"selector":{"app":"checkout","track":"blue"}}}'
```

The example above only illustrates the selector mechanism. In production, manifests must be managed via GitOps or a controlled change process, namespace and context must be verified before running commands, and EndpointSlices and metrics must be monitored after switching. Never run commands based solely on environment names without confirming the current route.

## 5. Health Checks and Testing the Standby Environment

The standby environment must be verified before receiving traffic. A Pod or VM being in the `Running` state only proves the process has started; it does not prove the entire business flow works.

Verification layers typically include:

- **Startup check:** has the application finished starting up, loading configuration, and initializing required components?
- **Readiness check:** can the instance serve real requests right now?
- **Liveness check:** is the process hung or in need of a restart?
- **Dependency check:** do connections to databases, caches, queues, object storage, and internal APIs have the right endpoints, credentials, and permissions?
- **Smoke test:** do core flows such as login, data reads, order creation, or status queries work?
- **Capacity check:** does the standby environment have enough replicas, CPU, memory, connection pools, and quota to absorb full production load?

Smoke tests should run over a dedicated access path or internal route to test Green without routing production users to it. If tests create data, they must use identifiable test data that can be safely cleaned up. Avoid running operations with real side effects such as sending emails, processing payments, or creating unintended transactions.

Health checks should reflect serving capability without being overly sensitive to a single external service. If a shared database has an issue, both environments may fail the dependency check together; that does not necessarily mean both applications need to be restarted.

## 6. Managing Data and Shared State

Blue-Green can give the impression that rollback is trivial because you only need to switch the route back to the old environment. However, if both environments write to the same database or queue, data can change while Green is active. In that case, Blue can only safely take traffic back if the Blue version understands the current data state.

### 6.1. Database Schemas and Migrations

Suppose `v1` uses an `orders` table with a `status` column, and `v2` wants to add `delivery_status`. If the migration adds the new column in a backward-compatible way and `v1` safely ignores it, switching back to Blue can still work. If `v2` changes the data type of `status` or drops an old column that `v1` requires, rolling back the application can cause read/write failures.

Use the **Expand-Migrate-Contract** pattern:

1. **Expand:** add new structures without breaking the old contract; retain columns, tables, or APIs required by the currently active version.
2. **Deploy:** deploy the new version capable of reading both old and new data, or writing in a way compatible with the previous version.
3. **Migrate:** migrate data in batches, verifying integrity and safe re-runnability.
4. **Switch:** shift production traffic to the new environment after testing.
5. **Contract:** remove old structures only in a subsequent release, after the rollback window has passed and it is confirmed no clients still depend on them.

Do not run destructive migrations right before switching traffic without a recovery plan. Backups and restore capability must be tested beforehand; rolling back an image does not automatically restore database data.

### 6.2. Cache, Sessions, and Message Queues

- **Cache:** if Blue and Green share cache keys with different value formats, the old version may read data written by the new version and fail. Keys can be versioned or compatibility with the old format maintained during the transition.
- **Sessions and tokens:** confirm both versions understand the same cookies, session stores, token signing keys, and token lifetimes. If changing keys or token formats, a transition strategy is required.
- **Message queues:** Green producers may publish messages that Blue consumers do not understand. Check schemas, producer/consumer deployment order, and handling of backlogged messages.
- **Background workers:** if both Blue and Green run workers, prevent duplicate task processing or double side effects. Use appropriate leader election, distributed locking, or idempotency mechanisms.
- **File/object storage:** if Green writes a new format, Blue must be able to read it during the rollback window, or a separate conversion and recovery process must exist.

### 6.3. External State and Side Effects

The database is not the only place where state is stored. A service may send emails, call payment gateways, emit events, or write data to partner systems. Side effects that have already occurred do not disappear when switching the route back to Blue. You must identify which actions can be repeated, which require an idempotency key, and which require a compensation workflow.

## 7. Resources, Cost, and Readiness Levels

While two environments are maintained concurrently, application compute costs can nearly double if each environment has full production serving capacity. Actual numbers depend on standby resource levels, whether databases or supporting services are duplicated, and how long the old environment is retained after cutover.

| Item | What to evaluate |
|---|---|
| Compute | Number of Pods/VMs per environment, CPU, memory, autoscaling, and peak load capacity |
| Network | IPs, subnets, bandwidth, ingress, load balancers, and connection limits |
| Database | Connection pools, read/write throughput, replication, migrations, and backups |
| Cache / Queue | Memory, connection counts, consumer groups, queue lag, and dual-version capability |
| Storage | Capacity, access permissions, file versions, and format compatibility |
| Cloud quota | Limits on instances, IPs, volumes, load balancers, targets, and cost over time |

An undersized standby may fail to handle full production traffic after switching. If saving cost by scaling standby down, account for scale-up time, warm-up time, and load handling during that interval. For systems requiring fast switchover, keep standby at a proven scale or maintain appropriate capacity reservations.

## 8. Rollback and Conditions for Retaining the Old Environment

An operational advantage of Blue-Green is that the old environment can remain running after traffic is shifted. When an error is found in Green, the team can switch the route back to Blue without rebuilding or restarting the old version, provided Blue is still healthy and data-compatible.

Before rolling back, verify:

1. Does Blue still have enough healthy replicas/instances to handle current load?
2. Are Blue's images, configs, secrets, certificates, and access permissions still valid?
3. Are the database, cache, messages, and files written by Green compatible with Blue?
4. Are there in-flight requests or transactions that need to drain before switching?
5. Who is authorized to switch the route and who confirms service recovery?

After switching back to Blue, monitor errors, latency, endpoints, and business metrics to confirm recovery. Do not delete Green immediately; retain logs, metrics, and the failing environment for as long as needed to investigate, if resources allow.

The old environment should only be decommissioned or reused when:

- The post-release observation period is complete.
- There are no pending rollback decisions.
- In-flight transactions and jobs have completed or been safely handled.
- Data is compatible with the version that will next be deployed to that environment.
- Required images, configurations, and release evidence have been archived.

When reusing Blue to deploy the next version, re-verify the environment as a fresh standby: update it, run health checks, run smoke tests, and confirm capacity before the next switch.

## 9. Common Risks and Limitations

| Risk | Why it happens | Mitigation |
|---|---|---|
| Standby is not truly ready | Instances were created without verifying dependencies, secrets, or load | Multi-layer health checks, smoke tests, and switchover drills |
| Switching route to the wrong environment | Active labels, target groups, or configurations were misidentified | Single source of truth for active state, two-person verification, and pre/post route checks |
| Old connections continue hitting the previous environment | Keep-alive, DNS cache, session affinity, or long-running requests | Connection draining, appropriate timeouts, and per-backend traffic observation |
| Rollback incompatible with data | New version altered schema or wrote new data formats | Expand-Migrate-Contract, backups, and post-rollback data read tests |
| Higher resource cost than expected | Both environments and dependencies are duplicated | Capacity estimation, limiting standby retention time, and monitoring quotas |
| Configuration drift between environments | Secrets, environment variables, policies, or dependency versions differ | Infrastructure as Code, versioned configs, and drift detection |
| Duplicate side effects | Workers or jobs run concurrently in both environments | Separate workers, distributed locks, idempotency, and ownership rules |
| Slow DNS cutover | Resolvers and clients cache records per TTL | Prefer direct backend control for fast switching; set appropriate TTLs ahead of time |

Blue-Green does not automatically solve all availability problems. If both environments share a single database, that database remains a single point of failure. If they share the same cluster, node pool, or network failure domain, an infrastructure outage can affect both. Clearly define whether Blue-Green is meant to reduce release risk, improve rollback, or also provide infrastructure fault tolerance; each goal requires a different architecture.

## 10. Hands-on Example: Switching the Checkout Service from Blue to Green

Suppose Blue is running `checkout:v1` with six replicas and receiving production traffic. The team prepares Green with `checkout:v2`, sharing the same database and adding a `delivery_status` field.

**Step 1 — Confirm initial state.** Verify the Service selects `track: blue`, all six Blue Pods are Ready, metrics are stable, and dashboards show a baseline. Confirm Green is not receiving production traffic.

**Step 2 — Prepare Green.** Deploy six Green Pods with the `v2` image, verified configs, secrets, and permissions. Wait for startup/readiness; confirm all Green endpoints are working.

**Step 3 — Verify data compatibility.** The migration only adds the new field in a compatible way. Test reading old records and records with `delivery_status`; confirm `v1` can still read data created by `v2` during the rollback window.

**Step 4 — Run smoke tests.** Send test requests to Green over an internal route without generating production transactions. Verify login, order reads, delivery status, logs, database connections, and resource load.

**Step 5 — Approve and switch the route.** The authorized approver confirms Go criteria. The operator updates the Service selector to Green or switches the target group per the runbook. Verify EndpointSlices and metrics show new traffic reaching Green; monitor remaining connections to Blue.

**Step 6 — Post-switch observation.** Monitor error rate, p95 latency, payment success, database queries, and queue lag. Keep Blue in standby during the rollback window.

**Step 7 — Decide whether to keep or roll back.** If Green remains stable through the observation window, record Green as active and Blue as standby. If errors exceed thresholds, switch the route back to Blue after verifying Blue is compatible with data written by Green; then continue investigating Green.

## 11. Blue-Green Operational Checklist

### Before deployment

- [ ] Identified which environment is active and which is standby.
- [ ] Both environments have the right config, network, secrets, certificates, and dependency versions.
- [ ] Standby has enough replicas/instances and resources to handle production load.
- [ ] Health checks, smoke tests, and integration tests have passed.
- [ ] Database schema, caches, messages, and files are compatible with both the new version and the potential rollback version.
- [ ] Background workers and jobs will not produce duplicate side effects while both environments run.
- [ ] Dashboards, stop thresholds, approvers, and route-switch operators are clearly assigned.

### During traffic switching

- [ ] Confirmed current route before making changes.
- [ ] Switched the correct backend, selector, or target group.
- [ ] Endpoints and health checks for the new environment meet requirements.
- [ ] Monitored existing connections, draining, error rate, and latency.
- [ ] Able to switch back to the previous environment per the runbook if needed.

### After switching

- [ ] Confirmed the new environment is active and the previous environment is standby.
- [ ] Technical metrics and business indicators remain stable across the observation window.
- [ ] Recorded switchover timestamp, versions, operator, and outcome.
- [ ] Old environment retained until the rollback window expires.
- [ ] Old environment decommissioned or updated only after checking data and dependencies.

Blue-Green is effective when both environments are managed as interchangeable serving deployments, active/standby status is always clear, and data remains compatible during the transition. The ability to switch routes quickly only has value when the standby environment is genuinely healthy, adequately sized, and able to continue handling state created by the previous environment.
