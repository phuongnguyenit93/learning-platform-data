# Backend Readiness, Session Affinity, and Traffic Policies

A Kubernetes Service has three `Running` backend Pods, yet users still hit intermittent HTTP 503 errors. Upon investigation, operations discovers one Pod is not `Ready` because cache warming is unfinished, another Pod is `Terminating` while a load balancer still holds an old TCP connection to it, and `sessionAffinity: ClientIP` funnels requests from an upstream proxy onto a single Pod. **The Service exists and DNS resolves properly, yet serving quality depends on choosing the right backend at the right time.**

That is why three concepts must be understood together:

1. **Backend readiness:** Which Pods are genuinely eligible to accept **new traffic**?
2. **Session affinity:** To what extent do new connections from the same client tend to hit the **same endpoint**, and when does stickiness break?
3. **Traffic policies:** Which node/zone backends does the Service prefer, how is internal vs. external traffic routed, and how do those policies trade off availability, client IP preservation, and latency?

This lesson belongs to the **Services and DNS** chapter in the Kubernetes orchestration module: from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, autoscaling, monitoring, updates, and workload troubleshooting under the **desired state** principle. We go beyond YAML syntax to trace endpoints, packet paths, Pod lifecycles, and rollout effects.

After this lesson, you will be able to:

- Distinguish `Pod.phase=Running`, container readiness, `Pod condition Ready`, `EndpointSlice.conditions.ready`, `serving`, and `terminating`.
- Explain readiness probes, startup probes, readiness gates, graceful termination, `minReadySeconds`, and endpoint propagation delays.
- Use `kubectl` to inspect Service selectors, EndpointSlices, Pod readiness, and logs/Events before blaming CNI or DNS.
- Configure `sessionAffinity: None/ClientIP`, `sessionAffinityConfig.clientIP.timeoutSeconds`, and analyze issues when clients sit behind NAT, proxies, or load balancers.
- Distinguish `internalTrafficPolicy: Cluster/Local` and `externalTrafficPolicy: Cluster/Local`.
- Understand `trafficDistribution`/topology preferences as **soft preferences** distinct from strict **`Local` constraints**, subject to version and dataplane support.
- Practice demonstrating that unready Pods are excluded from normal Service backends and observing session affinity with an app returning Pod names.
- Build a safe operations runbook for rollouts, node drains, HPA, stateful sessions, source IP preservation, and traffic troubleshooting.

> **Key Takeaway:** ClusterIP Service DNS returns a **stable virtual IP**; it does not filter individual Pods by readiness. The Service dataplane selects endpoints from EndpointSlice state and policies. A Pod can be `Running` and accept direct PodIP traffic while `Ready=False`, yet **is excluded from normal Service traffic** when readiness gating is applied properly.

## 1. Three Layers Deciding Which Backend Receives a Request

~~~mermaid
flowchart LR
    CL["In-cluster or external client"] --> ENTRY["Service DNS / ClusterIP / NodePort / LoadBalancer"]
    ENTRY --> POLICY["Traffic policy + affinity"]
    POLICY --> ENDS["Observed EndpointSlices"]
    ENDS --> E1["Pod A Ready / serving"]
    ENDS --> E2["Pod B Ready / serving"]
    ENDS -.->|"Unready backends normally excluded"| E3["Pod C Running, Ready=False"]
~~~

| Layer | Source of State | Question Answered | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **Pod health / readiness** | Pod/container status, probes, readiness gates | Is the Pod ready to serve? | End-to-end HTTP SLO or correct business data |
| **Service discovery** | Service selector, EndpointSlice, DNS | Which endpoints belong to the Service and at what address/port? | Equal request share across all endpoints |
| **Traffic steering** | Session affinity, internal/external policies, distribution hints, dataplane | Which backend gets the new packet/flow? | Durable stateful sessions, perfect fairness, zero-drop failover |

Always distinguish an HTTP request from a **TCP connection**. Most dataplanes route at the connection/flow level; HTTP keep-alive or HTTP/2 sends many requests over a single chosen connection. Even without session affinity, 100 requests over one HTTP/2 connection still hit the **same Pod**, which does not mean the Service has affinity enabled.

## 2. Running, Ready, and Available Mean Three Different Things

### 2.1. Pod Running Only Means Scheduled with Started Containers

`status.phase=Running` does not mean the app has loaded configuration, connected to the database, finished migrations, or can answer requests cleanly. For example:

~~~text
Pod phase:                     Running
Container state:               running
Pod condition Initialized:     True
Pod condition ContainersReady: False
Pod condition Ready:           False
Application:                   warming cache, not accepting traffic yet
~~~

A Pod can open a TCP port yet return HTTP 503 while initializing. Without a readiness probe, a container's readiness defaults to `true` as soon as it starts, even before the application is actually ready. Kubernetes cannot know business readiness unless the app and probe provide that signal.

### 2.2. Readiness Probes Control Eligibility for New Requests

An HTTP readiness probe:

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  initialDelaySeconds: 3
  periodSeconds: 5
  timeoutSeconds: 2
  successThreshold: 1
  failureThreshold: 2
~~~

Kubelet probes the endpoint; after consecutive failures reach the threshold, the container becomes unready and the Pod transitions to `Ready=False`. Service controllers and the dataplane observe this change and stop picking unready endpoints under normal semantics.

**Do not confuse "excluded from EndpointSlice selection" with "Pod deleted":** EndpointSlice may keep the endpoint entry with `ready:false` for observability. The Service dataplane normally avoids sending new traffic to unready endpoints unless overridden by supported configurations.

Probes should measure **ability to accept new traffic**. Putting non-critical dependencies inside readiness can cause all Pods to drop Ready simultaneously on a minor blip, leaving the Service with zero backends even while core functions work. Conversely, a probe returning 200 merely because the process is alive offers too little protection.

### 2.3. Liveness and Startup Probes Do Not Replace Readiness

| Probe | Question | On Failure | Common Mistake |
| --- | --- | --- | --- |
| **Startup** | Has the container finished starting? | After threshold, kubelet can restart container | Threshold too tight for slow-starting apps |
| **Readiness** | Can the container accept new requests? | Container/Pod marked NotReady; **does not restart solely from readiness failure** | "Always OK" probe or checking non-critical dependencies |
| **Liveness** | Is the container making progress or stuck? | Kubelet restarts container per policy | Checking external DB health, causing restart storms on DB outages |

When a `startupProbe` is configured, liveness and readiness probes wait for startup to succeed before running. Slow-starting apps need generous startup probes and accurate readiness rather than an overly sensitive liveness probe.

### 2.4. Pod Ready Can Be Gated by `readinessGates`

A Pod can declare `spec.readinessGates` requiring a **custom Pod condition** updated by an external controller. Until that condition is `True`, the Pod stays `Ready=False` even if all containers are `Ready=True`. This is useful to keep a Pod out of Service traffic until external load balancer registration, data replication, or pre-warming finishes.

~~~yaml
# Illustrative PodSpec snippet; requires a controller permitted to update Pod status.
spec:
  readinessGates:
    - conditionType: "example.com/LoadBalancerReady"
~~~

**Never add arbitrary readinessGates to production Deployments without a controller owning that condition.** If nothing sets the condition to `True`, Pods stay NotReady forever.

### 2.5. Deployment Available Differs from Endpoint Ready

