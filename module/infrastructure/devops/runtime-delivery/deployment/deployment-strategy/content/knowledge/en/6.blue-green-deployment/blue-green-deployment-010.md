# Evaluating Cost, Configuration Drift, and Limitations of Blue-Green

> **Chapter:** Blue-Green Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk; practicing traffic shifting, health checks, release observability, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms.

Blue-Green maintains two environments or two version groups: **blue** serving live traffic and **green** prepared for the new release. After verifying green, operations shifts routing from blue to green. If an error occurs and blue remains compatible with current data state, routing can switch back.

This fast switching capability comes at a cost. For a period of time, the system must maintain enough capacity for two application groups while ensuring both have proper configurations, permissions, connectivity, and dependencies. Two environments that look identical in manifests can still differ in secrets, network policies, IAM, database versions, caches, DNS, or resource limits. At cutover, a minor discrepancy can turn into a production outage.

This lesson focuses on estimating incremental costs, detecting and controlling configuration drift, and understanding limitations that make Blue-Green unsuitable or require supporting mechanisms.

After this lesson, learners will be able to:

- Calculate incremental costs over the duration blue and green are maintained concurrently.
- Distinguish compute costs from database, storage, network, license, and operational costs.
- Identify which configurations must match and which may differ per environment.
- Detect drift via IaC, manifest diffs, checksums, and runtime checks.
- Evaluate limitations regarding data, sessions, connections, side effects, traffic cutover, and capacity.
- Establish go/no-go criteria, blue retention duration, and rollback-window closure conditions.

## 1. True Cost of Two Environments

### 1.1. Components That May Incur Cost

Do not treat Blue-Green cost as simply "doubling the servers." List duplicated resources, shared resources, and traffic-scaled resources.

| Component | Cost during Blue-Green | How to estimate |
|---|---|---|
| Application compute | Blue and green coexist; green may need capacity for full peak load after cutover | Replica count × CPU/memory requests or instance type × runtime |
| Nodes/clusters | May require dedicated node pools, clusters, or capacity for green | Node-hours, cluster fees, quotas, IPs, and control-plane fees if billed separately |
| Database | Can be shared, given a separate replica, or need extra connections/throughput for smoke tests | Instance/storage/IO, replicas, connections, backups, and migration load |
| Cache and queues | Can be shared or require separate namespaces/clusters for isolation | Memory, throughput, broker partitions, retention, and consumer count |
| Storage | Artifacts, volumes, snapshots, or data copies for green | GB-months, IOPS, snapshots, replication, and retention time |
| Network | Load balancers, target groups, IPs, egress, and inter-environment traffic | Resource hours, bytes transferred, cross-zone/cross-region traffic |
| Observability | Two Pod/instance groups emit logs, metrics, and traces concurrently | Ingest volume, retention, cardinality, and licensing |
| Licenses and external services | Some licenses or quotas bill per instance, node, environment, or request | Vendor terms and actual resource counts |
| Operations | Testing green, syncing configs, rehearsing cutover/rollback, and maintaining old environment | Engineering hours, release on-call, and automation tooling |

If blue and green share a database, database costs do not necessarily double. However, the database may need extra capacity while green runs smoke tests, migrations, or opens additional connections. If the two environments have separate databases, include replication, data sync, backups, and storage costs.

### 1.2. Formula for Estimating Incremental Cost

Let:

- \(C_g\): cost of running green per unit time.
- \(C_s\): incremental cost on shared services caused by green.
- \(C_n\): incremental network, load balancer, storage, and observability cost per unit time.
- \(T\): duration blue and green are retained concurrently.
- \(C_o\): one-time cost for provisioning the environment, syncing data, testing, and cutover.

Estimated incremental cost compared to running blue alone:

\[
\Delta C \approx (C_g + C_s + C_n) \times T + C_o
\]

This is a simple budgeting model. For resources billed hourly, monthly, or per request, convert them to the same unit. If green runs only a few hours before and after cutover, incremental cost can be much lower than running two environments all month. If blue is retained as a rollback path for several days, include blue's maintenance cost across that window.

### 1.3. Calculation Example

