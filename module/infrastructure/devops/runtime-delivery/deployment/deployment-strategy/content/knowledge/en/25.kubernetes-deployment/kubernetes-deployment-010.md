# Identifying When Ingress, Service Mesh, or Additional Rollout Controllers Are Needed

> **Chapter:** Kubernetes Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** Selecting the right routing and orchestration layer for Recreate, Rolling Update, Blue-Green, and Canary; determining when native Kubernetes Services/Deployments suffice, when Ingress or Gateway API is needed, when a service mesh is needed, and when a progressive delivery controller is warranted.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the roles of Kubernetes Service, Ingress/Gateway API, service mesh, and rollout controllers.
2. Identify requirements for north-south traffic, east-west traffic, and progressive delivery.
3. Recognize the limits of native Deployment when traffic weights, analysis gates, or automated promotion are needed.
4. Choose Ingress/Gateway, service mesh, or a rollout controller based on actual requirements.
5. Understand required integrations between rollout controllers and routing components.
6. Avoid having multiple controllers claim ownership of the same resource or overwrite each other's configurations.
7. Design Recreate, Rolling Update, Blue-Green, and Canary with health checks, metrics, and rollback.
8. Evaluate operational cost, security, latency, and debuggability before adding infrastructure layers.

## 2. Start from Traffic Requirements, Not Tool Names

Kubernetes offers several traffic- and rollout-related components. They do not fully replace one another because they solve problems at different layers.

An external user HTTP request path typically traverses:

~~~text
Client
  |
  v
DNS / WAF / Cloud Load Balancer
  |
  v
Ingress Controller or Gateway
  |
  v
Kubernetes Service
  |
  v
Pod
~~~

A request between two services inside the cluster may traverse:

~~~text
Service A Pod
  |
  v
Mesh proxy / node dataplane (if present)
  |
  v
Service B
  |
  v
Service B Pod
~~~

A progressive rollout controller operates at the orchestration layer:

~~~text
Git / Release pipeline
        |
        v
Deployment or Rollout resource
        |
        v
Progressive delivery controller
        |
        +----> Ingress / Gateway / Service Mesh
        |
        +----> Metrics / Analysis provider
        |
        v
Pause / Promote / Abort / Rollback
~~~

Three questions identify the right components:

- Do users need an HTTP/HTTPS entry point with TLS and host/path routing?
- Do internal services need unified identity, mTLS, traffic policies, and consistent telemetry?
- Do releases need percentage traffic splitting, metric evaluation, automated pausing, or step-by-step promotion?

If you only need to run an application with a few replicas and basic Rolling Updates, native Kubernetes Deployment and Service may already suffice. Never introduce a mesh or rollout controller merely because the system runs on Kubernetes.

## 3. Distinguishing the Four Foundational Components

| Component | Primary responsibility | Typical scope | Does not replace |
|---|---|---|---|
| Kubernetes Service | Provides stable address and distributes traffic to Pod endpoints | In-cluster, L4 | Host/path routing, TLS policies, progressive analysis |
| Ingress / Gateway API | Routes inbound cluster traffic by host, path, TLS, and policies | North-south traffic | Full release lifecycle orchestration |
| Service mesh | Manages service-to-service communication, identity, mTLS, telemetry, and traffic policies | East-west traffic; may integrate ingress gateway | Does not replace rollout controllers by default |
| Progressive rollout controller | Orchestrates deploy steps, metric analysis, pause, promote, and abort | Release lifecycle | Needs a compatible traffic router and metrics provider for splitting and evaluation |

### 3.1. Kubernetes Service

A Service provides a stable endpoint for a group of Pods matched by a label selector. It serves internal communication and distributes traffic to eligible endpoints.

Common types:

- `ClusterIP`: in-cluster access.
- `NodePort`: exposes a port on nodes.
- `LoadBalancer`: requests load balancer integration from cloud/platform.
- `ExternalName`: maps Service name to external DNS.

Standard Services do not provide percentage traffic weights across two app versions. If two Services point to two different Deployments, backend selection must be handled by a separate routing layer or orchestration mechanism.

### 3.2. Ingress and Ingress Controller