Deployments support `minReadySeconds`, requiring Pods to remain Ready continuously before counting toward **`Available`**:

~~~yaml
spec:
  minReadySeconds: 15
~~~

A Pod that just turned `Ready=True` becomes a Ready Service endpoint **before** completing `minReadySeconds` to count as Deployment Available. `minReadySeconds` does not delay Service EndpointSlice updates; it governs Deployment rollout availability semantics. To withhold Service traffic until the app is genuinely ready, encode that delay in readiness probes or gates.

## 3. EndpointSlice Bridges Pod Readiness and Services

Suppose a Service selects `app: web`. The EndpointSlice controller watches matched Pods and their conditions to update EndpointSlices.

~~~yaml
# ILLUSTRATION of controller-generated EndpointSlice content; do not apply.
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  labels:
    kubernetes.io/service-name: web
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 80
endpoints:
  - addresses: ["10.244.1.11"]
    conditions:
      ready: true
      serving: true
      terminating: false
    nodeName: node-a
    zone: zone-a
  - addresses: ["10.244.2.21"]
    conditions:
      ready: false
      serving: false
      terminating: false
    nodeName: node-b
    zone: zone-b
~~~

In this example:

- Pod A's endpoint has `ready:true`, making it eligible for normal load balancing.
- Pod B's address appears in EndpointSlice with `ready:false`; direct calls to `PodIP` B can still reach the process depending on app/network, while the normal Service will not select it.
- `nodeName` and `zone` help topology-aware steering find local or nearby endpoints.

### 3.1. Three Important Conditions

| EndpointSlice Condition | Primary Meaning | What Not to Infer |
| --- | --- | --- |
| `ready` | Endpoint is ready for traffic per readiness rules; usually **serving and not terminating** | Not an SLA guarantee or business logic check |
| `serving` | Endpoint can still serve traffic, even while terminating | Not a guarantee new requests should pick it |
| `terminating` | Endpoint is undergoing termination | Does not necessarily mean sockets closed or process exited |

In modern Kubernetes, terminating endpoints normally set `ready` to `false` while `serving` can remain `true`. This tells dataplanes to prefer non-terminating backends for new traffic while supporting specialized draining behavior. **Exception:** when a Service sets `publishNotReadyAddresses: true`, endpoint `ready` semantics change to support discovery even before Pods are Ready. Always read the ServiceSpec before interpreting conditions.

### 3.2. Commands to Inspect EndpointSlices Properly

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> -o yaml
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml
~~~

One Service can span **multiple EndpointSlices**, e.g., for large endpoint counts, multiple IP families, or distinct port groups. Never read only the first EndpointSlice to count backends. Legacy `Endpoints` may also exist, yet troubleshooting should prefer EndpointSlice because it carries richer state and drives modern dataplanes.

### 3.3. Selector, targetPort, and Readiness Must All Align

Example Nginx backend:

~~~yaml
metadata:
  labels:
    app: web
spec:
  containers:
    - name: nginx
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
~~~

And Service:

~~~yaml
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

To produce usable endpoints:

1. Pod labels must match selector `app=web`.
2. With named `targetPort: http`, the Pod must declare container port name `http` with matching protocol.
3. Pod/container must be Ready per probes and readiness gates.
4. Dataplane and network policies must permit `client → Service → Pod`.
5. The app must actually listen on the corresponding `PodIP:port`, not just declare `containerPort`.

DNS can still return ClusterIP when the selector is wrong or all Pods are NotReady; never confuse DNS with backend health checks.

## 4. `publishNotReadyAddresses` and Headless Services: Intentional Exceptions

Some stateful systems must **discover unready Pods** to replicate data or elect a leader before becoming ready for application traffic. Kubernetes provides:

~~~yaml
spec:
  publishNotReadyAddresses: true
~~~

When enabled, controllers/discovery publish endpoints regardless of Pod Ready state per the field's semantics. It is typically paired with **headless Services** (`clusterIP: None`), especially for StatefulSet peer discovery.

**Never enable this on a production HTTP Service just to "stop 503s."** Doing so pushes traffic to starting, empty, failing, or terminating Pods. Separate:

- **Peer discovery Service:** legitimately needs visibility into unready Pods.
- **Client/user-facing Service:** should route only to genuinely ready backends.

Headless Services lack a virtual ClusterIP; DNS returns Pod/endpoint IPs directly. **Client-side load balancing, DNS caching, and stale connections** become much more critical. Setting `sessionAffinity: ClientIP` does not make headless DNS behave like a sticky ClusterIP load balancer.

## 5. Readiness During Deployment Updates: Avoiding Backend Loss

A rolling update creates new Pods, terminates old Pods, and reconciles EndpointSlices asynchronously.

~~~mermaid
sequenceDiagram
    participant DC as Deployment controller
    participant K as Kubelet
    participant ES as EndpointSlice controller
    participant DP as Service dataplane
    participant APP as App / client
    DC->>K: New Pod created and starting
    K->>ES: Ready=False while app warms up
    K->>ES: Ready=True once probes/gates pass
    ES->>DP: Publish Ready endpoint
    DP->>APP: Can send new traffic to new Pod
    DC->>K: Old Pod begins terminating
    K->>ES: Terminating=True / readiness changes
    ES->>DP: Dataplane stops picking old endpoint
    K->>APP: SIGTERM / grace period / exit
~~~

This diagram illustrates the logical flow. Exact ordering and delays depend on API watchers, EndpointSlice controller, dataplane, kubelet, and app; **there is no atomic transaction** guaranteeing "endpoint removed from every node" happens simultaneously with "container receives SIGTERM."

### 5.1. `preStop`, SIGTERM, and Grace Period

When a Pod is deleted:

- The API sets `deletionTimestamp`; EndpointSlice can mark the endpoint `terminating`.
- Kubelet starts termination, running any configured `preStop` hook.
- Kubelet sends a termination signal—normally SIGTERM—and waits up to `terminationGracePeriodSeconds` before forceful kill.
- Dataplanes/clients may still hold open connections or lag briefly in seeing endpoint removal.

Applications should implement **graceful shutdown**: stop accepting new work as appropriate, finish in-flight requests, close keep-alive connections cleanly, flush state, and finish within the grace deadline. Never treat adding `sleep 30` in `preStop` as a magic guarantee that all traffic drained; sleep is only useful as one tested part of a full draining strategy.

### 5.2. Watch Out: Terminating Endpoints Can Still Be `serving`

In EndpointSlice, a terminating endpoint can look like:

~~~yaml
conditions:
  ready: false
  serving: true
  terminating: true
~~~

It should not be treated like a normal Ready endpoint. However, under certain **`externalTrafficPolicy: Local`** setups, dataplanes can fall back to **local terminating-yet-serving endpoints** as a last resort during draining when no non-terminating local endpoints remain, depending on version and features (e.g., `ProxyTerminatingEndpoints`). Therefore, claiming "once terminating starts, zero packets can ever arrive" is too strong.

### 5.3. Rollouts and Availability Gates

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: docker.io/library/nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
~~~

This manifest **illustrates** a Deployment (in the current namespace when applied) without real business logic. `maxSurge: 1` needs node capacity for one extra Pod; `maxUnavailable: 0` reduces rollout disruption but cannot prevent node failures or sudden backend unready transitions. `minReadySeconds: 10` affects Deployment Available status, not delaying Service endpoint inclusion for 10 seconds after Ready.

