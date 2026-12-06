# Overview of Canary, Blue-Green, and Orchestration Needed Outside Deployment

Kubernetes `Deployment` includes built-in **RollingUpdate** to gradually replace old-version Pods with new-version Pods. However, real-world requirements often go further: "Route **5% of traffic** to the new version first," "Shift all users only when error rates hold steady," "Keep the old version warm for instant rollback," or "Halt the rollout if p95 latency spikes." That is the domain of **canary** and **blue-green deployments**, along with orchestration components **outside a standard Deployment**.

This lesson belongs to the **ReplicaSets and Deployments** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects maintaining desired state via Pods/Deployments/ReplicaSets with Services, networking, scheduling, storage, RBAC, autoscaling, monitoring, and safe cluster workload troubleshooting.

After this lesson, you will be able to:

- Distinguish **RollingUpdate**, **canary**, and **blue-green** by update unit, how traffic shifts to the new version, success criteria, and rollback paths.
- Explain accurately **what Deployment and ReplicaSet can do**, as well as what they **do not provide natively**: weighted traffic splitting, SLO evaluation, automated verification, and version promotion.
- Deploy two versions in parallel and use a Service selector to switch **blue → green → blue** without modifying a single Deployment's image.
- Understand how Gateway API / Ingress controllers / service meshes or delivery systems add **weighted routing** for canary releases.
- Design release workflows with metric verification, halt gates, data controls, and rollback handling when incidents occur.

## 1. How Do the Three Strategies Differ?

### 1.1. RollingUpdate: Gradually Replacing Pods Within One Deployment

On a Deployment with `replicas: 4` and `strategy.type: RollingUpdate`, updating `spec.template` (such as changing the image) prompts the Deployment controller to create or reuse a ReplicaSet matching the new template, then adjust old/new replica counts per `maxSurge` and `maxUnavailable`.

During this transition, a Service whose selector matches both Pod groups **may** route requests to both old and new versions once they are Ready. However, **there is no native Deployment field to say "send only 5% of HTTP requests to the new version,"** and Kubernetes does not natively evaluate application error rates before raising traffic share.

### 1.2. Canary: Routing a Slice of Traffic Through a Candidate Version

A **canary release** runs a candidate version alongside the stable version and routes only **a fraction of users/requests** to the new version. Operators watch metrics, logs, and business signals, then:

1. **Promote**: increase traffic to the canary step by step until the new version becomes stable.
2. **Hold**: keep the current traffic split to investigate, gather enough samples, or await approval.
3. **Abort/Rollback**: shift traffic back to stable, halt the failing version, and investigate.

Canaries can split **by request percentage**, **by user cohort**, headers/cookies, region, or other criteria. Clarify "5% of what": HTTP requests, connections, users, or tenants. These splits are not equivalent.

### 1.3. Blue-Green: Two Parallel App Environments and One Traffic Switch

A **blue-green deployment** maintains two servable environments/workload groups:

- **Blue**: the version currently serving primary traffic.
- **Green**: the new version deployed in parallel and verified prior to cutover.

Once green passes verification, flip the routing point (e.g., Service selector, Gateway/Ingress backend, or load balancer) so new traffic goes to green. Blue is typically kept warm for an appropriate window for fast rollback. "Environment" here does not strictly mean **two separate clusters**; it can be two Deployments in the same namespace/cluster, though isolation requirements depend on your organization.

### 1.4. Decision Comparison Matrix

| Criterion | RollingUpdate | Canary | Blue-green |
| --- | --- | --- | --- |
| Typical management unit | One Deployment, multiple revision ReplicaSets | Two stable/canary groups (Deployments or rollout-controller objects) | Two parallel blue/green groups |
| How traffic shifts | Old/new Pods swap gradually via readiness and Service selector | Controlled weight/cohort routing at router/LB/mesh | Switch routing from active group to verified inactive group |
| Automated metric-based quality checks | Not built in | Requires external analysis/orchestration system | Requires extra verification and approval gates |
| Blast radius per step | Driven by replaced Pod count | Can start with a tiny traffic slice | Typically shifts most traffic in one cutover step |
| Parallel resource usage | Temporary old/new overlap during rollout | Stable and canary run concurrently | Both full blue/green sets often need substantial capacity |
| Rollback | Revert Deployment template/revision | Shift traffic back to stable; then clean up canary | Flip router back to blue while blue remains viable |
| Typical risks | Unready new Pods stall rollout | Skewed split, insufficient sample size, noisy metrics | Wrong backend cutover, overload, incompatible data |
| Best suited for | Routine changes with Pod-level backward compatibility | High-risk changes needing gradual validation | Full pre-cutover testing with an explicit fallback path |

**No strategy guarantees zero downtime.** Open connections, readiness, endpoint propagation speed, quotas, node capacity, data mutations, and external dependencies still affect users.