A service runs blue at a compute cost of 600 USD/day. Green needs the same compute capacity to take full peak load. The team runs both environments concurrently for 8 hours; supporting components add 30 USD/day while green exists; one-time provisioning and testing costs are 20 USD.

| Component | Calculation | Incremental cost |
|---|---|---:|
| Green compute | 600 × 8/24 | 200 USD |
| Supporting services | 30 × 8/24 | 10 USD |
| Provisioning and testing | One-time cost | 20 USD |
| **Total estimated increment** | 200 + 10 + 20 | **230 USD** |

If blue is retained an extra 24 hours after cutover to ensure rollback, add blue's cost over that retention period. The example excludes separate databases, egress, per-instance licenses, or staffing costs; add them according to your system's actual component table.

### 1.4. Required Capacity Is Not Just Total Pod Count

Size each environment according to its role:

- Blue must continue serving full production load until cutover finishes.
- Green must reach committed capacity before route switching. Passing a light smoke test does not prove green handles peak load.
- During cutover, open connections may continue hitting blue while new requests go to green; both may carry load briefly.
- After cutover, blue still consumes resources during the rollback window even though it receives little or no traffic.
- If green smoke tests or migrations share the database, include test load in the dependency budget.

Do not assume both environments need identical replica counts at all times. What must hold is that each environment meets its phase's capacity target and can scale to required load within committed times.

## 2. Managing Configuration Drift Between Blue and Green

### 2.1. What Is Drift?

**Configuration drift** is when an environment's actual configuration diverges from the approved standard configuration or from the other environment beyond permitted differences.

For example, blue and green run the expected image versions yet differ in:

- Environment variables such as timeouts, feature flags, endpoints, or concurrency limits.
- ConfigMaps, secret references, or mounted secret versions.
- ServiceAccounts, IAM roles, bucket/database/queue permissions.
- NetworkPolicies, firewalls, security groups, DNS, and routes.
- CPU/memory requests, limits, autoscaling ranges, replicas, and topology spread.
- Sidecar versions, ingress/gateway settings, service mesh policies, or certificates.
- Database schemas, migration states, cache keys, or queue consumer configs.

Drift arises from manual edits in clusters, differing chart values, pipelines passing different input variables, unsynchronized secret rotation, or one environment missing an infrastructure update.

### 2.2. Distinguishing Valid Differences from Unintended Drift

Blue and green do not need every value to be identical. They may live in different regions, accounts, or clusters with their own endpoints, subnets, hostnames, and secrets. What matters is defining **invariants that must match** and **parameters allowed to differ**.

| Config group | Expectation between blue and green | Example |
|---|---|---|
| Artifact | Exact verified artifact for the respective release; versions differ only when intentional for the release | Image digest v1 in blue, digest v2 in green |
| Runtime contract | Compatible ports, protocols, health endpoints, and runtime requirements | Same port 8080, same TLS protocol |
| Resource policy | Sized per role and within approved budget | Green temporarily has fewer replicas during tests, must scale fully before cutover |
| Security/IAM | Functionally equivalent least-privilege permissions; principals may differ by environment | Separate roles with the same required permission set |
| Network | Paths and security policies must satisfy identical app requirements | Different subnets yet able to reach the same allowed dependencies |
| Application config | Critical functional values identical; environment endpoints explicitly declared | Identical timeouts and feature flags; distinct DB hostnames if environments are separate |
| Secrets | Do not need identical secret values if credentials are separate; must have right type, permissions, and approved version | Per-environment secret reference, explicitly version-pinned |
| Data/schema | Must satisfy the contract both versions need during the rollback window | Blue and green both read the expanded schema |

Intentional differences must be declared in the source of truth or an allowlist. Unexplained differences must be treated as drift and investigated prior to cutover.

### 2.3. Standardizing Configuration via IaC and Immutable Artifacts

To reduce drift:

1. **Use a single source of truth.** Manage infrastructure with Terraform, CloudFormation, or equivalent IaC; manage workloads with versioned Helm, Kustomize, or manifests.
2. **Build one immutable artifact.** Use the exact tested image digest; avoid rebuilding a mutable tag like `latest` separately for green.
3. **Separate configuration from images.** Pass environment-specific parameters through versioned ConfigMaps, secret managers, or deployment configs.
4. **Pin versions.** Explicitly specify chart versions, image digests, secret versions/references, sidecar versions, and policy versions.
5. **Automate both environments.** Provision and update blue/green through the same pipeline and IaC modules, passing only permitted environment variables.
6. **Detect drift periodically.** Run plans/diffs before releases and after changes; alert when live resources diverge from the source of truth.
7. **No unrecorded manual edits.** If emergency intervention is needed, reconcile changes back into IaC/manifests once stabilized and re-verify both environments.

For secrets, compare only references, versions, permissions, and sync status. Never place secret values into logs, public diffs, or release reports.

### 2.4. Checking for Drift Before Cutover

A verification workflow may include:

- Comparing image digests, Pod templates, labels, annotations, and command/args.
- Comparing ConfigMap hashes, non-sensitive environment variables, and secret references/versions.
- Comparing ServiceAccounts, RBAC, IAM, NetworkPolicies, security groups, and ingress/gateway policies.
- Comparing requests/limits, HPA, PDB, node selectors, affinity, and topology spread.
- Comparing dependency endpoints, DNS resolution, certificate chains, and database/queue connections.
- Running smoke tests on green via a dedicated path, checking health and representative business flows.
- Confirming green does not write unplanned data or emit unintended side effects during testing.

Example Kubernetes inspection commands:

```bash
kubectl -n prod get deployment api-blue -o yaml
kubectl -n prod get deployment api-green -o yaml
kubectl -n prod diff -f blue-green-release.yaml
kubectl -n prod get pods -l app=api -o wide
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api
```

These commands help inspect manifests and endpoints. They do not automatically detect drift in cloud IAM, firewalls, secret managers, or external systems; those require platform-specific plans/diffs and checks.

## 3. Technical and Operational Limitations of Blue-Green

### 3.1. Shared Databases and State

Blue and green often access the same production database. This lets green test against real data, yet also means green can mutate state that blue would need to read after rollback.

For instance, `v2` writes a new enum or JSON format that `v1` does not understand. After cutover, if an application error forces traffic back to blue, blue may misread the new data or reject processing. Fast route switching does not revert the schema back to the old state.

For schema changes, use **expand–migrate–contract**:

1. **Expand:** add columns/tables/indexes or fields in a backward-compatible way; do not drop old fields in the same step.
2. **Migrate:** deploy code capable of reading both old and new formats; backfill in batches, reconcile, and control dual-write if truly required.
3. **Contract:** drop old structures only after the rollback window closes and no consumers/versions still need them.

If green uses a separate database, account for replication time, data lag, and handling post-cutover writes. Never assume switching routes back to blue automatically syncs data in reverse.

### 3.2. External Side Effects Are Not Undone by Switching Routes

Actions such as sending emails, firing webhooks, charging payments, creating shipments, publishing messages, or writing to third-party systems may already have occurred before a fault is spotted. Shifting traffic back to blue does not recall those actions.

Solutions depend on business logic:

- Idempotency keys and deduplication so retries do not duplicate work.
- Outbox/inbox patterns to coordinate transactions and messages.
- Transaction reconciliation, compensation, or data-repair workflows.
- Feature flags or read-only mode while testing green.
- Permission and endpoint controls so smoke tests do not trigger real side effects.

Never allow green smoke tests to create real transactions without test data and clear reversal/compensation mechanisms.

### 3.3. Sessions, Caches, and Long-Lived Connections

If sessions reside in blue's memory, a user's next request after cutover may hit green and miss the session. Likewise, local caches in the two environments may differ or hold stale data.

Handling strategies:

- Store sessions in a shared store or use stateless tokens with appropriate lifetimes.
- Share caches with compatible schemas/keys or actively warm green caches.
- Use connection draining and appropriate timeouts for HTTP keep-alive, gRPC, WebSockets, and streaming.
- Support client reconnect/resume for long-lived connections.
- Inspect sticky sessions if the app still depends on backend-bound sessions; do not assume sticky sessions solve every cutover.

### 3.4. Route Switching Is Not Instantaneous Everywhere

