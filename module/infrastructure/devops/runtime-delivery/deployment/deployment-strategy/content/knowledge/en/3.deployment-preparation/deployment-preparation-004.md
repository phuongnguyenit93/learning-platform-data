# Verifying Execution Permissions, Connectivity, Quotas, and Capacity Headroom

## 1. Deployment Preparation Is a Decision Gate

Before releasing a new version, the operations team must prove that the pipeline and workload have sufficient permissions to execute changes, dependencies are reachable, the platform has adequate quotas, and the cluster/cloud has capacity to sustain the service during the transition. This is **deployment preflight**: the set of checks run before allowing a rollout or traffic shift to begin.

An image that built successfully does not prove the system is ready to deploy. For example, a Deployment may update while Pods fail to pull the image due to missing registry permissions; Pods may reach Running status while readiness probes fail to reach the database due to a NetworkPolicy; a Rolling Update may stall because the cluster lacks CPU for surge Pods; or Blue-Green may create the new group only for the load balancer to hit a quota limit when adding new targets or listeners.

The release decision can be viewed as four gates that must all pass:

| Check Gate | Question to Answer | Evidence to Store |
| --- | --- | --- |
| **Execution Permissions** | Which exact identities are allowed to modify Deployments, routes, configuration, schemas, and secrets? | Identities, RBAC/IAM policies, permission check results, namespace/project scope |
| **Connectivity** | Can the pipeline, Pods, and users reach the registry, APIs, databases, queues, gateways, and observability systems? | DNS/TLS/connectivity tests, endpoints, NetworkPolicies/firewalls, smoke tests |
| **Quotas** | Are API, IP, load balancer, storage, CPU, memory, and resource count quotas sufficient? | ResourceQuotas, cloud quotas, limits, current utilization, and alert thresholds |
| **Capacity Headroom** | Is there enough capacity to run version groups concurrently, keep replicas available, and handle load during traffic shifts? | Surge/overlap estimates, node allocatable, requests, HPA, PDB, capacity plan |

Proceed to deployment only when all four gates pass or have an exception approved by the accountable owner with a clearly documented scope and remediation plan. Never use "Pods Running" or "green pipeline" as a substitute for the full assessment.

## 2. Defining Scope and Execution Identities

### 2.1. List Everything the Release Will Touch

First, identify accurately:

- Cluster, cloud account/project/subscription, region, namespace, and target environment.
- Relevant Deployments/StatefulSets, Services, Ingress/Gateways, service mesh routes, and autoscalers.
- Registry, image digest, ConfigMaps, Secrets, and the service account used by the workload.
- Database/schema migrations, queues/topics, caches, object storage, and external services.
- Dashboards, alerts, logs, traces, synthetic checks, and who holds authority to halt or proceed.

Every change needs an owner and a post-apply verification method. This catches overlooked permissions or connections—especially when Blue-Green/Canary adds routes or when migrations run under a different identity than the application deployer.

### 2.2. Check Permissions Using the Exact Identity That Will Run

Distinguish three types of identities:

1. **Operator:** account belonging to an approver or emergency responder.
2. **Pipeline/deployer:** service account, workload identity, or cloud role used to update resources.
3. **Workload runtime:** Kubernetes ServiceAccount or cloud identity used by Pods when accessing databases, queues, secrets, and other services.

These three identities have different permissions. An engineer running an update command with a personal account does not prove the pipeline has the same permissions. Likewise, a deployer having permission to create a Deployment does not mean the Pod is allowed to read Secrets or call cloud APIs.

Minimum checks:

- **Scope:** permissions apply strictly to the required cluster, project, namespace, and resources.
- **Actions:** grant only required verbs such as get/list/watch, create/update/patch, or route-management permissions when required by the strategy.
- **Sensitive resources:** reading Secrets, modifying IAM, creating credentials, editing network policies, and running migrations must be separated, controlled, and audited appropriately.
- **Admission/policies:** check image signing rules, allowed image registries, Pod Security, resource request/limit policies, labels, and security contexts.
- **Indirect permissions:** Pod service account, kubelet/node image pull permissions, registry access, and cloud roles bound to the workload.