## 2. The Actual Scope of Deployment and ReplicaSet

Deployment is responsible for **maintaining Pod desired state**:

- Managing `spec.replicas` and Pod template `spec.template`.
- Coordinating old/new ReplicaSets when the template changes.
- Supporting `RollingUpdate`/`Recreate`, `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds`.
- Publishing updated/ready/available Pod counts and conditions; supporting revision history and `kubectl rollout undo` within retained history.
- Restoring replica counts when Pods are deleted or nodes fail, coordinating with the ReplicaSet controller.

Deployment **does not natively**:

- Control **percentages of HTTP requests** between stable and canary.
- Flip a **Service selector** or Gateway config from blue to green.
- Run synthetic tests, compare app error rates, p95 latency, or revenue metrics to approve releases.
- Automatically read observability telemetry and abort rollouts when quality degrades.
- Undo database schemas, written rows, queue states, external API versions, or config objects outside the Pod template.
- Guarantee user session consistency, session affinity, or data sync across two versions.

### 2.1. One Deployment with Two ReplicaSets Is Not a True Canary

Suppose a four-replica Deployment mid-rolling-update has 3 Ready old Pods and 1 Ready new Pod. If the Service selects all four Pods, you might **roughly** assume the new version gets 1/4 of traffic. Yet that **does not guarantee exactly 25% of requests**: load balancing, HTTP keep-alive connections, retries, session affinity, endpoint update timing, and traffic patterns all skew distribution.

More importantly, the Deployment controller drives toward **completing the rollout**, rather than pausing at 25% to wait for SLO validation. Real canaries require **controlling promotion pace and traffic splitting**, or a progressive delivery controller doing so per policy.

### 2.2. Readiness Is Necessary, Not Sufficient for Promotion

`readinessProbe` tells kubelet whether a container is ready to receive traffic. Pod Ready and Deployment Available do not prove:

- HTTP 5xx rates stay within error budget.
- p95/p99 latency hasn't spiked abnormally.
- User login or checkout actually works.
- API/DB outputs are business-valid.
- Regressions aren't isolated to one cohort or region.

**Rollout completion in Kubernetes does not mean a release passed service-quality verification.** You need metrics, functional tests, and explicit promotion criteria.

## 3. How Does Canary Work?

In the standard pattern, you run a **stable group**, a **canary group**, and a shared **traffic control point** in front of both:

```mermaid
flowchart LR
    C["Client requests"] --> G["Gateway / Ingress controller / service mesh"]
    G -->|"95% (target)"| SS["Service stable"]
    G -->|"5% (target)"| CS["Service canary"]
    SS --> SD["Deployment stable"]
    CS --> CD["Deployment canary"]
    SD --> SP["Pods stable"]
    CD --> CP["Pods canary"]
    SP --> M["Metrics, logs, traces"]
    CP --> M
    M --> A["Evaluate SLOs & decide promote/abort"]
    A -. "adjust routing / replicas" .-> G
```

The dashed line is **orchestration logic**: an automation controller or operator must actively update routing rules and scale workloads as needed. No analysis controller magically appears just because your manifest defines two Deployments.

### 3.1. Example Stages

| Stage | Stable | Canary | Verification action |
| --- | --- | --- | --- |
| Staging / Dark | 100% | 0% from real users | Deploy canary, run smoke tests via preview route |
| Step 1 | 95% | 5% | Check technical errors and baseline metrics |
| Step 2 | 80% | 20% | Monitor latency, business errors, saturation per cohort |
| Step 3 | 50% | 50% | Verify capacity, connections, and version compatibility |
| Promote | 0% | 100% | Confirm stability, then promote canary to stable |
| Abort | 100% | 0% | Cut canary traffic; retain logs/metrics to investigate |

These percentages are **examples**, not a universal schedule. You might start at 1% or internal employee accounts only, scaling faster or slower based on risk and traffic volume.

### 3.2. Why Doesn't Replica Ratio Equal Traffic Ratio?

Suppose you have 9 stable Pods and 1 canary Pod:

- One Service selecting all 10 Pods might balance connections roughly evenly in one setup, yet HTTP requests are not guaranteed to split 90/10.
- Clients holding persistent connections or slower request processing on one Pod skew distribution.
- HPA can scale stable and canary replicas independently, shifting the Pod ratio without any release decision.
- Some proxies balance **connections** rather than requests, so long-lived sessions diverge sharply from request proportions.

When you need **5% of requests**, use a router supporting **weighted backends**, verify its balancing algorithm, and measure **actual traffic proportions**. For user/cookie/header canaries, configure matching cohort rules rather than interpreting weights as unique-user percentages.

### 3.3. Compatibility While Stable and Canary Run Side by Side

During a canary, requests touch **both versions**. Check:

