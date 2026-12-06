# Distinguishing Fast Traffic Switching from Truly Atomic Cutover

## 1. The Cutover Problem in Blue-Green

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk. With Blue-Green, the operations team prepares a new environment alongside the current one, verifies the new environment, and then shifts traffic to it. Changing the route may be a single configuration update, yet that does not mean every client, proxy, and connection in the system switches to the new version at the exact same instant.

This lesson focuses on the differences between:

- **Fast cutover:** a quick route-control operation, such as changing a Service selector or switching a load balancer backend.
- **Atomic cutover:** the entire system observes a consistent transition boundary; no client or component continues using the old route outside allowed bounds, no out-of-budget service gap occurs, and related states follow the same rules.
- **Post-switch convergence:** distributed components receive and apply the new configuration over time; during this interval, old state, new state, or connections still using the old backend may coexist.

An update command may complete in milliseconds at the control plane, while the data plane needs additional time to converge. Open connections, DNS caches, session affinity, queues, and databases also have their own lifecycles. Therefore, cutover must be measured by actual request behavior, and the level of consistency required by the service must be clearly defined.

After this lesson, learners will be able to:

1. Distinguish updating route configuration from all requests actually reaching the new version.
2. Explain why Services, Ingresses, Gateways, load balancers, and DNS have different convergence latencies.
3. Identify the impact of long-lived connections, keep-alive, sessions, caches, and in-flight requests.
4. Design preparation, cutover, drain, verification, and rollback steps for Blue-Green.
5. Measure the interval during which both versions receive requests through a single service address.
6. Evaluate data compatibility and determine when a cutover requires quiescing or a stronger synchronization boundary.

## 2. The Blue-Green Model and Traffic Switch Point

Blue-Green maintains two version groups that can be deployed independently:

- **Blue:** the version currently serving users.
- **Green:** the new version provisioned and tested prior to receiving main traffic.

A stable access address such as a Service or load balancer hostname serves as the user entry point. Before cutover, the entry point selects Blue. After cutover, it selects Green. Blue is usually retained for a period of time so routes can switch back if an issue is detected.

~~~mermaid
flowchart LR
    C["Client"] --> E["Stable endpoint"]
    E -->|Before cutover| B["Blue v1"]
    E -.->|Dedicated prep / testing| G["Green v2"]
    G --> D[("Database / shared dependencies")]
    B --> D
    E -->|After cutover| G
    B -.->|Retained during rollback window| R["Blue ready for reverse route switch"]
~~~

This model separates two activities: preparing the new version and letting the new version receive production requests. Green can be deployed, health-checked, and smoke-tested over a dedicated preview path while users still access Blue.

### 2.1. Kubernetes Example

Two independent Deployments share an application label but have different `track` labels:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-blue
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
      track: blue
  template:
    metadata:
      labels:
        app: catalog
        track: blue
        app.kubernetes.io/version: "1.4.2"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:BLUE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-green
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
      track: green
  template:
    metadata:
      labels:
        app: catalog
        track: green
        app.kubernetes.io/version: "1.5.0"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:GREEN_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
~~~

Replace `BLUE_DIGEST` and `GREEN_DIGEST` with the full built and tested digests. The Deployments use distinct selectors so neither accidentally manages Pods belonging to the other group.

The production Service can select Blue before cutover:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  selector:
    app: catalog
    track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

An additional preview Service selecting only Green can be created for internal smoke tests:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-green-preview
spec:
  selector:
    app: catalog
    track: green
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Before cutover, wait for Green to become Available, check Ready Pods, test via the preview Service, and verify dependencies. For example:

~~~bash
kubectl wait --for=condition=Available deployment/catalog-green --timeout=5m
kubectl get pods -l app=catalog,track=green
kubectl get endpointslices -l kubernetes.io/service-name=catalog-green-preview
~~~

Update the production Service selector only after verification gates pass.

### 2.2. Cutover via Service Selector