Ingress is an API describing inbound HTTP/HTTPS rules such as hostnames, paths, and backend Services. An Ingress Controller watches Ingress resources and configures the underlying proxy/load balancer accordingly.

Distinguish:

- **Ingress resource:** route declaration.
- **Ingress Controller:** enforces routes on NGINX, cloud load balancers, or another implementation.

Creating an Ingress resource without a matching controller installed will not produce a working entry path.

Ingress fits when you need:

- A unified HTTP/HTTPS entry point for multiple services.
- Host-based or path-based routing.
- TLS termination.
- Selected L7 policies like redirects, headers, or auth integration depending on controller.
- Wiring external load balancers into Kubernetes Services.

The Ingress API is stable, though focused on basic routing models. For advanced routing and role separation, Gateway API is worth evaluating for new designs. Real capabilities still depend on the installed Gateway controller and implementation support.

### 3.3. Gateway API

Gateway API models traffic ingress and routing via resources such as:

- `GatewayClass`: class of implementation providing Gateways.
- `Gateway`: listeners, ports, protocols, hostnames, and entry config.
- `HTTPRoute`: HTTP matching and routing rules.
- `GRPCRoute`, `TCPRoute`, or other route types: depending on API version and implementation support.

Gateway API cleanly separates platform/network owners from application owners in many organizations. For instance, platform teams manage Gateways/listeners while application teams manage `HTTPRoute` resources attached to their services.

Gateway API can represent weighted backends via `weight` inside `backendRefs`. Verify whether your actual controller supports the required route types, filters, cross-namespace references, and features. Having the API CRD installed does not mean every implementation supports every capability.

### 3.4. Service Mesh

A service mesh provides a management layer for inter-service communication, typically comprising data-plane proxies or node-level dataplanes and a control plane.

Common capabilities:

- Service identity and mTLS.
- Service-to-service communication policies.
- Retries, timeouts, and circuit breaking depending on implementation.
- Request, latency, and error telemetry.
- Traffic splitting/weighting across subsets or destinations.
- Fault injection and traffic mirroring for controlled testing.
- Egress policies and optional ingress gateway functionality.

A mesh pays off when many services require uniform communication policies and security. Meshes are not automatically required for every cluster. With only a few simple services, proxy overhead, certificate lifecycles, control plane ops, policies, and debugging complexity can outweigh benefits.

### 3.5. Progressive Rollout Controllers

Native Kubernetes Deployment supports `Recreate` and `RollingUpdate`. It manages ReplicaSets, replica counts, readiness, and Pod replacement progression. It does not analyze business metrics to decide Canary promotion or provide L7 traffic weights between versions.

Progressive delivery controllers add staged rollout lifecycles, such as:

- Creating or updating the Candidate.
- Waiting for readiness and health checks.
- Shifting partial traffic.
- Running analysis/metric queries.
- Pausing for operator approval.
- Stepping weights up incrementally.
- Aborting or promoting when gates pass.

Ecosystem examples include Argo Rollouts and Flagger. These controllers integrate with traffic routers such as Ingress Controllers, Gateway API implementations, or service meshes, and typically with metrics providers like Prometheus. They cannot conjure weighted routing if the underlying router lacks support.

## 4. When Is Ingress or Gateway Needed?

Use Ingress/Gateway when applications need a managed HTTP/HTTPS entry point into the cluster with centralized hostnames, paths, TLS, or policies.

### 4.1. North-South Traffic Needs

Examples:

- `api.example.com` routes to API Service.
- `shop.example.com` routes to frontend Service.
- `/payments` routes to payment Service.
- TLS termination and certificate management.
- HTTP-to-HTTPS redirects.
- Rate limiting or auth integration per controller policy.
- Separating public routes from internal routes.

If an application communicates solely within the cluster without needing an HTTP entry point, Ingress may be unnecessary. If exposing only a raw TCP service, consider Service `LoadBalancer`, Gateway API `TCPRoute`, or an appropriate L4 solution rather than forcing HTTP Ingress.

### 4.2. Can Ingress Handle Canary?