- Are API/response formats and client SDKs backward compatible?
- How are cookies/sessions shared, or should a user session stick to one version?
- Can both versions safely read and write cache keys, queue messages, and event schemas?
- Could canary produce side effects or write data that stable cannot read upon rollback?
- Do internal endpoints, TLS/mTLS, NetworkPolicies, and ServiceAccounts permit both versions running concurrently?

Success requires more than **canary Pods Ready**—it requires **safe concurrent serving** throughout the experiment.

## 4. How Does Blue-Green Work?

In blue-green, the router points to **one active group** while the other group is deployed and tested independently:

```mermaid
flowchart TD
    U["Client"] --> L["Service web-live / Gateway / Load balancer"]
    L -->|"Before cutover"| B["Blue: currently serving version"]
    L -. "After cutover" .-> G["Green: verified version"]
    T["Preview route / smoke test"] --> G
    B --> BS["Blue Pods"]
    G --> GS["Green Pods"]
    OK{"Green passes checks?"} -->|"Yes"| SW["Switch routing from blue to green"]
    OK -->|"No"| HOLD["Keep blue active; investigate green"]
    SW -. "Rollback if needed & safe" .-> L
```

A standard blue-green cycle:

1. Deploy green with its new image digest and config **without live production traffic**.
2. Verify green via a preview route, synthetic tests, and startup metrics; confirm Services, Pods, Secrets, and PVCs.
3. Ensure capacity: both groups may run simultaneously, so CPU/RAM/volume quotas must suffice.
4. Switch the routing point for new requests to green.
5. Watch errors, latency, saturation, business flows, and verify live traffic reaches green.
6. Keep blue warm during a rollback window if data and budget allow, then retire blue.

### 4.1. Practical Limits of "Instant Cutover"

Updating a Service selector or Gateway backend is a **config update**, not every client instantaneously ceasing traffic to blue in the same nanosecond:

- Controllers must update EndpointSlices, then dataplanes/proxies apply changes.
- Open TCP/WebSocket connections may stay on old backends or drop when Pods terminate.
- DNS caches, external load balancers, proxy caches, and session affinity introduce architecture-specific lag.
- If green lacks capacity or readiness, new traffic immediately errors post-cutover.

Keeping blue alive during validation enables rapid traffic restoration, yet **application routing rollback does not automatically undo data** written by green.

### 4.2. Blue-Green Does Not Require Editing Blue's Pod Template

You can run two independent Deployments `web-blue` and `web-green`, each managing its own ReplicaSets/Pods. Flipping `Service.spec.selector.track` from `blue` to `green` **does not** increment revisions on either Deployment, since only the Service changed. This cleanly demonstrates "orchestration added outside Deployment."

## 5. Components Added Outside Deployment

Canary and blue-green are **release workflows**, not just a YAML field name.

| Need | Possible component / tool | Actual responsibility |
| --- | --- | --- |
| Maintain Pods by version | Deployment, ReplicaSet, or dedicated rollout controller | Create/scale/restart Pods, manage replica counts |
| Backend discovery | Service, EndpointSlice, DNS | Locate endpoints matching selector/readiness |
| Split requests by weight or cohort | Gateway API implementation, capable Ingress controller, service mesh, L7 LB | Decide which requests go to stable vs. canary |
| Blue/green switch | Service selector, backend route, load balancer, release manager | Cut over active backends and handle rollback |
| Version verification | Smoke tests, integration/contract tests, synthetic probes | Verify functionality beyond Running status |
| Quality evaluation | Metrics, logs, tracing, SLIs/SLOs, comparative analysis | Detect error spikes, latency regressions, or wrong behavior |
| Analysis / gating | CI/CD, GitOps workflows, progressive-delivery controllers | Pause, promote, or abort per policy/approvals |
| Resources & scaling | Requests/limits, HPA, quotas, cluster autoscaler, scheduling | Ensure both versions have capacity and scale properly |
| Security & connectivity | RBAC, ServiceAccount, NetworkPolicy, TLS/mTLS, admission policies | Permit valid traffic paths and enforce least privilege |
| Dependencies & data | Strategic migrations, backups, schema compatibility, retries/idempotency | Prevent switching/rollback from corrupting system state |
| Release traceability | Registry digests, GitOps/CI artifacts, audit logs, runbooks | Trace exactly which build served which user cohort |

Controllers like **Argo Rollouts** or **Flagger** can orchestrate progressive delivery when properly installed and integrated. They do not replace built-in Deployments by default and **do not work automatically** on unconfigured clusters. Capabilities depend on versions, CRDs/controllers, traffic providers, and metric sources used by your organization.

### 5.1. Who Decides to Promote?

A canary pipeline might execute:

```text
Build + test + sign/verify image
           ↓
Deploy canary (0% traffic)
           ↓
Smoke test via preview route
           ↓
Route 5% → observe metrics for at least N minutes and min sample size
           ↓
Metrics pass? ── No → route back to stable → halt/abort
     │
    Yes
     ↓
Route 20% → 50% → 100% through evaluation gates
           ↓
Promote & record release → keep/retire old stable
```

This is **orchestration performed by external people/tools**. `kubectl rollout status` only reports Deployment progress—it does not evaluate business errors at each canary step.

## 6. Controlling Traffic: Service Level vs. HTTP Routing Level

### 6.1. Service Selector: Suitable for Simple Blue-Green

With two Pod groups labeled:

```yaml
# Blue Pod labels
app: web-demo
track: blue

# Green Pod labels
app: web-demo
track: green
```

The active Service initially selects only blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-live
spec:
  selector:
    app: web-demo
    track: blue
  ports:
    - port: 80
      targetPort: 80
```

Changing `track: blue` to `track: green` updates the Service's EndpointSlices to point to Ready green Pods. This works cleanly for **0% → 100% cutovers**. It **does not natively support** splitting "95% to blue, 5% to green" across two backend Services via a standard selector.

### 6.2. Gateway API: Weighted Backend Balancing

**Gateway API** defines resources such as `GatewayClass`, `Gateway`, and `HTTPRoute`. When a cluster **has the CRDs and a conforming controller installed**, an `HTTPRoute` can describe two backend Services with weights:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-progressive
  namespace: progressive-lab
spec:
  parentRefs:
    - name: lab-gateway
  hostnames:
    - web.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web-blue
          port: 80
          weight: 95
        - name: web-green
          port: 80
          weight: 5
```

**Do not apply this verbatim on a cluster without Gateway API.** This is an illustrative manifest: you need a `Gateway` named `lab-gateway` in the namespace (or matching `parentRef`/`allowedRoutes`), a listener permitting the route and hostname, an `HTTPRoute` API version served by the API server, `web-blue`/`web-green` Services, network paths, DNS/LB, and a configured Gateway controller.

Prerequisite verification steps:

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl -n progressive-lab get gateway lab-gateway

# Only after your organization has installed/authorized Gateway:
kubectl -n progressive-lab apply --dry-run=server -f canary-route.yaml
kubectl -n progressive-lab apply -f canary-route.yaml
kubectl -n progressive-lab describe httproute web-progressive
```

Here `canary-route.yaml` is the file where you saved the `HTTPRoute` manifest above, **not a pre-existing file**. If `HTTPRoute` is unrecognized, CRDs are missing, or `Gateway` does not exist, never install cluster-wide extensions yourself on a shared cluster just to run an exercise.

Inspect conditions such as `Accepted` and `ResolvedRefs` on route status, then test DNS/traffic from a client. **API server acceptance does not guarantee the Gateway controller successfully programmed the route.** Weights represent routing targets across requests, not an exact guarantee that every 100 requests split 95/5—especially at low volume or with persistent sessions.

### 6.3. Ingress Controllers and Service Meshes

- Some **Ingress controllers** support canaries via annotations or custom CRDs; **there is no universal standard canary annotation syntax across all Ingress controllers**. Check your installed implementation's capabilities.
- **Service meshes** can route by HTTP path/headers, version labels, and weights, though you must check sidecar/ambient mode, mTLS, policies, and dataplane compatibility.
- **External L7 load balancers/API gateways** can also run canary/blue-green, provided external routing stays synced with release configs and cluster networking.

Choose one **source of truth for traffic splitting**. If Gateway, mesh, and ingress all independently adjust traffic splits, "5% canary" at one layer does not guarantee 5% of end-user requests.

## 7. Hands-On Blue-Green with Two Deployments and a Service Selector

This exercise **does not require Gateway API**. You will run blue and green in parallel, inspect both via dedicated preview Services, then switch `web-live` from blue to green and practice rolling back. The example uses `nginx:stable-alpine` and rewrites the default index page via startup script to differentiate versions.

**Prerequisites:** a test cluster with `kubectl`, permissions to create namespaces/Deployments/Pods/Services, nodes able to pull images, and security policies allowing the sample nginx image. On clusters enforcing `runAsNonRoot`, read-only root filesystems, or forbidding low ports, this demo manifest will need adapting to an unprivileged image/port. Never run commands changing production Services without cutover and rollback plans.

### 7.1. Create the namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace progressive-lab
kubectl auth can-i create deployments -n progressive-lab
kubectl auth can-i create services -n progressive-lab
kubectl auth can-i create pods -n progressive-lab
```

If the namespace already exists or belongs to someone else, use an assigned dedicated namespace and update commands consistently. Avoid colliding with or deleting another team's resources.