For Kubernetes, the following read-only commands help verify context and RBAC:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments -n prod
kubectl auth can-i patch deployments -n prod
kubectl auth can-i get services -n prod
kubectl auth can-i patch services -n prod
kubectl auth can-i get secrets -n prod
kubectl auth can-i --list -n prod
~~~

Run checks using the pipeline's exact kubeconfig/identity or an equivalent authorized identity. `can-i` queries only evaluate RBAC decisions at that moment; they do not guarantee that admission webhooks, quotas, the API server, or cloud APIs will accept the real operation. To inspect a specific ServiceAccount's permissions, use the `--as` impersonation flag (e.g., `system:serviceaccount:prod:deployer`) if the caller has impersonation rights; never borrow or escalate permissions just to run a test.

For cloud environments, confirm the active account/project/subscription and role using provider tools, then check policies at the right scope. Examples:

~~~bash
# AWS
aws sts get-caller-identity

# Google Cloud
gcloud auth list
gcloud config get-value project

# Azure
az account show
~~~

These commands identify the context; they do not prove full permissions on their own. Continue by inspecting role assignments/policies and permissions on specific resources such as clusters, load balancers, registries, databases, secret stores, and networks.

### 2.3. Required Permissions Vary by Deployment Strategy

| Strategy | Primary Orchestration Actions | Permission Checkpoints |
| --- | --- | --- |
| **Recreate** | Update workload to replace the old Pod group with the new group | Deployer can update the workload; new workload runtime can access secrets, registry, and dependencies |
| **Rolling Update** | Update Pod template and monitor rollout | Patch/update permissions on the Deployment or equivalent workload; read status of Pods/ReplicaSets/events to observe |
| **Blue-Green** | Create new group, verify, then switch Service selector or gateway route | Create/update workload groups and modify Service, Ingress, Gateway, or load balancer routes |
| **Canary** | Create canary group and adjust traffic weights via ingress/mesh/cloud LB | Manage subsets/routes/weights; read metrics and revert routes back to stable |

Permission to run database migrations should be treated as a separate privilege. Never grant broad DDL permissions to every Pod just because the pipeline deploys the application. Use a dedicated migration job with its own identity, execution window, logging, and controls; confirm migration completion before enabling features that depend on the new schema.

## 3. Verifying Connectivity from the Real Execution Location

### 3.1. Map the Request Path and the Deployment Path

At least two paths require verification:

**Deployment path:** CI/CD runner → cloud/Kubernetes API → registry → admission/controller → node image pull → Pod startup.

**Serving path:** client → DNS → CDN/WAF/load balancer/Ingress/Gateway → Service/mesh → Pod → database, queue, cache, and dependent services.

There is also an **observability path:** Pod/agent → metrics, logs, traces, alert manager. If this path is broken, the new version may serve traffic while the operations team remains blind to failures.

### 3.2. Layer-by-Layer Verification

| Layer | What to Verify | Common Failure Symptoms |
| --- | --- | --- |
| DNS | Internal service names and external hostnames resolve properly in target environment | NXDOMAIN, wrong IP resolution, stale DNS cache |
| Routing | Routes, subnets, peering, NAT, ingress/egress, and security groups/firewalls are correct | Timeouts, route blackholes, unreachable endpoints |
| NetworkPolicy | Namespace/Pods are permitted to talk to DNS, registry proxy, DB, queue, and telemetry | Pods run, but connections are silently dropped |
| TCP/TLS | Ports are open, certificates valid, hostname/SNI and CA trust correct | Connection refused, handshake errors, expired certificates |
| Identity | Workload identity, token audience, IAM, and dependency permissions are valid | 401/403, invalid token, permission denied |
| Application | APIs, schemas, protocols, timeouts, retries, and connection pools are compatible | 4xx/5xx, timeouts, retry storms, data parsing errors |
| Observability | Metrics/logs/traces are emitted and tagged with release labels | Missing data or inability to distinguish stable/canary |