### 5.4. Connection Draining Goes Beyond Readiness

Even after an endpoint stops receiving **new** traffic selection, existing TCP connections, HTTP/2 streams, long-lived gRPC streams, or WebSockets remain connected to the old backend. Service session affinity does not control closing these open sockets.

For stateful-session apps, combine:

1. Graceful shutdown and bounded request/stream lifetimes.
2. Readiness reflecting ability to accept **new traffic**.
3. Storing state/sessions externally with failover or replication/checkpointing.
4. Client retries with idempotency for side-effecting calls.
5. Tracking 5xx errors, connection resets, and endpoint churn during rollouts.

## 6. What Is Session Affinity?

When a Service has multiple backends, new connections from a client can land on different endpoints. `sessionAffinity` instructs Kubernetes to **prefer sending new connections from the same client IP to the same backend**, within the window and capabilities maintained by the dataplane.

Two common settings:

~~~yaml
spec:
  sessionAffinity: None
~~~

~~~yaml
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
~~~

`None` is the common default; `ClientIP` requests sticky selection keyed by the **source IP observed by the dataplane**. `timeoutSeconds` sets the mapping expiration, defaulting to **10800 seconds (3 hours)** when omitted, subject to API bounds. Never mistake this for an application login session timeout.

### 6.1. Session Affinity Operates on Connections, Not "Freezing" the App

~~~mermaid
flowchart LR
    C1["ClientIP A"] --> AFF["Service: ClientIP affinity"]
    C2["ClientIP B"] --> AFF
    AFF -->|"A tends to stick to backend A"| PA["Pod A"]
    AFF -->|"B may stick to backend B"| PB["Pod B"]
~~~

An affinity mapping breaks whenever:

- The backend Pod dies, turns NotReady, or leaves the eligible endpoint list.
- A node dataplane/proxy restarts, loses affinity state, or the client enters via another node/dataplane.
- The observed source IP changes due to NAT, CDNs, mobile networks, multiple reverse proxies, or LB path shifts.
- The affinity mapping timeout expires.
- Different plugin/dataplane versions enforce different affinity tables or limits.

**There is no guarantee client A stays on Pod A across every node, every rollout, and every day.** Kubernetes session affinity is best-effort routing assistance, not a durable session store.

### 6.2. Even Without Affinity, Many Requests Can Hit One Backend

With `sessionAffinity: None`, balancing still happens per **flow/connection**, not necessarily choosing a fresh backend per HTTP request. HTTP keep-alive, HTTP/2/gRPC multiplexing, conntrack, and client connection reuse can route many consecutive requests to the same Pod.

When testing, open **multiple new TCP connections**, inspect returned Pod names, and test across multiple client source IPs. Even then, do not expect strict `A → B → C` alternation; Service dataplanes do not promise a uniform round-robin algorithm across all implementations.

### 6.3. NAT and Proxies Collapse Many Users Behind One ClientIP

~~~text
Client 1 ──┐
Client 2 ──┤→ Corporate NAT / reverse proxy (source IP X)
Client 3 ──┘
                     ↓
                 Service ClientIP affinity
                     ↓
                  Same backend tends to be favored
~~~

When all users appear behind a single proxy/NAT IP, `ClientIP` affinity sends all of them to one backend, creating hotspots and defeating load balancing. Watch for this especially with `externalTrafficPolicy: Cluster` when dataplane SNATs traffic, or behind a cloud LB/proxy that rewrites source IPs before traffic reaches the Service.

### 6.4. When Should You Use ClientIP?

Suitable for legacy apps that benefit from keeping in-memory caches warm for a stable client IP while **handling affinity loss gracefully**. Never rely on it as the sole foundation for:

- Login state stored solely in one Pod's RAM.
- Uncommitted shopping carts or transactions.
- WebSockets/gRPC streams assumed never to drop if a Pod dies.
- Multi-tenant workloads behind a shared proxy IP.
- Strict per-user load fairness.

Instead of relying on sticky routing for state, prefer an **external session store**, stateless JWTs where appropriate, shared databases/caches, idempotency keys, and graceful reconnects.

### 6.5. Inspecting `timeoutSeconds`

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> \
  -o jsonpath='{.spec.sessionAffinity}{"\n"}{.spec.sessionAffinityConfig.clientIP.timeoutSeconds}{"\n"}'
~~~

When `sessionAffinity: None`, `sessionAffinityConfig` is typically omitted. Never see empty output here and blame kube-proxy. Also never confuse "3 hours" with connection or process lifetimes; it is purely the affinity mapping TTL, not a forced TCP reset after 3 hours.

## 7. `sessionAffinity` and Access Control: Security Boundaries

Session affinity **is not authentication, authorization, or tenant isolation**. Any client permitted by the network to reach the Service must still pass application authentication. Never authorize by IP affinity, since NATted users share IPs and IPs change.

| Goal | Appropriate Mechanism | Can Session Affinity Do This? |
| --- | --- | --- |
| User authentication | App auth, identity provider, secure cookies/tokens | **No** |
| Preserving cart state across Pod restarts | Distributed session/data store | **No** |
| Reducing backend switches across connections | `sessionAffinity: ClientIP` | **Partially**, within dataplane limits |
| Sticky routing by HTTP cookie or header | Supporting L7 Ingress/Gateway/load balancer | **No** in standard L4 Services |
| Keeping traffic in the same zone | `Local`/`trafficDistribution`/topology policies per design | **No** via ClientIP alone |
| Excluding unready Pods | Readiness + EndpointSlice/dataplane | Not affinity's role |

Cookie-based affinity on an Ingress/controller (if supported) is **different** from Service `ClientIP` affinity. A single request can pass through both L7 routing and L4 Service routing; trace the **actual path** and avoid conflicting settings.

## 8. `internalTrafficPolicy`: Cluster and Local

`spec.internalTrafficPolicy` controls **endpoint scope for internal traffic** passing through a ClusterIP Service.

~~~yaml
spec:
  internalTrafficPolicy: Cluster
~~~

~~~yaml
spec:
  internalTrafficPolicy: Local
~~~

| Value | Backend Selection for Internal Traffic | Benefit | Risk |
| --- | --- | --- | --- |
| **Cluster** (common default) | Can use eligible backends **across the whole cluster** | Higher availability when backends run on a subset of nodes | May cross nodes, adding hops |
| **Local** | Uses only backends **on the exact node handling the traffic** | Avoids cross-node hops when local backends exist | If node lacks eligible local endpoints, Service traffic drops/fails |

Example:

~~~text
Node A: client-a, Ready backend web-a
Node B: client-b, no web backends
Service web internalTrafficPolicy: Local

client-a → ClusterIP:web: normally selects web-a
client-b → ClusterIP:web: has no local backend → fails
~~~

**`Local` is a hard constraint**, not "prefer local, fall back to remote if missing." If you want low-latency nearby preference with cluster-wide fallback, inspect **`trafficDistribution`/topology preferences** instead of `internalTrafficPolicy: Local`.

### 8.1. `Local` Does Not Create Pods on Every Node

A Deployment with `replicas: 2` on a 10-node cluster does not place a `web` Pod on every node. Enabling `internalTrafficPolicy: Local` breaks clients on all nodes lacking local endpoints. Plan placement intentionally:

- Use a DaemonSet if the app is truly a per-node agent.
- Use Pod affinity, topology spread constraints, or scheduling rules where appropriate.
- Maintain sufficient replicas and surge capacity during rollouts/node churn.
- Or stick with `Cluster` to prioritize availability over locality.

Never try to "fix" `Local` by endlessly scaling replicas: node capacity, HPA, and scheduling topology still create gaps.

### 8.2. `Local` Differs from Session Affinity

`internalTrafficPolicy: Local` restricts **which nodes' endpoints are eligible**. `sessionAffinity: ClientIP` pins **a client source IP to one backend** within the eligible set. Combining both creates affinity within local endpoints, yet if a Pod moves or local endpoints disappear, traffic never falls back to an old Pod on another node.

## 9. `externalTrafficPolicy`: Cluster and Local

`spec.externalTrafficPolicy` applies primarily to `NodePort` and `LoadBalancer` Services when external traffic enters a node/LB. It is independent of `internalTrafficPolicy` for internal ClusterIP traffic.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-external
spec:
  type: NodePort
  selector:
    app: web
  externalTrafficPolicy: Local
  ports:
    - name: http
      port: 8080
      targetPort: http
      # NodePort allocated by API within permitted range.
~~~

| Policy | Node Receiving External Packet | Advantage | Trade-Off |
| --- | --- | --- | --- |
| **Cluster** | Can forward to Ready backends on other nodes | Any eligible node can accept traffic while cluster has endpoints | Extra cross-node hop; SNAT/source IP changes |
| **Local** | Selects only local backends on the receiving node | Typically preserves client IP and avoids cross-node hop | Nodes without local endpoints fail traffic; LB must avoid them |

### 9.1. `Local` Conditionally Preserves Source IP

When external clients reach `NodeIP:nodePort` directly with a local backend, `externalTrafficPolicy: Local` normally skips cross-node SNAT, letting the app see the client's source IP. However, behind a cloud proxy, L7 LB, or upstream NAT, the TCP socket still sees the **LB/proxy IP**. Headers like `X-Forwarded-For` are trustworthy only when set by trusted proxies within strict trust boundaries.

**Never promise "`Local` always reveals the real end-user IP"** without inspecting the full network path. Likewise, `Cluster` does not always SNAT in every dataplane; observe real packet paths, node configs, and LB providers.

### 9.2. What Happens on Nodes Without a Local Pod?

~~~text
Node A: web-a Ready
Node B: no Ready web Pods
NodePort Service 31234, externalTrafficPolicy: Local

Client → NodeA:31234  → Succeeds
Client → NodeB:31234  → Normally no local endpoint to serve
~~~

This is intended policy behavior; never blame CNI routing simply because NodePort fails on Node B.

### 9.3. LoadBalancer and Health Checks

With `type: LoadBalancer` and `externalTrafficPolicy: Local`, the LB controller/provider can use health checks (sometimes via `healthCheckNodePort`) to direct traffic only to nodes hosting local serving endpoints. Exact mechanics depend on cloud/LB/dataplane.

If the LB keeps sending traffic to a node lacking local backends, requests drop even while Pods on other nodes are Ready. Check **LB target health**, EndpointSlice node placement, NodePort policy, readiness, and cloud security groups rather than blindly scaling the Deployment.

### 9.4. Terminating Endpoint Fallback Needs Specific Verification

When a node has local endpoints that are terminating yet still `serving:true`, some dataplanes/versions fall back to those local terminating endpoints as a last resort to drain external `Local` traffic gracefully. Verify exact behavior in your cluster version; never rely on it as a zero-drop SLA when the last node drains.

### 9.5. Never Use `Local` as a Firewall or NetworkPolicy

`Local` is a **backend selection policy**, not authentication or network segmentation. NodePort still exposes the app on nodes holding local endpoints. Enforce routing/firewalls/cloud SGs, ingress TLS/auth, and CNI-enforced NetworkPolicies.

## 10. `trafficDistribution` and Topology-Aware Routing: Soft Preference, Not a Hard Constraint

Services can specify a **topology-based traffic distribution preference** to favor nearby endpoints, lowering cross-zone costs or latency where infrastructure and dataplane support it.

Example on supporting clusters:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  trafficDistribution: PreferClose
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

**Version note:** `trafficDistribution` and its valid values depend on Kubernetes version, feature gates, and Service proxy implementation. `PreferClose` expresses a preference for nearby endpoints (usually same zone); newer values such as `PreferSameZone` or `PreferSameNode` may require newer versions or configurations. Check API server, release notes, and cluster dataplane before deploying.

### 10.1. `Local` Policy vs. Proximity Preference

| Setting | Intent | When No Nearby/Local Backend Exists | Guarantee |
| --- | --- | --- | --- |
| `internalTrafficPolicy: Local` | Strictly same-node internal endpoints | **Fails to serve** | Hard node constraint |
| `externalTrafficPolicy: Local` | Strictly local endpoints on external-receiving node | Node stops serving | Hard node constraint |
| `trafficDistribution: PreferClose` | Prefer nearby endpoints (e.g., same zone) | Can fall back to other endpoints per dataplane | **Preference**, not an absolute cross-zone ban |
| `trafficDistribution: PreferSameNode` (if supported) | Prefer same node, then nearby topology | Can fall back | Version/feature-dependent preference |
| `sessionAffinity: ClientIP` | Prefer same backend per source IP | Breaks on endpoint loss or timeout | Best-effort stickiness, not durable |

When `internalTrafficPolicy` or `externalTrafficPolicy` is set to `Local` for a traffic direction, that hard constraint takes precedence over `trafficDistribution`. Do not expect `trafficDistribution` to override `Local` and restore cross-node fallback.

### 10.2. What Are Topology-Aware Hints?

In some setups, EndpointSlices carry `hints.forZones` or topology metadata guiding dataplanes to select endpoints by zone. Hint generation and consumption depend on cluster conditions, endpoint balance across zones, and proxy support.

~~~yaml
# Illustrative endpoint snippet when topology hints are active.
endpoints:
  - addresses: ["10.244.2.11"]
    zone: zone-b
    hints:
      forZones:
        - name: zone-b
~~~

Never manually edit controller-owned EndpointSlices to force zone hints. If distribution diverges from expectations, check version support, Pod zone placement, `topology.kubernetes.io/zone` node labels, availability, and policies before filing a bug.

### 10.3. `topologySpreadConstraints` Differs from `trafficDistribution`

`topologySpreadConstraints` belongs to **Pod scheduling**: it spreads Pods across nodes/zones during placement. `trafficDistribution` belongs to **Service traffic selection**: it steers existing endpoints' traffic. Both often work together:

- Scheduler spread ensures every zone has backends when capacity permits.
- Traffic preference steers clients toward the nearest zone when eligible backends exist.
- Readiness and failovers dynamically shift preferences over time.

Never confuse `topologySpreadConstraints` with a traffic-routing rule, or expect `trafficDistribution` to create Pods in an empty zone.

### 10.4. Zone Costs and Availability

Preferring same-zone traffic saves cloud cross-zone bandwidth charges, yet can overload a zone receiving disproportionate client traffic relative to its backend capacity. When readiness drops in one zone, the dataplane must be able to fall back per supported semantics. Monitor **error rates, p95/p99 latency, throughput, and per-zone backend load**, not just Pod counts per zone.