### 7.2. Create `blue-green-lab.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-blue
  labels:
    app: web-demo
    track: blue
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
      track: blue
  template:
    metadata:
      labels:
        app: web-demo
        track: blue
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'version=blue\n' > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-green
  labels:
    app: web-demo
    track: green
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-demo
      track: green
  template:
    metadata:
      labels:
        app: web-demo
        track: green
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'version=green\n' > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-blue
spec:
  type: ClusterIP
  selector:
    app: web-demo
    track: blue
  ports:
    - port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-green
spec:
  type: ClusterIP
  selector:
    app: web-demo
    track: green
  ports:
    - port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-live
spec:
  type: ClusterIP
  selector:
    app: web-demo
    track: blue
  ports:
    - port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: requester
  labels:
    app: lab-client
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Why don't the two Deployments manage each other's Pods?** Each Deployment's `spec.selector.matchLabels` includes its respective `track`. Service `web-live` also initially selects `track: blue`. Services `web-blue` and `web-green` serve **for previewing and for weighted routing if Gateway API is added**.

Writing `version=blue` and `version=green` is purely for observing routing, not a real multi-version app build pipeline. Nginx's html directory must be writable at startup; strict cluster policies may require baking content into separate images.

### 7.3. Apply and wait for both versions to become Ready

```bash
kubectl -n progressive-lab apply --dry-run=server -f blue-green-lab.yaml
kubectl -n progressive-lab apply -f blue-green-lab.yaml

kubectl -n progressive-lab rollout status deployment/web-blue --timeout=180s
kubectl -n progressive-lab rollout status deployment/web-green --timeout=180s
kubectl -n progressive-lab wait --for=condition=Ready pod/requester --timeout=120s

kubectl -n progressive-lab get deployments,pods,services -o wide
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live
```

Expect both Deployments to reach Ready replicas, `requester` Pod running, and `web-live` holding endpoints belonging to blue. If resources run short, image pulls fail, or policy blocks nginx, inspect Events before switching the Service.

### 7.4. Verify before cutover

From `requester` in the same namespace, query all three Services with BusyBox HTTP client:

```bash
kubectl -n progressive-lab exec requester -- wget -qO- http://web-blue/
kubectl -n progressive-lab exec requester -- wget -qO- http://web-green/
kubectl -n progressive-lab exec requester -- wget -qO- http://web-live/
```

Expected results:

```text
web-blue  → version=blue
web-green → version=green
web-live  → version=blue
```

These three lines **summarize expected output**, not literal output from one single command. This lab sends in-cluster requests without creating public Internet addresses; external testing requires an approved ingress path.

### 7.5. Cut over blue → green

Only once green is ready:

```bash
# Switch web-live Service selector to green Pods
kubectl -n progressive-lab patch service web-live --type=merge \
  -p '{"spec":{"selector":{"app":"web-demo","track":"green"}}}'

# Inspect actual selector and endpoints
kubectl -n progressive-lab get service web-live -o yaml
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live

# Send fresh HTTP request via Service DNS
kubectl -n progressive-lab exec requester -- wget -qO- http://web-live/
```

Once controller/dataplane converge, new requests via `web-live` should return `version=green`. If you briefly still see blue, inspect EndpointSlices, readiness, and send a **fresh request** after updates propagate; do not rush to delete blue.

**Do not use `kubectl port-forward service/web-live` to conclude traffic switched 100%**: port-forward binds to a single Pod selected when the session opened, so an open session keeps hitting the old Pod even after the Service selector changes. Test via Service DNS from a client opening fresh connections or through your real gateway/LB path.

Changing the Service selector **does not** bump revisions on `web-blue` or `web-green`. Blue keeps running two replicas and remains reachable via `web-blue`, ready if rollback is needed.

### 7.6. Roll back traffic green → blue

Suppose post-cutover monitoring reveals a business bug in green. Provided data remains compatible and blue has capacity:

```bash
kubectl -n progressive-lab patch service web-live --type=merge \
  -p '{"spec":{"selector":{"app":"web-demo","track":"blue"}}}'

kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live
kubectl -n progressive-lab exec requester -- wget -qO- http://web-live/
```

Once converged, output returns to `version=blue`. This is a **routing rollback**, not a Deployment `kubectl rollout undo`. If green already wrote data blue cannot parse, routing rollback can worsen errors; review data and migration rules before applying in production.

### 7.7. Cleanup

If you created the optional `HTTPRoute` in the next section, delete that route first. For lab resources:

```bash
kubectl -n progressive-lab delete -f blue-green-lab.yaml
```

Only delete the namespace if **you created it exclusively** for this lab and confirmed no one else's resources/data exist inside:

```bash
kubectl delete namespace progressive-lab
```

## 8. Extending the Lab to Canary with Gateway API (Optional)

Both lab Services `web-blue` and `web-green` can also serve as backends for an `HTTPRoute`. The prerequisite is a cluster that **already has** Gateway API and an active `Gateway` you are allowed to use. This section is **optional**—skip it if your cluster lacks the CRDs/controller or permissions.