Test from the exact network namespace or an approved test Pod in the target namespace. Testing from a laptop may traverse different VPNs, proxies, and permissions and does not represent the Pod's path. Avoid printing tokens, passwords, full connection strings, or Secret values to logs and terminal outputs.

Examples of basic checks from an environment equipped with suitable tools:

~~~bash
# Check DNS
nslookup orders-db.prod.svc.cluster.local

# Check TCP to service port
nc -vz orders-db.prod.svc.cluster.local 5432

# Check TLS/HTTP on health endpoint
curl -fsS https://orders.internal.example/health/ready
~~~

Hostnames and ports are illustrative only. Use real endpoints, valid certificates/identities, and never bypass TLS verification just to make a check pass. A successful TCP connection only proves the network handshake; it does not prove authentication, schema permissions, query correctness, or load capacity.

### 3.3. Critical Connections During Rollout

- **Registry:** nodes can pull the exact image digest and authenticate with the registry; check image pull secrets or node/workload registry permissions.
- **Kubernetes API and admission:** pipeline reaches the right cluster/context; webhooks and policy controllers are ready; API versions in manifests remain supported.
- **Ingress/Gateway/service mesh:** controllers are healthy, routes accept configuration, certificates and backend health are valid.
- **Database:** both v1 and v2 can access the schema during overlap; connection pools and max connection limits handle both Pod groups.
- **Queue/event bus:** producers and consumers understand the contract; ACLs, topics, and consumer groups are ready.
- **Secret store:** workloads fetch new secrets; rotation does not revoke credentials still needed by old Pods during the rollback window.
- **Telemetry:** metrics, logs, and traces include version/release/config revision labels; dashboards separate stable from the new version.

Blue-Green requires working connectivity and health checks for both groups before shifting traffic. Canary requires functional weighted routing and version-isolated telemetry. Rolling Update requires both old and new versions to connect simultaneously to dependencies throughout the rollout.

## 4. Checking Quotas and Capacity Headroom

### 4.1. Distinguishing Quotas, Limits, and Capacity

- **Quota** is the maximum allocation permitted by the platform, such as number of LoadBalancers, IPs, volumes, project CPU/memory quotas, or namespace ResourceQuotas.
- **Limit** is the ceiling enforced on a container, Pod, or workload, such as CPU/memory limits, storage limits, or connection caps.
- **Capacity** is the actual allocatable resources available at scheduling time: allocatable CPU/memory on nodes, free subnet IPs, storage space, and dependency serving capacity.

Available ResourceQuota in a namespace does not guarantee free node capacity in the cluster. A cluster with spare CPU still cannot create a new endpoint if the cloud account has exhausted its IP or load balancer quota. Check all three layers.

### 4.2. Checking Quotas and Cluster Health

~~~bash
kubectl -n prod get resourcequota
kubectl -n prod describe resourcequota
kubectl -n prod get limitrange
kubectl get nodes
kubectl describe nodes
kubectl top nodes
kubectl -n prod get pods -o wide
kubectl -n prod get pdb
kubectl -n prod get hpa
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

`kubectl top` requires Metrics Server or an equivalent metrics source. Current CPU/memory usage is only part of the picture; the scheduler places Pods based on resource **requests** and remaining allocatable capacity, not simply average utilization seen on dashboards.

Check additionally:

- Total requests of existing and planned Pods; remaining node allocatable per node type.
- Taints/tolerations, node selectors, affinity/anti-affinity, topology spread, and zone capacity.
- HPA may scale up replicas concurrently with the rollout; PDBs may restrict how many Pods can be disrupted.
- Ephemeral storage, inodes, volume attach limits, CSI capacity, IP addresses, conntrack, and process/file descriptor limits where applicable.
- Cloud quotas for load balancers, target groups/backends, listeners, reserved IPs, disks/volumes, instances, managed databases, NAT gateways, and API rate limits.
- Dependency capacity for databases/queues/external services: connections, throughput, partitions, consumers, IOPS, and request limits.