The selector can be changed with a single Service update:

~~~bash
kubectl patch service catalog --type=merge \
  -p '{"spec":{"selector":{"app":"catalog","track":"green"}}}'
~~~

Then watch the EndpointSlice and send requests through the production address:

~~~bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=catalog -w
kubectl get service catalog -o yaml
~~~

Roll back the selector to Blue if an issue is detected and Blue remains compatible with current data state:

~~~bash
kubectl patch service catalog --type=merge \
  -p '{"spec":{"selector":{"app":"catalog","track":"blue"}}}'
~~~

The `patch` command only updates a Service object in the Kubernetes API. This is a fast configuration operation at the control plane. The controller creates or updates the EndpointSlice afterward; nodes and proxies update forwarding rules on their own schedules. Therefore, you cannot deduce that all requests on all nodes have switched to Green the moment `patch` returns success.

## 3. Three Distinct Layers of a Route Switch

To evaluate a cutover, distinguish at least three layers:

| Layer | What happens | What is observable |
|---|---|---|
| Control plane | API receives the selector or route config update | Patch command succeeds, new `resourceVersion`, desired config |
| Reconciliation / distribution | Controller updates EndpointSlice or backend config; components distribute config to proxies | EndpointSlice, controller status, ACKs, or gateway sync status |
| Data plane | Proxies, nodes, load balancers, and live connections forward requests to backends | Request version headers, access logs, traces, responses, and actual errors |

A change at the control plane does not mean the data plane has applied it uniformly. Some nodes may receive the new config before others. Some proxies may still be handling connections established prior to cutover. One client may keep an old IP or connection while another client already hits Green.

### 3.1. Service Selector and EndpointSlice

When a Service selector changes from `track: blue` to `track: green`, Kubernetes must update the matching endpoint list. EndpointSlice is the API resource describing a Service's endpoints. Reconciliation and change distribution occur asynchronously.

Nodes in the cluster update forwarding rules via kube-proxy or an equivalent data plane mechanism. Update duration varies with control-plane load, cluster size, network plugin, and proxy implementation.

During convergence, inspect:

- Current Service selector.
- Whether the EndpointSlice includes Green endpoints with the right `ready` status.
- Whether Blue endpoints have been removed from the new endpoint list.
- Which version requests from various locations inside the cluster actually reach.
- Whether 503 errors, timeouts, or connection resets occur during the update.

Even after EndpointSlice reflects Green, previously established connections may continue going to Blue. Therefore, endpoint state and request logs are two separate forms of evidence.

### 3.2. Ingress, Gateway, and Load Balancer

If the entry point is an Ingress controller, Gateway API, or external load balancer, switching depends on how each product receives and applies configuration.

A controller may watch API changes, render new config, validate it, and distribute it across multiple proxy instances. Some proxies may reload before others. Cloud load balancers may take time to update targets, health status, or listener rules.

Check real status according to the platform in use:

- Are routes or backend references pointing to Green yet?
- Have all proxy instances confirmed the new config?
- Have Green backends passed health checks at the load balancer itself?
- Are any instances still sending new requests to Blue past the expected window?
- Is connection draining or deregistration delay holding Blue backends?

There is no single convergence time valid across all controllers and cloud providers. Measure it on the actual system and set timeout thresholds in the runbook.

### 3.3. DNS Is Not an Instant Switch

Another Blue-Green approach changes DNS records so the hostname switches from Blue's address to Green's. This is easy to grasp, yet does not ensure a fast or uniform cutover:

- Resolvers and clients may cache results per TTL or their own policies.
- Some clients do not honor TTL as expected.
- Open connection pools and TCP/TLS connections keep using the old address.
- Different resolvers may return different answers during the update window.
- Health checks on the new address do not prove all clients are using it.

DNS is suitable when the team accepts TTL-based transition times and plans to retain Blue longer than the cache window. If request-level cutover control is needed, routing at a gateway or load balancer is usually easier to observe and control.