Some Ingress Controllers provide Canary features via annotations or custom configs, routing a fraction of requests to a Candidate Service.

However:

- Weighted Canary is not portable behavior guaranteed across all Ingress Controllers.
- Annotations from one controller may be ignored by another.
- Verify how weight splitting, cookie/header affinity, and sessions behave.
- Confirm real traffic reaches the Candidate before trusting metrics.
- Define who updates weights and who owns the Ingress resource.

If a rollout controller mutates annotations/routes, establish explicit ownership conventions. Never let GitOps repeatedly overwrite weights updated by the rollout controller.

### 4.3. When Is Gateway API Worth Considering?

Gateway API is worth evaluating when:

- You want structured routing with clear ownership split between platform and app teams.
- You need more route/protocol types than basic Ingress offers.
- You need weighted backends through a standardized API.
- You want structured management of listeners, hostnames, route attachments, and policies.
- You are designing a new routing architecture and implementation maturity is adequate.

Do not migrate solely because the API name is newer. Verify controller conformance, observability, policy integrations, migration effort, and operational readiness first.

## 5. When Is a Service Mesh Needed?

A service mesh primarily addresses workload-to-workload communication. A clear signal arises when many services need uniform policies that are hard to implement individually in every app.

### 5.1. Signals That a Mesh Adds Value

- Many services require mTLS and workload identity.
- Allow/deny policies are needed across namespaces or workloads.
- Uniform per-call latency/error telemetry is needed.
- Consistent retries/timeouts/circuit breaking are required.
- Service-to-service Canary traffic splitting is needed.
- Internal traffic mirroring across versions is needed.
- Multiple teams are duplicating custom networking logic inconsistently.
- East-west security requirements exceed what L3/L4 `NetworkPolicy` covers.

### 5.2. A Mesh Is Not Automatically Required for Inbound Traffic

A service mesh may include an ingress gateway, yet both mesh and ingress gateway still need configuration. If an organization already operates an Ingress/Gateway Controller for external traffic, you can keep it and route internal traffic through the mesh.

Architecture may look like:

~~~text
External client
     |
     v
Cloud LB / WAF
     |
     v
Ingress or Gateway
     |
     v
Frontend Service
     |
     v
Mesh dataplane
     |
     v
Backend Service
~~~

Avoid letting multiple proxy layers independently perform TLS termination, retries, or timeouts without clear ownership. Two retry layers can amplify request storms; mismatched gateway and mesh timeouts can sever requests before backends finish.

### 5.3. Operational Costs and Risks of a Mesh

Before installing a mesh, evaluate:

- CPU/memory and latency overhead from proxies/dataplanes.
- How sidecar injection or ambient dataplanes are managed.
- Control plane availability and upgrades.
- Certificate issuance, rotation, and trust roots.
- Fail-open/fail-closed behavior if the control plane fails.
- Complexity of debugging requests across multiple proxies.
- Compatibility with protocols, WebSockets, gRPC, and streaming.
- Impact on observability, tracing, and metric cardinality.
- Migration paths, rollback, or disabling the mesh.

A mesh boosts east-west traffic control, while adding an infrastructure layer requiring ongoing operation.

## 6. When Is an Additional Rollout Controller Needed?

Native Kubernetes Deployment suffices for many workloads. Add a progressive rollout controller when release requirements exceed count-based Pod replacement and basic health checks.

### 6.1. Native Deployment Suffices When

- Only Recreate or Rolling Update is needed.
- Readiness/liveness/startup probes accurately reflect Pod health.
- Percentage traffic splitting between versions is unnecessary.
- Rollback via revisions/manifests and clear runbooks is sufficient.
- Automated SLO/business metric analysis per release is not needed.
- Simple pipelines can verify rollout status and run smoke tests.

### 6.2. Signals That Progressive Delivery Is Needed

- You want Canary steps like 1%, 5%, 10%, 25%, 50%, 100%.
- You want pauses between steps for observation or approval.
- You want automated aborts when error rates/latency/burn rates breach thresholds.
- You want Blue-Green with pre-promotion and post-promotion analysis steps.
- You want Stable/Candidate separated in metrics.
- You want integrated analysis templates, metric providers, and rollback policies.
- Many services need a uniform progressive rollout standard.
- Manual weight edits are error-prone or hard to audit.