Quotas must be checked in the exact target account/region/cluster. Remaining quota in staging proves nothing about quota in production.

### 4.3. Calculating Additional Resource Overhead in Advance

For a Deployment currently running **N** replicas, with each Pod requesting **CPU = c** and **memory = m**:

- Rolling Update with **maxSurge = S** may require up to roughly **N + S** Pods during the update; the planned minimum extra request overhead is **S × c CPU** and **S × m memory**.
- With **maxUnavailable = U**, minimum available Pods by rollout configuration may drop to **N − U** during the update. Assess whether that level still satisfies load and SLOs.
- Blue-Green typically requires capacity for two nearly equal groups; if the old group has N Pods and the new group has N Pods, extra capacity is approximately **N × c CPU** and **N × m memory**, excluding supporting systems.
- Canary requires capacity for the canary group and the load it receives. Never assume 5% traffic equals 5% resources: traffic may skew by key/session, canary requests may be heavier, or new Pods may perform worse.
- Recreate typically avoids running two application groups simultaneously, yet still needs capacity to recreate the new group after stopping the old one. This strategy trades a downtime window and the absence of an active old group during startup.

**Example:** Deployment `orders` currently runs 6 replicas; each Pod requests 500m CPU and 1 GiB memory. Rolling Update sets **maxSurge: 2**, **maxUnavailable: 0**. The plan needs capacity for roughly 1 extra CPU and 2 GiB memory for the two surge Pods, on top of existing workload requests. Choosing Blue-Green with 6 new Pods running in parallel requires roughly 3 CPU and 6 GiB memory for the new application group. These figures exclude DaemonSets, sidecars, system overhead, HPA, cache warm-up, migration jobs, traffic spikes, and per-node/zone constraints.

Do not simply sum cluster-wide CPU/memory. A Pod may fail to schedule despite ample total cluster resources if its requests don't fit individual nodes, a required zone lacks nodes, taints/affinity block placement, IPs run out, or volumes fail to attach. Calculate per node pool, zone, and workload group.

### 4.4. PDBs, HPA, and Headroom Can Change the Outcome

- **PodDisruptionBudget (PDB)** governs voluntary disruptions such as node drains; it does not replace Deployment **maxUnavailable** and does not guarantee new Pods can schedule.
- **HPA** can change replica counts mid-rollout. Resource forecasts must account for the maximum replicas reachable during the deployment window, not merely current replicas.
- **Node autoscalers** can add nodes, but require time, cloud quota, subnet IPs, and node startup capacity. Never treat autoscaling as instantaneous capacity unless response times are measured.
- **Topology spread/anti-affinity** may require new Pods to land in different zones or nodes. Headroom concentrated in one zone is insufficient when spread policies demand distribution.
- **Readiness and minReadySeconds** determine when a Pod counts as available; newly created Pods that are not yet ready consume resources without serving traffic.

Set operational headroom thresholds based on load, node scale-out latency, and acceptable risk. Thresholds must have numbers and owners; never apply one fixed reserve percentage to every cluster.

## 5. Using Preflight Results to Choose a Deployment Strategy

| Strategy | Expected Downtime | Overlap / Capacity Need | Critical Preflight Conditions | Risk When Conditions Are Missing |
| --- | --- | --- | --- | --- |
| **Recreate** | Disruption while old group stops and new group starts and is verified | Lower, since two app groups do not run concurrently | Workload update permissions; new image/config/dependencies ready; downtime approved; health checks before opening traffic | Service has no healthy backends; if new version fails, recovery takes longer |
| **Rolling Update** | Very low if sufficient replicas, readiness, capacity, and graceful shutdown exist | Requires headroom per maxSurge; v1/v2 coexist | Deployment update permissions; registry/network/DB support both versions; sufficient requests and Pod IPs | Rollout stalls, insufficient available Pods, compatibility bugs affect a subset of requests |
| **Blue-Green** | Typically very low on successful route switch; brief drops possible for open connections/sessions | High, often near double app capacity during overlap | Permissions to create new group and switch Service/gateway/LB; sufficient route/target/IP quota; both groups healthy; schema compatible | Cannot create new group or route; all traffic switches to an under-provisioned group |
| **Canary** | Very low when shifting traffic by weight with ability to revert to stable | Requires canary capacity plus stable headroom; may need extra gateway/mesh resources | Permissions to adjust weighted routes; per-version telemetry; dependencies handle test load; weight increase/decrease works | Cannot observe version-specific errors; canary overloads or data-write side effects impact whole system |

