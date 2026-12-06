# Headless Services and Individual Endpoint Discovery

When an application calls `http://orders` in Kubernetes, the name `orders` usually points to a **ClusterIP Service**, a stable virtual IP sitting in front of the app's Pods. Not every system, however, wants to connect through a virtual IP and let the dataplane distribute connections. Some systems need to know **each individual replica** to connect directly, elect a leader, synchronize data, shard partitions, or perform replication. Kubernetes supports this with a **Headless Service**: a Service with `spec.clusterIP: None`.

A Headless Service still has a **DNS name, selector, ports, and EndpointSlices**, yet it **is not assigned a virtual ClusterIP for traditional Service proxying/load balancing**. For a selector-based Headless Service, DNS returns **Pod endpoint addresses** instead of a single VIP. This enables per-Pod discovery while shifting responsibilities such as endpoint selection, timeouts, retries, and failover to the client or application protocol.

This lesson belongs to the **Services and DNS** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pods, Deployments, StatefulSets, Services, networking, storage, scheduling, RBAC, autoscaling, monitoring, and workload troubleshooting under the principles of **desired state and safe operations**.

After this lesson, you will be able to:

- Explain the meaning of `clusterIP: None` and how it differs from a **ClusterIP Service** and an **ExternalName Service**.
- Trace the flow **selector → EndpointSlice → DNS A/AAAA/SRV → Pod IP → direct connection**.
- Distinguish **discovering the endpoint list** from **load distribution, health checking, failover, and stable identity**.
- Understand the roles of `readinessProbe`, `publishNotReadyAddresses`, DNS caching, and changes when Pods are replaced.
- Configure a Headless Service as the **governing Service of a StatefulSet**, using DNS to reach `pod-0` and `pod-1` by stable names.
- Practice comparing a standard ClusterIP Service and a Headless Service, inspecting EndpointSlices, querying DNS, and sending HTTP requests to individual backends in a lab namespace.
- Diagnose missing DNS records, NotReady endpoints, failed Pod IP connections, blocking NetworkPolicies, and clients holding stale cached IPs.

## 1. Why Discover Individual Endpoints?

Suppose a data cluster has three members:

```text
database-0 → holds a data shard or acts as leader
database-1 → synchronous replica, cluster member
database-2 → synchronous replica, cluster member
```

In this system, internal clients may need to connect to **specifically `database-1`** to replicate a partition rather than hitting any random Pod. Distributed systems often need to:

1. **Discover the current member list** via DNS/service discovery.
2. **Call a specific member directly** using a stable name.
3. **Distinguish roles** like leader/follower or shard rather than load-balancing every operation uniformly.
4. **Handle membership changes**, Pod restarts, node failures, network partitions, and retries themselves.

A Headless Service provides the **DNS discovery foundation** for some of those needs. It **does not implement replication, consensus, leader election, sharding, or application failover**.

### 1.1. Core Differences from ClusterIP

| Criterion | Standard Service (`ClusterIP`) | Headless Service (`clusterIP: None`) |
| --- | --- | --- |
| Virtual ClusterIP | Has a primary VIP; may add second family IP if dual-stack | **No virtual ClusterIP** |
| DNS A/AAAA answer for selector-based Service | Normally points to the Service ClusterIP | Points directly to **IPs of eligible endpoints** |
| Forwarding through Service VIP | Handled by kube-proxy / dataplane replacement | Does not pass through a headless Service VIP |
| Default load balancing via VIP | Dataplane distributes connections | No VIP load-balancing layer; clients pick endpoints |
| Pod replacement | Service name and VIP usually stay stable | Returned endpoint records change when Pod IPs change |
| Reaching a specific Pod | Needs separate targeting mechanism | Can use endpoint addresses; StatefulSet gives stable per-Pod DNS |
| Best suited for | Stateless APIs, general service-to-service calls | Peer discovery, cluster membership, StatefulSet members |
| Guarantees fair request split? | Does not guarantee exact HTTP ratios, though dataplane distributes | **No**; DNS merely supplies addresses for clients to choose |

**Rule of thumb:** if clients only want to "call any healthy replica" without caring which one, a ClusterIP Service is simpler. Choose a Headless Service when the app **genuinely needs peer/endpoint awareness** or wants direct control over target selection.

### 1.2. Distinguishing from `ExternalName`

`ExternalName` returns a **DNS CNAME to an external name** per config and does not manage Pod backends with a selector. A Headless Service is a **VIP-less Service**, and when its selector matches Pods, DNS returns Kubernetes endpoint IPs.

These two concepts are not synonymous:

```text
ClusterIP Service:       Service name → VIP → endpoint(s)
Headless + selector:     Service name → Pod endpoint addresses
ExternalName Service:    Service name → configured DNS CNAME
```

Never treat `ExternalName` as a "drop-in substitute" for headless when you need Pod lists and EndpointSlices.

## 2. How a Headless Service Works from Selector to DNS

A Headless Service with a selector:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-headless
spec:
  clusterIP: None
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Notable points:

- `clusterIP: None` uses a special string with a **capital N**—not `0.0.0.0`, `null`, or a custom ClusterIP.
- `spec.selector.app: orders` picks backend Pods with matching labels; wrong labels leave the Service with zero endpoints.
- `ports[].name: http` names the port, supporting named `targetPort` and DNS SRV records.
- `port: 8080` describes the port advertised via the Service; for headless with a selector, clients actually connect to endpoint IPs and their corresponding ports.
- `targetPort: http` is the **container port name** that must be declared on Pods, e.g., `containerPort: 8080, name: http`.

### 2.1. Controller Creates No Service VIP

