# Building Two Blue-Green Environments and Rehearsing Cutover and Rollback

In this capstone, you will stand up two parallel application versions: **Blue** is the currently serving version, and **Green** is the new version under validation. Both have separate Deployments, Pods, and endpoints; users access them through one stable Service. Once Green passes health checks, smoke tests, and capacity checks, you switch the Service selector/routing so new requests go to Green. Afterward, you rehearse rolling back to Blue and collect evidence showing that traffic switching, recovery, and data compatibility meet targets.

Blue-Green typically enables fast cutover and a clear rollback path because the old pool can remain running. In return, the system requires enough resources for two environments to coexist, and keeping Blue does not automatically guarantee safe rollback if Green altered the schema or data in a way Blue cannot read. This capstone therefore validates traffic routing, health, capacity, side effects, data compatibility, observability, and rollback together.

The lab uses a dedicated Kubernetes namespace and an HTTP echo service so you can clearly observe which version receives requests. Commands affect only the `bg-lab` namespace. When applied to the cloud, the same workflow uses two target groups/backend pools and a stable listener/routing rule.

## Required Outcomes

The capstone is complete when you can:

1. Create two independent Blue and Green Deployments with version labels and health checks.
2. Create a stable Service initially routing only to Blue.
3. Verify Green is healthy and has sufficient capacity before cutover.
4. Switch routing to Green without changing the Service address used by clients.
5. Prove new requests reach Green using endpoint state and live responses.
6. Observe errors, latency, target health, resource usage, and traffic distribution after cutover.
7. Rehearse rolling back to Blue and measure recovery time.
8. Explain the database, session, cache, queue, and background job conditions required for safe rollback.
9. Archive release evidence, cutover/rollback decisions, and lab limitations.

## 1. Scenario and Architecture

### 1.1. Scenario

A `storefront` service currently runs version `blue-v1`. The team prepared version `green-v2` with application changes. The goal is to bring Green onto a production-like environment, validate it without altering user responses, and then switch the Service to Green. If health or business gates fail, the Service must be switched back to Blue.

In the lab, application response bodies indicate the version:

- Blue returns `BLUE release v1`.
- Green returns `GREEN release v2`.

Both Deployments run side by side. The `storefront` Service keeps the same name and port; only the `track` selector changes.

### 1.2. Architecture Diagram

```mermaid
flowchart TD
    U[Client / Smoke Test] --> S[Stable Service: storefront]
    S -->|selector track=blue| B[Blue Deployment v1]
    S -.->|after cutover track=green| G[Green Deployment v2]
    B --> BP[Blue Pods]
    G --> GP[Green Pods]
```

The Service is the stable entry point. Before cutover, the selector points to Blue. After cutover, the selector points to Green. Blue stays running during the rollback window so traffic can be routed back.

### 1.3. Execution Flow

```mermaid
sequenceDiagram
    participant O as Operator / Pipeline
    participant S as Service storefront
    participant B as Blue v1
    participant G as Green v2
    participant C as Client
    C->>S: Pre-cutover request
    S->>B: Route to Blue
    B-->>C: BLUE release v1
    O->>G: Deploy and inspect Green
    O->>G: Readiness + smoke + capacity gates
    O->>S: Switch selector to Green
    C->>S: Post-cutover request
    S->>G: Route to Green
    G-->>C: GREEN release v2
    Note over O,B: Keep Blue during rollback window
    O->>S: Roll back selector to Blue if gate fails
    C->>S: Post-rollback request
    S->>B: Route back to Blue
    B-->>C: BLUE release v1
```

## 2. Scope, Prerequisites, and Safety Rules

### 2.1. Lab Scope

- A Kubernetes cluster where you are permitted to create namespaces and workloads.
- Dedicated namespace: `bg-lab`.
- One stable Service: `storefront`.
- Two Deployments: `storefront-blue` and `storefront-green`.
- Each Deployment has two replicas to demonstrate capacity and readiness.
- Sample container `hashicorp/http-echo:1.0.0` simply returns a version string.