### 6.3. Rollout Controllers Do Not Replace Routers

Controllers orchestrate release state. Traffic routers move requests to backends. Metrics providers supply analysis signals.

~~~text
Progressive rollout controller
       |                    |
       v                    v
Traffic router          Metrics provider
(Ingress/Gateway/Mesh)  (Prometheus etc.)
       |                    |
       v                    v
Stable + Candidate      Analysis result
       |                    |
       +---------+----------+
                 |
                 v
         Pause / Promote / Abort
~~~

Without a router supporting weighted traffic, a controller cannot achieve true request-percentage Canary solely by scaling replicas. Without version-tagged metrics, the controller may lump Stable and Candidate together during evaluation.

## 7. Quick Selection Matrix

| Requirement | Kubernetes native | Ingress/Gateway | Service mesh | Rollout controller |
|---|---|---|---|---|
| Simple internal service | Sufficient | Optional | Optional | Optional |
| Expose external HTTP/HTTPS | Service + Pods | Needed | Can provide gateway, optional | No |
| Host/path/TLS routing | Partial via appropriate Service type | Suitable | Can integrate ingress gateway | Not directly |
| mTLS across many services | Not built into Services | Not primary purpose | Suitable | No |
| East-west retry/timeout policies | Mostly app/client-side | Some inbound policies per controller | Suitable | No |
| Blue-Green backend switching | Manual via Service selector | Routes to Blue/Green | Routes across destinations | Useful for orchestration |
| Weighted Canary | Not native to Deployment | Yes if controller supports | Yes if mesh supports | Orchestrates steps/analysis |
| Automated SLO-based promotion | Custom pipeline | Routes only, doesn't evaluate SLO | Provides telemetry/traffic policies | Suitable |
| Internal traffic mirroring | Not native to Service | Not primary purpose | Can support | Can coordinate per integration |

## 8. Mapping to the Four Deployment Strategies

### 8.1. Recreate

Recreate stops old Pods before creating new Pods. Native Deployment already supports this strategy.

A separate rollout controller is usually unnecessary if:

- Downtime is acceptable.
- Startup duration is measured.
- Readiness and smoke tests suffice to confirm service recovery.
- A clear recovery runbook exists.

Ingress/Gateway is still required if accepting external traffic. Service mesh is needed only for independent internal requirements. Recreate itself does not require a mesh or Canary controller.

### 8.2. Rolling Update

Rolling Update replaces Pods in batches and waits for new replicas to become Available. Native Deployment supports:

- `maxSurge`.
- `maxUnavailable`.
- `minReadySeconds`.
- `progressDeadlineSeconds`.
- `readinessProbe` and other probes.

For typical applications, this is often sufficient. Add a rollout controller if you need per-release metric analysis and automated proceed/halt decisions. Ingress/Gateway is not required for internal Rolling Updates, though normally needed for inbound traffic.

### 8.3. Blue-Green

Blue-Green runs two independent versions and shifts traffic from Blue to Green.

Options include:

- Two Deployments and two Services.
- Ingress/Gateway routes switching backends.
- Service mesh routes switching destinations.
- A rollout controller orchestrating pre-promotion analysis, cutover, and rollback.

If switching solely via Service selector, remember selector updates affect all matching traffic concurrently. To test Green in isolation, expose a controlled internal route/host and verify tests actually hit Green.

### 8.4. Canary

Canary shifts partial traffic to Candidate and ramps up based on observation.

Normally requires three capabilities:

1. Isolated Stable and Candidate backends.
2. A traffic router capable of required weight/header/cookie splitting.
3. Metrics/analysis able to evaluate Candidate independently.

An Ingress Controller may suffice if it offers matching Canary features. Gateway API can supply weighted backends if the implementation supports them. Service meshes can split internal or ingress traffic via route policies. Rollout controllers orchestrate steps, analysis, pauses, and aborts.

No single architecture fits every cluster. Choose routers based on where traffic must be controlled, then add a controller if automating progressive release lifecycles.