```mermaid
flowchart TB
    D["Deployment / StatefulSet creates Pods"] --> P1["Pod A (app=orders, Ready)"]
    D --> P2["Pod B (app=orders, Ready)"]
    D --> P3["Pod C (app=orders, Not Ready)"]
    S["Headless Service: clusterIP=None, selector app=orders"] --> EC["EndpointSlice controller"]
    P1 --> EC
    P2 --> EC
    P3 --> EC
    EC --> E["EndpointSlices: IP, port, addressType, conditions"]
    E --> DNS["Cluster DNS: matching A / AAAA / SRV"]
    C["Client Pod"] --> DNS
    DNS -->|"Returns eligible endpoint IPs"| C
    C -->|"Direct connection to chosen endpoint"| P1
    C -->|"Can select Pod B IP"| P2
```

In the diagram, unready Pod C is normally **excluded from DNS publication as a ready endpoint**, unless special settings such as `publishNotReadyAddresses` alter publication semantics. EndpointSlices may still list unready endpoints with their conditions for controllers/dataplanes to inspect.

### 2.2. EndpointSlice Bridges Pods and DNS

For selector-based Services, the controller maintains corresponding `EndpointSlice` objects. Typical fields:

| Field | Purpose |
| --- | --- |
| `metadata.labels["kubernetes.io/service-name"]` | Links the EndpointSlice to the Service |
| `addressType` | Address family `IPv4` or `IPv6` |
| `endpoints[].addresses[]` | Endpoint IP addresses |
| `endpoints[].conditions.ready` | Whether the endpoint is ready per controller semantics |
| `endpoints[].conditions.serving` / `terminating` | Serving/terminating signals when published |
| `ports[].name` / `ports[].port` / `ports[].protocol` | Port and protocol usable at the endpoint |
| `endpoints[].targetRef` | Link to the corresponding Pod object when applicable |

Abbreviated structural example **for illustration only**:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-headless-example
  labels:
    kubernetes.io/service-name: orders-headless
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses: ["10.244.1.11"]
    conditions:
      ready: true
  - addresses: ["10.244.2.18"]
    conditions:
      ready: true
```

**Do not apply this abbreviated EndpointSlice manifest to a cluster.** When a Headless Service has a selector, Kubernetes controllers own EndpointSlices; manually creating or editing them conflicts with the controller's source of truth.

### 2.3. When Replicas Scale Up or Pods Change IPs

When a Deployment or StatefulSet scales up by one replica:

1. The workload controller creates a new Pod.
2. Scheduler and kubelet prepare the node, network, and container.
3. CNI assigns a Pod IP and readiness is evaluated.
4. The EndpointSlice controller reflects the updated endpoint list.
5. Cluster DNS serves answers based on EndpointSlices, subject to DNS and client caching/TTL.

**A Headless Service does not permanently bind Pod IPs to a Service name.** When a Pod is recreated on another node, its Pod IP can change, and DNS eventually returns the new address. Clients must handle endpoint changes over time.

## 3. DNS A, AAAA, SRV, and Service Names

Kubernetes DNS uses namespace and cluster domain, for example:

```text
orders-headless.team-a.svc.cluster.local
```

Here:

- `orders-headless` is the Service name.
- `team-a` is the namespace.
- `svc` is the Service DNS branch.
- `cluster.local` is an **example cluster domain**, which can be configured differently.

From a Pod in the **same namespace**, you can normally use the short name `orders-headless`. From another namespace, use `orders-headless.team-a` or the full name matching the real cluster domain.

### 3.1. Service A/AAAA Records

Suppose Ready Pods have IPs:

```text
Pod orders-a: 10.244.1.11
Pod orders-b: 10.244.2.18
```

Headless Service DNS can return:

```text
orders-headless.team-a.svc.cluster.local. A 10.244.1.11
orders-headless.team-a.svc.cluster.local. A 10.244.2.18
```

These are **illustrative addresses**, not specific cluster output. For Pods with eligible IPv6 endpoints, DNS can return **AAAA** records. In dual-stack clusters, verify A and AAAA **separately**, since making a Service headless does not grant IPv6 addresses to Pods on its own.

By contrast, a standard ClusterIP Service has:

```text
orders.team-a.svc.cluster.local. A 10.96.8.20
```

where `10.96.8.20` is an **illustrative Service VIP**, not a Pod IP.

### 3.2. SRV Records for Named Ports

If a Service has port name `http` and protocol `TCP`, SRV-aware clients can query:

```text
_http._tcp.orders-headless.team-a.svc.cluster.local
```

SRV records provide **target names and ports**. For headless Services, records can point to individual Pod/endpoint hostnames per DNS data rather than a single VIP. With StatefulSets, targets linked to stable member hostnames are especially useful.

**Not every HTTP client queries SRV records automatically.** Most clients only resolve A/AAAA records for URL hostnames. To leverage SRV, the application or discovery library must explicitly query and process SRV records. Never assume SRV provides health checks, leader election, or weighted load balancing.

### 3.3. `/etc/resolv.conf` and DNS Search Paths

Pods normally receive search suffixes via kubelet and DNS policy. Example:

```text
search team-a.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

This is an illustrative config; actual cluster domain, `ndots`, and DNS servers may differ. Inspect inside a Pod:

```bash
kubectl -n headless-discovery-lab exec pod/dns-client -- cat /etc/resolv.conf
```

`ndots` and search paths affect query counts and resolution order, especially for names with multiple dots. In some clusters, node-local or client DNS caching also affects how quickly apps see new endpoints.

### 3.4. Accounting Properly for DNS Caching

Headless Services rely on DNS to deliver current addresses, yet:

- CoreDNS and caching layers apply TTLs and negative caching.
- Language/runtime resolvers may cache results longer or shorter than the DNS server.
- Connection pools can hold connections to old IPs even after DNS updates.
- There is no guarantee that **DNS reflects the exact endpoint count instantaneously after every readiness change**.

For fast failover, design **periodic refreshes, timeouts, bounded retries, bad-endpoint eviction**, and metrics. DNS is a discovery mechanism; it does not close stale connections or guarantee cluster-wide membership consistency.

## 4. Readiness and `publishNotReadyAddresses`

By default, Kubernetes separates ready and unready endpoints based on Pod state and controllers. For Headless Services, DNS normally publishes only **eligible serving endpoints**.

### 4.1. Role of readinessProbe

Example HTTP container with:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  failureThreshold: 3
```

This is a **container spec snippet**, not a standalone manifest. If readiness fails, the Pod exists and has a Pod IP, yet its endpoint may not be published in DNS as Ready.

This prevents sending regular application traffic to unready Pods, but creates a bootstrap dilemma:

> A distributed cluster marks a Pod Ready only after discovering enough peers, while DNS publishes peers only after Pods become Ready.

If every peer waits for DNS to find the others before reporting Ready, the cluster enters a bootstrap deadlock.

### 4.2. `publishNotReadyAddresses: true`

A Service can configure:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peers-headless
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: peers
  ports:
    - name: peer
      port: 7000
      targetPort: peer
```

With this setting, Kubernetes handles endpoints/DNS to **publish addresses even when Pods are not Ready**. It is designed for **StatefulSet peer discovery at startup** when members must locate each other before passing readiness.

**Crucial trade-off:** an address returned by DNS **no longer implies the backend is ready for application requests**. Clients and peers must:

1. Attempt protocol connections with bounded timeouts.
2. Tolerate peers still starting up or unavailable.
3. Retry with backoff and jitter to avoid retry storms.
4. Never treat a successful DNS lookup as a health check.

Do not enable `publishNotReadyAddresses` on every Headless Service just so "DNS always returns something." On standard app Services, it directs clients to unready Pods.

### 4.3. Terminating Pods and Endpoint Conditions

EndpointSlices represent `ready`, `serving`, and `terminating`. During graceful termination:

- DNS and endpoint membership change asynchronously.
- Clients with existing connections may still talk to the old Pod.
- Pod deletion does not synchronize instantaneously across every resolver or open socket.
- `publishNotReadyAddresses` alters `ready` interpretation on published endpoints; inspect real Pod state and client behavior.

For distributed systems, implement **draining, leadership handoff, or leave protocols** at the application layer rather than relying solely on DNS record removal to stop traffic to departing members.

## 5. A Headless Service Is Not a Complete DNS Load Balancer

Some developers see multiple A records and assume DNS splits requests 50/50. That **is never guaranteed**.

### 5.1. Why Multiple DNS A Records Do Not Mean Load Balancing

- DNS returns a **set of addresses**; it does not route individual HTTP requests.
- Resolvers may pick the first address or cache one result.
- Clients may open one long-lived keep-alive connection to a single Pod.
- One Pod may attract heavier load due to its shard/data or client session pinning.
- DNS round-robin, when present, only shuffles record order—**it does not enforce request proportions**.
- IPv4/IPv6 preferences, retries, and caching skew distribution.

### 5.2. Application / SDK Responsibilities

When clients pick endpoints directly, they must handle:

| Concern | Capability Needed |
| --- | --- |
| Reading endpoint list | DNS resolver or discovery library with periodic refresh |
| Distributing requests | Client-side round-robin, consistent hashing, leader routing, or custom rules |
| Dead endpoints | Connect/read timeouts, bounded retries, bad-endpoint eviction |
| Backpressure | Circuit breakers, concurrency caps, rate limiting |
| DNS/IP changes | Periodic re-resolution, connection pool recycling, cache handling |
| Replica scaling | Shard/peer list rebalancing, membership protocol |
| Observability | Per-peer metrics, connect errors, failover latency, discovered endpoint count |
| Security | TLS/mTLS, peer identity verification, NetworkPolicy, and proper ServiceAccounts |

A Headless Service **cannot replace** database consensus, leader election, or complex membership logic.

### 5.3. When Not to Use Headless

If a simple stateless API just needs a stable address backed by multiple Pods, a ClusterIP Service is usually better:

- Clients do not manage lists of Pod IPs.
- Provides a shared entry point even across Pod recreations.
- Service dataplane forwards connections to Ready endpoints.
- Observability and networking tools integrate cleanly with Service VIPs.

Avoid choosing Headless Services just to "optimize performance" without measuring latency and accounting for the load-balancing burden shifted to clients.

## 6. StatefulSets and Stable Per-Pod DNS

A **StatefulSet** manages Pods with stable ordinal identities:

```text
peer-web-0
peer-web-1
peer-web-2
```

When paired with a Headless Service named in `StatefulSet.spec.serviceName`, Kubernetes provides **per-Pod DNS names**:

```text
<pod-name>.<service-name>.<namespace>.svc.<cluster-domain>
```

For StatefulSet `peer-web`, Service `peer-headless`, and namespace `headless-discovery-lab`:

```text
peer-web-0.peer-headless.headless-discovery-lab.svc.cluster.local
peer-web-1.peer-headless.headless-discovery-lab.svc.cluster.local
```

**Note:** `cluster.local` is an example. If your cluster uses a different domain, adjust the suffix accordingly.

### 6.1. Governing Service

Key StatefulSet structure:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: peer-web
spec:
  serviceName: peer-headless
  replicas: 2
  selector:
    matchLabels:
      app: peer-web
  template:
    metadata:
      labels:
        app: peer-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