Do not connect this lab to production databases, payments, emails, or webhooks. If practicing in a real cloud account, use a lab-assigned sandbox project/subscription/VPC and credentials.

### 2.2. Prerequisites

- `kubectl` and access to a test cluster.
- Current context points to the authorized cluster.
- Sufficient CPU/memory quota for at least four small Pods.
- Ability to run `kubectl port-forward` from your local machine.
- Understanding of Service selectors, Deployment selectors, and readiness probes.

Verify context before creating resources:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

If the context does not match the lab environment, stop and switch context per your workflow. Never apply manifests to a production namespace.

### 2.3. Rules to Uphold

1. Never cut over before Green has all required replicas Ready.
2. Never delete Blue immediately after cutover; keep it for the defined rollback window.
3. Never run two background worker pools writing side effects simultaneously without fencing/idempotency.
4. Never run destructive database migrations before rollback compatibility is proven.
5. Route switching requires observing actual targets/endpoints, not merely trusting a successful patch command.
6. If telemetry is missing or the version receiving requests cannot be identified, the status is Hold.

## 3. Preparing the Blue-Green Manifest

Create `blue-green-lab.yaml` in your working directory with the contents below. This file is solely a lab artifact; do not apply it to other namespaces.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bg-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-blue
  namespace: bg-lab
  labels:
    app: storefront
    track: blue
spec:
  replicas: 2
  selector:
    matchLabels:
      app: storefront
      track: blue
  template:
    metadata:
      labels:
        app: storefront
        track: blue
        version: v1
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: hashicorp/http-echo:1.0.0
          args:
            - "-listen=:8080"
            - "-text=BLUE release v1"
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 1
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-green
  namespace: bg-lab
  labels:
    app: storefront
    track: green
spec:
  replicas: 2
  selector:
    matchLabels:
      app: storefront
      track: green
  template:
    metadata:
      labels:
        app: storefront
        track: green
        version: v2
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: hashicorp/http-echo:1.0.0
          args:
            - "-listen=:8080"
            - "-text=GREEN release v2"
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 1
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: storefront
  namespace: bg-lab