## 9. Example: Ingress for Inbound HTTP

Basic Ingress routing a hostname to a Service:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout-api
  namespace: production
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - checkout.example.com
      secretName: checkout-tls
  rules:
    - host: checkout.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: checkout-api
                port:
                  number: 8080
~~~

The manifest requires an Ingress Controller matching the declared class. The TLS secret must exist and hold a valid certificate. This Ingress illustrates basic routing only; it contains no weighted Canary.

Some controllers support Canary via custom annotations. Read your running implementation's docs and test behavior before letting a rollout controller mutate weights.

## 10. Example: Gateway API Weighted Route

Example `HTTPRoute` splitting traffic between two Services:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-api
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 8080
          weight: 90
        - name: checkout-canary
          port: 8080
          weight: 10
~~~

In this example, weights express an intended 90/10 traffic split. Confirm the Gateway controller supports the API version and weighted `backendRefs`; real distribution still depends on request patterns, session affinity, and implementation. With sticky sessions, user groups stay on one backend, so observed request shares need not match 90/10 over every window.

If a rollout controller manages weights, prevent another GitOps process from resetting `HTTPRoute` back to 100/0. Keep static fields in Git and grant weight updates to the rollout controller under a documented ownership model.

## 11. Example: Service Mesh Traffic Split

Inside a mesh, routing can split internal requests across two destinations or subsets. Conceptual Istio example:

~~~yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout-api
  namespace: production
spec:
  hosts:
    - checkout-api
  http:
    - route:
        - destination:
            host: checkout-api
            subset: stable
          weight: 90
        - destination:
            host: checkout-api
            subset: canary
          weight: 10
~~~

For this example to work, the mesh needs matching destination/subset definitions—typically via `DestinationRule` and workload labels. This is Istio-specific, not a standard Kubernetes API or universal across all meshes.

Traffic splits apply only to requests traversing the mesh dataplane and matching routes. Requests bypassing proxies, hitting Pod IPs directly, or egressing the mesh may bypass the policy. Verify proxy injection/dataplane enrollment and active routes.

## 12. Example: Rollout Controller Orchestrating Canary

A progressive delivery controller can express traffic ramp steps and analysis windows. The following pseudocode illustrates the concept:

~~~yaml
steps:
  - setWeight: 5
  - pause:
      duration: 5m
  - analysis:
      template: checkout-canary-health
  - setWeight: 20
  - pause:
      duration: 10m
  - analysis:
      template: checkout-canary-health
  - setWeight: 50
  - analysis:
      template: checkout-canary-health
  - setWeight: 100
~~~

This is conceptual pseudocode, not a literal manifest for a specific controller. Argo Rollouts, Flagger, and others have their own schemas, traffic routing integrations, and analysis resources.

A solid policy should define:

- Minimum sample size per metric.
- Adequately long observation windows.
- Hard error rate/latency thresholds.
- Business correctness gates.
- Timeouts and pause limits.
- Behavior when the metrics provider loses data.
- Clear abort/rollback targets.
- Authorized manual approvers when policy requires human resume.

## 13. Common Pitfalls When Combining Controllers

### 13.1. Two Controllers Claiming the Same Field

For instance, GitOps keeps resetting weight to 100/0 while the rollout controller updates it to 90/10. Traffic oscillates or the Canary never receives its intended weight.

Fixes:

- Assign explicit owners per resource/field.
- Use narrowly scoped ignore/diff policies where appropriate.
- Separate static manifests from dynamic fields.
- Inspect managed fields or controller statuses.
- Never force ownership to mask conflicts.

### 13.2. Readiness Does Not Mean Traffic Split Works

Candidate Pods being Ready only proves probes passed. It does not prove Ingress/Gateway/Mesh routes requests to the Candidate.

Verify via:

- Response version/build ID on a protected test route.
- `track`/`version` metric labels.
- Traces showing actual destination.
- Router status/config.
- Dedicated Candidate request counts.

### 13.3. Metrics Failing to Separate Stable and Candidate

If Prometheus queries only measure overall service totals, Stable carrying 95% of traffic can hide regressions in the Canary. Tag metrics with `version`/`track` and check denominators/traffic mix.