Select the strategy based on downtime SLOs, capacity headroom, traffic orchestration capabilities, and risk tolerance. If quotas or capacity are insufficient for Blue-Green, add capacity, scale down the new group in a controlled manner, or select another strategy after evaluating downtime. Never arbitrarily slash resource requests to force Pods to schedule, as that causes CPU throttling/OOMs and defeats safety goals.

## 6. Verifying Health Before Shifting Traffic

### 6.1. Distinguishing Health Check Types

- **Startup probe:** gives slow-starting applications time to initialize; until startup succeeds, Kubernetes suspends normal liveness/readiness checks.
- **Readiness probe:** determines whether a Pod is ready to receive traffic. Unready Pods are excluded from normal Service endpoints.
- **Liveness probe:** determines whether the process must be restarted. Overly sensitive probes or checks tied to external dependencies can trigger cascading restarts.
- **Smoke test:** sends controlled business requests through the intended access path to test real integration.
- **Synthetic/telemetry gate:** measures errors, latency, and business signals across a sufficient sample window before raising traffic weights.

Health checks should reflect the application's ability to serve requests, not merely that a process is alive. Likewise, do not make every optional dependency a hard readiness condition; a non-critical analytics service failing should not pull the entire orders API out of traffic.

### 6.2. Checking Kubernetes Status and Endpoints

~~~bash
kubectl -n prod rollout status deployment/orders --timeout=5m
kubectl -n prod get deployment orders
kubectl -n prod get pods -l app=orders
kubectl -n prod describe pods -l app=orders
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Inspect Ready, Available, restart counts, probe failures, image digests, scheduling events, and live endpoints. Do not shift traffic merely because Deployment `observedGeneration` updated; confirm new replicas are Ready, endpoints are published, and requests through the gateway succeed.

### 6.3. Health Gate Criteria

Before starting, define thresholds for:

- Ready Pod ratio and Available replica count.
- HTTP 5xx, timeouts, error rates, and p95/p99 latency.
- Business success rate, duplicate orders, failed transactions, or dead-lettered messages.
- Database connections, locks, slow queries, CPU/IOPS, and migration progress.
- Queue lag, retries, circuit breakers, and downstream errors.
- CPU/memory, throttling, OOMKilled events, restarts, and autoscaler activity.

For example, the deployment team may require: all canary Pods Ready, order create/read smoke tests passing, 5xx rate within SLO, and p95 showing no significant regression over stable within a sufficient sample window. Specific numeric thresholds must match the service's baseline and SLO; never copy numbers mechanically from another system.

## 7. Rehearsing Traffic Shifts and Rollback Paths

### 7.1. Rolling Update

Rolling Update uses the Deployment controller to replace Pods in batches. Example configuration:

~~~yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Preflight must prove the cluster has enough requests for surge Pods, dependencies accept v1/v2 simultaneously, and readiness probes are accurate. During the rollout, watch rollout status, available Pods, endpoints, and telemetry. If new Pods fail to become Ready, pause progress and diagnose image/config/permission/network/capacity causes before deciding to roll back.

### 7.2. Blue-Green

Blue-Green maintains the active blue group alongside the new green group. Before switching routes:

1. Verify green has full replicas, exact image digest, and config revision.
2. Run health checks and smoke tests against green via a test-only access path.
3. Verify quota/capacity is adequate for full load once green takes 100% traffic.
4. Confirm Service selector, gateway, or load balancer target switching works and post-switch state is observable.
5. Keep blue ready throughout the rollback window, provided schemas and data remain compatible.