spec:
  type: ClusterIP
  selector:
    app: storefront
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
```

The sample image lets the lab observe versions via response text. In a real system, replace it with an immutable digest-pinned image with SBOM/provenance that passed test pipelines. Never use mutable tags as proof of release identity.

### 3.1. Validating the Manifest Before Applying

```bash
kubectl apply --dry-run=server -f blue-green-lab.yaml
```

If the cluster does not support server-side dry-run, use validation compatible with your Kubernetes version. Review the manifest and confirm namespace, selectors, images, ports, probes, and resource requests before applying.

### 3.2. Creating Both Environments

```bash
kubectl apply -f blue-green-lab.yaml
kubectl -n bg-lab rollout status deployment/storefront-blue
kubectl -n bg-lab rollout status deployment/storefront-green
```

Inspect Pods and labels:

```bash
kubectl -n bg-lab get deployments,pods -l app=storefront -L track,version -o wide
```

Expected result: both Deployments have `2/2` available replicas, Blue Pods carry `track=blue`, and Green Pods carry `track=green`. If any Pod is not Ready, check `describe`, events, image pulls, and probes before continuing.

## 4. Verifying Blue Is Serving and Green Is Isolated

### 4.1. Checking the Service Selector

```bash
kubectl -n bg-lab get service storefront -o yaml
```

Before cutover, the selector must include both `app: storefront` and `track: blue`. The Service does not select Green.

### 4.2. Checking EndpointSlice

```bash
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
```

Ready endpoints of the Service must belong to Blue Pods. Inspect details:

```bash
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o yaml
```

EndpointSlice shows the endpoints and conditions Kubernetes publishes for the Service. If using an ingress, service mesh, or cloud load balancer, verify those routing layers as well; an EndpointSlice update does not prove every proxy has picked up the change.

### 4.3. Calling the Stable Service

Start port-forward in the first terminal:

```bash
kubectl -n bg-lab port-forward service/storefront 8080:80
```

In a second terminal, send a request:

```bash
curl -i http://127.0.0.1:8080/
```

On Windows PowerShell, you can use `curl.exe` or `Invoke-WebRequest`. Expected response contains `BLUE release v1`.

### 4.4. Testing Green Directly Before Cutover

Open a port-forward directly to the Green Deployment in another terminal:

```bash
kubectl -n bg-lab port-forward deployment/storefront-green 18080:8080
```

Send a request:

```bash
curl -i http://127.0.0.1:18080/
```

The response must contain `GREEN release v2`. This step verifies the candidate directly; it does not replace testing through the Stable Service after cutover.

## 5. Pre-Cutover Gates

Do not switch traffic solely because the Deployment applied cleanly. Record evidence before changing the selector.

### 5.1. Technical Gate

- [ ] Blue still has `2/2` Ready replicas.
- [ ] Green has `2/2` Ready replicas.
- [ ] Readiness and liveness probes operate properly.
- [ ] Green returns the expected version marker when called directly.
- [ ] Stable Service still selects Blue.
- [ ] Stable EndpointSlice contains only Ready Blue endpoints.
- [ ] No image pull errors, crash loops, or unresolved warning events.

### 5.2. Capacity Gate

The lab runs two Pods per environment, totaling four Pods. Before cutover, the cluster needs enough CPU/memory for both pools. In production, size Green capacity for the entire post-cutover expected traffic, plus headroom for peak load and one instance/zone failure if required.

Do not infer Green has enough capacity simply because two Pods are Ready. Run load tests or benchmarks covering request mix, concurrency, DB connections, cache warm-up, and dependency capacity.

A simple model can be used:

\[
C_{green} \times u_{max} \ge D_{peak}
\]

Where `C_green` is measured capacity of the Green pool, `u_max` is the verified utilization ceiling, and `D_peak` is projected post-cutover peak demand. While both pools run concurrently:

\[
C_{cluster} \ge C_{blue} + C_{green} + C_{reserve}
\]

For example, if Blue needs 8 Pods for peak demand and Green also needs 8 Pods at the same load, during the rollback window the cluster needs capacity for 16 Pods plus reserve unless a verified scale/placement strategy is used. Overlap compute cost can be estimated as `C_green × hourly_rate × overlap_hours`; this excludes LB, network, storage, and operational labor.

### 5.3. Data Compatibility Gate

If Blue and Green share a database or message schema, verify:

- Blue continues reading/writing the schema after expansion.
- Green can read both old and new data.
- No destructive migrations run during the rollback window.
- Cache keys, serialization, and session formats are compatible.
- Old and new event/message producers and consumers can coexist.
- Background workers do not execute duplicate side effects.
- Reconciliation and a roll-forward plan exist if code rollback becomes unsafe.

The echo lab has no database; this is a mandatory gate when translating the pattern to real applications.

### 5.4. Operational Gate

- [ ] Dashboards have a release/version dimension.
- [ ] Synthetic requests and error/latency alerts are active.
- [ ] An operator/automation is assigned to observe post-cutover.
- [ ] Rollback selector/route is prepared and syntax-checked.
- [ ] Blue remains healthy and has not been scaled down.
- [ ] Rollback window and window-closure criteria are defined.

If any mandatory gate fails, keep routing on Blue and investigate.

## 6. Cutting Over from Blue to Green

### 6.1. Recording Pre-Change State

```bash
kubectl -n bg-lab get service storefront -o jsonpath='{.spec.selector}'
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
kubectl -n bg-lab get pods -l app=storefront -L track,version
```

Save the output along with timestamp and release ID. Record the pre-cutover desired state as `track=blue`.

### 6.2. Switching the Selector to Green

```bash
kubectl -n bg-lab patch service storefront --type merge \
  -p '{"spec":{"selector":{"app":"storefront","track":"green"}}}'