## 11. How Readiness, Affinity, and Policies Interact During Rollouts and Scaling

All three control layers interact:

| Scenario | Readiness / EndpointSlice | Session Affinity | Traffic Policy |
| --- | --- | --- | --- |
| New Pod warming cache | New Pod NotReady; excluded from normal Service traffic | Existing clients stay pinned to old Pods if still valid | `Local`/zone preference considers only eligible endpoints |
| Old Pod becomes Terminating | Endpoint has `terminating:true`; `ready` usually false | Affinity to old Pod breaks once endpoint is removed | Some dataplanes apply specialized drain fallbacks |
| Node has client, no backend | Zero local Ready endpoints | Affinity cannot invent a local backend | `internalTrafficPolicy: Local` drops; `Cluster` falls back |
| Proxy collapses users onto one IP | Endpoints stay Ready normally | `ClientIP` creates a hotspot | `Local`/zone preference can worsen hotspots |
| HPA adds replicas | New Pods accept traffic only once Ready | Existing sticky clients stay on old Pods | Distribution may favor locality without balancing evenly |
| Node disconnects / eviction | Ready endpoints converge with node/Pod status | Affinity to lost endpoint invalidates with sync lag | `Local` lacking endpoints causes traffic failures |

### 11.1. HPA Adding Pods Does Not Instantly Rebalance Traffic

If 1,000 clients hold `ClientIP` affinity to two Pods and HPA scales to six Pods, existing sticky clients keep hitting the two old Pods until mappings expire or reset. New Pods receive less traffic than expected—especially behind NATted proxies sharing one IP.

With autoscaling, monitor **requests/connections per Pod**, per-Pod CPU/latency, connection churn, and affinity stickiness. Never conclude HPA "isn't working" from total replica count alone when routing stays sticky.

### 11.2. RollingUpdate with `Local` Policy Can Drop Traffic on a Node

Suppose only one backend Pod runs on Node B. During a Deployment update, while the old Pod on B terminates and before a replacement Pod on B becomes Ready, `internalTrafficPolicy: Local` leaves clients on Node B with zero local endpoints. `maxUnavailable: 0` / `maxSurge: 1` lowers risk yet cannot guarantee the scheduler places the new Pod on Node B or keeps a local endpoint Ready continuously.

If a per-node agent is required, a DaemonSet may fit better than a Deployment—though even DaemonSets experience readiness gaps during updates unless update strategies are planned. Weigh capacity, placement, readiness, and fallback needs before assuming `Local` improves availability.

### 11.3. Broken Readiness During Rollout Can Wipe Out All Endpoints

If a new version's readiness probe returns 404, all new Pods stay `Ready=False`. With a loose `maxUnavailable` or flawed rollout strategy, old Pods get terminated before new ones turn Ready, leaving the Service with zero Ready endpoints. Inspect probes, `kubectl rollout status`, Deployment conditions, EndpointSlices, and Events.

### 11.4. PDBs, Affinity, and Topology Are Not Interchangeable

PodDisruptionBudgets constrain voluntary evictions via the Eviction API—they do not stop node crashes or kernel OOMs. Pod anti-affinity/spread affects scheduling placement, not guaranteeing every client hits a different Pod. `ClientIP` affinity affects flow selection, not preserving in-memory state. High availability requires coordinating readiness, replicas, scheduling, disruption budgets, draining, and external state management.

## 12. Safe Lab: Observing Unready Pods and Backend Identity

This lab deploys a **two-replica Ready Deployment** returning Pod names over HTTP alongside a **third Pod whose readiness probe intentionally fails**. The Service selector matches all three, yet normally sends traffic only to the two Ready endpoints. Everything stays inside a dedicated namespace without NodePort or LoadBalancer.

### 12.1. Prerequisites and Scope

You need a test cluster, `kubectl` with permissions to create namespaces/Deployments/Pods/Services, and ability to pull Nginx/BusyBox images. The lab does not alter node labels, taints, kubelet/CNI configs, RBAC, or system NetworkPolicies. **Never apply an intentionally NotReady manifest to shared or production namespaces.**

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace backend-traffic-lab
~~~

If your cluster enforces strict admission policies, substitute an approved Nginx image and `securityContext`. Never relax infrastructure security policies just to run a demo.

### 12.2. Create Backends Returning Pod Names

Save `backend-traffic-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: backend-traffic-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 20
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'backend=%s\n' "$POD_NAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: backend-traffic-lab
spec:
  type: ClusterIP
  selector:
    app: web
  sessionAffinity: None
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: backend-traffic-lab
  labels:
    app: client
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

The sample Nginx container writes `backend=<PodName>` before starting Nginx. Because each Pod serves its own name, the client can observe which backend was chosen without using real tokens or secrets.

~~~bash
kubectl apply -f backend-traffic-lab.yaml
kubectl -n backend-traffic-lab rollout status deployment/web --timeout=180s
kubectl -n backend-traffic-lab wait --for=condition=Ready pod/client --timeout=180s
kubectl -n backend-traffic-lab get pods,services -o wide
~~~

If Nginx cannot write the file due to security policies, Pods stay NotReady and you should use an approved image/permission set in the **test cluster**—never enable `privileged` or weaken organization-wide Pod Security.

### 12.3. Inspect Ready Endpoints Before Creating the Unready Pod

~~~bash
kubectl -n backend-traffic-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml

kubectl -n backend-traffic-lab get pods -l app=web \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,READY:.status.conditions[?(@.type=="Ready")].status,NODE:.spec.nodeName,POD_IP:.status.podIP'
~~~

Expected: two Deployment Pods show `Ready=True` and EndpointSlice lists two backend addresses with `ready:true`. Note `kubectl get endpointslices` can return multiple objects; inspect all of them.

Test the Service:

~~~bash
kubectl -n backend-traffic-lab exec client -- nslookup web
kubectl -n backend-traffic-lab exec client -- \
  wget -T 5 -qO- http://web:8080/
~~~

Sample output:

~~~text
backend=web-7d6c-example
~~~

Actual names depend on the Pods created by the Deployment. Do not expect every request to alternate perfectly between both backends.

### 12.4. Create a Pod Whose App Runs Yet Readiness Probe Fails

Save as `unready-backend.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-unready
  namespace: backend-traffic-lab
  labels:
    app: web
spec:
  automountServiceAccountToken: false
  containers:
    - name: nginx
      image: docker.io/library/nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /not-ready-for-training
          port: http
        periodSeconds: 3
        failureThreshold: 1
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
~~~

~~~bash
kubectl apply -f unready-backend.yaml
kubectl -n backend-traffic-lab get pods -l app=web -o wide
kubectl -n backend-traffic-lab describe pod web-unready
kubectl -n backend-traffic-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
~~~

Expected:

- `web-unready` enters `phase=Running` because the Nginx process is running.
- The HTTP probe to `/not-ready-for-training` returns 404, leaving `Ready=False`.
- EndpointSlice may list `web-unready` with `conditions.ready:false` (or updated per controller logic), excluding it from normal Ready Service backends.
- Clients can still call `web-unready`'s `PodIP:80` directly and get Nginx's default page, proving **direct PodIP reachability ≠ Service readiness**.

Test direct Pod IP of the unready Pod:

~~~bash
# Bash/Unix; run only after the Pod gets an IP.
UNREADY_IP=$(kubectl -n backend-traffic-lab get pod web-unready \
  -o jsonpath='{.status.podIP}')

kubectl -n backend-traffic-lab exec client -- \
  wget -T 5 -qO- "http://$UNREADY_IP:80/"
~~~

The sample assumes an IPv4 PodIP; on IPv6 clusters wrap literals in square brackets. If direct call fails, check NetworkPolicy, app listener, node placement, and Pod Events; never assume readiness blocks direct Pod IPs at the network layer.

### 12.5. Verify the Service Does Not Select the Unready Pod

~~~bash
kubectl -n backend-traffic-lab exec client -- \
  sh -c 'i=0; while [ "$i" -lt 10 ]; do wget -T 5 -qO- http://web:8080/; i=$((i+1)); done'
~~~

The app returns Pod names for the Ready Deployment backends; `web-unready` would return default Nginx HTML if reached directly. Under normal lab conditions, Service requests **route only to Ready endpoints**. Never conclude from 10 requests that zero race conditions are possible: dataplanes and EndpointSlice reconciliation have lag, connections linger, and state transitions take time to converge.

Inspecting the full EndpointSlice YAML and comparing `web-unready`'s conditions is the direct proof of readiness gating.

### 12.6. Clean Up the Intentionally Unready Pod

~~~bash
kubectl -n backend-traffic-lab delete pod web-unready
kubectl -n backend-traffic-lab get pods -l app=web -o wide
~~~

Verify only the Deployment backends remain before testing session affinity. Never leave intentionally broken Pods in shared environments.

## 13. Lab: `sessionAffinity: ClientIP` and Stickiness Window

### 13.1. Enable ClientIP on the Lab Service

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"sessionAffinity":"ClientIP","sessionAffinityConfig":{"clientIP":{"timeoutSeconds":60}}}}'

kubectl -n backend-traffic-lab get service web \
  -o jsonpath='{.spec.sessionAffinity}{"\n"}{.spec.sessionAffinityConfig.clientIP.timeoutSeconds}{"\n"}'
~~~

Expected output: `ClientIP` and `60`. Sixty seconds is purely to make lab observation fast; short timeouts are not a blanket recommendation for production. If admission/policy blocks the patch, never try to bypass RBAC.

### 13.2. Open Multiple New TCP Connections from the Same Client Pod

~~~bash
kubectl -n backend-traffic-lab exec client -- \
  sh -c 'i=0; while [ "$i" -lt 12 ]; do wget -T 5 -qO- http://web:8080/; i=$((i+1)); sleep 1; done'
~~~

Each `wget` invocation opens a new TCP connection from the same client Pod IP. With a Service dataplane supporting `ClientIP` affinity and stable endpoints, repeated calls normally hit the **same backend name**. If an endpoint disappears, the mapping expires, or the implementation differs, results can vary. This is an observational exercise, **not a durability proof for session state**.

### 13.3. Disable Affinity to Compare

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"sessionAffinity":"None","sessionAffinityConfig":null}}'

kubectl -n backend-traffic-lab exec client -- \
  sh -c 'i=0; while [ "$i" -lt 12 ]; do wget -T 5 -qO- http://web:8080/; i=$((i+1)); sleep 1; done'
~~~

With `None`, you may observe multiple backends answering, though **seeing both within 12 calls is not guaranteed**. New connections can still land on one backend due to probability, dataplane hashing, or conntrack; HTTP keep-alive also affects clients that reuse sockets. To test further, use multiple client Pods/source IPs or measure server-side traffic rather than reading too much into a short loop.

### 13.4. Affinity Does Not Preserve Backends Across Scale or Rollouts

You can scale replicas in the **lab cluster**:

~~~bash
kubectl -n backend-traffic-lab scale deployment/web --replicas=3
kubectl -n backend-traffic-lab rollout status deployment/web --timeout=180s
kubectl -n backend-traffic-lab get pods -l app=web -o wide
~~~

Repeat the test after scaling. Existing `ClientIP` mappings may stay pinned to old backends until timeout, while new client IPs may pick the newly added Pods. Track timestamps, endpoint membership, and per-Pod traffic accurately; **uneven request counts immediately after scaling do not mean HPA or the Service is broken**.

## 14. Optional Lab: Observing `Local` Policy Without Opening NodePort

This step is for **inspecting fields and understanding limits**, not mandatory multi-node failover verification.

### 14.1. Change `internalTrafficPolicy` on the Lab Service

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Local"}}'

kubectl -n backend-traffic-lab get service web \
  -o jsonpath='{.spec.internalTrafficPolicy}{"\n"}'

kubectl -n backend-traffic-lab get pods -o wide
~~~

Expected: `internalTrafficPolicy: Local`. If the client Pod shares a node with at least one Ready `web` Pod, calling `web:8080` succeeds. If the client runs on a node **with no local `web` endpoint**, ClusterIP requests fail even while backends on other nodes are healthy.

**Never alter node labels/taints or edit system DaemonSets just to force Pod placement.** On a single-node cluster, this step cannot show the difference between `Cluster` and `Local`. On multi-node clusters, scheduling may place client and `web` on the same node; record actual placement honestly rather than claiming `Local` was fully tested without a client on a backend-free node.

Restore the default:

~~~bash
kubectl -n backend-traffic-lab patch service web --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Cluster"}}'
~~~

### 14.2. Observing `trafficDistribution` When Supported by Cluster Version

On a test cluster **only if the API and dataplane support it**, you can apply:

~~~yaml
# Illustrative Service spec snippet; do not apply standalone.
spec:
  internalTrafficPolicy: Cluster
  trafficDistribution: PreferClose
~~~

After updating via a properly managed Service manifest, inspect:

~~~bash
kubectl -n backend-traffic-lab get service web -o yaml
kubectl -n backend-traffic-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
~~~

Seeing `trafficDistribution` accepted by the API **does not prove routing is actively preferring zones**. Verification requires multiple zones, Ready Pods spread across them, traffic metrics, and dataplane support. On clusters lacking support for this field, skip it; never patch CRDs or feature gates just to force an experiment.

### 14.3. Lab Cleanup

Once sure the namespace is dedicated solely to this lesson and holds no data to keep:

~~~bash
kubectl delete namespace backend-traffic-lab
~~~

This deletes **all namespaced resources** inside it. Never run on shared or production namespaces. This lab requires no edits to node configs, firewalls, CNI, or external load balancers.

## 15. Troubleshooting: Service Has Running Pods Yet Traffic Drops

### 15.1. Safe Read-Only Sequence

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get service <SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> describe service <SERVICE_NAME>
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o yaml
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Inspect `ServiceSpec` fields:

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> \
  -o jsonpath='{.spec.sessionAffinity}{"\t"}{.spec.internalTrafficPolicy}{"\t"}{.spec.externalTrafficPolicy}{"\t"}{.spec.trafficDistribution}{"\n"}'
~~~

Some fields print blank if inapplicable to the Service type, unsupported on older versions, or omitted defaults. Never mistake empty output for a CNI bug; check the resource type and version docs.

### 15.2. Diagnostic Table