In Kubernetes, switching a Service selector is a straightforward orchestration method; in cloud environments, you may switch target groups or backend pools. Account for connection draining, session affinity, DNS/caching, and long-lived connections, as in-flight requests do not switch instantaneously.

### 7.3. Canary

Canary directs a portion of traffic to the new group—for instance 5%—and ramps up as health gates pass. Standard Kubernetes Service selectors do not split traffic weights accurately; an ingress controller, service mesh, or cloud load balancer supporting weighted routing is required. Preflight must verify route-editing permissions, controller health, healthy backends on both sides, version-split metrics, and capacity as weights change.

Never increase traffic on a fixed timer if signals haven't passed. When errors cross thresholds, reduce weight to 0 or route back to stable, confirm traffic genuinely leaves canary, and then analyze. Canary limits request blast radius, but it does not completely isolate side effects if both versions share the same database, queue, or external services.

### 7.4. Rollback Is a Preflight Check

Before releasing, answer:

- By what action can traffic be reverted to the old version, and which identity holds permission to run it?
- Are the old image, configuration, secrets, and routes still available?
- Can the old version run against the schema and data created by the new version?
- Will old credentials, certificates, API contracts, or topics be revoked during the rollback window?
- If a migration is irreversible, who authorizes roll forward and what data repair plan exists?
- Have backups/PITR been tested for restorability and restore duration?

Deployment rollback commands only restore the Deployment's Pod template revision if that revision remains in history. They do not undo database migrations, emitted messages, written data, or independent cloud route/config changes. When data has changed incompatibly, rolling forward may be safer than rolling back the application. Use the Expand–Migrate–Contract pattern: expand the schema compatibly first, migrate data in a controlled manner, and remove old structures only after the need to run the old version has passed.

## 8. Evidence-Based Go/No-Go Process

A practical preflight can be structured into the following phases:

| Phase | Action | PASS Condition |
| --- | --- | --- |
| 1. Lock release | Record image digest, config revision, migration, namespace/cluster, and strategy | All components and owners identified |
| 2. Check permissions | Verify pipeline identity, runtime identity, and route/migration permissions | No missing required permissions; accurate scope |
| 3. Check connectivity | Test registry, API, DNS, TLS, DB, queue, gateway, telemetry | Required paths work from the target environment |
| 4. Check quotas | Reconcile namespace quotas, cloud quotas, IP/LB/storage, and API limits | Quota available for planned resources plus headroom |
| 5. Check capacity | Calculate surge/overlap, requests, node/zone placement, HPA/PDB | New Pods can schedule while maintaining SLOs |
| 6. Check data | Verify migrations and v1/v2 compatibility, backup/restore, side effects | Viable rollback or roll-forward path exists |
| 7. Check health/traffic | Probes, smoke tests, route weights, and dashboards | New version verifiable before and after receiving traffic |
| 8. Decision | Record PASS/FAIL, exceptions, accountable owner, and timestamp | Authorized owner approves release start |

**NO-GO** when required permissions are missing, essential dependencies are unreachable, quotas/capacity are insufficient, Pods cannot schedule, health gates cannot be measured, or no data-handling path exists for rollback. Document evidence and remediation owners; never proceed simply because the release window is about to close.

## 9. Hands-On Lab: Preflight for the Orders Service

**Scenario:** The `orders` service runs 4 replicas in the `prod` namespace. The team plans to release v2 and is considering Rolling Update, Blue-Green, or Canary. v2 uses a new ConfigMap, accesses a database and queue, and operations has per-version dashboards.

### Part A – Checking Identities and Permissions

1. Confirm the kube context and target namespace.
2. Run `kubectl auth can-i` using the deployer identity to check Deployment read/patch permissions and Service/route update permissions if choosing Blue-Green/Canary.
3. Verify the Pod's runtime ServiceAccount can read required secrets and the workload identity has permission to call dependencies.
4. Build a table of who is authorized to run migrations and who is authorized to shift traffic.