```

Paired with the Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peer-headless
spec:
  clusterIP: None
  selector:
    app: peer-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

This is a structural example. The governing Service must live in the **same namespace**, match `serviceName`, and select the Pods via its selector. StatefulSet assigns ordinal Pod names and matching hostname/subdomain fields so DNS creates per-member names.

### 6.2. Stable DNS Identity Does Not Mean Stable Pod IP

When `peer-web-0` is replaced:

- The StatefulSet preserves the **name/ordinal** `peer-web-0`.
- The replacement Pod has a **new UID**, may land on a different node, and gets a **new Pod IP**.
- The DNS name `peer-web-0.peer-headless...` updates to the new endpoint once readiness and DNS converge.
- Clients must still re-resolve DNS and never treat an old IP as permanent.

**Stable network identity means the DNS name/ordinal is preserved—not a fixed IP address or physical node.**

### 6.3. A Headless Service Does Not Create Persistent Storage

A StatefulSet can use `volumeClaimTemplates` so each ordinal gets its own PVC, yet a **Headless Service does not create PVCs, replicate data, or synchronize state**. Storage identity and network identity must be designed independently.

A common pattern:

```text
peer-db-0 → stable ordinal DNS → PVC data-peer-db-0
peer-db-1 → stable ordinal DNS → PVC data-peer-db-1
peer-db-2 → stable ordinal DNS → PVC data-peer-db-2
```

Data correctness remains the responsibility of the application/database and storage driver. Never treat a DNS record as proof that PVC data is intact or replicas are in sync.

## 7. Selector-Based vs. Selectorless Headless Services

### 7.1. With Selector: Kubernetes Manages EndpointSlices

Common pattern:

```yaml
spec:
  clusterIP: None
  selector:
    app: web-demo
```

This is a **Service spec snippet**. The controller uses the selector to watch Pods and manage EndpointSlices, and DNS returns eligible endpoint addresses. This is what you will practice in the lab.

### 7.2. Without Selector: Requires an External Endpoint Source

A Headless Service can also omit `selector`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: external-peers
spec:
  clusterIP: None
  ports:
    - name: tcp
      port: 7000
      targetPort: 7000
```

**Kubernetes does not search Pods to create EndpointSlices for selectorless Services.** For DNS to publish endpoints, an authorized controller or operator must maintain EndpointSlices linked via `kubernetes.io/service-name` with accurate addresses, ports, and readiness.

This is **not a complete manifest to reach a real backend**. Do not apply it expecting DNS to magically know external system IPs. If a selectorless Service targets arbitrary addresses, evaluate security/routing and Kubernetes API proxy/port-forward restrictions; the API server restricts proxying to endpoints not safely mapped to Pods.

### 7.3. When to Use Selectorless Headless?

Consider it when endpoints are managed outside Kubernetes, noting:

- Operators are responsible for **updating and cleaning up endpoints** when IPs/ports change.
- DNS/EndpointSlices do not run application health checks against external backends.
- Restrict RBAC on `discovery.k8s.io/endpointslices`, since bad writes misroute traffic.
- Client Pods still need routes and NetworkPolicies allowing paths to the real endpoints.
- If you only need a DNS alias to an external hostname, `ExternalName` may fit better depending on requirements, though TLS/SNI and client behavior must be checked.

## 8. Readiness, Networking, and Security When Connecting Directly to Pod IPs

Headless DNS returning Pod IPs does not make Pod IPs public on the Internet.

### 8.1. Connectivity Scope

| Caller Location | Reachability to Pod IP |
| --- | --- |
| Another Pod in same cluster | Normally reachable Pod-to-Pod if CNI and policies permit |
| Pod in another namespace | Internally routable, subject to NetworkPolicies and security boundaries |
| Host / node | Depends on CNI, routing, and node policy |
| Client outside cluster | **Not reachable by default**; requires approved routing/proxy/Ingress/LB/Gateway |
| IPv4-only client to IPv6-only Pod IP | Cannot connect directly without proxy/translation |

Never publish private Pod IPs into public DNS just because a Headless Service returns multiple A/AAAA records. Pod IPs change, usually lack external routes, and may lack perimeter TLS/auth.

### 8.2. NetworkPolicy Still Applies

When clients connect directly to Pod IPs:

- CNI/NetworkPolicy still inspects **source and destination Pod traffic** per implementation support.
- A default-deny ingress policy on the backend blocks TCP 80 even when DNS returns valid IPs.
- A default-deny egress policy on the client can block Pod IP connections or DNS queries to CoreDNS.
- Rules for Service VIPs vs. Pod IPs can interact differently depending on the dataplane; always test real traffic.

**Successful DNS is not proof TCP/HTTP is permitted.** Verify layer by layer: DNS record → endpoint readiness → Pod IP/port → NetworkPolicy → CNI routing → app listener.

### 8.3. Identity Models and TLS

Headless DNS is not peer authentication. For TLS/mTLS connections:

- Certificates must match the identity/TLS names verified by the app.
- If clients connect by per-Pod DNS names, ensure certificate SANs, wildcards, or identity systems match.
- Never disable TLS verification just to "make Pod IP connections succeed."
- If workload identity based on ServiceAccounts is needed, pair with an organization-managed service mesh or PKI rather than assuming DNS names imply authenticity.

### 8.4. RBAC and Selector Modification Permissions

Users authorized to create/edit Services or EndpointSlices can alter endpoint discovery. Users authorized to edit Pod labels can pull Pods into or out of a Service. Review permissions:

```bash
kubectl auth can-i get services -n headless-discovery-lab
kubectl auth can-i patch services -n headless-discovery-lab
kubectl auth can-i list endpointslices.discovery.k8s.io -n headless-discovery-lab
```