When changing a Service selector, listener, or target group, routing layers take time to update. DNS caches, connection pools, keep-alive, NAT, and client retries can keep sending some requests to blue after cutover.

Therefore, specify:

- Switching mechanism: Service selector, load balancer listener, target group, ingress, gateway, or DNS.
- Measured propagation and connection draining durations.
- How to confirm new traffic arrives at green and old traffic drops to expected levels.
- How in-flight requests and client reconnects are handled.
- Criteria confirming cutover completion.

Do not claim "rollback in seconds" without measuring route switching, propagation, connection draining, and post-switch application stabilization time.

### 3.5. Blue-Green Does Not Provide Gradual Traffic Shifting Out of the Box

Basic Blue-Green typically moves most or all traffic from blue to green. It lets you test green before cutover, but does not by itself limit production exposure to 1% or 5% on green.

If gradual traffic steps like 1% → 5% → 20% → 50% are required, add weighted routing, traffic splitting, a service mesh, or a rollout controller. That hybrid implementation shares Canary characteristics; clearly describe traffic-control mechanisms and responsibilities in the release plan.

## 4. Comparing Cost, Drift, and Limitations Across Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Temporary application resources | Usually no dual sets running; incurs downtime instead | Increases by `maxSurge` and current replicas | Usually keeps two full-capacity groups during rollback window | Increases by canary Pods plus stable capacity |
| Supporting costs | May rise due to downtime, restarts, or maintenance | Extra load while two versions coexist | Can rise significantly if duplicating clusters, databases, storage, or licenses | Extra routing/telemetry and canary capacity; infrastructure-dependent |
| Drift risk | Lower with one active environment, though post-release config still needs control | Two ReplicaSets in one Deployment share config; dependencies can still drift | Higher when blue/green are separate environments, clusters, or accounts | Risk of drift between stable and canary; routing and config need management |
| Cutover scope | Entire workload once new build starts | Pod by Pod, unfixed request ratio | Usually all or most traffic | Can be scoped by request/cohort if routing supports it |
| Key limitations | Downtime and startup time | Requires version compatibility and surge capacity | Cost, shared data/sessions, cutover, and maintaining two environments | Routing/metric complexity, sample sizes, and side effects |

Blue-Green excels when a new environment needs full verification and the organization can afford retaining a fallback path. It fits poorly when quotas only cover one environment, data is backward-incompatible, or strict partial exposure is mandatory without weighted routing.

## 5. Implementing and Verifying Blue-Green on Kubernetes

### 5.1. Creating Two Separate Deployments

Each Deployment uses a distinct selector so blue and green Pods never mix. A shared `app` label lets the Service recognize the application; a `track` label identifies the version group.

Abbreviated example for blue:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-blue
  namespace: prod
spec:
  replicas: 6
  selector:
    matchLabels:
      app: api
      track: blue
  template:
    metadata:
      labels:
        app: api
        track: blue
        version: v1
    spec:
      containers:
        - name: api
          image: registry.example.com/api@sha256:BLUE_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

Green has a matching manifest with `metadata.name: api-green`, selector `track: green`, label `version: v2`, and the tested image digest. Both Deployments must have appropriate resources, security contexts, service accounts, probes, volumes, and policies; permitted differences must be recorded in the release record.

### 5.2. Service Selecting Blue Before Cutover

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: prod
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Create a separate internal Service, such as `api-green-test`, selecting `app: api` and `track: green` to smoke-test green without shifting production traffic. Restrict access to the test route and ensure it triggers no real side effects.

### 5.3. Checking Green Before Cutover

```bash
kubectl -n prod rollout status deployment/api-green --timeout=10m
kubectl -n prod get pods -l app=api,track=green -o wide
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api-green-test
kubectl -n prod diff -f blue-green-release.yaml
```

Before switching routes, confirm:

- All required green Pods are Ready/Available.
- Image digest, ConfigMap hash, secret references, and runtime settings match the release record.
- Green reaches required dependencies and has enough capacity for expected load.
- Functional smoke tests, latency, logs, and business metrics meet thresholds.
- Current schema and data are compatible with both green and the rollback path to blue.
- On-call operators, cutover/rollback commands, and monitoring dashboards are ready.

