# Implementing Blue-Green with Separate Workloads and Proper Backend Selection

> **Chapter: Kubernetes Deployment.** Within module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud. This lesson guides implementing Blue-Green using two independent workloads, using Service selectors or traffic routing to select backends, verifying the new version before cutover, and preserving a safe fallback path.

## 1. What Is Blue-Green?

Blue-Green Deployment maintains two workload pools capable of serving the same application:

- **Blue:** the version currently receiving production traffic.
- **Green:** the new version deployed in parallel and verified separately before taking production traffic.

Once Green meets validation criteria, the system shifts traffic from Blue to Green. Blue is retained during a rollback window so traffic can switch back if issues surface and data remains compatible.

Both workload pools can share databases, caches, message brokers, and object storage. Blue-Green does not require duplicating all infrastructure or data. However, sharing dependencies makes version compatibility critical.

### 1.1. Overall Flow

~~~text
                 Client traffic
                       |
                       v
                Stable entry point
                       |
                 Backend selection
                    /       \
                   /         \
                  v           v
             BLUE pool     GREEN pool
             version 1     version 2
                  |           |
                  +-----+-----+
                        |
                        v
                Shared dependencies
              DB / Cache / Broker / APIs

Initial state: Stable -> BLUE
Preview tests:                 -> GREEN
Cutover:       Stable -----------------> GREEN
Rollback:     Stable <------------------ BLUE
~~~

The core requirement is that the two pools must be distinctly identifiable and operated independently. While testing Green, production traffic must not inadvertently reach Green before the cutover decision.

### 1.2. When Does Blue-Green Fit?

- You need to verify the new version in a production-like environment before shifting traffic.
- You want to shift traffic back to an already-running pool rather than rebuilding the old version during an incident.
- The application is stateless or holds state externally with a compatible schema.
- Sufficient capacity and quota exist to run both pools concurrently.
- A clear backend selection mechanism exists at the Service, Ingress, Gateway, load balancer, or service mesh layer.
- Readiness, smoke tests, and business outcomes can be verified before and after cutover.

Blue-Green typically consumes more resources than Rolling Update because it maintains two pools. In return, workload separation offers clearer candidate validation and faster traffic reversal when data conditions allow.

## 2. Blue-Green Architecture on Kubernetes

A common implementation creates two separate Deployments:

- `orders-api-blue` running the currently serving image version.
- `orders-api-green` running the new image version.

Both Deployments share an application label while carrying distinct slot labels. Each Deployment has its own selector so it never selects Pods from the other pool.

Services can be structured in two ways:

1. **Stable Service + Preview Service:** the production Service selects Blue; the preview Service selects only Green. At cutover, update the Stable Service's selector to Green.
2. **Dedicated Service per pool:** Blue Service and Green Service act as two independent backends. Ingress/Gateway/service mesh selects the backend or splits traffic weights.

Both patterns are valid. Choose whichever aligns with your routing capabilities and cutover needs.

### 2.1. Labels Must Separate the Two Pools

Example labels:

| Label | Blue | Green |
| --- | --- | --- |
| `app` | `orders-api` | `orders-api` |
| `slot` | `blue` | `green` |
| `release` | `3.1.0` | `3.2.0` |

Deployment selectors must include both `app` and `slot`. The production Service initially selects `app=orders-api, slot=blue`. The preview Service selects `app=orders-api, slot=green`.

If a Service only selects `app=orders-api`, it will match both Blue and Green Pods. Production traffic could then reach the new version before cutover, defeating Blue-Green isolation.

A Kubernetes Deployment's selector is immutable after creation. Do not design a single Deployment and mutate its selector to turn Blue into Green. Create two separate Deployments with stable selectors.

## 3. Example Manifest: Two Deployments and Two Services

The following manifest illustrates a stateless HTTP workload. Replace sample image tags with built, scanned, and approved image digests in real releases. Tune probes, resources, and replicas to fit the service.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-blue
  namespace: production
  labels:
    app: orders-api
    slot: blue
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: orders-api
      slot: blue
  template:
    metadata:
      labels:
        app: orders-api
        slot: blue
        release: "3.1.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-green
  namespace: production
  labels:
    app: orders-api
    slot: green
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: orders-api
      slot: green
  template:
    metadata:
      labels:
        app: orders-api
        slot: green
        release: "3.2.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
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
  name: orders-api-preview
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
~~~