## 4. Why Do Open Connections Make Cutover Non-Atomic?

Backend selection typically happens when creating a connection or when a proxy decides the upstream for a request. Once a connection is established, it may persist even after new route config is applied.

Cases to account for:

| Connection type | Possible behavior |
|---|---|
| HTTP keep-alive | Sequential requests may reuse an already-open connection to the Blue backend |
| HTTP/2 | Multiple streams may keep running over the same TCP connection to an old proxy/backend |
| WebSocket | Bidirectional connections can outlive cutover by a long time |
| gRPC streaming | Open streams continue using the selected backend until closed or timed out |
| TCP database/session | Application or proxy connection pools may remain bound to the old address |
| Background job | Old workers may continue processing work picked up before the route switch |

Thus, after new requests begin reaching Green, final responses from Blue may still appear. That is not necessarily an error; old requests may simply be finishing. However, if Blue and Green are incompatible with the same data or API contract, this period can produce hard-to-reproduce errors.

### 4.1. Draining Blue Connections

A controlled drain workflow typically includes:

1. Stop distributing new requests to Blue.
2. Mark Blue backends as draining or reduce new connection intake per proxy/load balancer features.
3. Allow in-flight requests to finish within a configured deadline.
4. Monitor open connections, in-flight requests, and completion times.
5. After timeout, handle remaining connections according to documented policy.
6. Scale down or stop Blue only once confirmed no critical work remains.

Do not delete the Blue Deployment right after patching the selector. Premature deletion can sever WebSockets, gRPC streams, long requests, or active work.

`terminationGracePeriodSeconds`, `preStop`, and graceful shutdown assist Pod draining, but do not automatically replace connection draining at the gateway/load balancer. Verify ordering and timeouts across layers so Pods are not terminated before proxies finish draining.

## 5. Sessions, Cookies, and User State

Even after new requests route to Green, users may still hold sessions tied to Blue.

Some applications store sessions in Pod memory. When a client moves to Green, the session does not exist there and the user may be logged out or lose state. Sticky sessions or cookie affinity can also keep users pinned to Blue.

To reduce risk:

- Store sessions in a shared store accessible to both versions.
- Maintain session format compatibility across the Blue-Green window.
- Ensure cookies, tokens, and authentication mechanisms are understood by both versions.
- If using affinity, clearly define how long affinity can keep clients on Blue and when it expires.
- Test transferring an active session through the production entry point.
- For long-lived connections, specify drain duration and how clients reconnect.

If sessions cannot be shared, you may need to accept users creating new sessions, retain Blue longer, or design a separate session-migration phase. Do not evaluate cutover success solely from an HTTP 200 on a health endpoint.

## 6. Shared Data and Business Consistency

Blue and Green frequently access the same database, cache, object storage, or message broker. During cutover, both versions may read/write data concurrently due to open requests, background workers, or old connections.

A route-switching operation is not a transaction spanning data systems. It does not automatically lock all writers, roll back committed transactions, or guarantee backward-compatible migrations.

### 6.1. Compatible Schemas During the Transition Window

For database changes, use the expand–migrate–contract workflow:

1. **Expand:** add new columns, tables, or structures while Blue can still operate.
2. **Migrate:** backfill data and deploy code capable of compatible reads/writes.
3. **Cutover:** shift traffic to Green once data conditions are confirmed.
4. **Contract:** remove old structures after Blue is outside the rollback window and all consumers have migrated.

For example, if Green needs a `preferred_currency` field, add it as nullable or with a suitable default first. Blue must continue functioning while this field exists. If Green writes data in a format Blue does not understand, rolling back to Blue can fail even if switching the selector succeeds.

### 6.2. Background Workers and Side Effects

If both Blue and Green run workers, schedulers, or queue consumers, both groups may execute the same task or emit duplicate side effects. Clearly decide which workers operate in each phase.

Control mechanisms:

- Separate worker Deployments from web Deployments to toggle them on schedule.
- Use leader election or distributed locks with fencing tokens when only one group may run tasks.
- Design idempotent consumers so repeated processing does not corrupt data.
- Tag messages and logs with version or release IDs.
- Stop accepting new messages in the old group and wait for in-flight messages to finish before shutting down.

If you only switch the web Service selector and forget workers, Blue-Green may move the user interface to Green while Blue keeps mutating background data.

## 7. Cutover Levels and What Counts as Atomic

"Atomic" must be defined by scope. A change may be atomic at one layer without being atomic system-wide.

| Level | Meaning | Example | Limitation |
|---|---|---|---|
| API object atomicity | An object update is saved as a new configuration version | Changing a Service selector with one API patch | Controllers and data plane may not apply it simultaneously |
| Controller convergence | The controller has observed and processed the new config | EndpointSlice reflects the Green group | Proxies/nodes may not be synced yet |
| Per-proxy cutover | One proxy instance starts using the new route | One gateway instance sends new requests to Green | Other proxy instances may still use the old route |
| Request-level decision | Each new request is routed according to an explicit config or generation | Gateway selects backend by route generation | In-flight requests may finish on the old backend |
| Global quiescent cutover | No old requests or writers remain; all entry points controlled before opening new version | Pause incoming requests, drain, confirm barrier, then open Green | May require a serving pause and multi-system coordination |

In most distributed Kubernetes/cloud environments, standard Blue-Green achieves a **fast cutover with eventual convergence**, not a single global atomic instant. A single entry point helps define a cleaner boundary for new requests, yet still requires handling old connections and data state.

### 7.1. When Is a Stronger Boundary Needed?

If the business requires that zero requests are processed by both versions after a specific cutoff, the team may need a quiesce workflow:

1. Pause incoming requests or place the system into controlled maintenance mode.
2. Stop dispatching new work to Blue workers.
3. Wait for in-flight requests, transactions, and messages to complete.
4. Confirm no old writers remain and data is in a consistent state.
5. Update routes to Green and confirm gateways/proxies have applied them.
6. Reopen requests and workers.
7. Verify live requests and business metrics.

This workflow creates a more provable operational boundary, but may incur downtime. If the requirement is strict zero downtime while also forbidding any request from touching two versions during the transition, requirements may conflict; clarify the atomicity scope and acceptable disruption.

## 8. Fast Cutover Does Not Mean Instant Rollback

If Green fails after cutover, switching the selector or backend back to Blue can be fast. Yet rollback goes through a similar convergence process:

- Control plane accepts the revert config to Blue.
- Controllers and proxies distribute the old route.
- Open connections may continue on Green.
- New requests may temporarily go to Blue or Green depending on convergence timing.
- Blue must remain healthy and compatible with data written by Green.
- Gateways, sessions, and workers must be checked after switching back.

Therefore, keeping Blue ready is necessary but not sufficient. Verify Blue can operate with current schemas, messages, and data. If Green made breaking changes, switching routes back to Blue can worsen the incident.

### 8.1. Rollback Runbook

| Step | Action | Verification condition |
|---|---|---|
| 1 | Stop expanding or scaling Green; record errors and release ID | Version, scope, and failure signals identified |
| 2 | Check that Blue is Ready and has enough capacity | Blue passes health checks and smoke tests |
| 3 | Check database/schema/sessions and side effects | Blue is compatible with current data |
| 4 | Switch route back to Blue | Control plane accepted the configuration |
| 5 | Observe EndpointSlice/proxies and requests | New requests reach Blue, errors drop |
| 6 | Drain Green connections | No critical requests remain on Green or handled per policy |
| 7 | Confirm service recovery | SLOs, error rate, latency, and business metrics stabilize |

Do not delete Green right when selector rollback finishes. Retain logs, metrics, traces, and the environment for investigation. Only reclaim resources once the observation window ends and an operational decision is made.