### 13.4. Retries Can Amplify Failures

Gateways, meshes, and applications can all retry. If each layer retries independently, one failing request triggers cascading backend calls and surges load. Define a single retry strategy with one owner, capped attempts, and an overall deadline.

### 13.5. Session Affinity Skews Canary Ratios

Cookie/header affinity pins users to one backend long-term. A 10% weight need not yield 10% of users or 10% of transactions across cohorts. Analyze by user/tenant/transaction and verify how the router distributes load.

### 13.6. Cross-Region Routing Is Not Solved Automatically

Ingress/Gateway inside one cluster does not orchestrate multi-region traffic. You need a global load balancer/DNS/failover layer with regional health/routing rules. Rollout controllers typically operate at cluster/application scope; define cross-region promotion scope explicitly.

## 14. Component Selection Decision Tree

~~~text
Does the application need traffic from outside the cluster?
  |
  +-- No --> Native Service/Deployment may suffice
  |
  +-- Yes --> Need HTTP/HTTPS host/path/TLS?
                |
                +-- Yes --> Ingress or Gateway API
                |
                +-- No --> Service LoadBalancer / appropriate L4 Gateway

Do many services need mTLS, identity, policies, and east-west telemetry?
  |
  +-- No --> No need for service mesh just to deploy
  |
  +-- Yes --> Evaluate service mesh and operational costs

Need weighted or header-based traffic splitting between Stable/Candidate?
  |
  +-- No --> Deployment RollingUpdate may suffice
  |
  +-- Yes --> Pick a router supporting splits:
                Ingress controller / Gateway API / Service mesh

Need automated metric analysis, pause, promote, abort?
  |
  +-- No --> Pipelines and manual workflows may suffice
  |
  +-- Yes --> Progressive rollout controller + router + metrics
~~~

## 15. Reference Architecture Scenarios

### Scenario A — Internal API, Three Replicas

Requirements: service called only inside the cluster, deployed via Rolling Update, with readiness probes and rollback on rollout failure.

Suitable architecture:

- Native Deployment.
- `ClusterIP` Service.
- Startup/readiness/liveness probes.
- CI pipeline verifying rollout status and internal smoke tests.

No clear reason to add Ingress, mesh, or a rollout controller.

### Scenario B — Public API with Multiple Hostnames

Requirements: public HTTPS, multiple domains, path routing to Services, centralized inbound certs and policies.

Suitable architecture:

- Deployment + Service.
- Ingress Controller or Gateway API.
- TLS/certificate management.
- Monitoring at gateway and application.

Service mesh is added only if independent east-west requirements exist.

### Scenario C — Many Microservices Requiring mTLS

Requirements: dozens of services communicating internally needing workload identity, mTLS, policies, and unified telemetry.

Architecture to consider:

- Service mesh for east-west traffic.
- Ingress/Gateway for north-south if needed.
- Native Deployment for simple rollouts.
- Progressive rollout controller if automated Canary/Blue-Green is required.

The mesh does not have to own every inbound route; it can integrate behind existing Gateways/Ingress.

### Scenario D — Checkout Needing SLO-Driven Canary

Requirements: new pricing release starting at 5%, ramping incrementally based on error rate, p95 latency, and amount mismatches; auto-abort on breach.

Architecture needed:

- Separate Stable and Candidate.
- Ingress/Gateway or mesh with weighted routing.
- Metrics distinguishing `track`/`version`.
- Progressive rollout controller with analysis and abort.
- Business correctness metrics independent of HTTP health.
- Rollback runbook and side-effect reconciliation.

Ingress alone cannot evaluate SLOs automatically; a rollout controller alone cannot split traffic without a router and metrics provider.

## 16. Assessing Costs Before Adding an Infrastructure Layer

