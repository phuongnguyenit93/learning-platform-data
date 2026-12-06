# Choosing the Switchover Point at a Load Balancer, Proxy, or Routing Mechanism

In Blue-Green, two environments are prepared in parallel: **Blue** serves the current version and **Green** holds the new version. Once Green passes verification, operations switches the request path from Blue to Green at a traffic control point. The switchover point can live at a load balancer, reverse proxy, Kubernetes Service, Ingress/Gateway, service mesh, or DNS. The chosen location determines convergence speed, blast radius, connection draining behavior, and the ability to fall back to Blue.

This lesson belongs to the **Blue-Green Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. It helps learners select a cutover point based on architecture and operational requirements, configure routes to each environment, verify traffic after switching, handle open connections, and practice rollback on Kubernetes or cloud platforms.

## 1. Where Does the Switchover Point Sit in the Request Path?

A request typically traverses several layers before reaching a Pod. The switchover point is the layer where operations changes the target backend from Blue to Green.

```text
Client / Mobile / Browser
          |
          v
DNS / CDN
          |
          v
Cloud Load Balancer / API Gateway
          |
          v
Reverse Proxy / Ingress / Gateway / Service Mesh
          |
          v
Kubernetes Service / Backend Pool
          |
          +-------------------+
          |                   |
          v                   v
      BLUE (v1)            GREEN (v2)
      serving              prepared and tested
```

Not every architecture includes all of the layers above. A Kubernetes application may go from a cloud load balancer to an Ingress and then a Service. A VM-based application may go from a load balancer to reverse proxies on servers. A serverless system may switch an alias or revision at the platform layer. Identify the exact layer deciding the backend before planning.

For example, if DNS points to a fixed load balancer and the load balancer selects a target group, changing DNS is unnecessary; just switch the target group. If an Ingress controller sends requests to a Kubernetes Service, you can keep the Ingress stable and change the Service selector or the backend in the route. Changing at a lower layer often preserves public access addresses and avoids waiting for DNS caches.

## 2. Criteria for Choosing a Cutover Point

No single switchover point is optimal for all systems. Compare options against the following criteria:

| Criterion | Question to answer | Significance when choosing |
| --- | --- | --- |
| Switching speed | How long does a config change take to take effect across all nodes/zones? | Determines transition duration and fast rollback capability |
| Control scope | Can you switch a single host, path, tenant, or the entire service? | Reduces blast radius and prevents switching other apps by mistake |
| Consistency | Do all data-plane components receive the new configuration together? | Prevents part of traffic unexpectedly hitting Blue and part hitting Green |
| Health checks | Can Green be checked before receiving real traffic? | Prevents routing to unready backends |
| Open connections | Can requests, WebSockets, and gRPC streams be drained? | Reduces errors when switching routes and stopping the old environment |
| Sessions and state | Can sessions, cookies, caches, and tokens be shared? | Prevents users losing sessions or hitting stateless/stale backends |
| Rollback capability | Can traffic switch back to Blue quickly and be verified? | Shortens recovery time when Green fails |
| Platform dependencies | Which controllers, plugins, permissions, or services are needed? | Avoids choosing a mechanism unsupported by the cluster/cloud |
| Cost and resources | Must two environments and extra routing layers be maintained? | Estimates cost while Blue and Green coexist |

Before choosing, draw the actual request path and mark where you have authority to change the backend. If a service has multiple entry points (public API, internal API, worker callbacks, WebSockets), list every path. Switching HTTP routing does not mean background jobs or long-lived connections have switched with it.

## 3. Comparing Common Switchover Points

| Switchover point | How Blue switches to Green | Advantages | Limitations and risks |
| --- | --- | --- | --- |
| **Cloud load balancer** | Change backend pool/target group or listener rule | Preserves public endpoint; built-in health checks and backend zoning | Apply time depends on provider; must understand connection draining, stickiness, and multi-zone config |
| **Reverse proxy** | Change upstream from Blue to Green and reload config | Granular control by host/path/header; keeps proxy and client addresses stable | Must distribute config to all proxies; reload does not immediately terminate old worker connections |
| **Kubernetes Service selector** | Change Service label selector from Blue Pods to Green Pods | Simple, uses core Kubernetes APIs; preserves Service DNS and ClusterIP | EndpointSlice and dataplane converge asynchronously; not an instant global request switch |
| **Ingress / Gateway route** | Change backend Service in route or listener rule | Controls by host/path/header; can integrate health and traffic policies | Depends on controller/Gateway implementation; route config must be verified and observed |
| **Service mesh** | Change destination/subset or routing rule | Routes by service, header, identity, and connection policies | Requires healthy mesh/control plane; misconfiguration can affect many services |
| **DNS** | Update record to point to Green or a new LB | Simple concept, useful for switching between independent endpoints or environments/regions | Resolver/client caching, TTLs, and open connections make cutover/rollback unpredictable |