```

This patch replaces the selector map, so keep both `app` and `track`. Accidentally patching only `track` and overwriting the selector can cause the Service to select wrong Pods or zero endpoints.

### 6.3. Verifying the Cutover

```bash
kubectl -n bg-lab get service storefront -o yaml
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
kubectl -n bg-lab get pods -l app=storefront -L track,version
```

Restart the Service port-forward if the old port-forward session remains pinned to a Blue Pod:

```bash
kubectl -n bg-lab port-forward service/storefront 8080:80
```

Send multiple requests:

```bash
curl -i http://127.0.0.1:8080/
```

New responses must contain `GREEN release v2`. Repeat requests to verify stability. With multiple replicas, requests need not all land on the same Pod; the requirement is that every endpoint served through the Service belongs to the Green pool once propagation completes.

### 6.4. Understanding Cutover Timing

Kubernetes EndpointSlice updates and proxy components take time to converge on the new state. Already-open connections, HTTP keep-alive, HTTP/2 streams, or sticky sessions may remain bound to the old path for a period. Therefore:

- Successful selector change means desired routing state changed.
- Updated EndpointSlice shows endpoints have been published.
- Real per-version requests show routing has converged.
- Old connections may need to drain according to protocol and timeouts.

Similarly, with a cloud LB, poll target health and measure real traffic; a successful listener-update API call does not prove all clients switched immediately.

## 7. Post-Cutover Observation

### 7.1. Metrics to Monitor

| Metric | Purpose | Signal Requiring Investigation |
| --- | --- | --- |
| Healthy endpoint/target count | Confirm Green has enough serving targets | Endpoints empty or below minimum |
| Per-version request rate | Confirm traffic reaches Green | Green gets no traffic or Blue still gets unintended new requests |
| 4xx/5xx/timeouts | Measure user errors | Spike over baseline or breach of hard threshold |
| p95/p99 latency | Measure UX and tail latency | Regression exceeding SLO/budget |
| CPU/memory | Check capacity | Saturation, OOM, or throttling |
| DB/cache/queue metrics | Detect shared dependency impact | Connection exhaustion, locks, lag, or rising backlog |
| Business invariants | Validate business outcomes | Duplicates, amount mismatches, or invalid states |
| Version/digest | Verify serving artifact | Version or digest does not match release |

### 7.2. Observation Window

Choose the observation window based on SLO and traffic, rather than using one default duration for every system. The window must cover:

- Minimum duration.
- Minimum request/message sample count.
- Route, region, and cohort coverage.
- Cache warm-up and relevant business cycles.
- Telemetry freshness.

If traffic is low or a critical route lacks samples, the state is Hold. Do not treat zero errors in a tiny sample as proof that the candidate is safe.

If calculating time to reach the sample floor:

\[
T_{samples} = \frac{N_{required}}{R_{green}}
\]

Where `N_required` is the minimum valid requests and `R_green` is the actual request rate received by Green. Minimum observation must satisfy sample floor, duration, and coverage together; do not use routing-configuration time as a proxy for time Green actually served traffic.

### 7.3. Post-Cutover Quality Gates

| Status | Condition | Action |
| --- | --- | --- |
| `PASS` | Green healthy, SLO/business gates pass, sufficient samples, telemetry fresh | Continue observing within rollback window |
| `WARN` | Minor regression within tolerance or signal needing review | Keep Green, do not close rollback window; owner review |
| `HOLD` | Insufficient samples, stale telemetry, or incomplete cycle coverage | Do not scale down Blue; await more evidence |
| `FAIL` | Hard threshold or critical business invariant violated | Roll back/contain per runbook |
| `UNKNOWN` | Unable to determine version/routing or evaluator failed | Do not promote; restore telemetry |

Never let good latency offset a payment mismatch or authorization bug. Critical business/security gates must stand independently.

### 7.4. Lab Observation Commands

```bash
kubectl -n bg-lab get pods -l app=storefront -L track,version -o wide
kubectl -n bg-lab top pods -l app=storefront
kubectl -n bg-lab get events --sort-by=.lastTimestamp
kubectl -n bg-lab describe service storefront
kubectl -n bg-lab logs -l app=storefront,track=green --all-containers=true --since=10m
```

`kubectl top` requires an active Metrics Server; if the cluster provides no metrics, document the limitation and use another observation source. The HTTP echo sample does not emit rich business access logs, so in real applications use access logs/traces and version-labeled metrics to verify traffic.

## 8. Rehearsing Rollback from Green to Blue

### 8.1. Proactive Rollback

After verifying cutover, execute a controlled rollback to prove the reverse routing path works. Keep both Deployments running.

Switch the selector back to Blue:

```bash
kubectl -n bg-lab patch service storefront --type merge \
  -p '{"spec":{"selector":{"app":"storefront","track":"blue"}}}'