In this example:

- `orders-api` is the stable Service used by production clients.
- `orders-api-preview` routes exclusively to Green for smoke testing.
- Both Deployments run three replicas so Green can be validated at production-like capacity.
- Readiness probes govern whether Pods qualify as endpoints.
- Startup probes protect slow-starting apps; liveness probes detect stalled processes.

Image tags in the example improve readability. Production should pin immutable digests and record image digests in release records. Never use mutable tags like `latest` as sole identifiers.

### 3.1. Verify Services Select the Intended Pods

After creating both Deployments and Services, inspect Pod labels:

~~~bash
kubectl get pods -n production -l app=orders-api --show-labels
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api-preview
~~~

The stable Service's EndpointSlice must contain only Ready endpoints from Blue. The preview Service must contain only Ready endpoints from Green. If endpoints from the wrong slot appear, halt before switching traffic and inspect selectors/labels.

## 4. Blue-Green Deployment Procedure

A deployment can be broken into the following phases:

1. Confirm Blue is serving and record its release identity.
2. Create or update the Green Deployment.
3. Wait for Green startup and readiness to succeed.
4. Verify capacity, configs, secrets, and dependencies.
5. Run smoke/synthetic tests via the Preview Service.
6. Verify business flows, schema compatibility, and side effects.
7. Approve cutover per release gate.
8. Switch the stable backend to Green.
9. Observe post-cutover health throughout the rollback window.
10. Keep Blue standing by until the rollback window closes and data compatibility is confirmed.
11. Once the release is stable, decommission the Blue pool per policy.

### 4.1. Deploying Green

Apply the Green manifest:

~~~bash
kubectl apply -f orders-api-green.yaml
kubectl rollout status deployment/orders-api-green -n production --timeout=10m
kubectl get pods -n production -l app=orders-api,slot=green
~~~

Proceed only when all desired replicas are running, Pods are stably Ready, and no abnormal restarts occur. Deployment `rollout status` only confirms rollout progress by Kubernetes criteria; it does not prove business correctness.

### 4.2. Verifying Green via Preview Service

The Preview Service allows calling Green internally without touching the stable Service.

~~~bash
kubectl run orders-api-smoke -n production --rm -i --restart=Never --image=curlimages/curl -- curl -fsS http://orders-api-preview/readyz
~~~

This command illustrates checking an endpoint from an ephemeral Pod in the same namespace. Depending on cluster policy, use approved test jobs or an internal test runner. Never expose preview services publicly just for testing convenience.

Smoke tests should cover:

- Health endpoints and essential dependencies.
- Representative read requests with realistic data.
- Safe test business flows.
- Serialization/deserialization of legacy state.
- API compatibility with supported clients and consumers.
- Access permissions and environment configuration.

Never run synthetic transactions that trigger real payments, email real customers, or leave irreversible side effects. Use sandboxes, test tenants, or safely cleanable data.

## 5. Cutover by Updating the Service Selector

With a stable Service selecting one slot, cutover switches the selector from Blue to Green:

~~~bash
kubectl patch service orders-api -n production --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"green"}}}'
~~~

The Service keeps its name and ClusterIP. Kubernetes updates EndpointSlices to match the new selector; kube-proxy or the dataplane updates forwarding paths afterward. Clients keep calling the same DNS/service name.

### 5.1. Post-Cutover Verification

~~~bash
kubectl get service orders-api -n production -o yaml
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
kubectl get pods -n production -l app=orders-api,slot=green
~~~

Verify the stable Service's endpoints point solely to Green and readiness stays healthy. Then inspect metrics by release version, business outcomes, error rates, latency, dependencies, and data integrity.

### 5.2. A Service Selector Switch Is Not a Network-Wide Atomic Transaction

Updating a selector alters an API object; the EndpointSlice controller and dataplane need time to converge. Do not describe cutover as an instantaneous atomic switch across every node:

- Some nodes may update endpoints earlier than others.
- Already-open connections can keep flowing to the old backend until closed.
- WebSockets/gRPC streams and long-lived requests may stay pinned to Blue.
- External load balancers can have their own propagation delays.