**Practical rule:** if a stable load balancer, gateway, or proxy already sits in front, prefer switching backends at that layer when it provides adequate health checks, observability, and rollback. DNS is usually less precise for cutovers requiring short recovery times because you cannot force all resolvers and clients to update simultaneously.

### Distinguishing Blue-Green from Canary

Blue-Green typically shifts most or all traffic from Blue to Green after Green is verified. Some load balancers and service meshes allow temporary weights, but splitting traffic proportionally to evaluate a new version over multiple stages uses progressive delivery / Canary techniques. Explicitly document the goal: switching the complete environment or testing a new version on a slice of traffic.

## 4. Switching Backends at a Cloud Load Balancer

A load balancer is often convenient when Blue and Green are registered as two separate backend pools or target groups. The listener retains the public hostname/port; operations changes the rule so the listener sends requests to Green.

```text
Before cutover                        After cutover

Client                                Client
  |                                     |
  v                                     v
Load Balancer                         Load Balancer
  |                                     |
  v                                     v
Target Group BLUE                     Target Group GREEN
  |                                     |
  v                                     v
App v1                                App v2

Target Group GREEN                    Target Group BLUE
  |                                     |
  v                                     v
App v2 (test / standby)               App v1 (kept for rollback)
```

General workflow:

1. Create separate backend pools for Blue and Green; attach the right instances/Pods/IPs or endpoints.
2. Configure Green health checks using an endpoint reflecting true serving readiness, such as `/readyz`.
3. Wait for Green to be marked healthy across relevant zones/nodes; run synthetic tests via an internal path.
4. Check listener rules, host/path matching, TLS certificates, security groups/firewalls, and session affinity.
5. Change the listener rule or backend attachment to Green following the provider's procedure.
6. Observe new requests, status codes, latency, connection counts, and individual target states.
7. Retain Blue during the observation window and remove it only after the rollback window closes.

Specific terms such as backend pool, target group, backend service, listener rule, or URL map vary by cloud provider. Do not run one provider's commands on another platform. Verify config update behavior, propagation time across points of presence, and how the provider handles active connections.

### Health Checks and Draining

Load balancer health checks usually probe an endpoint periodically. A backend marked healthy does not necessarily prove all business flows work. Include:

- **Readiness/health checks:** confirm the process loaded configuration and can accept traffic.
- **Smoke tests:** call APIs over a user-like path, checking status codes and business results.
- **Dependency checks:** confirm databases, caches, or essential services operate as needed.
- **Per-version metrics:** separate requests to Blue and Green to spot errors isolated to Green.

When removing Blue from the backend pool, enable or verify connection draining / deregistration delay policies. This mechanism generally stops sending new connections to the old target and gives active connections a window to finish. It cannot hold a connection indefinitely; requests exceeding the timeout may be closed. Drain duration must match application, proxy, client timeouts, and task lengths.

## 5. Switching Upstreams at a Reverse Proxy

Reverse proxies such as NGINX, HAProxy, or Envoy can route to Blue or Green upstreams. This fits setups where operations manages the proxy and needs control by host, path, or header.

Abbreviated NGINX example:

```nginx
upstream checkout_backend {
    server checkout-green.internal:8080;
}

server {
    listen 443 ssl;
    server_name checkout.example.com;

    location / {
        proxy_pass http://checkout_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

This is an illustrative snippet that must be integrated into your real system's TLS, timeout, and logging configuration. Switchover steps:

1. Prepare the Green upstream and verify DNS/service discovery from the proxy itself.
2. Confirm the proxy can connect to Green and receive proper responses.
3. Update the upstream or config variable reference from Blue to Green.
4. Validate syntax with `nginx -t` before reloading.
5. Perform a graceful reload per proxy procedure and watch logs/errors/connections.
6. Verify every proxy instance has picked up the new config; with multiple nodes, never reload just one node.

Example NGINX validation/reload commands:

```bash
nginx -t
nginx -s reload
```

A graceful reload typically lets new workers load the new config while old workers finish active connections per NGINX mechanics. Consequently, requests may still hit the Blue upstream for a period after reload. Monitor old connections and do not shut down Blue immediately after the reload command returns.

With HAProxy or Envoy, updates may use reloads, runtime APIs, or an xDS/control plane. Use your deployment's supported mechanism, confirm the config has applied across all proxies, and prepare how to revert to the previous config.

## 6. Switching Backends via Kubernetes Service Selector

In Kubernetes, you can maintain one stable Service and two independent Deployments. Blue and Green Pods carry distinct labels `slot: blue` and `slot: green`; the Service selector decides which Pod group receives requests.

Example Pod templates:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
      slot: blue
  template:
    metadata:
      labels:
        app: checkout-api
        slot: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v1
          ports:
            - containerPort: 8080
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
      slot: green
  template:
    metadata:
      labels:
        app: checkout-api
        slot: green
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - containerPort: 8080
```

Primary Service initially selecting Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: checkout
spec:
  selector:
    app: checkout-api
    slot: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Once Green is ready and passes tests, update the selector:

```bash
kubectl patch service checkout-api -n checkout --type=merge -p '{"spec":{"selector":{"app":"checkout-api","slot":"green"}}}'
```

Inspect the selector and endpoints:

```bash
kubectl get service checkout-api -n checkout -o yaml
kubectl get endpointslice -n checkout -l kubernetes.io/service-name=checkout-api
kubectl get pods -n checkout -l app=checkout-api -L slot
```

If rolling back to Blue is necessary, update the selector back to `slot: blue`:

```bash
kubectl patch service checkout-api -n checkout --type=merge -p '{"spec":{"selector":{"app":"checkout-api","slot":"blue"}}}'
```

**Important limitation:** changing a selector modifies an object in the Kubernetes API; the EndpointSlice controller, kube-proxy or eBPF/CNI dataplane, and nodes need time to converge. Do not treat a successful patch command as proof that all requests immediately go to Green. Existing connections may continue reaching Blue Pods; the Service DNS stays the same, yet forwarding paths on individual nodes can update at slightly different times. Monitor EndpointSlices, the dataplane, and real requests from multiple locations in the cluster.

The example above uses one Service for primary traffic. You can create a dedicated `checkout-green` Service to test Green directly without putting Green in the production path. Avoid letting the primary selector accidentally match both slots; if the selector were only `app: checkout-api`, the Service would select both Blue and Green Pods.

## 7. Routing via Ingress, Gateway API, or Service Mesh

When managing multiple applications or requiring host/path control, the switchover point can sit at the route level rather than the Service selector. Blue and Green can have separate Services; the Ingress/Gateway keeps the access address and swaps the target backend.

Example Gateway API `HTTPRoute` pointing all requests to the Green Service:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-green
          port: 80