| Criterion | Ingress/Gateway | Service mesh | Rollout controller |
|---|---|---|---|
| Purpose | Entry routing | Service-to-service policy | Release orchestration |
| Operational components | Controller, load balancer, certificates | Control plane, dataplane, certificates | Controller, CRDs, analysis provider, router integration |
| Resource impact | Proxy/LB and controller | Proxy/node dataplane, control plane | Usually lighter than mesh, adds control-plane/CRDs |
| Config risks | Misconfigured routes/TLS/policies | Misconfigured mTLS/policies/timeouts/retries | Misconfigured promotion/abort/ownership |
| Debugging | DNS, TLS, routes, backends | Multiple hops and proxies | Rollout state and metric analysis |
| Primary value | Inbound management | East-west security/observability | Controlled progressive delivery |

Before deploying, answer:

- Who is on-call for and upgrades the controller?
- Who owns `Gateway`/`VirtualService`/`HTTPRoute`?
- Who approves policies and cross-namespace permissions?
- Where are certificates issued and rotated?
- Is the metrics provider available and reliable?
- If the controller goes down, does existing traffic keep flowing?
- If route configs break, is there an independent recovery path?
- Can controller upgrades be tested and rolled back?

Do not add components without owners and operational runbooks.

## 17. Runbook: Selecting and Verifying a Traffic Router for Canary

**Context:** `checkout-api` needs to shift 10% of requests to v2. The cluster runs an Ingress Controller, with no service mesh or progressive rollout controller yet.

### Step 1 — Define Scope

- Is traffic to be split inbound from clients or east-west from other services?
- Only `checkout-api` or multiple services?
- Are mTLS or internal policies required?
- Are automated pause/promote/abort required?
- Which metric distinguishes v1 and v2?

### Step 2 — Audit Existing Router

- Identify the Ingress Controller implementation and version.
- Check whether weighted Canary is supported and how it is configured.
- Check cookie/header affinity behavior.
- Verify routes to the Candidate Service.
- Check how GitOps manages annotations/weights.

If the current Ingress supports splitting and the pipeline can control promotion, you do not need a mesh merely for Canary.

### Step 3 — Create Isolated Candidate

- Create v2 Deployment and Candidate Service.
- Attach clear labels/versions.
- Ensure accurate readiness probes.
- Verify capacity and database compatibility.
- Create an internal test route to validate Candidate.

### Step 4 — Shift Traffic and Observe

- Start at 5% weight first; avoid jumping straight to 10% without baseline.
- Verify requests actually hit the Candidate.
- Compare error ratio, p95/p99, and business correctness against Stable.
- Wait for adequate samples.
- Pause if metrics are INCONCLUSIVE or telemetry is missing.

### Step 5 — Decide

- PASS: increment weight per policy.
- FAIL: abort and shift traffic back to Stable.
- INCONCLUSIVE: hold weight, fix telemetry, or collect more samples.
- Record release ID, weight, metric window, and approver.

### Step 6 — Evaluate Whether a Controller Is Needed

If workflows demand multi-step automation, repeated analysis, approvals, auto-aborts, and auditing, evaluate a progressive rollout controller. Add a mesh only if east-west control or mesh-specific features are needed.

## 18. Lab: Choosing Architectures for Four Services

**Context:** a cluster runs four workloads:

- Public `frontend` requiring HTTPS and host routing.
- `checkout-api` called by `frontend` and `order-service`.
- `payment-worker` processing only internal queues.
- `pricing-api` requiring Canary because pricing formula changes carry high risk.

### Tasks

1. Identify which workloads need inbound Gateway/Ingress.
2. Classify north-south vs. east-west traffic.
3. Decide whether the whole cluster needs a service mesh or only specific workloads.
4. Design Stable/Candidate Services for `pricing-api`.
5. Choose Ingress annotations, Gateway API weighted routes, or mesh routes matching the traffic path.
6. Decide whether a rollout controller is needed or manual pipelines suffice.
7. Set metric gates for error ratio, p95, and amount/price correctness.
8. Define which controller owns `HTTPRoute`/`VirtualService`/Ingress weights.
9. Simulate GitOps overwriting weights updated by a rollout controller.
10. Simulate a router supporting weights while the metrics provider fails to separate Candidate.
11. Assess CPU/memory/latency and operational cost of adding a mesh.
12. Write runbooks for pause, promote, abort, and rollback.

### Sample Decision Matrix