Measure convergence time, enforce timeout/drain policies, and track requests by backend version. If you need weighted traffic shifts or granular connection draining, use Ingress/Gateway/service mesh or an appropriate load balancer.

### 5.3. Ensure the Service Selector Does Not Match Both Pools

After cutover, the selector must retain both `app` and `slot`. Never remove `slot` from the selector while Blue and Green still share `app=orders-api`. Dropping `slot` causes the Service to distribute requests across both versions.

## 6. Rollback by Switching the Stable Service Back to Blue

If Green fails after cutover and Blue remains compatible with current data, patch the selector back:

~~~bash
kubectl patch service orders-api -n production --type merge -p '{"spec":{"selector":{"app":"orders-api","slot":"blue"}}}'
~~~

Then confirm the stable Service's EndpointSlice contains only Blue and verify requests/business outcomes.

Rolling back via Service selector does not alter images in either Deployment. It only changes which backend the stable Service selects. Keep Green intact for investigation if needed; never delete Pods or logs before preserving evidence.

### 6.1. Conditions for Rolling Back to Blue

- Blue is still running with sufficient capacity to serve traffic.
- Blue passes readiness and has healthy dependency access.
- Blue can read the schema/state written by Green.
- No new side effects exist that require Green to finish.
- Workers/cronjobs and event consumers are under control.
- Connection draining and retry policies will not duplicate transactions.

If Green already wrote schemas or enum values Blue cannot parse, routing back can worsen the outage. In that situation, perform a forward fix, adapter deploy, or data repair before switching back to Blue.

### 6.2. Do Not Confuse `rollout undo` with Cutover Rollback

With two separate Deployments, traffic rollback means switching the stable Service's selector. Running `rollout undo` on the Green Deployment only alters Green's Pod template; it does not point the stable Service back to Blue. Conversely, running `rollout undo` on Blue is not how traffic shifts.

Target the right object:

- Service selector/route: selects backend.
- Deployment: selects artifact and Pod template for a pool.
- Config/Secret: selects verified runtime settings/credential references.
- Database: manages schema and data separately.

## 7. Using Gateway API or Ingress for Backend Selection

Service selectors suit full-cutover backend swaps in a single update. When gateway-layer traffic control is needed, route to two separate Services and use weighted backends when supported by the implementation.

Gateway API `HTTPRoute` can express multiple backends with weights:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - orders.example.com
  rules:
    - backendRefs:
        - name: orders-api-blue
          port: 80
          weight: 90
        - name: orders-api-green
          port: 80
          weight: 10
~~~

To use this pattern, create two separate Services:

- `orders-api-blue` selecting `app=orders-api, slot=blue`.
- `orders-api-green` selecting `app=orders-api, slot=green`.

The Gateway implementation must support weighted `backendRefs` with matching `GatewayClass`/route settings. Check `Accepted`/`Programmed` route statuses and live metrics; do not assume every controller supports all features identically.

### 7.1. Choosing Between Selector Switching and Weighted Routing

| Mechanism | Suitable when | Characteristics |
| --- | --- | --- |
| Stable Service selector | Switching primary backend from Blue to Green | Simple; shifts nearly all new requests after propagation |
| Gateway/Ingress weighted backends | Testing partial traffic or gradual cutover | Splits ratios; depends on controller |
| Service mesh traffic policy | Routing by header, identity, locality, or retry policy | Flexible, but adds control plane and operational overhead |
| External LB target groups | Blue/Green run across separate node pools/clusters/environments | Can integrate health checks and traffic switching outside the cluster |
| DNS switch | Shifting between independent endpoints/environments | Affected by TTL, resolver caching, and connections; hard to control instantly |

Weighted routing like 90/10 progressing to 25/75 is a form of progressive delivery close to Canary. Classic Blue-Green prepares Green completely and then cuts over; you can combine both patterns, provided goals and measurements are clearly stated.

## 8. Resources and Capacity in Blue-Green

If Blue runs three replicas and Green runs three replicas, running both pools concurrently requires nearly double the workload's resources—before accounting for surge during Green rollout and testing overhead.

Calculate:

- CPU/memory requests and limits for both pools.
- Node capacity, quotas, Pod density, and IP addresses.
- HPA min/max for each Deployment.
- Resource overhead of sidecars, proxies, and observability agents.
- Combined database connection pools for Blue and Green.
- Cache connections, broker connections, and downstream rate limits.
- Headroom for migration jobs, cache warming, and synthetic tests.

### 8.1. HPA and Independent Scaling per Pool

Because Blue and Green are separate Deployments, HPAs should manage each independently. Never point a single HPA using `app=orders-api` at shared Pods or target the wrong pool.

Example HPA for Green:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api-green
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api-green
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

This HPA simply illustrates scaling Green independently. If CPU does not reflect the bottleneck, choose a better metric and configure requests properly so utilization stays meaningful.

### 8.2. Do Not Scale Blue to Zero Too Early

Keeping enough Blue replicas during the rollback window enables rapid traffic fallback. Scaling Blue to zero saves compute, yet introduces cold starts, cache warming, connection establishment, and scale-up delay during rollback.

Decide how many replicas to retain based on:

- Release risk level.
- Target rollback time.
- Current capacity and cost.
- Boot/warm-up duration.
- Schema/state compatibility status.

## 9. Shared Databases and Data Between Blue and Green

Blue-Green does not isolate the database when both Deployments connect to the same database. During transition, both versions may read and write concurrently. Schemas and semantics must stay compatible.

Example:

- Blue only understands statuses `PAID`, `PACKING`, `SHIPPED`.
- Green introduces `READY_FOR_PICKUP`.
- Green writes `READY_FOR_PICKUP` before or after cutover.
- If traffic rolls back to Blue, Blue code may fail to understand the new state.

### 9.1. Expand-Migrate-Contract

A safe workflow:

1. **Expand:** add fields/tables/indexes additively while preserving old schema.
2. **Deploy compatible version:** both Blue and Green can read data during transition.
3. **Migrate:** backfill in checkpointed batches with reconciliation.
4. **Switch:** shift traffic after health/business gates pass.
5. **Observe:** hold the rollback window and monitor data written by Green.
6. **Contract:** drop old schema only after the rollback window closes and no old consumers remain.

Destructive migrations must not be bundled into cutover if doing so prevents Blue from running.

### 9.2. Check Semantics, Not Just Schema

Two versions can read the same column while interpreting it differently. Check:

- Enums and state transitions.
- Currency units, timezones, and precision.
- Access control rules.
- Idempotency keys and deduplication.
- Event ordering and retry semantics.
- Default/null handling.
- Invariants spanning multiple tables or services.

## 10. Background Workers, Queues, and CronJobs

Blue-Green can easily cause duplicate processing if both pools run workers or schedulers simultaneously.

Examples:

- Blue and Green subscribe to the same topic using two separate consumer groups: both process every message.
- Both Deployments run schedulers: duplicating periodic reports or billing runs.
- Green workers consume production messages while you only intended to test the API.
- Both versions fire webhooks or notifications.

### 10.1. Decoupling API Traffic from Job Processing Ownership

During Green preview:

- Deploy the API container with worker intake disabled.
- Separate workers into an independent Deployment with explicit replica/feature config.
- Enable Green consumers only after cutover or under an explicit ownership strategy.
- Use idempotency/deduplication and leases/fencing when multiple workers might contend.
- For CronJobs, manage suspend/activation and schedules so both pools do not run overlapping jobs.

Do not rely solely on Service selectors to control consumers, since consumers normally connect directly to brokers rather than receiving HTTP traffic through a Service.

### 10.2. Smoke Test Side Effects

Testing Green against production data can generate real orders, emails, payments, or messages. Use test tenants, sandbox providers, cancellable transactions, and dedicated idempotency keys. Tag test events clearly to exclude them from business metrics without masking real errors raised during testing.

## 11. Sessions and Connections During Backend Switching

Blue and Green can share a session store so users keep logical session state as new requests hit Green. However, active TCP sockets, WebSockets, and gRPC streams remain bound to whichever Pod owns the connection.

Before cutover, examine:

- Is the session schema backward- and forward-compatible?
- Are cookies/tokens/signing keys compatible?
- Does connection draining enforce time bounds?
- Can clients reconnect/resume cleanly?
- Will sticky sessions pin clients to Blue after cutover?
- Should WebSocket/gRPC streams drain or persist through the rollback window?