## 9. Measuring Cutover Speed and Consistency

Measuring only how long a patch command runs is not enough. Track the control plane, endpoints, and requests over the real access path simultaneously.

### 9.1. Milestones to Record

| Milestone | Meaning |
|---|---|
| `T_patch_start` | Route-change request initiated |
| `T_api_accepted` | API confirms config update |
| `T_endpoint_green` | EndpointSlice begins reflecting Green endpoints |
| `T_first_green_request` | First production client receives a response from Green |
| `T_last_new_blue_request` | Last new request routed to Blue |
| `T_last_blue_inflight_done` | Last critical in-flight request/connection on Blue completes |
| `T_all_edges_green` | Monitored entry points/proxies all apply the Green route |
| `T_stable` | Error rate, latency, and business metrics reach stable thresholds |

Milestones may not follow strict order on every platform. For example, a request holding an open connection to Blue may finish after the gateway has switched new requests to Green.

### 9.2. Metrics to Calculate

~~~text
Control-plane update time = T_api_accepted - T_patch_start

First-green latency = T_first_green_request - T_patch_start

Mixed-routing window = T_last_new_blue_request - T_first_green_request

Blue drain time = T_last_blue_inflight_done - T_last_new_blue_request

Service recovery time = T_stable - T_patch_start
~~~

If `T_last_new_blue_request` occurs before `T_first_green_request`, there may be a routing gap; check for failed requests between those two points. If the two overlap, there is a window where new requests are served by both Blue and Green. Use version headers, logs, or traces to distinguish backends.

**Downtime** and **mixed-routing window** are different metrics. If both Blue and Green are healthy, mixed routing may cause zero downtime, yet still cause errors if the two versions are incompatible. Conversely, a cutover with zero mixed routing can still incur downtime if the entry point has no backend briefly.

### 9.3. Example Measurement Results

Suppose a staging measurement records:

| Milestone | Relative timestamp |
|---|---:|
| Patch started | 0 ms |
| API accepted | 35 ms |
| EndpointSlice reflects Green | 180 ms |
| First request reaches Green | 240 ms |
| Last new request reaches Blue | 1,850 ms |
| Last Blue connection completes | 4,600 ms |
| Monitored edges all use Green | 2,100 ms |
| Service metrics stabilize | 8,000 ms |

Results:

~~~text
Control-plane update time = 35 ms
First-green latency = 240 ms
Mixed-routing window = 1,850 - 240 = 1,610 ms
Blue drain time = 4,600 - 1,850 = 2,750 ms
Service recovery time = 8,000 ms
~~~

The example shows the API operation takes only 35 ms, yet new requests can still reach Blue for over a second and Blue connections remain active for several more seconds. This is why Blue must be kept long enough to drain and why patch duration must not be mistaken for complete cutover time.

## 10. Pre-, During-, and Post-Cutover Checklists

### Before cutover

- [ ] Green uses the approved image digest and configuration.
- [ ] Green has sufficient replicas and capacity for expected traffic.
- [ ] Readiness, startup, and health checks pass.
- [ ] Smoke tests via the preview path succeed.
- [ ] Production Service/Gateway still points to Blue.
- [ ] Metrics/logs/traces distinguish Blue and Green releases.
- [ ] Database, cache, session, and message contracts are dual-version compatible.
- [ ] Workers and schedulers have start/stop or fencing plans.
- [ ] Stop criteria, convergence timeouts, and rollback runbook exist.
- [ ] Blue retains sufficient capacity throughout the rollback window.

### During cutover

- [ ] Record timestamps when starting and when API accepts new config.
- [ ] Monitor EndpointSlice or backend health.
- [ ] Send synthetic requests through the production hostname.
- [ ] Check response versions to tell whether requests reach Blue or Green.
- [ ] Monitor 5xx, timeouts, resets, p95/p99 latency, and saturation.
- [ ] Do not delete Blue while critical requests or connections remain.
- [ ] If error thresholds trigger, halt and execute the runbook.