Never grant `cluster-admin` just to debug DNS in a namespace; grant minimal read permissions scoped to the task.

## 9. Use Cases for Headless Services

### 9.1. Distributed Databases and Storage Systems

Databases or distributed queues can use per-replica DNS names to:

- Connect directly to a specific peer.
- Identify ordinals during cluster initialization or recovery.
- Replicate logs or state among members.
- Route requests to leaders or shards using application metadata.

However, **stable DNS names do not prevent split-brain**. You still need membership/consensus protocols, quorums, and safe initialization workflows. Storage systems must also account for PVCs/PVs, zone topology, disk failures, and durability.

### 9.2. Sharded Stateful Workers

An app distributing partitions by ordinal can use:

```text
worker-0.peer-workers.namespace.svc.cluster.local
worker-1.peer-workers.namespace.svc.cluster.local
worker-2.peer-workers.namespace.svc.cluster.local
```

The application must handle scaling from 3 to 4 replicas, ordinal changes, shard rebalancing, and node failures. DNS supplies **current member addresses**; it does not manage partition ownership.

### 9.3. Systems Performing Custom Client-Side Load Balancing

Clients with custom logic like consistent hashing or leader routing can consume DNS endpoint lists. Verify:

- Does the client refresh DNS after Pods change IPs?
- Does it drop NotReady or failing endpoints from its pool?
- Is it protected against retry storms?
- Does it emit per-peer logs and metrics?
- When DNS temporarily returns empty results, does it back off cleanly instead of crash-looping?

If the answers are unclear, a ClusterIP Service is usually safer and simpler initially.

## 10. Hands-on Lab: Comparing ClusterIP and Headless Services

This lab creates **two nginx Pods via a Deployment**, one standard ClusterIP Service, one Headless Service selecting the same Pods, and a client Pod for DNS/HTTP queries. Each Pod serves **its own Pod name** so you can identify which backend answered.

**Prerequisites:** test cluster with `kubectl`, permissions to create namespaces/Deployments/Services/Pods and inspect EndpointSlices/Pod logs, and nodes able to pull `nginx:stable-alpine` and `busybox:1.36`. The demo nginx manifest writes a static page and runs on port 80; clusters enforcing Pod Security Restricted / non-root may reject it. If so, use an approved unprivileged image with the matching port instead of disabling security policies.

### 10.1. Create a Dedicated Namespace

```bash
kubectl config current-context
kubectl cluster-info

kubectl create namespace headless-discovery-lab
kubectl auth can-i create deployments.apps -n headless-discovery-lab
kubectl auth can-i create services -n headless-discovery-lab
kubectl auth can-i create pods -n headless-discovery-lab
kubectl auth can-i list endpointslices.discovery.k8s.io -n headless-discovery-lab
```

If the namespace already exists or belongs to someone else, pick another test namespace name and update it consistently. Never overwrite shared resources.

### 10.2. Save Manifest `headless-lab.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: headless-web
  labels:
    app: headless-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: headless-web
  template:
    metadata:
      labels:
        app: headless-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'served-by=%s\n' "$POD_NAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-headless
spec:
  type: ClusterIP
  clusterIP: None
  selector:
    app: headless-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-clusterip
spec:
  type: ClusterIP
  selector:
    app: headless-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  labels:
    app: headless-lab-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Explanation:

1. The Deployment runs two Pods, each writing its own name to `/usr/share/nginx/html/index.html` and serving HTTP.
2. Both Services select the **same set of Pods** via `app: headless-web`.
3. `web-headless` sets `clusterIP: None` (no VIP); `web-clusterip` gets a VIP from the API server.
4. `readinessProbe` ensures EndpointSlices reflect basic HTTP readiness.
5. `dns-client` requires no Kubernetes API token, host privileges, or privileged image.
6. One Pod group can be selected by **multiple Services** simultaneously without creating extra Pods.

### 10.3. Dry-Run, Apply, and Wait for Pods Ready

```bash
kubectl -n headless-discovery-lab apply --dry-run=server \
  -f headless-lab.yaml

kubectl -n headless-discovery-lab apply -f headless-lab.yaml
kubectl -n headless-discovery-lab rollout status \
  deployment/headless-web --timeout=180s

kubectl -n headless-discovery-lab wait \
  --for=condition=Ready pod/dns-client --timeout=120s

kubectl -n headless-discovery-lab get deployments,pods,services -o wide
```

Expected **if cluster and images succeed**:

```text
Service web-headless   CLUSTER-IP None
Service web-clusterip  CLUSTER-IP <cluster-allocated virtual IP>
Pod headless-web-...   2 Ready replicas
Pod dns-client         Running/Ready
```

This is an **expected outcome**, not live run output. If the Deployment does not become Ready, check image pulls, Pod Events, resource requests, and readiness before assuming DNS is broken.

### 10.4. Inspect Service VIP and EndpointSlices

```bash
# Headless has clusterIP None
kubectl -n headless-discovery-lab get service web-headless \
  -o jsonpath='{.spec.clusterIP}{"\n"}'

# ClusterIP Service has a virtual IP
kubectl -n headless-discovery-lab get service web-clusterip \
  -o jsonpath='{.spec.clusterIP}{"\n"}'

# Inspect real Pod IPs and endpoints
kubectl -n headless-discovery-lab get pods \
  -l app=headless-web -o wide

kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-headless -o yaml

kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-clusterip -o yaml
```

**Two Services with identical selectors have separate EndpointSlices containing the same backend Pod addresses, owned by their respective Service names.** The real difference lies in **how DNS resolves them and whether traffic passes through a VIP**, not in creating separate Pods for headless.

### 10.5. Compare DNS Responses