### 5.4. Cutover and Rollback

Update the Service selector from `track: blue` to `track: green` by applying the tested manifest. Then verify EndpointSlices and live traffic.

```bash
kubectl -n prod apply -f service-green.yaml
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api -w
kubectl -n prod get pods -l app=api,track=green
```

If an error is detected and blue remains data-compatible, re-apply the Service manifest selecting `track: blue`:

```bash
kubectl -n prod apply -f service-blue.yaml
kubectl -n prod get endpointslice -l kubernetes.io/service-name=api -w
```

Changing the selector only changes the selected endpoint set for new requests as control plane and data plane update. Open connections, sessions, DNS caches, or requests already hitting green may persist. After rollback, confirm traffic returned to blue, metrics recover, and data written by green has been reconciled.

Retain blue for the defined rollback window. Scale down or delete blue only once the retention period expires, the release is accepted, and returning to the old version is no longer needed.

## 6. Mapping to Cloud Platforms

In the cloud, Blue-Green is often implemented with two environments, two instance/container groups, or two target groups. The load balancer shifts listeners or routes from blue to green after green passes health checks.

| Component | Blue | Green | What to check |
|---|---|---|---|
| Compute/cluster | Serving production | Launched and ready for cutover | Capacity, quotas, autoscaling, and parallel retention cost |
| Target group/backend pool | Receiving current traffic | Tested via internal route | Health checks, target registration, and connection draining |
| Network/IAM | Active policies | Functionally equivalent policies | Security groups, routes, roles, secret access, and certificates |
| Config/secrets | Current config version | Release config version | Diffs, permitted-difference allowlist, and secret references |
| Data/dependencies | Using production data | Shared or separate replication | Schema compatibility, lag, connections, and side effects |
| Observability | Current dashboards | Dashboards labeled by version/environment | Metrics, logs, traces, and alerts pre/post cutover |

Service names and routing behavior differ across providers. Verify listener update times, health check intervals, deregistration delays, DNS caches, quotas, and actual costs on your target platform.

## 7. When to Choose Another Strategy?

| Real-world condition | Assessment |
|---|---|
| Capacity fits only one environment and maintenance windows are acceptable | Recreate may fit better if downtime is measured and approved |
| Need sequential updates with minimal extra resources | Rolling Update may fit if versions are compatible and minimal surge capacity exists |
| Need exact limits on how much traffic hits the new release | Canary or Blue-Green with weighted routing fits better than full cutover |
| Blue cannot read data written by green and no data-conversion plan exists | Do not use Blue-Green expecting fast rollback for that change |
| Two environments have many custom configs, hard to sync, and lack drift checks | Reduce differences via IaC or pick a single-environment deployment model |
| Long blue retention required but budget is insufficient | Evaluate rollback windows, snapshots/backups, blue rebuild capability, and recovery cost |

Blue-Green is not an automatic fix for destructive migrations, stateful sessions, shared data, or side effects. If these limitations are unresolved, adjust release ordering, add compatibility layers, or choose a strategy matching your constraints.

## 8. Cost and Drift Decision Template

Before each release, record the following so approvers understand cost and rollback conditions:

| Field | What to record |
|---|---|
| Concurrent runtime | From green creation until blue is cleared for removal |
| Blue/green capacity | Replicas/instances, CPU, memory, autoscaling max, and peak load |
| Incremental compute cost | Node/instance/Pod-hours during the rollback window |
| Supporting costs | Databases, caches, queues, storage, networking, observability, and licenses |
| Shared resources | Which dependencies are shared; expected extra load and limits |
| Artifact | Image digest, chart/package version, and build identifier |
| Configuration | IaC revision, manifest/chart values, ConfigMap hash, and policy version |
| Secrets | Secret references/versions and access confirmation; never record secret values |
| Permitted drift | List of environment-specific differences and rationale |
| Unexplained drift | List, owners, remediation, and go/no-go decision |
| Data compatibility | Schema/API/events, replication lag, sessions, and side effects |
| Cutover/rollback | Mechanism, propagation time, operators, and rehearsed duration |
| Rollback window | Start/end times and conditions permitting blue removal |