### After cutover

- [ ] Entry points have applied the Green route per observation criteria.
- [ ] New requests stabilize with no unexpected new requests reaching Blue.
- [ ] Blue connections have drained or been handled per policy.
- [ ] Sessions, background workers, and messages are neither dropped nor duplicated.
- [ ] Business metrics and data are verified.
- [ ] Blue remains available throughout the defined rollback window.
- [ ] Release ID, digest, cutover time, and decision are logged in the release record.

## 11. Practice Lab: Observing a Non-Simultaneous Cutover

### Objective

Deploy two Deployments `catalog-blue` and `catalog-green` in a test namespace. Use a production Service selecting Blue, a preview Service selecting Green, and a client sending continuous requests through the production address. The objective is to measure the route-switching interval, identify which requests hit each version, and verify draining/rollback.

### Tasks

1. Deploy Blue and Green with two different image digests; application responses must return a version field or `X-Release` header.
2. Confirm both Pod groups are Ready with sufficient capacity.
3. Test Green via the preview Service; verify health checks and dependencies.
4. Start sending continuous requests through the production Service and record timestamp, status, latency, and version.
5. Patch the production Service selector from Blue to Green.
6. Record `T_api_accepted`, when EndpointSlice changes, the first Green request, and the last Blue request.
7. Keep a test HTTP keep-alive or WebSocket connection open to observe open-connection behavior.
8. Watch until Blue finishes draining; compare that time against the last new request hitting Blue.
9. Simulate a Green failure using a demo version with a failing health check or business endpoint; trigger rollback to Blue.
10. Verify Blue continues reading/writing existing data, requests succeed, and service metrics stabilize.

### Results Table

| Metric | Measured value | Notes |
|---|---|---|
| API update time |  |  |
| Latency to first Green request |  |  |
| Timestamp of last new Blue request |  |  |
| Mixed-routing window |  |  |
| Blue connection drain time |  |  |
| Timestamp all edges confirmed on Green |  |  |
| Service stabilization time |  |  |
| Downtime from failed/timed-out requests |  |  |
| Rollback time to first Blue request |  |  |
| Rollback time to stable state |  |  |

### Analysis Questions

- How long did the API patch take to complete? How long did the data plane take to converge?
- Did any new requests reach Blue after the first Green request succeeded?
- How did keep-alive or WebSocket connections behave when the selector changed?
- If Blue and Green used different session formats, what errors could users encounter?
- If Green wrote a new schema, could Blue continue operating?
- What would need to change if cutover rules forbade any new requests reaching Blue after a specific cutoff?
- Which quiesce, drain, and barrier mechanisms achieve a stronger boundary? Does that require downtime in return?
- What conditions must be met before deleting Blue?

### Completion Criteria

- Separate evidence recorded for control plane, endpoints, and live requests.
- Calculated mixed-routing window and Blue drain time.
- Explained why patching a selector does not create an instant global switchover moment.
- Verified sessions, long-lived connections, workers, and data across the transition window.
- Rehearsed rollback, retained Blue long enough, and confirmed service recovery using requests and metrics.

## 12. Self-Assessment

Learners complete the lesson when they can pinpoint exactly which action only updates configuration, which components need to converge, and which requests may still use the old backend. Learners must distinguish when the first request reaches Green from when the last new request reaches Blue and when the last Blue connection completes.

**Pitfalls to avoid:** treating a successful Service patch as all clients having switched; deleting Blue right after cutover; checking only Pod Ready without testing the production access path; ignoring DNS caches, connection pools, sticky sessions, and workers; or assuming route switching can undo data.

The final deliverable is a Blue-Green runbook featuring cutover milestones, convergence criteria, drain duration, observational evidence, and rollback conditions. When business requirements demand stronger atomicity, the team must explicitly define scope, consider quiescing, and accept the cost of downtime or extra coordination.