| Symptom | Likely Causes | Verification Clues |
| --- | --- | --- |
| 3 Pods Running yet Service has no backends | `Ready=False`, wrong selector, or named `targetPort` mismatch | Pod conditions/probes, Pod labels, EndpointSlices |
| One Pod Running yet `Ready=False` | Readiness probe 404/timeout, still starting, `readinessGate` not True | `describe pod`, probes, custom conditions |
| Service DNS resolves yet HTTP 503 | Empty Ready endpoints, gateway/app returning 503, dataplane sync lag | EndpointSlice, direct PodIP, response headers/logs |
| Direct PodIP works yet Service fails | Service selector/port, EndpointSlice, policy, dataplane | Compare ServiceIP vs. PodIP, `targetPort` |
| Brief traffic drops during rollout | Overly optimistic readiness, insufficient surge, incomplete drain, sync lag | Rollout events, readiness timing, 5xx, Pod termination |
| Terminating backend still receives requests | Existing open connections, propagation lag, terminating fallback | Endpoint conditions, connection/flow logs, dataplane behavior |
| Some users always hit one overloaded Pod | `ClientIP` affinity + NAT/proxy collapsing IPs, unexpired sessions | Per-Pod traffic, source IP seen by dataplane |
| HPA adds Pods yet traffic stays skewed | Existing connections or affinity mappings stick to old Pods | New vs. old connections, traffic per Pod, affinity timeout |
| Client on node B fails ClusterIP, node A works | `internalTrafficPolicy: Local` lacking local endpoint on B | Client node, EndpointSlice `nodeName`, internal policy |
| NodePort on B fails, NodePort on A works | `externalTrafficPolicy: Local` lacking local endpoint, or firewall | Node placement, external policy, LB target health |
| Original client IP lost | SNAT/dataplane, external LB/proxy, or upstream source NAT | Packet path, Cluster/Local policy, trusted proxy headers |
| High cross-zone traffic despite `PreferClose` | Plugin lacks hint/preference support, missing/imbalanced zone backends, policy precedence | Version, zone labels, endpoint hints, flow metrics |
| Headless Service returns unready Pod IPs | `publishNotReadyAddresses: true` or headless DNS behavior | ServiceSpec, EndpointSlice conditions, DNS behavior |
| Client loses session after node failure | State lived only in old Pod; affinity invalidated | Session store, app reconnect/transaction logs |
| Pods Ready yet app returns 500 | Shallow probe, broken dependency, or app route differs from probe | App logs, HTTP health semantics, tracing |
| Traffic looks uneven across Pods | Too few samples, HTTP keep-alive/HTTP2, connection-level selection | Test with fresh connections and server-side metrics |

### 15.3. Separating Cause Layers

**A — DNS:** `nslookup web` fails. Check name/namespace, `dnsPolicy`, resolver, CoreDNS, and DNS NetworkPolicies; endpoint readiness does not normally break ClusterIP DNS (unlike specific headless semantics).

**B — Service / Discovery:** DNS returns ClusterIP yet no Ready endpoints exist, `targetPort` is wrong, or `Local` policy lacks a local backend. Read EndpointSlices, selectors, Pod Ready status, and internal/external policies.

**C — Pod Network:** Direct `PodIP:targetPort` fails across two nodes even when Pods are Ready. Check CNI/routes/NetworkPolicy/firewalls/MTU; never restart CoreDNS when the fault is in the packet path.

**D — Application:** TCP connect works while HTTP 500/503 comes from the app. Kubernetes Ready status does not replace tracing, DB diagnostics, dependency SLOs, or request logs.

### 15.4. Explaining a 5xx Spike Right After Rollout

Suppose a rollout starts new Pods and as soon as they turn Ready, requests return 503 for a few seconds. Possible reasons:

- Readiness probe returns 200 before cache warming finishes.
- App opens its port before loading configs/certs; probe is too shallow.
- Endpoint was added while a downstream dependency wasn't ready yet.
- Sessions in old Pods were not stored in a shared session store.
- Long-lived requests on old Pods got killed when the grace period expired.

Never just bump `minReadySeconds` assuming the Service will wait. Fix readiness semantics, graceful shutdown, state storage, and rollout strategy based on evidence.

## 16. Operational Metrics to Monitor

| Signal | Purpose |
| --- | --- |
| **Ready endpoints / total endpoints** | Detect Services losing eligible backends |
| **Pod Ready transition frequency** | Spot flapping probes or unstable dependencies |
| **Readiness probe success / latency** | Verify health checks correlate with real request quality |
| **5xx / timeouts / connection resets** | Measure client impact during rollouts |
| **In-flight requests / open TCP connections** | Verify draining and impact on long-lived sessions |
| **Traffic per Pod** | Catch hotspots caused by affinity, keep-alive, or capacity |
| **Source IP distribution** | Detect many clients collapsed behind NAT onto one IP |
| **EndpointSlice changes / endpoint churn** | Correlate failures with Pod/rollout/node events |
| **Local endpoint coverage per node** | Detect nodes missing backends under `Local` |
| **Traffic across zones / nodes** | Measure trade-offs among locality, cost, and availability |
| **LB target health / NodePort reachability** | Verify `externalTrafficPolicy` coordinates with LB checks |
| **Session error / loss rate** | Measure impact of broken stickiness, Pod restarts, or reconnects |

Kubernetes API exposes status and Events, yet **does not emit durable business-session metrics on its own**. For real user workloads, combine Service dataplane, ingress/LB, application, and session-store metrics, tracking P95/P99 and error rates by zone, node, and Pod.

### 16.1. Defining a Realistic Traffic Routing SLO

Example SLO:

> "During normal rolling updates, 99.9% of requests complete successfully and recovery time when a Pod loses readiness stays below the threshold measured in staging."

Never treat this number as a built-in Kubernetes guarantee. SLOs must match real infrastructure, application resilience, and business agreements.

### 16.2. Testing Failure Modes

In an authorized test environment, verify:

- A backend unready from startup.
- A Ready backend turning NotReady after a dependency outage.
- A terminating endpoint with active open connections.
- HPA scaling Pods while stale `ClientIP` affinity mappings persist.
- A node with a client and no local backend under `internalTrafficPolicy: Local`.
- A LoadBalancer sending traffic to a node lacking local endpoints under `externalTrafficPolicy: Local`.
- One zone temporarily losing all Ready endpoints when `trafficDistribution` sets a preference.

Never kill production infrastructure or edit production NetworkPolicies/firewalls to demonstrate these cases. Every test needs clear scope, metrics, rollback, and ownership.

## 17. Policy Design and Change Runbook

### Step 1 — Map the Traffic Path

Classify callers as internal Pods, NodePort clients, LoadBalancer, Ingress/Gateway, or headless consumers; note the source IP seen by the dataplane and any NAT/proxies. Record Service type, `port/targetPort`, and Ready endpoint count.

### Step 2 — Define Business-Meaningful Readiness

Pick a health endpoint confirming the app can serve new requests without over-coupling to optional dependencies. Configure startup and liveness separately. If using `readinessGates`, identify the owning controller and failure recovery when that controller stops.

### Step 3 — Choose Traffic Policy Favoring Availability

Default to `Cluster` when the priority is letting every client reach any Ready backend. Pick `Local` only when client IP preservation, latency/locality, and node coverage justify it. For external `Local`, verify LB health checks and backend placement.

### Step 4 — Decide Whether Session Affinity Is Needed