| Workload | Entry requirement | East-west requirement | Rollout requirement | Possible component choices |
|---|---|---|---|---|
| `frontend` | Public HTTPS, host/path | Calls `checkout-api` | Rolling Update | Ingress/Gateway + Deployment |
| `checkout-api` | Internal only or public via Gateway | Calls payment/order | Rolling Update / Blue-Green by risk | Service + Deployment; mesh if policy required |
| `payment-worker` | No public ingress | Queue/database | Rolling Update, drain jobs | Internal Deployment/Service; mesh if identity/policy needed |
| `pricing-api` | Internal or Gateway route | Multiple callers | Metric-driven Canary | Weighted router + rollout controller + metrics |

### Self-Check Questions

1. **Is creating an Ingress resource enough to expose an app?**  
   *No. The cluster needs a matching Ingress Controller to reconcile the resource.*

2. **Does Ingress support weighted Canary by default?**  
   *No. That depends on the Ingress Controller or Gateway implementation capabilities.*

3. **Does a service mesh replace a rollout controller?**  
   *No. A mesh provides traffic policies and telemetry; a rollout controller orchestrates release steps and promotion/abort decisions.*

4. **Does native Kubernetes Deployment analyze SLOs to raise Canary weights?**  
   *No. Deployment supports Recreate/RollingUpdate; progressive analysis requires pipelines/controllers and metric integrations.*

5. **When is a service mesh unnecessary?**  
   *When service count is small, communication is simple, and no unmet east-west requirements exist for identity, mTLS, policy, or telemetry.*

6. **What happens if a rollout controller and GitOps both edit weights?**  
   *Drift and mutual overwrites occur; establish explicit resource/field ownership and configure sync policies accordingly.*

## 19. Pre-Addition Checklist for Ingress, Mesh, or Rollout Controllers

**Traffic path**

- [ ] North-south and east-west traffic classified.
- [ ] Protocols identified: HTTP, HTTPS, gRPC, TCP, or streaming.
- [ ] TLS termination points and certificate owners defined.
- [ ] Known which proxies/dataplanes requests traverse.
- [ ] Ability to verify which backend/version served a request.

**Ingress/Gateway**

- [ ] Supported controller/implementation and version in place.
- [ ] Clear ownership for hosts/paths/listeners/routes.
- [ ] TLS, DNS, WAF, and network policies verified.
- [ ] Weighted routing/filters verified if Canary is needed.
- [ ] Diff review and route rollback procedures established.

**Service mesh**

- [ ] Concrete east-west requirements exist (mTLS, identity, policies, or telemetry).
- [ ] Resource, latency, and compatibility impacts evaluated.
- [ ] Clear owners for control plane, dataplane, and certificate lifecycle.
- [ ] Retries/timeouts do not multiply across layers.
- [ ] Traffic debugging and mesh exit/rollback path ready.

**Progressive rollout**

- [ ] Stable and Candidate separated.
- [ ] Router supports the desired traffic split.
- [ ] Metrics include version/track labels and accurate denominators.
- [ ] Analysis defines minimum samples and observation windows.
- [ ] PASS/FAIL/INCONCLUSIVE outcomes and actions defined.
- [ ] Pause, promote, abort, and rollback paths verified.
- [ ] Ownership between GitOps and rollout controller free of conflicts.

**Operations**

- [ ] On-call owners, runbooks, and upgrade procedures ready.
- [ ] Failure modes checked when controller/metrics/router fail.
- [ ] No infrastructure layer added without real requirements and owners.
- [ ] Staging/rehearsal used to test cutovers.
- [ ] Resource cost and latency measured post-deployment.

**Conclusion:** Ingress/Gateway manages inbound cluster traffic; service meshes manage inter-service communication and policies; progressive rollout controllers orchestrate release steps and drive promotion/abort decisions using health and metrics. Native Kubernetes Services and Deployments remain completely adequate for many workloads using simple Rolling Updates. Add extra layers only for clear routing, east-west security/observability, or progressive delivery needs—and explicitly define which router, metric provider, and controller owns each resource and field to prevent reconciliation conflicts.