```bash
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup web-headless

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup web-clusterip

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  cat /etc/resolv.conf
```

Expected:

- `web-headless` normally returns **one or more Ready Pod IPs**, e.g., two IPv4 addresses when two Pods are Ready on an IPv4-only cluster.
- `web-clusterip` normally returns the Service's **ClusterIP VIP**, not the two Pod addresses.
- On dual-stack clusters, A and/or AAAA records appear per configured Pod/Service addresses.

DNS is not guaranteed to print exactly two lines across every tool or timing state. You may see an unready endpoint, stale cache, or tool-specific formatting.

### 10.6. Send HTTP Requests and Identify Backends

```bash
# May hit one of the Ready Pods
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://web-headless/

# Through the ClusterIP VIP
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://web-clusterip/
```

Example output:

```text
served-by=headless-web-6cbddf8c4a-abcde
```

Pod name is **illustrative**. Repeated requests **do not guarantee an even 50/50 split**: headless depends on resolver/client choices, while ClusterIP depends on the dataplane and new connections.

To test a specific endpoint directly, list addresses:

```bash
kubectl -n headless-discovery-lab get pods \
  -l app=headless-web \
  -o custom-columns='NAME:.metadata.name,IP:.status.podIP,NODE:.spec.nodeName'
```

From `dns-client`, use a **real** IP copied from above (e.g., IPv4):

```bash
# Replace ACTUAL_POD_IP with an IPv4 from kubectl get pods
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://ACTUAL_POD_IP:80/
```

If Pods use IPv6 only, client and URL must use bracketed IPv6 literals `[IPv6]`. Never treat example IPs as real destinations.

### 10.7. Observe Scaling or Losing All Endpoints

In a **lab-only** namespace, scale the Deployment to 0 to watch the endpoint list become empty:

```bash
kubectl -n headless-discovery-lab scale deployment/headless-web --replicas=0
kubectl -n headless-discovery-lab get pods -l app=headless-web
kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-headless -o yaml

# Restore replicas immediately after observing
kubectl -n headless-discovery-lab scale deployment/headless-web --replicas=2
kubectl -n headless-discovery-lab rollout status \
  deployment/headless-web --timeout=180s
```

When **no Ready endpoints exist**, querying a Headless Service may return empty answers or DNS errors depending on CoreDNS/config/caching. That does not mean the Service object was deleted. With ClusterIP, the VIP DNS record still resolves even with zero Ready backends, while connections fail.

Never perform scale-to-zero tests on production workloads to test DNS.

## 11. Extended Practice: StatefulSet and Per-Pod DNS Names

This section is **optional**, yet it best illustrates why Headless Services exist: clients can call **a specific Pod by name**, rather than picking an IP from a service list.

### 11.1. Save `stateful-peers-lab.yaml`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: peer-headless
spec:
  clusterIP: None
  selector:
    app: peer-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: peer-web
spec:
  serviceName: peer-headless
  replicas: 2
  selector:
    matchLabels:
      app: peer-web
  template:
    metadata:
      labels:
        app: peer-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'stateful-peer=%s\n' "$POD_NAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
```

This StatefulSet **omits `volumeClaimTemplates`** because the lab observes DNS identity without persistent data. For real databases, design storage, replication, and backups explicitly.

### 11.2. Deploy and Query Peers

```bash
kubectl -n headless-discovery-lab apply --dry-run=server \
  -f stateful-peers-lab.yaml

kubectl -n headless-discovery-lab apply -f stateful-peers-lab.yaml
kubectl -n headless-discovery-lab rollout status \
  statefulset/peer-web --timeout=180s

kubectl -n headless-discovery-lab get pods -l app=peer-web -o wide
kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=peer-headless -o yaml
```

On common cluster domains, full DNS names look like:

```text
peer-web-0.peer-headless.headless-discovery-lab.svc.cluster.local
peer-web-1.peer-headless.headless-discovery-lab.svc.cluster.local
```

To avoid assuming the cluster domain, query by **hostname and subdomain** from `dns-client` in the same namespace:

```bash
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup peer-web-0.peer-headless

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup peer-web-1.peer-headless

# Call each Pod explicitly by peer DNS
kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://peer-web-0.peer-headless/

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  wget -qO- http://peer-web-1.peer-headless/
```

Expected in order:

```text
stateful-peer=peer-web-0
stateful-peer=peer-web-1
```

These are **illustrative outputs**. If DNS is not available immediately once a Pod turns Ready, check caching/propagation, EndpointSlices, and Pod state before changing config.

### 11.3. Verify Name Persists Across Pod Recreation

Only inside the lab namespace, delete **one StatefulSet Pod** so the controller recreates it:

```bash
kubectl -n headless-discovery-lab delete pod peer-web-0
kubectl -n headless-discovery-lab rollout status \
  statefulset/peer-web --timeout=180s
kubectl -n headless-discovery-lab get pod peer-web-0 -o wide

kubectl -n headless-discovery-lab exec pod/dns-client -- \
  nslookup peer-web-0.peer-headless