Example decision: "Run blue and green concurrently for 8 hours; green uses the same signed image digest and same IaC module, with separate subnets and IAM principals per allowlist. Cut over only when green has 6 Ready Pods, smoke tests pass, database connections stay below threshold, and zero unexplained drift exists. Retain blue for 24 hours post-cutover; after that period, remove only when business metrics stabilize and migrations no longer depend on old schemas."

## 9. Practice Lab: Measuring Cost, Finding Drift, and Testing Limitations

Execute in staging or a budget-capped cloud sandbox. Use mock data and accounts/roles unauthorized for real transactions.

1. **Provision blue.** Deploy `v1` with a simulated production Service, metrics, and dashboards. Record capacity, resources, and baseline cost.
2. **Create green.** Using the same pipeline and IaC, release `v2` with a pinned image digest. Record compute, storage, network, and supporting service costs.
3. **Create an intentional difference.** Change an allowed parameter such as hostname or IAM principal; add it to the allowlist. Then introduce an unintended drift in staging, such as differing timeouts or resource requests.
4. **Detect drift.** Run an IaC plan and manifest diff; determine which differences are valid and which must be fixed before cutover.
5. **Verify green.** Confirm health, smoke tests, permissions, schemas, and metrics. Verify smoke tests create no production side effects.
6. **Measure capacity and cost.** Run simulated load against green; calculate incremental cost over the concurrent retention window and compare against budget.
7. **Cutover.** Switch the Service selector or load balancer route to green; measure propagation, requests still hitting blue, and time for green to stabilize.
8. **Test limitations.** Test a session, long-lived connection, or new-data scenario that blue cannot understand; identify conditions making rollback unsafe.
9. **Rollback.** Switch routing back to blue if data is compatible; confirm metrics, sessions, requests, and data are reconciled.
10. **Close rollback window.** Record when blue can be removed, the cost of retaining blue, and evidence supporting closure.

Recording table:

| Metric | Result |
|---|---|
| Pre-release blue cost / day | … |
| Incremental green cost / day | … |
| Incremental DB, network, storage, and observability cost | … |
| Concurrent runtime | … |
| Actual total incremental cost | … |
| Declared valid drift | … |
| Unintended drift detected | … |
| Time to detect and fix drift | … |
| Time for green to reach full capacity/health | … |
| Cutover and propagation time | … |
| Requests/sessions remaining on blue after cutover | … |
| Data / side-effect impact | … |
| Actual rollback time | … |
| Time and rationale for closing rollback window | … |

**Completion criteria:** learners estimate incremental costs with data; distinguish valid config differences from drift; prove green meets capacity and health before cutover; explain limitations around data, sessions, side effects, and traffic; and confirm conditions for retaining/removing blue post-release.

## 10. Checklist Before Choosing and Operating Blue-Green

- [ ] Budget covers two application groups across the full rollback window.
- [ ] Accounted for compute, nodes/clusters, databases, caches, queues, storage, networking, logs/metrics, and licenses.
- [ ] Green has capacity for expected load, not merely smoke tests.
- [ ] Blue and green are built via the same pipeline/IaC; artifacts are digest-pinned.
- [ ] Valid configuration differences are declared; zero unexplained drift remains.
- [ ] ConfigMaps, secret references/versions, IAM, networking, certificates, and policies are verified.
- [ ] Database schemas, events, cache keys, and new data remain compatible with the rollback version.
- [ ] Sessions, WebSockets, gRPC, and connection draining have handling plans.
- [ ] Green smoke tests cause no unintended real side effects.
- [ ] Cutover and rollback mechanisms are rehearsed; propagation time is measured.
- [ ] Dashboards distinguish blue/green and track both technical and business metrics.
- [ ] Go/no-go decision-makers and blue retention duration are defined.
- [ ] Blue is removed only once the rollback window closes and data/operational conditions are met.

**Decision principle:** Blue-Green is worth choosing when the benefits of a thoroughly tested new environment and fast fallback outweigh the cost of maintaining two environments. The decision is trustworthy only once resources are budgeted, drift is controlled, data is verified, and route-switching times are measured under near-production conditions.