If apps are stateless or share a session store, `None` is simpler. If `ClientIP` is required, measure source IP/NAT skew, hotspots, timeouts, and rollout/Pod-loss behavior. Never rely on affinity for durable session state.

### Step 5 — Verify Locality Preferences by Version

If using `trafficDistribution`, verify API version, dataplane support, zones, EndpointSlice hints, and fallback behavior. Check whether `Local` settings override soft preferences.

### Step 6 — Rehearse Rollouts and Drains

Provide sufficient replicas, surge capacity, accurate readiness, realistic grace periods, and graceful shutdown in apps. Test long-lived requests, gRPC, or WebSockets if used, watching 5xx rates during endpoint churn.

### Step 7 — Roll Out with Monitoring and Rollback

Watch Ready endpoint counts, request errors, latency, per-backend/zone traffic, LB health, and session loss. If rolling back, revert policies in the owning GitOps/controller source rather than leaving manual patches to be overwritten unexpectedly.

## 18. Self-Check Questions

**1. Is a `Running` Pod guaranteed to be a Ready backend of its Service?**  
No. The Pod may be Running while its readiness probe or `readinessGate` is unmet; EndpointSlice may show `ready:false`.

**2. When a readiness probe fails, does kubelet restart the container?**  
Not from readiness failure alone. Readiness controls Ready status; liveness/startup failures trigger container restarts per policy.

**3. Does EndpointSlice `ready:false` mean calling PodIP directly will definitely fail?**  
No. It governs Service routing. The app may still listen and answer HTTP on its Pod IP.

**4. Why might a `Ready=True` Pod not yet count as Deployment Available?**  
Because Deployment `minReadySeconds` requires the Pod to stay Ready continuously for that duration before counting as Available.

**5. What does `terminating:true, serving:true, ready:false` represent?**  
The endpoint is terminating and still capable of serving existing/draining traffic, though excluded from normal Ready selection; some dataplanes support special drain fallbacks.

**6. What does `publishNotReadyAddresses:true` do, and what is the risk?**  
It allows publishing/discovering unready endpoints—helpful for stateful peer discovery, yet risky if misused because it sends traffic to unready apps.

**7. Does `sessionAffinity: ClientIP` preserve login sessions after a Pod dies?**  
No. Once the endpoint disappears, the mapping breaks; state must be persisted/replicated at the application layer.

**8. Why can many users pile onto one Pod despite multiple replicas?**  
They may share one NAT/proxy source IP causing `ClientIP` affinity hotspots, or clients may reuse persistent connections.

**9. Does `sessionAffinity: None` force each HTTP request onto a different Pod?**  
No. Connection reuse, HTTP/2, and dataplane hashing can keep many requests on the same backend.

**10. Does `internalTrafficPolicy: Local` fall back to another node if the client's node lacks a backend?**  
Not under normal `Local` semantics; ClusterIP traffic on that node fails.

**11. Why does `externalTrafficPolicy: Local` make NodePort fail on certain nodes?**  
Because those nodes have no eligible local endpoints; the LB or client must target nodes with local backends.

**12. Does `externalTrafficPolicy: Local` always preserve the end user's true public IP?**  
No. Upstream LBs, proxies, or NATs can still rewrite the source IP; verify the full packet path and trusted headers.

**13. Is `trafficDistribution: PreferClose` identical to `internalTrafficPolicy: Local`?**  
No. `PreferClose` is a soft preference with implementation-dependent fallback, whereas `Local` is a strict node constraint.

**14. Does `topologySpreadConstraints` steer traffic across zones or place Pods?**  
It controls **Pod placement** during scheduling; Service `trafficDistribution`/endpoint hints steer **traffic selection**.

**15. HPA adds Pods yet clients keep hitting old Pods; is HPA necessarily broken?**  
No. Existing connections or `ClientIP` affinity mappings can keep traffic on old Pods; check timeouts and per-Pod metrics.

**16. Does ClusterIP Service DNS remove NotReady Pods from its A record?**  
Standard DNS returns the Service ClusterIP; Pod endpoint filtering by readiness happens in EndpointSlice/dataplane. Headless Services behave differently.

**17. Should you fix rollout 503 errors by increasing `minReadySeconds`?**  
No. `minReadySeconds` controls Deployment Available status, not delaying Service readiness; fix health probes and shutdown handling.

**18. When a Service has zero Ready endpoints, what should you check first?**  
Selector/labels, Pod conditions/probes, EndpointSlice `ready/serving/terminating`, `targetPort`, `Local` policies, app logs, and rollout history.

## 19. Quick Reference Table and Official Docs

| Need | Resource / Field / Command |
| --- | --- |
| Is backend actually Ready? | `kubectl describe pod`, `status.conditions[Ready]` |
| Container readiness | `containers[].readinessProbe`, `containerStatuses[].ready` |
| Startup/liveness vs. readiness | `startupProbe` and `livenessProbe` |
| Custom readiness gate | `spec.readinessGates` |
| Deployment Available | `minReadySeconds` |
| Backend selection | `Service.spec.selector` + `EndpointSlice` |
| Endpoint state | `conditions.ready`, `serving`, `terminating` |
| Publish NotReady Pods | `Service.spec.publishNotReadyAddresses` — use deliberately |
| L4 stickiness by source IP | `Service.spec.sessionAffinity: ClientIP` |
| Affinity timeout | `sessionAffinityConfig.clientIP.timeoutSeconds` |
| Cluster-wide internal traffic | `internalTrafficPolicy: Cluster` |
| Node-local internal traffic | `internalTrafficPolicy: Local` |
| Node-local external traffic | `externalTrafficPolicy: Local` |
| Prefer nearby zone/node | `trafficDistribution` per version/dataplane |
| Topology hints | EndpointSlice hints, zone/node labels |
| Graceful termination | `terminationGracePeriodSeconds`, `preStop`, app SIGTERM |
| Debug endpoints | `kubectl get endpointslices -l kubernetes.io/service-name=<NAME> -o yaml` |
| Debug Service | `kubectl get/describe service` |
| Long-lived connections | TCP keep-alive / HTTP2 / gRPC / WebSockets; handle in app |
| Durable sessions | Distributed store or application-level strategy |

Official and related documentation:

- [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/) — session affinity, traffic policies, and Service configuration.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint conditions and topology.
- [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — readiness semantics and probe settings.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod conditions, readiness gates, and termination.
- [Terminating with Grace](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination) — SIGTERM, `preStop`, and graceful shutdown.
- [Traffic Distribution](https://kubernetes.io/docs/reference/networking/virtual-ips/#traffic-distribution) — `trafficDistribution` and policy precedence by version.
- [Topology Aware Routing](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/) — endpoint topology hints and zone-aware routing.
- [Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — availability and rolling updates.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — controlling ingress/egress traffic when CNI supports it.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — ClusterIP/headless DNS behavior.

**Conclusion:** Accurate Service routing requires more than valid DNS and ports. **Readiness** determines which backends are truly ready; **EndpointSlice** communicates that state to the dataplane; **sessionAffinity** provides bounded flow stickiness by source IP; and **internal/externalTrafficPolicy plus `trafficDistribution`** govern node/zone endpoint scope or preference. Safe operations require readiness reflecting real application capacity, graceful draining on rollouts, Pod-independent session state, continuous endpoint/traffic monitoring, and verifying policies with real evidence rather than assuming an existing Service IP works.