If all new requests must reach Green immediately, check affinity, cookie routing, or service mesh policies. Clients may continue using existing connections to Blue briefly even after the stable Service flips.

## 12. Health Gates and Business Gates Before Cutover

Do not cut over simply because the Green Deployment is Available. Combine:

### Kubernetes/Technical Gates

- Sufficient Ready replicas.
- No abnormal startup/liveness/readiness errors.
- Zero crash loops or OOMs.
- Capacity sufficient for expected load.
- Dependency connectivity and latency within targets.
- Preview Service selects only Green endpoints.
- Network policies, TLS, and identities verified.

### Functional/Business Gates

- Smoke tests and synthetic transactions pass.
- API contracts compatible with clients/consumers.
- Business outcomes within baseline bounds.
- Zero data integrity violations.
- Zero duplicate side effects.
- Metrics separated by release/version.
- Telemetry complete with adequate sample size.

### Approval Gate

- Release digest/config revision confirmed.
- Data/schema compatibility verified.
- Cutover scope and timing approved.
- Rollback target and route-back conditions defined.
- Post-cutover observation owner assigned.

## 13. Post-Cutover Observation

After shifting traffic, monitor throughout a predefined rollback window. Never delete Blue the instant smoke tests pass.

Split metrics by version/slot:

- Request rate, 4xx/5xx, timeouts.
- p50/p95/p99 latency.
- CPU, memory, throttling, and restarts.
- Database pools, query latency, and errors.
- Cache hit/miss, evictions, and latency.
- Queue lag, retries, DLQ, and job completion.
- Checkout/payment/order success or core outcomes.
- Session restores, forced logouts, and reconnects.
- Data integrity, duplicate transactions, and reconciliation mismatches.

Attach release ID, image digest, config revision, slot, and region to logs/traces/metrics while avoiding excessive cardinality and never logging sensitive data.

### 13.1. Continue, Pause, or Roll Back?

| Condition | Action |
| --- | --- |
| Green passes technical and business gates over sufficient window | Continue serving; plan rollback window closure |
| Insufficient metric samples or telemetry lag | Hold current state; pause promotion/cleanup |
| Minor regression with unclear cause | Hold or reduce exposure per policy; investigate |
| Hard business/data/security guardrail breached | Stop expansion; shift traffic or disable features per verified recovery plan |
| Blue incompatible with new state | Do not route back blindly; roll forward or repair first |

## 14. Cleaning Up Blue Once the Release Stabilizes

Scale down or delete Blue only when:

- The rollback window has elapsed.
- Green meets SLOs/business outcomes over the observation period.
- No active connections/requests/jobs remain on Blue.
- Worker/cron ownership has transferred.
- Data written by Green aligns with upcoming release plans.
- Artifact/config release records and alternative recovery paths exist.
- Owner approves closing the route-back option.

Retain image digests, manifests, config revisions, and logs per retention policy. You do not have to keep Blue Pods running indefinitely; keeping artifacts and metadata enables redeployment when needed.

## 15. Common Blue-Green Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Service selector filters only `app`, not `slot` | Traffic hits both Blue and Green before cutover | Include both `app` and `slot` in selector |
| Using one Deployment and mutating its selector | Selector is immutable or Pods get mismatched | Create separate Blue and Green Deployments |
| Switching Service before Green is Ready | Requests fail or hit empty endpoints | Wait for rollout, readiness, and preview tests |
| Assuming Service selector switch is cluster-wide atomic | Some requests/connections still reach Blue | Monitor propagation and draining |
| Deleting Blue immediately after cutover | Lose fast rollback path | Keep Blue during the rollback window |
| Rolling back traffic despite incompatible schema | Old code errors or corrupts data | Expand-contract and compatibility tests |
| Both pools running consumers/schedulers | Jobs, payments, or notifications duplicated | Separate worker ownership, pause standby, and use idempotency |
| Running synthetic tests with real data | Causes production side effects | Test tenants/sandboxes and safe cleanup |
| Failing to budget double-run resources | Missing CPU/memory/quota to run Green | Capacity planning and independent HPAs |
| HPA selector targeting both pools | Scales wrong workload | Set `scaleTargetRef` per Deployment |
| Checking only Pod Ready | Fails to catch business regressions | Business gates and per-version metrics |
| DNS cutover ignoring TTL | Clients still hit old endpoints | Use controlled routing layer or plan TTL/connection behavior |