```

Verify the selector and EndpointSlice:

```bash
kubectl -n bg-lab get service storefront -o yaml
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
```

Send requests through the Stable Service; expected response is `BLUE release v1`. Record elapsed time from the rollback decision until synthetic and business checks pass again. That is recovery time; merely running the patch command is not RTO.

### 8.2. Rehearsing Rollback When Green Loses Readiness

In the lab namespace, simulate the candidate losing all capacity by scaling Green to 0:

```bash
kubectl -n bg-lab scale deployment/storefront-green --replicas=0
kubectl -n bg-lab get pods -l app=storefront -L track
kubectl -n bg-lab get endpointslice \
  -l kubernetes.io/service-name=storefront -o wide
```

While the Service still selects Green, endpoints become empty and lab requests fail. Immediately switch the selector back to Blue using the rollback command above, then confirm requests return `BLUE release v1`. This is lab fault injection to test detection and recovery; never perform this in production.

Restore Green to two replicas after finishing the rehearsal:

```bash
kubectl -n bg-lab scale deployment/storefront-green --replicas=2
kubectl -n bg-lab rollout status deployment/storefront-green
```

### 8.3. Measuring Recovery Time

Record these milestones:

| Milestone | Description |
| --- | --- |
| `t_failure` | Candidate begins failing health/business gate |
| `t_detect` | Alert/synthetic test detects failure |
| `t_decision` | Operator/automation decides to roll back |
| `t_route_change` | Service/LB route switches back to Blue |
| `t_endpoint_ready` | Blue endpoints published/healthy |
| `t_service_recovered` | Synthetic and business checks pass again |

\[
T_{recovery} = t_{service\ recovered} - t_{failure}
\]

If the target RTO is 5 minutes, measured time to `t_service_recovered` must be less than or equal to 5 minutes. Never stop the clock as soon as the routing command returns success.

## 9. Data Compatibility During the Rollback Window

### 9.1. Why Keeping Blue Is Not Enough

Blue-Green keeps Blue running, yet Green still writes to the database or emits events. If Green modifies the schema in a way Blue cannot understand, rolling traffic back to Blue can cause application errors or misread data.

Safe rollback requires all of:

- Blue stays healthy with enough capacity.
- Routing can switch back to Blue.
- Schema/data remain readable by Blue.
- New events/messages remain compatible with old consumers or have an adapter.
- Cache/session state does not depend exclusively on Green.
- Committed side effects can be reconciled.

### 9.2. Expand-Migrate-Contract

A compatible migration sequence typically follows:

1. **Expand:** add new columns/tables/fields so Blue keeps working.
2. **Deploy compatible Green:** Green reads both old and new schemas.
3. **Dual-write/backfill if needed:** with checkpoints, idempotency, and reconciliation.
4. **Switch reads:** move reads to the new field once data is ready.
5. **Observe rollback window:** Blue can still read data written by Green.
6. **Contract:** drop old fields only after the rollback window closes and all old consumers have stopped.

Never execute contract migrations before deciding to close the rollback window.

### 9.3. Sessions and Cache

- Externalize sessions outside Pods/VMs if sessions must survive cutover.
- Use versioned cache keys/namespaces so Blue and Green do not overwrite incompatible formats.
- Token/session formats must be understood by both versions during overlap.
- Have a policy for sticky sessions and long-lived connections.

### 9.4. Queues and Background Workers

Two web pools can coexist, but two worker pools must not blindly process the same side effect concurrently. Ensure:

- Only one active consumer version per queue, or clear partition/ownership boundaries.
- Leases/fencing tokens and idempotency prevent duplicate processing.
- Stop polling new messages before draining old workers.
- Checkpoint/ack at the proper time.
- Verify new message schemas remain compatible with old consumers on rollback.
- Do not enable schedulers/cron jobs on both Blue and Green if jobs are not idempotent.

### 9.5. Conditions to Close the Rollback Window

Scale down/delete Blue only when:

- Green has remained stable across the observation window and required business cycles.
- SLOs and business invariants pass.
- Data reconciliation is complete.
- No workers/messages still require Blue.
- Schema is in a state not requiring Blue fallback, or a new recovery plan exists.
- Blue's release artifact/config remain archived for redeploy if needed.

## 10. Equivalent Implementation on Cloud Load Balancers

### 10.1. Two Target Groups and One Stable Entry Point

In the cloud, Blue and Green are typically two separate backend pools/target groups. A listener, ingress, or routing rule maintains a stable client endpoint. Cutover switches the forward action from Blue to Green; rollback reverses it.

```mermaid
flowchart LR
    C[Client] --> L[Stable Listener / DNS / Gateway]
    L -->|Blue 100% before cutover| TB[Blue Target Group]
    L -.->|Green 100% after cutover| TG[Green Target Group]
    TB --> B[Blue instances]
    TG --> G[Green instances]