**Required output:** identity, scope, passing/missing permissions, evidence, and accountable owner.

### Part B – Checking Connectivity

1. From the target namespace, test DNS and TLS to database and queue endpoints.
2. Verify nodes can pull the v2 image from the registry.
3. Verify Ingress/Gateway/service mesh routes and certificates.
4. Send smoke tests to the new backend without opening user traffic.
5. Confirm metrics/logs/traces appear with the `v2` version label.

**Required output:** endpoints, verification methods, results, errors, and remediation steps; do not save secrets/tokens in reports.

### Part C – Calculating Quotas and Capacity

1. Gather Pod CPU/memory requests and per-node/zone allocatable capacity.
2. Inspect ResourceQuotas, LimitRanges, PDBs, HPA, and events.
3. For Rolling Update with `maxSurge: 1`, estimate headroom for one Pod.
4. For Blue-Green with 4 new Pods, estimate capacity for the green group running in parallel.
5. For Canary with 1 Pod, evaluate its ability to absorb test load and scale to subsequent traffic weights.
6. Verify cloud quotas/IPs/LBs/storage and database/queue capacity.

**Required output:** current figures, incremental demand, headroom, scheduling constraints, and PASS/FAIL conclusion.

### Part D – Rehearsing Traffic Shifts and Rollback

1. Deploy v2 in a lab environment or a group not receiving live user traffic.
2. Wait for startup/readiness, run smoke tests, and compare telemetry.
3. Shift a portion of traffic via weighted routing if supported; verify observed traffic ratios.
4. Simulate a v2 failure, dial traffic back to stable, and confirm requests succeed again.
5. Inspect data written by v2 and determine whether application rollback remains compatible.
6. Record detection time, route-switch time, recovery time, and improvement items.

**Completion criteria:** learners deliver an evidence-backed Go/No-Go decision; explain permissions, connectivity, quotas, and headroom required for each strategy; prove health gates and traffic shifting work; and articulate rollback limitations once data has changed.

## 10. Pre-Deploy Button Checklist

### Permissions

- [ ] Target cluster/account/project/namespace confirmed.
- [ ] Pipeline identity has exact permissions to update workloads and read rollout status.
- [ ] Permissions to switch Service/Ingress/Gateway/weighted routes verified for the chosen strategy.
- [ ] Workload identity, registry pull, and secret access verified.
- [ ] Migration permissions separated, owned, and audited.

### Connectivity

- [ ] DNS, routing, firewall/security groups, and NetworkPolicies are accurate.
- [ ] Registry and Kubernetes/cloud APIs are reachable from pipeline/nodes.
- [ ] Database, queue, cache, and dependent services are reachable from target Pods.
- [ ] TLS/certificates, tokens, and IAM work properly.
- [ ] Health endpoints, gateways/routes, and telemetry are observable.

### Quotas and Resources

- [ ] ResourceQuota, LimitRange, and cloud quotas are sufficient.
- [ ] Requests/allocatable calculated per node pool and zone.
- [ ] `maxSurge` or Blue-Green/Canary overlap overhead calculated.
- [ ] HPA, PDB, topology spread, IPs, volumes, and autoscalers evaluated.
- [ ] Database/queue and dependencies have capacity for elevated load during rollout.

### Health and Recovery

- [ ] Startup/readiness/liveness probes have accurate semantics.
- [ ] Smoke tests and traffic pause/increase criteria defined.
- [ ] Dashboards compare stable and new release separately.
- [ ] Schema and data compatible throughout the rollback window.
- [ ] Rollback/roll-forward actions, operators, and trigger conditions defined.

**Key takeaway:** permissions allow the action, connectivity lets the action reach the right destination, quotas allow creating the resources, and capacity keeps the system operating through the transition. All four conditions must be verified before selecting and executing Recreate, Rolling Update, Blue-Green, or Canary. Thorough deployment preparation turns a release into a sequence of steps that are measurable, stoppable, and recoverable.