## 16. Lab: Setting Up Blue-Green for `orders-api`

### Context

`orders-api` is running v3.1.0 on Kubernetes with three replicas. The `orders-api` Service selects `app=orders-api`. The team wants to deploy v3.2.0 using Blue-Green while preserving a rollback path.

### Tasks

1. Create Blue and Green Deployments with slot-separated selectors.
2. Create a stable Service and a preview Service.
3. Prove the stable Service initially selects only Blue.
4. Deploy Green and wait for readiness.
5. Run smoke tests via the preview Service.
6. Verify schema/session compatibility and worker side effects.
7. Switch the stable Service selector to Green.
8. Observe business/technical metrics.
9. Practice routing back to Blue in the lab environment.
10. Define criteria for retaining or cleaning up Blue.

### Solution Hint

Label Blue with `app=orders-api, slot=blue` and Green with `app=orders-api, slot=green`. Each Deployment's selector must match both labels. The stable Service initially selects `slot=blue`; the preview Service selects `slot=green`. Inspect EndpointSlices to confirm neither Service mixes Pods.

Deploy Green with adequate capacity, verify startup/readiness, then invoke the preview service via internal smoke tests. Verify version, config, secret references, dependencies, and business flows. Disable Green workers/schedulers during preview or ensure they do not consume production work concurrently.

Once release gates pass and approval is granted, patch the stable Service's selector to `slot=green`. Verify EndpointSlices, response versions, and business outcomes. In the lab, patch back to `blue` to practice traffic rollback. Before routing back in production, confirm Blue can read data written by Green and no pending side effects require follow-up.

## 17. Blue-Green Deployment Checklist

### Workload and Routing

- [ ] Blue and Green are two separate Deployments.
- [ ] Deployment selectors include distinct `app` and `slot` labels and are never mutated post-creation.
- [ ] Stable Service selects only the active pool.
- [ ] Preview Service selects only Green.
- [ ] EndpointSlices verified before and after cutover.
- [ ] Gateway/Ingress implementation supports the chosen routing mechanism.
- [ ] Handling exists for old connections, sticky sessions, and draining.

### Green Validation

- [ ] Image digest and config revision match the release.
- [ ] Green has full replicas, stable Ready status, and sufficient capacity.
- [ ] Smoke/synthetic tests pass through the preview backend.
- [ ] Dependencies, TLS, identities, and network policies pass.
- [ ] Session/schema/API compatibility verified.
- [ ] Workers/CronJobs do not duplicate runs.
- [ ] Tests create no unintended production side effects.

### Cutover and Rollback

- [ ] Approval and release gates satisfied.
- [ ] Post-cutover observation window established.
- [ ] Technical/business metrics separated by version/slot.
- [ ] Blue retained throughout the rollback window.
- [ ] Route-back validated against current data.
- [ ] Service selector rollback is not confused with Deployment `rollout undo`.
- [ ] Blue cleaned up only after rollback window closes and confirmation is recorded.

### Capacity and Data

- [ ] Concurrent resources budgeted for both pools.
- [ ] HPAs and quotas configured independently.
- [ ] Combined database connection pools stay within capacity.
- [ ] Migrations follow expand-migrate-contract.
- [ ] Idempotency/reconciliation handles side effects.
- [ ] Plans cover events, queues, caches, sessions, and object state.

## Key Takeaways

Blue-Green on Kubernetes requires two separate workloads and an explicit backend selection mechanism. Use `slot` labels to isolate Pods, immutable Deployment selectors, a stable Service pointing to Blue, and a preview Service pointing to Green. Switch the stable Service selector or Gateway route only after Green passes readiness, smoke tests, compatibility checks, and business gates.

A Service selector switch is not an atomic transaction across every node; EndpointSlices and the dataplane take time to converge, and existing connections can continue reaching Blue. Retain Blue during the rollback window, yet route back only if schemas, sessions, and side effects remain compatible. Budget resources for both pools, control workers/CronJobs to prevent duplicate execution, and decommission Blue only after confirming release stability.