### 8.1. Attach route to both backends

Save the `HTTPRoute` manifest from Section 6 as `canary-route.yaml`, and **replace placeholders** `lab-gateway` and `web.example.test` with your assigned Gateway and hostname. Start with weights `95` and `5`, then inspect:

```bash
kubectl -n progressive-lab apply --dry-run=server -f canary-route.yaml
kubectl -n progressive-lab apply -f canary-route.yaml

kubectl -n progressive-lab get httproute web-progressive -o yaml
kubectl -n progressive-lab describe httproute web-progressive
```

Before sending live traffic, check `Accepted`, `ResolvedRefs`, listener/hostname, DNS, TLS certs, backend readiness, and network policies. This 95/5 rule **flows through the Gateway**, not through `Service/web-live`. `Service/web-live` keeps its own selector; editing `web-live` does not change HTTPRoute weights.

### 8.2. Shift traffic incrementally and verify

When metrics and quality gates pass, update `web-blue`/`web-green` weights in `canary-route.yaml` from `95/5` to `80/20` or `50/50`, apply, and re-verify route status. No Deployment edits are needed when adjusting **traffic routing** alone.

If the canary fails, set `web-blue: 100`, `web-green: 0` in the route or follow your organization's abort procedure. Verify **real traffic** via per-version request counts at the gateway/mesh/app; never treat 10 manual test calls as statistical proof of a 95/5 split.

To prevent unintended traffic after finishing the exercise:

```bash
kubectl -n progressive-lab delete -f canary-route.yaml
```

**Run this command only if you actually created that file/`HTTPRoute` in the lab.** Deleting a route can make its hostname stop serving, so never run it against shared routes.

## 9. Promote/Abort Criteria: From Readiness to SLOs

A rollout can succeed at the Pod layer yet fail on service quality. Perform **comparative analysis of canary vs. stable** over matching time windows and conditions.

| Metric group | Examples | Evaluation question |
| --- | --- | --- |
| Availability | HTTP 5xx rate, timeouts, connection errors | Is the canary increasing error rates compared to stable? |
| Latency | p50/p95/p99 by route and version | Is tail latency degrading, especially under high-load cohorts? |
| Saturation | CPU throttling, memory, queue depth, connection pools | Is the canary nearing resource limits or causing backpressure? |
| Runtime/Kubernetes | `CrashLoopBackOff`, `restartCount`, `OOMKilled`, Pod Ready | Is the new version unstable at the runtime/health level? |
| Business | Checkout success, payment errors, job completions, invalid outputs | Are user behavior and data intact? |
| Dependencies | Database errors, cache misses, message broker lag | Is the canary overloading shared dependencies? |
| Access & security | Unexpected 401/403, policy violations, auth handshakes | Are there auth/permission bugs in the new build? |

### 9.1. Gate on Data, Not Gut Feel

An **illustrative policy (not a universal threshold)** might specify:

- Route 5% of traffic to canary for at least a meaningful observation window.
- Promote only once canary accumulates enough requests/transactions for statistical relevance.
- Compare error rate and p95 latency against stable over the same window; control for cohort, region, or request-type skew.
- Pause if samples are insufficient or telemetry is missing; abort if agreed error thresholds are breached.
- Require human sign-off for high-risk changes.

For instance, 5% on a low-traffic service might send only a few requests per hour to canary. Observing **zero 5xx** in a tiny sample does not prove safety; run functional tests, extend the window, or increase samples safely. Conversely, if canary receives heavy endpoints while stable receives light ones, comparing raw p95 directly misleads.

### 9.2. Tag Metrics and Logs by Version

To compare stable vs. canary, metrics and logs must distinguish **version/track**, e.g., `release_track=stable|canary` or image digest. Keep label cardinality bounded and protect sensitive user data.

Kubernetes-side checks:

```bash
kubectl -n progressive-lab get deployments -o wide
kubectl -n progressive-lab get pods -L track -o wide
kubectl -n progressive-lab get services -o wide
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live
kubectl -n progressive-lab get events \
  --sort-by=.metadata.creationTimestamp
```

These check **infrastructure state**, not replacing Prometheus/metrics backends, tracing, app logs, or business KPIs. In particular, `kubectl top` (if Metrics Server exists) only reflects recent resource usage and is insufficient to judge overall canary quality.

## 10. Safe Rollback Must Account for Data and In-Flight Sessions

Rolling back traffic can be fast, yet real deployments can leave **changes that routing alone cannot reverse**.

### 10.1. Database Migrations via Expand-and-Contract

Suppose green needs a new column:

1. **Expand:** add new columns/tables in a backward-compatible way so blue continues functioning.
2. Deploy green; during canary/blue-green, both blue and green read/write under the compatible contract.
3. Verify data correctness and metrics, then promote green.
4. **Contract:** drop old fields/schemas only once blue is gone and no rollback path needs the old schema.