```

The example assumes the Gateway, listener, controller, and both Services are already configured. Gateway API is a standard API, but capabilities and route application times depend on the controller and supported features. Check route status (e.g., `Accepted`/`Programmed`), backend health, and requests via the real hostname.

Traditional Ingress controllers may use annotations or controller-specific settings to change the backend Service. Service meshes may use `VirtualService`/`DestinationRule` or equivalent resources to switch target subsets. Syntax and semantics vary by product; do not copy one controller's config to another without verification.

An advantage of the route layer is scoping cutover by host, path, or header. For instance, switching only `/checkout` to Green while `/catalog` remains on the old route. However, if two paths share sessions, APIs, or data, verify compatibility between them. Switching one path independently can create a mix of old and new versions at the business level.

With a service mesh, monitor both the control plane and proxy data plane. Route config accepted by the control plane does not mean all sidecars/gateways have received it. Observe config distribution status, live routes, and metrics by cluster/zone before concluding cutover.

## 8. Why Is DNS Usually Not a Fast Cutover Point?

DNS can switch the `checkout.example.com` record from Blue's address to Green's address. This is easy to understand and useful for switching between two independent endpoints, but switchover latency depends heavily on caches.

Contributing factors:

- Recursive resolvers may cache records until TTL expires.
- Clients, runtimes, JVMs, browsers, or libraries may hold their own caches or enforce different TTLs.
- Open TCP/TLS, HTTP keep-alive, HTTP/2, WebSocket, and gRPC connections continue using the old endpoint.
- Some clients connect directly by IP or cache DNS longer than expected.
- After rolling back DNS, clients may keep hitting Green while stale caches remain valid.

Lowering TTL prior to cutover can shorten cache lifetimes on TTL-compliant resolvers, but must be done early enough for the old TTL to expire. A low TTL does not guarantee instant switchover. If rollback within minutes is required, consider keeping a fixed load balancer/proxy and switching backends behind it instead of changing DNS addresses.

## 9. Open Connections, Sessions, and User State

Route switching affects **new connections** most directly. Already-established connections can remain bound to the old backend until they finish or are closed. This is especially important for:

- HTTP keep-alive and HTTP/2 carrying multiple requests over one connection.
- WebSockets and gRPC streaming.
- Long-running requests, uploads/downloads, and long synchronous tasks.
- Sessions stored in Pod memory rather than a shared store.
- Sticky sessions or cookie affinity pinning a user to a backend.

Before cutover, define maximum request and connection durations, drain policies, timeouts at each layer, and client reconnect behavior. If Blue is shut down too early, users may experience connection resets even when new requests succeed on Green.

If sessions reside in Blue's memory, Green may not recognize login state or shopping carts. Use a shared session store, tokens verifiable by both versions, or a tested session migration mechanism. If sticky sessions are unavoidable, understand how long users may remain pinned to Blue after cutover and how to terminate that affinity.

For background tasks, switching HTTP routes does not switch consumers. Coordinate producers, workers, schedulers, and queues separately. Before stopping Blue, confirm running jobs have completed or have safe checkpoints/retries; ensure two schedulers do not emit the same task concurrently.

## 10. Controlled Cutover and Rollback Workflow

A Blue-Green transition should be executed in phases with clear criteria.

### Before cutover

1. **Identify the release:** record Green's image digest, config, manifest, migrations, and release ID.
2. **Provision Green:** check capacity, network policies, secrets, certificates, permissions, and dependencies.
3. **Prepare data:** confirm schema compatibility; sync required data and handle differences if Green has a separate database.
4. **Test independently:** call Green via an internal endpoint or test Service; run smoke tests and representative business flows.
5. **Warm up:** warm caches, connection pools, and required resources; test near-production load.
6. **Prepare the route:** identify switching commands/configs, operators, verifiers, and revert steps.
7. **Capture baseline:** record request rate, 5xx, timeouts, p95/p99, transaction counts, queue lag, and Blue health.

### At cutover

1. Confirm Green remains healthy with no unplanned configuration changes.
2. Apply the change at the exact chosen point: listener/backend pool, proxy upstream, Service selector, or route.
3. Wait for config convergence per platform behavior; check from multiple nodes/zones or vantage points.
4. Send test requests via the production hostname/entry point and verify requests hit Green.
5. Monitor request rate, errors, latency, connection resets, sessions, and business data.
6. Keep Blue ready throughout the observation window to allow switching back if needed.

### When rollback is needed

1. Stop expanding the change or disable new features if safe to do so.
2. Identify whether the fault is in the app, config, data, or network route; save logs/traces and timestamps.
3. Switch the cutover point back to Blue using the rehearsed mechanism.
4. Wait for route/dataplane convergence; verify new requests reach Blue and old connections are handled.
5. Check whether Blue can read data written by Green and whether queues/events are compatible.
6. Reconcile request/transaction counts and continue observing after Blue resumes traffic.

Switching the route back to Blue does not reverse data written on Green. If Green created data in a schema or format Blue cannot understand, a controlled roll-forward or data recovery is required. Before cutover, clearly document rollback limits for schemas, events, caches, and sessions.

## 11. Post-Switchover Observability

Dashboards should distinguish Blue and Green by release, slot, or backend label. Aggregated metrics can hide errors when some requests still go to Blue or Green.

| Category | Metrics / evidence | Questions to answer |
| --- | --- | --- |
| Traffic | Requests/sec by backend, route, zone, and release | Have new requests shifted to Green? Is unexpected traffic still reaching Blue? |
| Errors | 4xx/5xx, timeouts, resets, TLS errors, and business errors | Is Green generating new errors or dropping requests? |
| Latency | p50, p95, p99, and end-to-end duration | Is latency elevated due to cold caches or dependencies? |
| Connections | Open connections, drains, reconnects, and session affinity | Are users or jobs still pinned to Blue? |
| Health | Health checks, Pod Ready, restarts, endpoints, and capacity | Can Green sustain production load? |
| Data | DB errors, record counts, successful transactions, events, and queue lag | Are both environments reading/writing consistently? |
| Routing | Listener/route version, EndpointSlice, controller status | Has the new config reached the entire data plane? |

Do not declare success simply because Green is healthy or the load balancer shows green targets. Verify real or synthetic traffic through the actual access path and check business outcomes. If traffic volume is low, define a minimum sample size and sufficient observation period.

## 12. Practice: Choosing the Switch Point from Blue to Green

**Scenario:** `checkout-api:v1` serves via a fixed address. The team deploys `checkout-api:v2` as the Green environment with three Pods. Both versions share a compatible database; the system has Kubernetes Services and an Ingress/Gateway in the lab environment.

### Part A — Map Architecture and Choose the Switch Point

1. Draw the request path from client through DNS, load balancer, gateway/Ingress, and Service to Pods.
2. Identify which layer selects the backend and who has permission to change config.
3. Compare switching the Service selector vs. switching the route at the Gateway; list pros/cons for convergence, scope, and rollback.
4. Explain why DNS is unsuitable if fast rollback is required.

### Part B — Prepare Blue and Green

1. Confirm Blue and Green Deployments have distinct labels and the Service does not accidentally match both slots.
2. Test Green via a separate test Service/endpoint.
3. Run readiness, smoke tests, database checks, and dependency checks.
4. Record baseline metrics per release and define stop thresholds.
5. Check sessions, sticky connections, long-running requests, and background workers.

### Part C — Execute Cutover

1. Update the Service selector or Gateway route per the chosen plan.
2. Observe EndpointSlice/route status and confirm new requests reach Green.
3. Run test read/write operations, reconcile data, and monitor errors/latency.
4. Monitor remaining connections to Blue and terminate Blue only after drain time and the rollback window pass.

### Part D — Test Rollback

In the test environment, inject a controlled error in Green, such as failing a business smoke test or breaching an error threshold. Switch the route back to Blue and measure the time from decision until new requests stabilize on Blue. Verify Blue can read data written by Green and old connections are handled as expected.

### Results Log

| Check | Evidence to record |
| --- | --- |
| Chosen cutover point | Load balancer, proxy, Service selector, route, mesh, or DNS; rationale |
| Green pre-cutover | Health, smoke tests, capacity, config, and release ID |
| Convergence time | Config update timestamp, route/EndpointSlice, and first request reaching Green |
| Open connections | Remaining connections on Blue, drain/reconnect, and timeout/reset errors |
| Post-switch results | Traffic by slot, 5xx, p95/p99, transactions, and queues |
| Rollback | Time switched back to Blue, convergence time, and smoke test results |
| Data | Blue's ability to read Green-written data; discrepancies to reconcile |

## 13. Exercise Completion Criteria

Learners complete the lesson when they can:

1. Identify the backend-selection point in the request path of a specific architecture.
2. Compare load balancers, reverse proxies, Kubernetes Services, Gateways/service meshes, and DNS across convergence, scope, health checks, and rollback.
3. Prepare Green, test before receiving traffic, and retain Blue throughout the rollback window.
4. Execute cutover and verify the route/data plane and live requests.
5. Explain the impact of connection draining, session affinity, WebSockets/gRPC, and DNS caching.
6. Measure switchover and rollback times; distinguish updated config from truly converged traffic.
7. Verify data compatibility and explain why route switching does not automatically reverse data.

A good cutover point is one that operations can observe, control, and revert within a timeframe matching service requirements. Blue-Green achieves its purpose only when Green has been verified, the new route converges, old connections are handled, and data remains safe if falling back to Blue is required.