```

**The name `peer-web-0` is preserved**, while the new Pod UID and Pod IP **may change**. DNS updates after the new Pod turns Ready and caches expire. Never delete a StatefulSet Pod in production holding live data just to test DNS stability; doing so can disrupt replication or quorum.

### 11.4. Clean Up StatefulSet First

```bash
kubectl -n headless-discovery-lab delete -f stateful-peers-lab.yaml
```

Then clean up the initial lab resources:

```bash
kubectl -n headless-discovery-lab delete -f headless-lab.yaml
```

Delete the namespace only if **you created it exclusively** and verified it contains no one else's resources:

```bash
kubectl delete namespace headless-discovery-lab
```

## 12. Verifying the Full Path: From Service to Pod

When a Headless Service name fails, inspect in order: **API object → selector → endpoints → DNS → connectivity → app**, avoiding simultaneous edits across multiple layers.

### 12.1. Evidence Table

| Question | Command / Source | Valid Conclusion |
| --- | --- | --- |
| Is it truly headless? | `get svc web-headless -o yaml` | `spec.clusterIP: None` |
| Which Pods match selector? | `get svc -o yaml` + `get pods --show-labels` | Whether labels match |
| Do Pods have IPs yet? | `get pods -o wide` or `status.podIPs` | CNI assigned addresses to backends |
| Are Pods Ready? | `describe pod` or `get pods` | Endpoints eligible to be published |
| Do EndpointSlices have right IPs? | `get endpointslices -l ... -o yaml` | Actual backend set and conditions |
| What does DNS return? | `nslookup` from client Pod | Current A/AAAA/SRV records |
| Does TCP/HTTP connect? | `wget`/`curl` inside client Pod | End-to-end connectivity to real backend |
| Is NetworkPolicy blocking? | `get networkpolicies`, CNI logs/flows | Verify egress/ingress policy |
| Is client holding stale IP? | App logs, DNS cache/pool metrics | Fix refresh and retries |

### 12.2. Low-Risk Diagnostic Commands

```bash
kubectl config current-context
kubectl -n headless-discovery-lab get services,pods -o wide

kubectl -n headless-discovery-lab get service web-headless -o yaml
kubectl -n headless-discovery-lab get pods \
  -l app=headless-web --show-labels
kubectl -n headless-discovery-lab get endpointslices \
  -l kubernetes.io/service-name=web-headless -o yaml

kubectl -n headless-discovery-lab get networkpolicies
kubectl -n headless-discovery-lab get events \
  --sort-by=.metadata.creationTimestamp