If green **dropped a column blue still uses**, flipping traffic back to blue causes blue to fail continuously. Rollback then requires a separate data migration plan—sometimes **rolling forward** with a fix is safer than reverting to the old binary.

### 10.2. Other Easily Overlooked Dependencies

- **Queue/event schemas:** can blue consumers parse new events published by green?
- **Sessions/cookies:** if green writes cookies or session formats blue cannot read, rollback logs users out or errors.
- **Caches:** did the new version change namespaces/key encoding in a way that corrupts reads for the old version?
- **PersistentVolumes:** do both versions share volumes with compatible access modes/topology? Avoid concurrent read-write mounts unsupported by storage/workload.
- **Migration Jobs:** a Job that already ran does not reverse when a Service selector changes.
- **External side effects:** emails sent, payments charged, webhooks fired require business-level idempotency/compensation.
- **Long-lived connections:** WebSocket/gRPC streams stay pinned to old Pods; plan graceful draining before retiring old backends.

### 10.3. Deployment Rollback vs. Routing Rollback

| Mechanism in use | Typical recovery action | Follow-up checks needed |
| --- | --- | --- |
| Single Deployment RollingUpdate | `kubectl rollout undo deployment/<name>` if history remains | Old Pod template, availability, external DB/config |
| Canary weighted route | Set canary weight to 0, stable to 100; confirm route applied | Existing connections, real request split, canary Pods, telemetry |
| Blue-green Service selector | Flip active selector back to blue; inspect EndpointSlices/requests | Blue Ready/capacity, open connections, data compatibility |
| Blue-green via gateway/LB | Revert backend rule to blue per rollback runbook | Gateway accepted, certificates, health checks, DNS/caches |

**Never assume `kubectl rollout undo` modifies `HTTPRoute`/`Service`**, nor assume reverting traffic swaps a Deployment's image/digest. Any rollback plan must name **the exact object being reverted**.

## 11. Common Failures and Isolation Runbook

| Symptom | Possible failing layer | How to verify |
| --- | --- | --- |
| Canary Deployment Pods Running yet receiving zero traffic | Gateway/Ingress route, backend weights, Service selector, hostname | Check route conditions, Service, EndpointSlices, router telemetry |
| Weight set to 5% yet measured split differs from 5% | Small sample, keep-alive, session affinity, multi-layer routing, retries | Check what traffic unit is weighted and sample size/window |
| Blue-green cutover returns 503 | Green NotReady, missing endpoints, wrong port/selector, or proxy lag | `describe` Service/Pod, EndpointSlices, Gateway/LB health |
| Green runs yet p95 latency worsens | Resource/CPU throttling, config, dependencies, cold cache | Compare metrics by version on matching request types |
| Both canary and stable report 5xx | Shared dependency, DB/schema, network, or cluster overload | Trace shared dependencies before aborting/restarting blindly |
| Route `Accepted` yet no traffic arrives | Hostname/listener/DNS/LB/TLS or network policy mismatch | Inspect `HTTPRoute` status, Gateway listener, DNS, network path |
| Selector rolled back yet some clients still hit green | Endpoint propagation, persistent connections, proxy/session affinity | Issue fresh requests; monitor draining and route metrics |
| HPA scaling canary shifts replica ratio | Scaling is independent of traffic-routing rules | Separate replica counts from request weights; check each HPA |
| Both groups run out of capacity | Quotas, node resources, PV/volume topology, affinity | `FailedScheduling` Events, requests/limits, quotas, nodes |
| Deployment revision rolled back yet system stays broken | Unreverted DB migration, Secret/ConfigMap, or Gateway route | Compare release artifacts and all updated dependencies |
| New Pods crash-loop repeatedly | Image/command/probes/secrets/`OOMKilled` | `kubectl describe pod`, Events, `logs --previous` |

### 11.1. Layered Investigation Sequence

```bash
# 1. Right cluster and namespace?
kubectl config current-context
kubectl -n progressive-lab get deployments,pods,services -o wide

# 2. Is the workload ready?
kubectl -n progressive-lab describe deployment web-green
kubectl -n progressive-lab get pods -l app=web-demo --show-labels
kubectl -n progressive-lab get events \
  --sort-by=.metadata.creationTimestamp

# 3. Which backends is routing selecting?
kubectl -n progressive-lab get service web-live -o yaml
kubectl -n progressive-lab get endpointslices \
  -l kubernetes.io/service-name=web-live

# 4. Only if HTTPRoute exists and you have read permission:
kubectl -n progressive-lab describe httproute web-progressive
```

Continue tracing by stage:

1. **API:** do manifests/CRDs/controllers exist without admission rejections?
2. **Deployment/ReplicaSet:** what are desired/available replicas, rollout status, and revisions?
3. **Pods:** which nodes are they on, are they Ready, any Events/scheduling/image/volume/probe failures?
4. **Service/EndpointSlices:** do selectors and endpoints match the intended version?
5. **Gateway/LB:** are routes `Accepted` and `ResolvedRefs`, do hostnames/weights match, and what do per-backend request metrics show?
6. **App/data:** how do HTTP errors, latency, auth, databases, queues, and side effects differ?

`Forbidden` errors when reading resources may simply mean insufficient RBAC rather than missing objects. Never grant `cluster-admin` or edit production resources "for a quick check."

## 12. Checklist Before Using Canary or Blue-Green in Production

1. **Define versions explicitly:** image digests, Git commits, release manifests, configs, and matching DB migrations.
2. **Choose one primary routing mechanism:** Service selector, Gateway, ingress, or mesh; know clearly where traffic is steered.
3. **Verify selectors/hostnames/ports:** stable and canary never mix accidentally; preview backends hit the right version.
4. **Ensure accurate readiness and startup:** new Pods receive traffic only when truly ready to serve; liveness does not kill Pods under high load.
5. **Size capacity:** blue+green or stable+canary run concurrently—budget CPU/RAM, quotas, surge, HPA, and node placement.
6. **Design coexisting data compatibility:** schemas/databases/events/sessions/caches remain compatible while two versions run.
7. **Set explicit quality gates:** metrics, observation windows, minimum sample sizes, promote/hold/abort thresholds, and approval owners.
8. **Verify from real clients:** never rely solely on `kubectl get pods` or assume Service selectors converge instantaneously.
9. **Prepare multi-layer rollback:** traffic rules, workloads, configs, data, long-lived connections, and roll-forward plans when needed.
10. **Rehearse in staging:** test failing readiness, Gateway 503s, quota exhaustion, dependency outages, and misrouting.
11. **Audit and observe:** log who changed weights/selectors and when, active image digests, and pre/post-cutover metrics.
12. **Clean up at the right time:** retire old stable/blue only once confident; never prematurely delete fallback groups or unbacked-up PVCs.

## 13. Self-Check Questions

1. Why is a Deployment with 3 old Pods and 1 new Pod during RollingUpdate **not automatically equivalent** to a 25% request canary?
2. Can a Deployment automatically reject promotion when app p95 latency breaches a threshold? What additional components are needed?
3. Contrast **blue-green cutover** via `Service.spec.selector` with **canary weighted routing** via `HTTPRoute.spec.rules[].backendRefs`.
4. If Gateway API is not installed or lacks a controller, what issues will an `HTTPRoute` manifest encounter?
5. An `HTTPRoute` specifies `blue=95`, `green=5`. Will exactly 5 out of every 100 requests always hit green? Why or why not?
6. When switching `web-live` from blue to green, must the revisions of the blue/green Deployments increment?
7. Why is `kubectl port-forward service/web-live` an unreliable way to verify a cutover that just occurred?
8. Does rolling traffic back to blue undo database migrations executed by green?
9. When keeping both blue and green alive, what risks arise around node capacity, PVCs, and long-lived connections?
10. If HPA changes canary replica counts while Gateway holds fixed weights, does the 5% canary traffic share automatically rise too?
11. If green Pods are Ready yet `HTTPRoute` lacks `Accepted` or `ResolvedRefs`, which layer should you inspect first?
12. A release spikes 5xx errors on both stable and canary simultaneously. Why check shared dependencies before blaming the canary?

**Answer hints:** (1) Pod ratio does not guarantee request ratio; connections, readiness, and proxy algorithms matter. (2) No; requires metrics/SLIs, quality gates, and controller/pipeline/operator decisions. (3) Service selector switches the active backend group; `HTTPRoute` splits traffic by weights. (4) API may not recognize the Kind, no controller programs the dataplane, or the route fails to attach to a Gateway. (5) No, weights are statistical targets across many requests influenced by sample size and implementation. (6) No; editing a separate Service does not modify Pod templates. (7) Port-forward binds to a Pod picked before the Service selector changed. (8) No. (9) Quota/node exhaustion, incompatible volume mounts, session/connection draining issues. (10) Not if route weights stay fixed; replicas and traffic routing are separate control loops. (11) Gateway listeners, references, hostnames, controller, and routing config. (12) Shared dependencies can fail both groups; compare telemetry before concluding.

**Takeaway:** **Deployment/ReplicaSet manage Pods toward desired state; canary and blue-green additionally require traffic control, quality verification, promote/abort decisions, and multi-layer rollback plans.** Canary shifts a measured slice of requests; blue-green runs two groups and flips the active backend. For safe releases, evaluate **Pod Ready → Service endpoints → Gateway/LB routing → SLOs/business correctness → data and recovery readiness**, rather than stopping at rollout completion.