```

### 10.2. Cloud Sequence

1. Create Green instance group/VMs from a pinned image/template revision.
2. Register Green in a separate target group.
3. Wait for health checks to pass and warm-up.
4. Run smoke tests directly against Green within allowed scope.
5. Verify capacity, security groups/firewalls, secrets, and dependencies.
6. Switch listener/routing rule to Green or shift weights per policy.
7. Monitor access logs, target health, and request distribution.
8. Retain Blue during the rollback window.
9. If gates fail, switch routing back to Blue and verify recovery.
10. Scale down Blue only after the rollback window ends and data gates pass.

### 10.3. DNS Cutover Caveats

If using DNS to switch Blue/Green, client resolvers and connections may cache records by TTL or keep-alive. Updating a record does not switch every client immediately. For tightly controlled cutovers, listener/weighted routing typically gives better observability and control; if using DNS, measure residual traffic and keep Blue up long enough.

### 10.4. Weighted Routing

Some load balancers support splitting traffic between Blue and Green by weight. This is a transitional step or Canary rather than an immediate 100/0 Blue-Green cutover. When using weights, measure actual distribution, samples, observation, and clearly define when Green reaches 100%.

API names and target states vary across AWS, Azure, Google Cloud, and self-managed LBs. Consult provider documentation for deregistration delay, connection draining, slow start, and target health semantics.

## 11. Comparing Blue-Green with the Other Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Transition | Stop old, then start new | Replace in batches | Prepare new pool, then cut over | Gradually ramp candidate traffic |
| Downtime | Possible if no standby pool exists | Low with good capacity/readiness | Very low with clean cutover/routing | Low when routed properly |
| Overlap resources | Low | Low–moderate | High, often nearly two pools | Moderate, depends on candidate size |
| Blast radius | Potentially wide | Limited per batch | Potentially wide at cutover | Small initially, grows by stage |
| Rollback | Redeploy old version | Roll back batches/revisions | Switch route back to old pool | Reduce weight to Stable |
| Primary evidence | Downtime/startup/recovery | Capacity/mixed-version/batch | Green readiness/cutover/Blue rollback-ready | Candidate-vs-Stable/sample/traffic share |

Blue-Green fits when fast route switching is needed, resources suffice for two pools, and data compatibility holds. If capacity is constrained, Rolling Update may be more economical. If limiting exposure before full cutover is desired, Canary fits better. Recreate is acceptable when downtime is permitted and resource minimization is required.

## 12. Acceptance Criteria Checklist

The capstone passes only when the following mandatory criteria have evidence:

| Item | Acceptance Criterion | Evidence |
| --- | --- | --- |
| Two environments | Blue and Green have independent Deployments/replicas | `kubectl get deployments,pods` |
| Stable entry point | Service keeps the same name/port | Service YAML before and after |
| Initial routing | Before cutover, Service selects Blue | Selector + EndpointSlice + Blue response |
| Green readiness | Green has all replicas healthy | Rollout status + Pod conditions |
| Pre-cutover smoke | Green returns expected response/version | Direct request to Green |
| Cutover | Service/Listener switches to Green | Routing config + endpoint/target state |
| Actual traffic | New requests reach Green | Response marker, access logs, or version metrics |
| Observation | SLO, capacity, and business gates pass | Dashboard/evidence snapshot |
| Rollback | Route returns to Blue within RTO | Timestamps and Blue response |
| Data safety | Schema/session/queue compatible | Migration/contract/reconciliation evidence or note lab has no DB |
| Rollback window | Blue kept long enough, not scaled down early | Deployment/target state and decision record |
| Cleanup | Resources deleted only after evidence saved | Namespace/resource inventory |

### 12.1. Pass/Hold/Fail Outcomes

- **PASS:** all mandatory gates pass; cutover and rollback rehearsed; sufficient evidence collected.
- **HOLD:** missing samples, telemetry, data compatibility proof, or unmeasured recovery time.
- **FAIL:** incorrect routing, unhealthy Green, broken business invariants, rollback misses RTO, or uncontrolled side effects.

Never use Deployment `Available` or `rollout complete` status as the sole criterion.

## 13. Evidence Report to Submit

Produce an exercise report containing these sections:

1. **Environment:** cluster/context, namespace, timestamp, and operator.
2. **Release identity:** Blue version/digest, Green version/digest, manifest revision.
3. **Architecture:** diagram of the two pools and stable routing point.
4. **Pre-cutover evidence:** Pod/Deployment status, readiness, selector, EndpointSlice, and smoke response.
5. **Cutover evidence:** before/after selector/listener, target health, actual request response, and timestamps.
6. **Observation:** errors/latency, resource usage, dependency health, samples/window, and business checks.
7. **Rollback evidence:** trigger, decision, route change, service recovery timestamp, and RTO.
8. **Data compatibility:** schema/session/cache/queue/worker assessment; explicitly state what the lab did not simulate.
9. **Cost/capacity:** Blue+Green resources, headroom, and rollback pool retention duration.
10. **Decision:** Pass/Hold/Fail, evidence limitations, and pre-production recommendations.

### 13.1. Decision Record Template

```yaml
blueGreenExercise:
  service: storefront
  environment: lab
  namespace: bg-lab
  blue:
    deployment: storefront-blue
    version: v1
    readyReplicas: 2
  green:
    deployment: storefront-green
    version: v2
    readyReplicas: 2
  routing:
    stableService: storefront
    before: track=blue
    after: track=green
    rollback: track=blue
  checks:
    greenReadiness: PASS
    preCutoverSmoke: PASS
    cutoverRouting: PASS
    postCutoverSmoke: PASS
    rollbackRouting: PASS
    dataCompatibility: NOT_APPLICABLE_IN_ECHO_LAB
  recovery:
    startedAt: "<UTC timestamp>"
    recoveredAt: "<UTC timestamp>"
    measuredRtoSeconds: "<measured value>"
  decision: PASS