```

If Pods are Ready yet endpoints are missing:

1. Verify exact selector/labels, including namespace.
2. Check which Service an `EndpointSlice` belongs to via the `service-name` label.
3. Check for `deletionTimestamp`, readiness conditions, or `publishNotReadyAddresses`.
4. Check the EndpointSlice controller/CNI if multiple Services are affected and you have appropriate infrastructure access.

If DNS returns endpoints yet HTTP fails:

1. Verify TCP port and `targetPort`/container port names.
2. Verify the process binds an accessible interface, not only `localhost`.
3. Check ingress/egress NetworkPolicies and CNI routing.
4. Check app logs, timeouts, TLS, and whether clients hold stale addresses.

## 13. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| `kubectl get svc` displays `CLUSTER-IP None` | **Expected** Headless Service behavior | Do not "fix" to ClusterIP if peer discovery is intended |
| Headless Service DNS returns no IPs | No Ready Pods, wrong selector, DNS cache, missing EndpointSlice | Inspect Pod labels/readiness, EndpointSlice, and resolver |
| DNS returns only one IP despite two Pods | One Pod not Ready, endpoint excluded, DNS/cache, or sync lag | Compare EndpointSlice conditions with Pod status |
| DNS has A records yet HTTP times out | NetworkPolicy, CNI routing, firewall, app not listening | Test `PodIP:port`, check Pod logs and policies |
| Multiple DNS A records yet all requests hit one Pod | Client caches/picks first IP and reuses connection | Check resolver/connection pool; implement client load balancing |
| StatefulSet Pod keeps name yet IP changes | Pod recreated on another node | Normal behavior; client must re-resolve |
| `peer-web-0.peer-headless` fails to resolve | Wrong `serviceName`, missing/wrong-namespace Service, Pod NotReady, DNS cache | Inspect StatefulSet `serviceName`, Service selector, Pod hostname/subdomain |
| Distributed cluster deadlocks waiting for peers | DNS publishes only Ready endpoints; bootstrap loop | Consider controlled `publishNotReadyAddresses` and startup protocol |
| Enabled `publishNotReadyAddresses` and requests fail | Clients connect to unready Pods | Design retries and protocol health checks; DNS success != Ready |
| Selector-based Headless Service has manually edited EndpointSlice | Contention with managing controller | Never manually manage EndpointSlices for selector-based Services |
| Selectorless Headless Service has no endpoints | Controller does not auto-generate EndpointSlices | Manage EndpointSlices explicitly with proper permissions |
| `nslookup` works yet unreachable from outside cluster | Pod IPs lack public routes; no Gateway/LB | Use an approved ingress mechanism |
| Headless returns IPv4 without IPv6 | Pod/CNI family is IPv4-only or client did not query AAAA | Inspect `status.podIPs`, `EndpointSlice.addressType`, DNS |
| SRV record missing or unexpected | Port unnamed, client lacks SRV query, unready endpoint/hostname | Check named ports and DNS implementation |
| Terminating Pod still receives connections | DNS cache/open connections and grace period | Draining, client failover, watch endpoint conditions |
| Pod Ready yet clients see 503 after scale | Clients hold stale IPs, lack retries, or new Pod not handling app traffic | Refresh DNS, tune timeouts/retries, check app readiness/logs |

### 13.1. Three Analytical Scenarios

**Scenario A — Headless Service selects two Pods, yet `nslookup` returns only one A record.** One Pod may not be Ready, EndpointSlice may not have synced yet, or DNS/client caches hold old records. Check `get pods -o wide`, readiness, and `EndpointSlice.endpoints[].conditions` before blaming DNS.

**Scenario B — StatefulSet Pod `peer-web-0` is replaced and peers still hit the old IP.** The ordinal DNS name still resolves correctly once updated, yet client caches or connection pools did not refresh. Re-resolve DNS and recycle connections; **never try to pin Pod IPs manually in the CNI**.

**Scenario C — DNS returns both endpoints and HTTP succeeds to Pod A yet fails to Pod B.** The Headless Service completed discovery; the fault lies in Pod B's readiness/probes, ports, app bind address, NetworkPolicy, or node routing. Investigate the failing endpoint rather than converting to ClusterIP to mask symptoms.

## 14. Production Checklist for Headless Services

1. **Clear need for peer selection:** if an API only needs one address, prefer a ClusterIP Service.
2. **Understand DNS does not load-balance requests:** clients must implement endpoint selection, retries, timeouts, and failing-peer eviction.
3. **Match selectors/labels and named ports:** ensure EndpointSlices include the exact Pods and ports needed.
4. **Design readiness carefully:** default to publishing only Ready endpoints; enable `publishNotReadyAddresses` only when peer bootstrap truly requires it and apps handle unready peers safely.
5. **Do not equate DNS identity with Pod IP:** especially for StatefulSets; ordinal DNS names remain stable while IPs and UIDs can change.
6. **Account for caches and TTLs:** resolvers, NodeLocal DNSCache, CoreDNS, SDKs, and connection pools all cache results.
7. **Secure networking:** CNI, NetworkPolicy, DNS egress, pod-to-pod routing, firewalls, and dual-stack as needed.
8. **Design security identity:** TLS/mTLS, certificate SANs, ServiceAccounts, and Secrets are not supplied automatically by Headless Services.
9. **Ensure storage and consensus:** for databases, network discovery does not replace PVCs, backups, membership, or quorum.
10. **Monitor per endpoint:** per-peer connection/latency/error metrics, Pod readiness, EndpointSlice updates, and DNS lookup failures.
11. **Track rollouts and scaling:** new Pods become Ready after scheduling, image pull, and probes pass; clients must refresh membership.
12. **Never manually edit selector-based EndpointSlices:** the controller owns them; selectorless Services need their own endpoint controller.
13. **Do not confuse internal with public:** Pod IPs require routing; Internet access demands proper LB/Gateway/Ingress architecture.
14. **Rehearse failures:** delete/recreate a Pod in staging, simulate stale DNS, lose a node, and measure real failover.
15. **Control permissions:** anyone able to edit Service selectors, Pod labels, or EndpointSlices can alter traffic paths; enforce RBAC and auditing.

## 15. Self-Check Questions

1. Which field declares a Headless Service, and is `None` a special IP address?
2. How does DNS for a ClusterIP Service differ from DNS for a selector-based Headless Service in terms of returned addresses?
3. Which resource does a selector-based Headless Service use to publish its endpoint list, and who manages it?
4. When a Pod is recreated with a different IP, can Headless Service DNS change?
5. Why do two DNS A records not guarantee 50% of HTTP requests reach each Pod?
6. By default, is a NotReady Pod published as a Ready endpoint of a Headless Service? What does `publishNotReadyAddresses` change?
7. Why can a distributed system deadlock if every peer waits to discover all others via DNS before becoming Ready?
8. How does `StatefulSet.spec.serviceName` relate to a Headless Service and the DNS name of `pod-0`?
9. Does a StatefulSet's stable DNS name guarantee the Pod IP, UID, or node never changes?
10. Does a Headless Service automatically provision PVCs, backups, or leader election for a database?
11. Inside the same namespace, can clients call the short Service name? What name is needed across namespaces?
12. Does a selectorless Service automatically generate EndpointSlices from Pods?
13. Why must `ports[].name` be set to query SRV records?
14. DNS returns accurate Pod IPs yet connections time out: which layers should you inspect?
15. Can `kubectl port-forward service/web-headless` serve as proof that client DNS load-balances across all Pods?
16. When a Headless Service returns AAAA records, what network/app prerequisites are still needed for IPv6 clients to succeed?
17. Why should you not put Pod IPs from a Headless Service into public DNS instead of a LoadBalancer?

**Suggested Answers:** (1) `spec.clusterIP: None`; no VIP is allocated. (2) ClusterIP returns a VIP; selector-based headless returns eligible endpoint addresses. (3) EndpointSlice, normally managed by a Kubernetes controller. (4) Yes, the new Pod IP appears after controller/DNS convergence. (5) DNS does not route per request; clients/connection pools can pin one IP. (6) Normally no; `publishNotReadyAddresses` can publish unready Pods for bootstrap. (7) No peer gets published in DNS prior to readiness. (8) It identifies the governing headless Service for ordinal DNS identity. (9) No. (10) No; that is storage/application responsibility. (11) Yes; across namespaces use `service.namespace` or the FQDN for the real domain. (12) No, it requires a separate EndpointSlice source. (13) DNS SRV records are keyed by named port and protocol. (14) Readiness, ports, NetworkPolicy, CNI routing, TLS, and client caches. (15) No; port-forward connects to one Pod and bypasses client DNS discovery. (16) Pod IPv6, EndpointSlice IPv6, app listening, CNI routing, policies, and client support. (17) Pod IPs normally lack Internet routes, change frequently, and lack perimeter security/frontend controls.

**Key Takeaways:** **A Headless Service is an endpoint discovery mechanism, not a load-balancing VIP.** With `clusterIP: None` and an accurate selector, DNS returns **Ready Pod IPs** from EndpointSlices. Paired with `StatefulSet.spec.serviceName`, you also gain **stable per-ordinal Pod DNS names**, though **Pod IPs can still change**. Verify along the path **Service selector → Pod labels/readiness → EndpointSlice → DNS A/AAAA/SRV → Pod IP connection → app, CNI, and NetworkPolicy**, and design clients to handle caching, retries, failover, and changing membership.