```

This is a fillable template, not completed results. Replace placeholders with measured data. For applications with databases or workers, `dataCompatibility` must never be marked `NOT_APPLICABLE`.

## 14. Lab Cleanup

Clean up only after saving manifests, outputs, the evidence report, and rollback results. Verify the exact namespace:

```bash
kubectl get namespace bg-lab
kubectl delete namespace bg-lab
```

Deleting the namespace deletes all resources in `bg-lab`. Do not change the namespace in the command without verifying scope. If retaining resources for review, skip cleanup.

## 15. Extended Exercises

### Exercise 1 — Green Not Ready

Green has only 1/2 replicas Ready, yet an operator wants to cut over. Explain why you must Hold and list the evidence to check.

**Hint:** capacity and redundancy gates are unmet; inspect Pod events, readiness, resources, image pull, EndpointSlice, and failure domains. Do not switch the selector until Green meets minimum healthy capacity.

### Exercise 2 — Selector Switched, Yet Requests Still Hit Blue

The Service selector is `track=green`, yet some requests from an existing client still receive `BLUE release v1`. List possible causes and how to distinguish them.

**Hint:** an old port-forward may remain bound to a Blue Pod; keep-alive/HTTP2 connections remain open; proxy/ingress/LB has not converged endpoint updates; sticky sessions or DNS cache. Inspect EndpointSlice, per-target/per-version access logs, and test with a fresh connection.

### Exercise 3 — Green Already Wrote to a New Schema

After cutover, Green writes to a new column unknown to Blue. Alerts force a rollback. Propose a safe response.

**Hint:** hold state and assess data impact; do not blindly route back to Blue if old code cannot read the schema. Use an adapter/roll-forward or compatible migration; run reconciliation and backups per recovery plan.

### Exercise 4 — Two-Environment Capacity Math

Blue needs 8 Pods to serve peak load. Green also needs 8 Pods at 100% traffic. The cluster currently has resources for only 12 Pods. State options before cutover.

**Hint:** increase quota/surge capacity, scale Blue/Green to measured load without dropping below minimum, choose another rollout strategy, or use a maintenance window. Never cut over an under-provisioned Green just because readiness passes.

### Exercise 5 — Evaluating the Rollback Window

Green has been stable for 20 minutes, but a critical batch job only runs hourly. Should Blue be deleted immediately?

**Hint:** no evidence covers the batch cycle yet. Retain Blue or use equivalent verification/reconciliation and record risk acceptance. The rollback window must cover critical business behavior, not an arbitrary timer.

## Remember

- Blue-Green uses two independent pools and one stable routing point; cutover switches traffic from Blue to Green.
- Green must pass readiness, smoke, capacity, compatibility, and observability gates before cutover.
- Verify routing using selector/target state, endpoints, and real requests; a successful patch command does not prove every connection switched.
- Keep Blue during the rollback window and measure recovery until service/business checks recover.
- Blue still running does not mean rollback is safe if Green changed schemas, events, caches, or side effects.
- Use expand-migrate-contract; contract only after the rollback window and old consumers finish.
- Parallel web pools do not mean workers/crons are permitted to execute side effects concurrently.
- Blue-Green requires overlap resources; size Green for full traffic and headroom before cutover.
- Shadow traffic can add evidence before cutover, but does not replace Canary or rollback drills.
- Capstone conclusions must include evidence, timestamps, release identities, RTO, and explicit limits for aspects not simulated in the lab.
