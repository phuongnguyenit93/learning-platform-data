# Inspecting ClusterIP, Headless Service, NodePort, and LoadBalancer by Access Path

An API is running on Kubernetes. Its Pod reports `Ready`, and `kubectl get service` shows `ClusterIP 10.96.42.10` with `PORT(S) 80/TCP`. Another Pod calls `http://api.demo.svc.cluster.local` successfully, yet a user's machine outside the cluster cannot reach `10.96.42.10:80`. The operations team tries changing the Service to `NodePort`; connecting to one node works while the second node times out. They then switch to `LoadBalancer`, yet `EXTERNAL-IP` stays `<pending>`. Are these really three separate network failures, or are the tests **applying the wrong access-scope expectations to each Service type**?

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is path-accurate diagnosis: identifying symptoms, access source, DNS, IP addresses and ports, Service/EndpointSlice, Pod listener, node dataplane, NetworkPolicy, load balancer, TLS, and HTTP. Analysis relies on read-only observation commands, packet captures, and logs; **do not change Service type, edit firewalls, delete Pods, or create resources just because a test failed**.

> **Example environment:** Namespace `demo`, Service `api`, Service IP `10.96.42.10`, Pod IP `10.244.2.17`, node `198.51.100.20`, and external VIP `203.0.113.50` are all assumed values. `198.51.100.0/24` and `203.0.113.0/24` are documentation ranges, not real test targets. Do not run commands that create Pods, generate load, capture packets, or access unauthorized clusters. Kubernetes output can reveal internal endpoints, hostnames, topology, and sensitive metadata; collect only needed fields and never paste Secrets or tokens into reports. YAML examples are for learning only—**never `kubectl apply` them into a live environment**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **ClusterIP**, **Headless Service (`clusterIP: None`)**, **NodePort**, and **LoadBalancer** by **the address clients call**, the translating/forwarding components, and the expected reachability scope.
2. Trace packet paths from **client → DNS/Service VIP or node/LB → dataplane → EndpointSlice → Pod IP:targetPort → application → response**.
3. Accurately read `spec.type`, `spec.clusterIP`, `spec.clusterIPs`, `spec.ports[].port`, `targetPort`, `nodePort`, `selector`, `externalTrafficPolicy`, and `status.loadBalancer.ingress`.
4. Explain why **a Service existing does not guarantee ready backends**; verify with EndpointSlices, Pod readiness, selectors, and port names.
5. Distinguish **DNS pointing to a ClusterIP** from **headless DNS returning endpoint IPs**, and understand DNS caching, namespaces, search paths, and A/AAAA/SRV records.
6. Diagnose NodePort by **node IP, node port, node firewall, and routing**, without confusing Pod ports and published ports.
7. Analyze LoadBalancer from the **controller/cloud/MetalLB or VIP allocator** through health checks and nodes/backends down to the Pod.
8. Understand the effects of `externalTrafficPolicy: Cluster/Local`, `internalTrafficPolicy`, source IP, session affinity, NetworkPolicy, and dual-stack.
9. Use `kubectl get/describe` to inspect state, run DNS/HTTP probes inside **authorized** debug Pods, and combine packet captures/logs at the right hops.
10. Write scoped findings and safe post-change verification plans across all four access paths.

## 2. Foundational Concept: A Service Is Not the Pod Itself

A Pod is the unit running containers and holding an IP in the cluster network. Pods can be replaced and change IPs during rollouts; a Service provides a **logical access point** to a matching set of backends. However, how a Service is represented and reached changes depending on `type` and `clusterIP`.

### 2.1. Objects to Keep Separate

| Object | Answers Which Question | Cannot Prove on Its Own |
|---|---|---|
| **Pod IP:container port** | Which address is the actual backend at, and which port does the app listen on? | Service DNS, VIP, or LB works |
| **Service `port`** | Which port does the client connect to on the Service? | Container uses this exact port |
| **`targetPort`** | Which backend port will the dataplane/endpoint forward to? | A process has a listening socket on that IP:port |
| **ClusterIP** | Internal VIP for ClusterIP/NodePort/LB when allocated | VIP is routable from the Internet |
| **EndpointSlice** | Endpoint IPs/ports/readiness conditions attached to the Service | Host/network policy permits traffic to the Pod |
| **NodePort** | Port on the node configured to receive traffic | Every node IP is reachable by every client |
| **LoadBalancer ingress** | Address/hostname published by LB infrastructure | Cloud firewall, LB health, and backends are healthy |
| **Service DNS** | Whether the name resolves to a VIP or endpoints | TCP/TLS/HTTP will complete |
| **CNI/dataplane** | Routes or executes Service traffic and Pod-to-Pod networking | Application returns valid business HTTP responses |

### 2.2. Example Typical Paths

```text
             In-Pod Client                               External Client
                  |                                             |
     DNS api.demo.svc.cluster.local                     DNS api.example.test
                  |                                             |
         ClusterIP or endpoint IP                       LB VIP or node IP
                  |                                             |
            Service dataplane                        External LB / NodePort
                  |                                             |
                  +--------- Service selection/forwarding ------+
                                         |
                             EndpointSlice ready Pod
                                         |
                              Pod 10.244.2.17:8080
                                         |
                                App TCP/TLS/HTTP
```

This diagram shows the **typical model**, not a mandatory pipeline for every CNI or LB: Headless DNS can point clients **directly to Pod IPs**, dataplanes use iptables/IPVS/eBPF depending on the cluster, and a LoadBalancer may forward directly to Pods or via nodes depending on the controller. When investigating, identify the **actual deployment** rather than treating a generic diagram as sole proof.

### 2.3. Why "Service Unreachable" Must State the Source

- **Inside the same Pod:** `localhost:8080` tests that Pod's own socket, not the Service VIP or DNS.
- **Pod in the same namespace:** `http://api:80` can rely on internal search domains.
- **Pod in another namespace:** `http://api.demo.svc.cluster.local:80` tests the explicit Service name.
- **Node:** calling ClusterIP may be supported by the dataplane, yet node conditions, CNI, and routing differ from a Pod source.
- **Machine outside the cluster:** normally has no route to ClusterIP/Pod IP ranges; requires NodePort/LB/Gateway/Ingress or an organization-defined access path.
- **IPv6-only client:** requires checking DNS A/AAAA, address family, routing, VIP, and dual-stack Service/endpoints.

Write "from source C1, TCP to `10.96.42.10:80` times out" instead of "Kubernetes Service is broken" if you do not yet know **where C1 sits** and whether it is expected to route to ClusterIP.

## 3. Four Access Models: Quick Comparison Before Testing

| Model | Client Typically Connects To | Backend Selection/Forwarding | Default Scope to Understand |
|---|---|---|---|
| **ClusterIP** | Service DNS → ClusterIP:`port` | Service dataplane → EndpointSlice Pod IP:`targetPort` | Internal to cluster/networks designed to route to the VIP |
| **Headless** (`clusterIP: None`) | Service DNS → one/many endpoint IP:`targetPort`/appropriate port | Client chooses endpoint; **no default Service VIP** | Depends on direct routing to endpoint IPs and client logic |
| **NodePort** | `NodeIP:nodePort`, normally also has ClusterIP | Node dataplane → backend (subject to external policy) | Via node IPs that the source has routes and firewall access to |
| **LoadBalancer** | `LB-IP/hostname:port`; normally backed by NodePort/ClusterIP | LB/controller/cloud → node or Pod → backend | Sources allowed per LB visibility and security rules |

**Important:** `NodePort` and `LoadBalancer` are **Service types**, whereas Headless is the attribute `clusterIP: None`. A headless Service has no VIP for `kube-proxy` to balance in the usual way; do not assume all Headless variants behave like ClusterIP access paths. `ExternalName` is a distinct type—primarily a DNS alias—outside these four cases.

### 3.1. A URL Can Be Syntactically Valid Yet Target the Wrong Layer

```text
Inside a Pod:
  http://api.demo.svc.cluster.local:80      # Service port
  http://10.244.2.17:8080                   # Pod IP + app targetPort

Outside the cluster:
  http://198.51.100.20:30080                # Node IP + NodePort
  http://203.0.113.50:80                    # LB IP + Service port

Common mismatched expectations:
  http://203.0.113.50:30080                 # LB IP + nodePort (barring special design)
  http://198.51.100.20:8080                 # NodeIP + Pod targetPort (not published automatically)
  http://10.96.42.10:80 from Internet       # ClusterIP is not publicly routed by default
```

These are common port examples, not IPs/ports of any specific cluster. Fetch the real mapping from `kubectl get svc` and backend status before running tests.

## 4. ClusterIP: Internal VIP with Dataplane-Selected Backends

### 4.1. Illustrative Configuration

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

When the Service is created validly, the cluster control plane normally allocates a **ClusterIP** from the Service CIDR (e.g., `10.96.42.10`). An in-cluster client calls `api.demo.svc.cluster.local:80`, DNS returns the VIP, and the dataplane routes to a backend endpoint such as `10.244.2.17:8080`. `port: 80` does not force the container application to listen on 80; **`targetPort: 8080` is the backend port**.

### 4.2. Step-by-Step Verification

1. Does Service `api` have `type: ClusterIP`, a VIP, and `port: 80`?
2. Does DNS for the Service name return the right VIP for its namespace/cluster domain?
3. Does the EndpointSlice hold matching addresses and app port, and which endpoints are Ready?
4. Are packets from the client Pod to the VIP processed/forwarded by the Service dataplane to the backend?
5. Does the backend Pod have a socket listening on IP:8080 and accept traffic from the client/proxy?
6. If TCP completes yet HTTP returns 503/404, inspect the proxy/backend app rather than blaming the VIP.

**ClusterIP is normally not designed for direct calls from Internet clients.** If an external client cannot route to `10.96.42.10`, that may be **by design**. Never alter a firewall to "allow all sources into the Service CIDR" just to prove ClusterIP works from WAN.

### 4.3. Short Service Names Depend on Namespace/Search Path

From a Pod in namespace `demo`, short name `api` is tried by the resolver under `demo.svc.cluster.local`. From a Pod in namespace `tools`, `api` is searched in `tools` first; if the cluster domain differs from `cluster.local`, the FQDN changes too. When debugging, compare **explicit FQDNs** and DNS responses rather than assuming short names are global.

## 5. Headless Service: DNS Returns Endpoints, Not a Service VIP

### 5.1. Illustrative Configuration

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-headless
  namespace: demo
spec:
  clusterIP: None
  selector:
    app: api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
```

`clusterIP: None` requests **no Service VIP allocation**. For a Headless Service with a selector and eligible endpoints, DNS normally returns **one or more Pod endpoint IPs (A/AAAA)** rather than a single ClusterIP. Clients connect **directly to Pod IP:port**; success depends on routing, NetworkPolicy, readiness, endpoint lifecycle, and client address selection.

### 5.2. What Changes Without a Service VIP?

```text
ClusterIP:
  DNS api -> 10.96.42.10
  client -> VIP:80 -> dataplane -> Pod IP:8080

Headless:
  DNS api-headless -> [10.244.2.17, 10.244.3.21, ...]
  client -> Pod IP:8080 (client picks address)
  NO default headless VIP for kube-proxy to forward
```

With headless, `kube-proxy` has no ClusterIP for that Service to forward via the VIP model; therefore, you cannot diagnose it by looking for a DNAT rule for `clusterIP: None`. Inspect **DNS records**, EndpointSlices, client address selection, and direct Pod reachability. If a client lacks fallback on a bad endpoint or caches DNS too long, it can fail even while other endpoints are healthy.

### 5.3. StatefulSet and Headless DNS

Headless Services are commonly used as the governing service for a StatefulSet to provide stable ordinal Pod names such as `db-0.db-headless.demo.svc.cluster.local`. While the name is stable, **the Pod IP can still change** on recreation. DNS records for ready endpoints follow readiness and settings like `publishNotReadyAddresses`; some StatefulSet workloads need peer discovery before readiness to form a cluster and configure `publishNotReadyAddresses` intentionally. **Do not turn this flag on by yourself** to "fix empty DNS," as it can direct clients to unready Pods.

### 5.4. Selectorless Headless Service

A **selectorless** Headless Service may rely on operator/controller-managed EndpointSlices; the control plane cannot infer Pod selectors/EndpointSlices if no selector is specified. When DNS returns empty answers, check **whether a valid endpoint source exists**, the Service link label, `addressType`, ports, and endpoint conditions. Do not manually create production Endpoints/EndpointSlices without an owner.

## 6. NodePort: Connecting to a Node's IP and Allocated Port

### 6.1. Configuration and the Two Different Ports

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-node
  namespace: demo
spec:
  type: NodePort
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 30080
      protocol: TCP
```

Typical path:

```text
Client outside -> Node 198.51.100.20:30080
                   |
                node Service dataplane
                   |
                Pod 10.244.2.17:8080
```

`nodePort` must fall within the cluster's configured range (default is typically `30000–32767`, configurable). `port: 80` is the Service port for ClusterIP; `targetPort: 8080` is the backend; `nodePort: 30080` is the port clients pair with **NodeIP**. Do not read `80:30080/TCP` in `kubectl get svc` and try `NodeIP:80` or `NodeIP:8080`.

### 6.2. "NodePort on Every Node" Is Conditional

NodePort is normally configured to accept traffic on appropriate node addresses, even when the backend sits on another node, **provided** dataplane, routing, and `externalTrafficPolicy` permit it. In practice, it can be constrained by:

- **NodePort address selection** or `nodePortAddresses` settings in `kube-proxy` or the replacement dataplane.
- **Node firewalls/security groups/ACLs** differing across nodes or subnets.
- **`externalTrafficPolicy: Local`**: a node without an eligible local endpoint may **not** forward to a Pod on another node.
- CNI eBPF/implementation details, how `kube-proxy` is replaced, node routing, and source IP handling.
- A node lacking an externally routable IP; clients cannot reach it even if the NodePort exists.

Therefore, never conclude "the Service is broken" just because testing one node is disallowed or lacks a local endpoint. Record **NodeIP, client source, `nodePort`, protocol, and endpoint placement** for every test.

### 6.3. `ss LISTEN` on a Node May Not Show the NodePort

Many NodePort implementations operate via a **kernel dataplane** such as iptables/IPVS/eBPF without requiring a user-space process listening on `NodeIP:nodePort`. Thus, **`ss -lntp` on a node not showing `:30080` does not prove NodePort is unconfigured**. Inspect the Service spec, dataplane, and actual packet path; CNI-specific tools may provide dedicated counters/logs.

## 7. LoadBalancer: Address Provisioned by the Infrastructure Layer

### 7.1. Configuration and Status

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-public
  namespace: demo
spec:
  type: LoadBalancer
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Type `LoadBalancer` requires a matching Kubernetes/cloud/controller integration to allocate or attach a frontend address. Once provisioned, `status.loadBalancer.ingress` may contain an **IP** or **hostname**, e.g., `203.0.113.50`. External clients call **`LB IP/hostname:Service port 80`**, not `LB IP:nodePort` by default.

A LoadBalancer Service normally also gets a ClusterIP and may get nodePorts. However, some setups/implementations allow `allocateLoadBalancerNodePorts: false` when the LB **routes directly to Pods** or uses a distinct mechanism; do not assume every LoadBalancer must traverse NodePort.

### 7.2. Path Depends on Infrastructure

```text
          External client
                |
       LB public/private VIP:80
                |
      Cloud LB / on-prem LB controller
             /            \
   NodeIP:nodePort      PodIP:targetPort
     (one pattern)       (another pattern)
          \              /
            Ready endpoint
                |
          TCP/TLS/HTTP app
```

Determine the **LB controller, public/private exposure, health checks, target registration, and security policy**, rather than guessing from `type: LoadBalancer`. Some LBs operate strictly inside a VPC despite having an ingress address; others require cloud-specific annotations, on-prem L2/BGP VIPs, or valid node routes.

### 7.3. Why `EXTERNAL-IP: <pending>` Is Not Necessarily a Pod Error

`<pending>` usually means **no LB address has been written to the Service status yet**. The cluster may lack an LB controller, the controller has not allocated an IP, quota/permissions are missing, the address pool is exhausted, or annotations/class mismatch. Diagnose via authorized Events, status, and controller logs—**do not change Pod `targetPort`** just because no VIP was allocated.

If an LB has an IP yet client TCP times out, trace **client→VIP**, LB listener/firewall, target health, and the route to node/Pod. If LB TCP connects yet returns HTTP 502/503, inspect proxy/LB/backend logs; do not say "the VIP doesn't exist" when an HTTP responder already answered.

## 8. Internal DNS: ClusterIP and Headless Answer Differently

### 8.1. Common Names to Check

In a cluster with example domain `cluster.local`, Kubernetes DNS may resolve:

```text
api.demo.svc.cluster.local       -> A 10.96.42.10 (ClusterIP IPv4)
api-headless.demo.svc.cluster.local
                                -> A 10.244.2.17, 10.244.3.21 (Pod IPs)
api                           -> search suffix of the Pod's current namespace
api.demo                       -> may expand to svc.cluster.local
```

Do not assume every cluster uses `cluster.local` or identical DNS policies: read `/etc/resolv.conf` inside the Pod and authorized cluster DNS configs. `ndots`/search domains can trigger multiple queries for shortened hostnames; a wrong namespace can accidentally resolve a different Service or fail to resolve.

### 8.2. A, AAAA, and SRV Have Different Meanings

| Query | ClusterIP Service | Headless Service |
|---|---|---|
| **A/AAAA** | Normally the Service IP of that family | Normally matching endpoint IPs, no VIP |
| **SRV** for named port | Describes port and Service target name per DNS convention | May return endpoint/Pod target names for the named port |
| **No ready backends** | VIP record may still exist depending on DNS config | Eligible endpoint addresses may be omitted |
| **Client cache** | Normally holds stable VIP across Pod changes | May cache stale Pod IPs when EndpointSlices/Pods change |

With Headless, DNS records can change rapidly during rollouts or readiness shifts; apps need appropriate retry, re-resolution, and fallback logic. A previously successful DNS answer does not prove that endpoint IP is still valid at TCP connect time. For StatefulSet peer discovery, `publishNotReadyAddresses` may be used intentionally so DNS publishes addresses before readiness: **DNS returning an IP does not equal TCP readiness**.

### 8.3. DNS Errors Differ from Service Dataplane Errors

- `NXDOMAIN`, `SERVFAIL`, or DNS resolver timeout: inspect CoreDNS, DNS policy, search path, and network reachability to DNS—do not call it a NodePort failure.
- FQDN returns the **right ClusterIP** yet connections time out: DNS is likely fine; shift to EndpointSlices, dataplane, NetworkPolicy, and Pod listener.
- Headless FQDN returns a Pod IP yet TCP is refused: the client bypassed VIPs; check `Pod IP:port`, readiness/app bind, `hostNetwork`, and policy.
- DNS resolver returns an IPv6 address yet the client lacks an IPv6 route: distinguish **DNS returning an IP** from the **actual IP path**.

To compare, test both the **FQDN** and the **verified destination IP** from the same authorized Pod/client. Do not dismiss DNS from the investigation if endpoints could change mid-test.

## 9. Three Port Kinds: `port`, `targetPort`, and `nodePort`

### 9.1. Decoding YAML Accurately

```yaml
spec:
  type: NodePort
  selector:
    app: api
  ports:
    - name: web
      protocol: TCP
      port: 80
      targetPort: http
      nodePort: 30080
```

| Field | Meaning | Check |
|---|---|---|
| `port: 80` | Client uses Service VIP/LB on TCP/80 | `curl service:80` or `LB:80` |
| `targetPort: http` | Backend port looked up by **container port name `http`** on selected Pods | `kubectl get pod -o yaml` and EndpointSlice resolved ports |
| `nodePort: 30080` | Client connects to `NodeIP:30080` for NodePort Service | Check per-node reachability/firewall/policy |
| `protocol: TCP` | Mapping applies to TCP, not UDP by default | Test UDP Services/paths separately |
| `name: web` | Service port name used for multi-port/SRV | Need not match `targetPort` name |

If `targetPort` is numeric like 8080, match against the app socket. If `targetPort` is a string like `http`, Kubernetes must locate the matching named container port in the Pod template to build the endpoint port. Wrong names, missing container ports, mismatched names across rollouts, or selector mismatches can leave EndpointSlice ports wrong or unusable; **read EndpointSlice ports** instead of looking only at Service YAML.

### 9.2. `containerPort` Does Not Open a Socket

`containerPort: 8080` in the Pod spec is metadata supporting named ports/declarations; it **does not start a process or force the app to listen**. An app can bind `127.0.0.1:8080` inside the Pod network namespace while Service forwarding targets `Pod IP:8080`. Just like a standalone container, a loopback-only listener lets the Pod call `localhost` on itself while Service calls to Pod IP are refused.

### 9.3. Protocol and Application Layer Must Match

A TCP/80 Service can forward to a container's TCP/8080 HTTP socket. If the app actually speaks TLS on 8443 while the Service sends plaintext HTTP to 8080 (or vice versa), TCP may hit another process or TLS reports `wrong version number`. `protocol: UDP` on a Service does not open TCP on that port. For gRPC/HTTP2 or QUIC/HTTP3, verify **TCP vs. UDP**, TLS terminator, SNI, ALPN, and ports at every hop.

In multi-port Services, a **port name** identifies the intended protocol but is not proof the app serves that protocol. Naming a port `https` in YAML does not turn on TLS inside the container.

## 10. Selector, EndpointSlice, and Readiness: Do Real Backends Exist?

### 10.1. Chain from Selector to Endpoint

```text
Service selector:
  app=api
      |
      v
Pods in namespace demo with matching labels
      |
      v
EndpointSlice controller / operator
  addresses: [10.244.2.17, ...]
  ports: [8080/TCP]
  conditions: ready, serving, terminating
      |
      v
Service dataplane or headless DNS
```

A standard selector-based Service has its EndpointSlices managed by the controller. Missing matching Pods, unmet readiness, or unpublished endpoints can leave the Service with **zero usable backends**. EndpointSlice is the preferred source in modern debugging, as legacy `Endpoints` has limits and is superseded; an empty list on the client side can also reflect RBAC or wrong namespace—always verify.

### 10.2. Conditions Involve More Than One Flag

| Condition | Practical Meaning | Warning |
|---|---|---|
| `ready` | Endpoint is considered ready for normal backend selection | Can be affected by `publishNotReadyAddresses` |
| `serving` | Endpoint can currently serve even while terminating | Useful when analyzing graceful draining |
| `terminating` | Endpoint/Pod is ending its lifecycle | Do not assume new traffic should always be sent here |
| `nodeName`/`zone` | Endpoint placement in the cluster | Used for Local policy and topology |
| `addressType` IPv4/IPv6 | Address family of endpoints in the Slice | Do not mix families during dual-stack debugging |

In the standard model, `ready` reflects whether an endpoint can be chosen for normal traffic; terminating endpoints are normally excluded from new traffic, though dataplanes/controllers may handle draining and the "all local endpoints terminating" edge case per policy. `publishNotReadyAddresses` can also make readiness behave counterintuitively; therefore **inspect both conditions and Pod lifecycle**, never concluding from a single flag in isolation.

### 10.3. Multiple EndpointSlices Can Exist, Not Just One

EndpointSlices are sharded by endpoint count, port, address family, and controller; one Service can own multiple EndpointSlices. Never read only the first Slice and assume only one Pod exists. The Service association label is normally `kubernetes.io/service-name=api` in the same namespace. Besides selector-based Services, **operator/manually managed** EndpointSlices also exist—verify ownership and validity.

### 10.4. Pod Ready ≠ App TCP on targetPort Works 100%

A readiness probe may target a different port/path than user traffic, a sidecar may answer health checks for the app, or the probe passed moments earlier before the app overloaded. A Ready Pod does not prove business TLS/HTTP works from all sources; readiness is **one signal**. Conversely, an unready Pod might still accept TCP while excluded by the Service. Diagnosis requires cross-checking **Pod listener + readiness + EndpointSlice ports + actual TCP**.

## 11. `externalTrafficPolicy` and `internalTrafficPolicy`: Which Path Picks Which Pod?

### 11.1. ExternalTrafficPolicy Cluster

For NodePort/LoadBalancer Services, `externalTrafficPolicy: Cluster` allows the dataplane to select backends on other nodes in the cluster (per implementation), typically maximizing availability across nodes while potentially **altering/masking client source IP** via SNAT/forwarding. Do not assume every implementation always SNATs; LBs or CNIs can behave differently.

```text
External client -> Node A:30080 -> Service dataplane
                              -> Pod on Node B:8080
                              -> response through configured path
```

If Node A has no local endpoint, it **can** still serve traffic when Node B has an endpoint and dataplane/routing/firewall work. If all endpoints are unready, every node can fail.

### 11.2. ExternalTrafficPolicy Local

`externalTrafficPolicy: Local` requires external traffic arriving at a node to be handled by **local endpoints**, without proxying to another node. When a node **has no eligible local endpoint**, NodePort connections to that node can fail/drop even when ready endpoints exist on other nodes.

```text
Node A: Pod api-1 Ready, Local endpoint available
  Client -> Node A:30080 -> api-1 -> OK

Node B: no local api endpoint
  Client -> Node B:30080 -> cannot forward to Node A under Local -> FAIL
```

Local policy normally helps **preserve original source IP** to the backend when LB and dataplane do not SNAT, though it is not guaranteed if an upstream LB/proxy rewrites source IP itself. Verify node endpoint placement, Service policy, NodePort packet traces, and backend peer IP logs.

### 11.3. LoadBalancer healthCheckNodePort with Local

For LoadBalancers supporting `externalTrafficPolicy: Local`, Kubernetes can allocate a `healthCheckNodePort` so the LB/controller detects which nodes have healthy local backends. If an LB continues sending requests to a node **lacking local endpoints**, proportional failures can occur, especially during rollouts or scale-down. Inspect controller/LB target health, Pod placement across nodes, and Service events; do not tamper with readiness or force Pods onto every node just to make health checks green if the architecture does not intend it.

### 11.4. InternalTrafficPolicy Local

`internalTrafficPolicy: Local` restricts **internal ClusterIP traffic** to local backends on the same node. If a client Pod on Node B has no local endpoint, Service calls from B can have **zero backends** even while a Ready Pod runs on Node A. This does not mean CoreDNS failed or a network partition occurred. Inspect the source Pod's node, Service internal policy, EndpointSlice `nodeName`, and application requirements.

### 11.5. Session Affinity and Topology Hints

`sessionAffinity: ClientIP` or topology hints can influence endpoint selection and distribution depending on the cluster/dataplane. One failing Pod can cause **only a subset of clients** to fail consistently if affinity pins them to that backend. Record client IP and selected endpoint, and never assume traffic is evenly split. Topology hints are **serving hints**, not hard constraints like Local external/internal policies.

## 12. IPv4, IPv6, and Dual-Stack Services

### 12.1. Service Family and Endpoints Must Match

Kubernetes supports fields such as `ipFamilyPolicy`, `ipFamilies`, and `clusterIPs` on clusters configured for them:

```yaml
spec:
  ipFamilyPolicy: PreferDualStack
  ipFamilies:
    - IPv4
    - IPv6
  # clusterIPs will be allocated per cluster configuration if valid
```

`SingleStack`, `PreferDualStack`, and `RequireDualStack` have distinct semantics; **do not apply example configs on a cluster without dual-stack support**. A Service with an IPv4 ClusterIP does not automatically get an IPv6 VIP. Headless DNS can return A/AAAA records for matching-family endpoints, whereas IPv4 and IPv6 NodePort/LB require per-family node addresses, forwarding, LB VIPs, firewalls, and Pod IP families.

### 12.2. Examples of Family-Split Failures

- An IPv6-only client resolves an A record for an IPv4 ClusterIP without NAT64/dual-stack routing → fails before reaching the Pod.
- LoadBalancer has a working IPv4 ingress yet no IPv6 frontend allocated/published → `curl -6` fails while `curl -4` succeeds.
- Dual-stack Service returns both A and AAAA, yet the IPv6 EndpointSlice is empty or Pods lack IPv6 IPs → per-family backend selection differs.
- Dual-stack ClusterIP works from Pods while NodePort is reachable only on a subset of node IPv6 addresses → check `nodePort` address selection and per-family firewalls.

**Do not use a successful `curl -4` to conclude IPv6 works.** With HTTPS, keep FQDN/SNI and certificate validation intact when forcing address family or IP—never disable verification just to test.

## 13. Service Dataplane: kube-proxy, IPVS, iptables, nftables, or eBPF

Service VIPs and NodePorts are processed by the **cluster's dataplane implementation**, which varies across Kubernetes versions and CNIs:

- **kube-proxy `iptables`**: installs NAT/filter rules with no user-space listener on VIP/NodePort.
- **kube-proxy `IPVS`**: uses kernel IPVS virtual services and backend destinations.
- **kube-proxy `nftables`** or other implementations: use distinct rule structures depending on the environment.
- **CNI/eBPF service replacement**: service load balancing runs in an eBPF dataplane, with `kube-proxy` disabled or partially scoped.
- **External Proxy/LB outside Kubernetes**: source→NodePort or direct-to-Pod passes through external health/security appliances.

**Do not treat `iptables -t nat -L` as the source of truth on every cluster.** Rules seen on one node may not reflect every node, and `hostNetwork` containers, NAT64, hairpin, overlays, DSR, or policy routing can alter return paths. Identify the actual component, record node/CNI mode, and use authorized read-only commands.

### 13.1. Kubernetes NetworkPolicy and CNI

`NetworkPolicy` selects Pods, ingress/egress peers, and ports and can restrict reachability to `Pod IP:targetPort`; enforcement depends on CNI policy support. A client Pod succeeding on DNS yet timing out on backend TCP can reflect egress/ingress policy or the dataplane. **NetworkPolicy normally applies to Pod traffic**, while host/network-namespace/LB traffic has implementation exceptions. Never assume namespace A's policy automatically allows namespace B just because Service DNS resolves.

### 13.2. Why Traceroute to a VIP Is Rarely Useful

ClusterIP is a **virtual VIP** handled by the dataplane, not necessarily an interface-bound IP, and may not respond to ICMP Echo. `ping 10.96.42.10` failing does not prove TCP to the Service port is broken. Use **TCP/HTTP probes on the exact Service port** to evaluate the service and inspect dataplane counters/captures when needed.

## 14. Choosing the Access Path to Test: Source × Destination Matrix

| Source / Destination Address | ClusterIP:80 | Headless PodIP:8080 | NodeIP:30080 | LB VIP:80 |
|---|---|---|---|---|
| Pod in namespace `demo` | Usually works if policy/route OK | Works if DNS/endpoint/route OK | May work, not primary test; depends on node route/ACL | Depends on hairpin/external LB design |
| Pod in another namespace | Depends on DNS/policy, usually works with FQDN | Depends on endpoint route/NetworkPolicy | Depends on node routing, not normally tested | Depends on NAT/hairpin/cloud |
| Node inside cluster | May depend on dataplane implementation | Pod IP usually routable from node | `NodeIP:nodePort` per policy | Depends on load balancer/hairpin |
| Machine on external LAN/VPN | Not by default | Pod CIDR not routed by default | When `NodeIP`/port open and routed | When LB is advertised to that network |
| Internet client | Not by default | Not by default | Only if node IP/port public and protected | When LB is public and firewall/LB policy allows |

**There is no "always succeeds" across every row.** The matrix shows **paths that can be valid when design permits**, not a recommendation to expose NodePort to the Internet. Before marking a test FAIL, confirm **the test path is actually supposed to work**.

## 15. Gathering Evidence with `kubectl`: Read Before Modifying

### 15.1. Confirm Cluster, Namespace, and Service

```bash
# READ-ONLY: verify context and relevant namespaces/services
kubectl config current-context
kubectl -n demo get service
kubectl -n demo get service api -o wide
kubectl -n demo describe service api
```

`kubectl config current-context` on a laptop might point to a production cluster; always verify permissions, namespace, and window before probing or debugging. `describe service` usefully prints type, ClusterIP, port, `targetPort`, `nodePort`, `selector`, external traffic policy, LoadBalancer ingress, and events, though **displayed fields vary by version**. Do not conclude from a single `Endpoints: <none>` line without checking EndpointSlices, selectors, and read permissions.

### 15.2. EndpointSlices, Pods, Labels, and Node Placement

```bash
# Assuming Service selector app=api; adjust selector to the real Service
kubectl -n demo get pods -l app=api -o wide
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=api -o wide

# Inspect conditions, ports/targetRef/nodeName as permitted
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=api -o yaml

# Read-only: inspect specific Pod status and warnings/events
kubectl -n demo describe pod api-7c9b89d4c7-abc12
kubectl -n demo get events --sort-by=.lastTimestamp
```

Pod names above are examples. `get endpointslices -o wide` is a summary; to analyze `ready`/`serving`/`terminating` and named ports, inspect the **actual Slices and `endpoints`/`ports` fields**. A Service can have multiple EndpointSlices, so do not stop after seeing one empty Slice. `kubectl get endpoints` is the legacy API; for large endpoint counts and modern clusters, prefer EndpointSlice.

If `kubectl` returns `Forbidden`, that is the **investigator's RBAC limit**, not proof the Service lacks endpoints. Do not alter RBAC or grant `cluster-admin` just to debug a ticket; ask an authorized owner to verify missing fields.

### 15.3. Target Specific Service Fields Instead of Dumping All YAML

```bash
kubectl -n demo get svc api \
  -o jsonpath='{.spec.type}{"\n"}{.spec.clusterIP}{"\n"}{.spec.ports}{"\n"}{.spec.externalTrafficPolicy}{"\n"}'

kubectl -n demo get svc api \
  -o jsonpath='{.spec.selector}{"\n"}{.spec.internalTrafficPolicy}{"\n"}{.status.loadBalancer.ingress}{"\n"}'

kubectl -n demo get pods -l app=api \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IP:.status.podIP,READY:.status.containerStatuses[*].ready'
```

Shell examples use POSIX quoting; PowerShell/cmd may require different quoting/escaping. Missing policy fields can reflect type, defaults, or Kubernetes version; **do not assume an empty printed field means arbitrary traffic policy**. Verify effective Kubernetes API defaults and the actual dataplane rather than inferring from print output.

### 15.4. Correlate Rollout History

```bash
kubectl -n demo get deployment -l app=api
kubectl -n demo get pods -l app=api -o wide
kubectl -n demo describe deployment api
```

During a rollout, Pods can be `Terminating` or `NotReady`, EndpointSlice updates may not align to the exact millisecond of a TCP connect, and DNS caches persist briefly. Record **timestamps and resource generation/revision** for tests; do not draw conclusions from a snapshot taken after the failure passed. Never run `kubectl rollout restart` to erase an unanalyzed symptom.

## 16. Testing from a Pod: Separating DNS, ClusterIP, and Pod IP

### 16.1. Pick an Authorized Source Pod

If an existing utility Pod `toolbox` in namespace `demo` has `getent`/`nslookup`/`curl`, you can test:

```bash
# Does not create resources; runs lightweight read/probe commands inside an authorized Pod
kubectl -n demo exec toolbox -- cat /etc/resolv.conf
kubectl -n demo exec toolbox -- nslookup api.demo.svc.cluster.local

# Probe Service VIP on the exact Service port
kubectl -n demo exec toolbox -- \
  curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://api.demo.svc.cluster.local:80/health

# Probe directly to a Pod IP verified from EndpointSlice
kubectl -n demo exec toolbox -- \
  curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://10.244.2.17:8080/health
```

This tests **an existing utility Pod**, without assuming every image ships `bash`/`curl`/`nslookup`. In distroless containers, `kubectl exec -- sh` fails simply because no shell exists; that is **not a Service error**. Launching an ephemeral debug container or new test Pod **mutates the cluster** and requires separate authorization/approval—never spin one up automatically in production.

### 16.2. How to Read the Three Outcomes

| DNS | Service VIP TCP | Pod IP TCP | What to Check |
|---|---|---|---|
| FAIL | Cannot test by name | Pod IP OK | CoreDNS, `resolv.conf`, search path, DNS egress |
| OK | FAIL | Pod IP OK | Service dataplane, policy, Service `port`/`targetPort`, selected endpoint |
| OK | FAIL | Pod IP FAIL | App listener, readiness, CNI Pod routing, NetworkPolicy, port |
| OK | OK | Specific backend Pod IP FAIL | Service may be picking **another backend**; inspect the failing endpoint |
| Headless DNS returns Pod IPs | No ClusterIP to test | One Pod fails, another OK | Client DNS selection, endpoint health, stale cache |
| OK | TCP OK, HTTP 503 | Pod IP HTTP 200 | Proxy/Service backend selection, request path, target Pod differences |

A multi-Pod Service can pick a healthy backend so `curl Service VIP` passes while **another Pod IP is broken**. To verify all backends, build a matrix across authorized endpoints and check app logs/requests rather than sending thousands of requests to "hit every Pod" in production.

### 16.3. Check the Listener Inside the Real Pod

```bash
# Only when app Pod has ss and exec is permitted
kubectl -n demo exec api-7c9b89d4c7-abc12 -- ss -lntp

# If Pod has multiple containers, specify -c <container-name>
kubectl -n demo logs api-7c9b89d4c7-abc12 \
  --container api --tail=80 --timestamps
```

Containers in the **same Pod** share network namespace and IP: `localhost` between sidecar and app is shared. Yet an app binding only `127.0.0.1:8080` inside the Pod still **cannot receive** Service-forwarded traffic arriving at **`PodIP:8080`** from other Pods. If a sidecar proxy forwards traffic, the diagram gains another hop; verify exact ports and processes.

## 17. Testing from Nodes and External Clients

### 17.1. NodePort Must Test the Exact `NodeIP:nodePort`

```bash
# READ-ONLY: node addresses/status/placement as authorized
kubectl get nodes -o wide
kubectl -n demo get svc api-node -o wide
kubectl -n demo get pods -l app=api -o wide

# Only from a client/lab host authorized to reach this NodePort
curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://198.51.100.20:30080/health
```

If NodePort on Node A succeeds while Node B fails, compare `externalTrafficPolicy`, endpoint node placement, bound `NodeIP` addresses, per-node firewalls/security groups, and client routing. Analyze only **real `NodeIP`s** on authorized interfaces; internal/private node IPs may not be routable from the Internet.

### 17.2. LoadBalancer Must Test the Real Frontend and Destination

```bash
kubectl -n demo get svc api-public -o wide
kubectl -n demo describe svc api-public

# From an authorized network client; only once LB IP exists and is routed
curl --noproxy '*' -v --connect-timeout 3 --max-time 10 \
  http://203.0.113.50:80/health
```

If the LB provides a hostname instead of an IP, use that hostname and the corresponding DNS view. With HTTPS behind LB termination, test FQDN/SNI/cert and listener 443 per actual config; **do not swap `http://` for `https://` and call it the same test**. Calling a public LB VIP back from an in-cluster Pod can hit hairpin/SNAT restrictions; **testing through the LB internally** does not replace a real external client.

### 17.3. Distinguish Destination Rules from Source Rules

An **internal** LB may allow VPC/VPN connections while timing out from the Internet: that can be intended configuration. NodePort may only be open from the LB subnet, disallowing direct admin access to NodeIP; failing from an out-of-subnet admin workstation does not prove `kube-proxy` is broken. Always record source IP, routing zone, security group, allowlist, and intended exposure before classifying PASS/FAIL.

## 18. Layer-by-Layer Error Analysis: DNS → IP → TCP → TLS → HTTP

| Client Symptom | Likely First Failing Layer | Next Check |
|---|---|---|
| `Could not resolve host`, `NXDOMAIN` | DNS/search suffix/CoreDNS | Query FQDN, `/etc/resolv.conf`, CoreDNS reachability |
| `No route to host` or ICMP unreachable | IP routing/CNI/policy | Source route, address family, network policy, node route |
| Repeated TCP SYN with no reply | Routing/firewall/NetworkPolicy/dataplane/return path | Capture at client, node, and backend |
| TCP RST/`Connection refused` | No listener on IP:port or active REJECT | Pod socket, `targetPort`, RST origin |
| Service VIP TCP timeout while PodIP OK | Service dataplane, ports/policy, backend selection | EndpointSlice, `kube-proxy`/eBPF status, counters |
| NodePort Node A OK, Node B fails | Local external policy, NodeIP firewall/route | Endpoint placement, NodePort selection |
| LB ingress pending | LB provisioning/controller/cloud | Service events, address pool/quota/class |
| LB VIP connects yet HTTP 502/503 | LB/proxy/backend health or app | Target health, proxy logs, Pod request logs |
| TCP OK, TLS handshake errors | TLS SNI/ALPN/cert/termination | SNI, cert SAN, TLS version, endpoint |
| HTTP 401/403/404 | App/auth/Host/route | HTTP path, headers, policy, request ID |
| HTTP 200 health yet business 5xx | Application/backend dependency | Tracing, logs, per-Pod health, database |

**An HTTP status from an LB/proxy** proves an HTTP responder answered on the test path, not that the request reached the Pod app. A `403` may come from WAF, proxy policy, or auth; check request IDs and access logs to pinpoint the layer. **Do not attribute every timeout to TCP** when DNS/TLS/HTTP already provides layer-specific evidence.

### 18.1. Reading `curl` Timings Is Helpful Within Limits

```bash
# Only against an authorized real endpoint
curl --noproxy '*' -sS -o /dev/null \
  --connect-timeout 3 --max-time 10 \
  -w 'remote=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://api.example.test/health
```

`connect`/`tls`/`ttfb`/`total` are cumulative timings in `curl`'s model, **not four independent intervals to add together**. `remote_ip` can be the **LB/frontend** IP rather than the backend Pod; behind a proxy, it can be the proxy IP. Keep FQDN, TLS verification, and path consistent when comparing Nodes/LBs.

## 19. Packet Capture and Telemetry: Right Point, Right Tuple

### 19.1. Which Hop Needs a Capture?

```text
External client -> LB VIP -> NodePort or Pod IP -> Pod app
        [A]        [B]         [C]             [D]

Pod client -> ClusterIP VIP -> CNI/kube-proxy -> Pod IP
      [A]          [B]              [C]          [D]

Headless client -> DNS Pod IP -> direct Pod IP/port
        [A]           [B]             [C]
```

On TCP timeout, if [A] sends SYN yet [B] sees none, inspect client→LB/host routing. If [B] receives it yet [C] sees none, check LB/backend health and NodePort/dataplane policy. If [D] receives SYN and sends RST, inspect the app socket, `targetPort`, or active REJECT. If [D] sends SYN-ACK yet the client never sees it, inspect reverse NAT, return path, and stateful firewalls.

### 19.2. Linux Node Capture When Authorized

```bash
# Only on an authorized node/scope; verify real interface name
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and port 30080'

# On the verified interface/overlay carrying backend traffic
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 10.244.2.17 and port 8080'
```

At measurement points after NAT/LB, source/destination IPs or ports may already be translated; a filter using only `client IP` may **miss** packets on the Pod side. CNI overlays, DSR, eBPF, VXLAN/Geneve, and `hostNetwork` paths may not traverse `eth0` as expected; never see duplicate frames under `tcpdump -i any` and assume TCP retransmission. Packet captures can expose sensitive data and incur I/O load; restrict scope, duration, and interfaces to what is authorized.

### 19.3. Do Not Guess Components from Tool Names

`iptables`, `ipvsadm`, `nft`, BPF maps/counters, and CNI tools vary across deployments. If `kube-proxy` is absent because the cluster uses an eBPF replacement, you cannot conclude "the Service has no dataplane." Likewise, missing `ss LISTEN :30080` can be completely normal for NodePort kernel forwarding. Obtain **status/counters from the actual component** confirmed by the operator.

### 19.4. Correlate Request IDs Across Proxy/TLS Termination

A LoadBalancer or Gateway can terminate TLS and open a separate TCP connection to the backend. **TCP seq/ack numbers on the two connections do not match**, so correlate via original/translated 5-tuples, trace IDs, timestamps, upstream targets, and request IDs. A frontend HTTP 502 does not prove the Kubernetes Service VIP was reached if the proxy failed on another upstream leg.

## 20. Decision Diagram: Four Service Types, One Hop-by-Hop Process

```mermaid
flowchart TD
    A["Client reports service unreachable"] --> B["Lock source, FQDN/IP, port, cluster/namespace, and time"]
    B --> C{"Service type/clusterIP?"}
    C -->|"ClusterIP"| D["Pod client -> DNS VIP:port -> EndpointSlice -> PodIP:targetPort"]
    C -->|"Headless None"| E["DNS returns endpoint IP -> direct PodIP:port"]
    C -->|"NodePort"| F["Client -> NodeIP:nodePort -> dataplane -> eligible Pod"]
    C -->|"LoadBalancer"| G["Client -> LB VIP:port -> LB health/backend -> node or Pod"]
    D --> H{"DNS and ready endpoints correct?"}
    E --> H
    F --> I{"Node IP/port route and externalTrafficPolicy correct?"}
    G --> J{"LB IP provisioned, listener/target healthy?"}
    H -->|"No"| K["Revise DNS, selector, readiness, port, policy hypotheses"]
    H -->|"Yes"| L["Compare TCP to VIP and PodIP from same client"]
    I -->|"No"| M["Check Local endpoint placement, Node firewall, NodePort backend"]
    I -->|"Yes"| L
    J -->|"No"| N["Check LB controller, address pool, health check, firewall"]
    J -->|"Yes"| L
    L --> O{"TCP SYN/ACK reaches app?"}
    O -->|"No"| P["Capture client, LB/node, Pod; routing/NAT/NetworkPolicy"]
    O -->|"Yes"| Q["Check TLS SNI/cert, HTTP Host/path, proxy upstream"]
    K --> R["Record evidence, certainty level, and owner"]
    M --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Approved change; post-verify four paths and source security"]
```

This diagram guides **measurement selection** rather than replacing cluster architecture. With a Headless Service, there is no ClusterIP VIP to find; with eBPF NodePort, iptables DNAT need not exist; with direct-to-Pod LB, NodePort need not be traversed. When lacking permission to inspect controllers/nodes, document the **limitation** instead of asserting a root cause.

## 21. Case Study A — ClusterIP Has VIP and Valid DNS Yet Zero Endpoints

**Simulated context:** Client Pod in namespace `demo` resolves `api.demo.svc.cluster.local` to `10.96.42.10`, yet TCP/80 times out. `kubectl get svc api` shows `ClusterIP 10.96.42.10 80/TCP`.

### 21.1. Controlled Evidence

```text
Service:
  type: ClusterIP
  clusterIP: 10.96.42.10
  port: 80 -> targetPort: 8080
  selector: app=api

kubectl get pods -n demo -l app=api:
  No resources found

kubectl get pods -n demo -l app=api-v2:
  api-v2-... Ready 1/1, PodIP 10.244.2.17

EndpointSlices with service-name=api:
  No ready endpoints for TCP/8080
```

The Service exists and VIP DNS is accurate, yet **selector `app=api` does not match the new Pods `app=api-v2`**, leaving the dataplane with zero eligible backends. This is an **endpoint selection condition error**, not broken DNS. Client symptoms when a Service lacks endpoints depend on dataplane/CNI and can appear as timeout, ICMP reject, or RST; do not demand a single fixed error code.

### 21.2. Distinguishing Cause and Action

- Check both the Service selector **and** Pod labels in the same namespace, Deployment rollout revision, and readiness.
- Inspect the EndpointSlice link label, ports, and `Ready` conditions—not just `kubectl get pods`.
- If the selector shifted during a rollout/version bump, the owner fixes the **declarative source** under change control; never run `kubectl label pod` in production, as Pod controllers recreate Pods and cause drift.
- After the fix, EndpointSlices hold valid endpoints, and VIP:80, PodIP:8080, and TLS/HTTP business calls succeed from client Pods. Monitor old/new Pods and other sources through the rollout window.

## 22. Case Study B — ClusterIP Has Endpoints Yet `targetPort` Is Wrong

**Simulated context:** API Pod is Ready, EndpointSlice binds Pod IP `10.244.2.17`, and Service TCP/80 forwards to backend TCP/8081. The app actually listens on TCP/8080.

```text
kubectl get svc api:
  10.96.42.10:80 -> targetPort: 8081

EndpointSlice:
  address: 10.244.2.17
  port: 8081/TCP
  ready: true

App in Pod:
  LISTEN 0.0.0.0:8080 (PID=api)
  No LISTEN :8081

Pod direct test:
  curl PodIP:8080 -> HTTP 200
  curl PodIP:8081 -> connection refused

Service test:
  curl ClusterIP:80 -> refused/reset, depending dataplane
```

**Conclusion:** A backend is selected, yet the destination port **does not match any open socket**. This highlights the difference between `port` (client Service port) and `targetPort` (backend port). If `targetPort` is a name like `http`, cross-check container port names and EndpointSlice resolved ports; do not blindly edit numeric ports when multiple containers exist.

**Pitfall:** Pod readiness may probe a separate port and stay Ready even when the user port is wrong; conversely, a sidecar listening on the target port might return HTTP 200 health without being the main app. Verify PID/process, route/path, and exact target.

**Post-verification:** `Service VIP:80` succeeds from another Pod and `PodIP:8080` works; if external NodePort/LB also uses that Service, verify both paths too. Do not alter the app listener to "fit the YAML" if the product standard specifies 8080 and the Service config was wrong.

## 23. Case Study C — Headless DNS Omits Pod IPs While Workload Is Unready

**Simulated context:** StatefulSet `db` uses headless Service `db-headless` with `clusterIP: None`. During a rollout, a client running `nslookup db-headless.demo.svc.cluster.local` receives no A records; the admin thinks the ClusterIP was accidentally deleted.

### 23.1. Relevant Facts

```text
Service db-headless:
  clusterIP: None
  selector: app=db
  port: 5432/TCP

Pods:
  db-0 Running, Ready=False, PodIP 10.244.3.21
  db-1 Running, Ready=False, PodIP 10.244.2.19

EndpointSlices:
  endpoints exist, conditions ready=False
  no currently ready endpoints published to ordinary headless DNS lookup
```

**Having no VIP in Headless mode is by design.** Headless DNS is built around endpoint addresses; by default it may not publish unready Pods. While `publishNotReadyAddresses` can be enabled intentionally by the workload owner for StatefulSet peer discovery, do not treat enabling that flag as a universal safe fix.

### 23.2. Diagnostic Steps

1. Confirm whether `clusterIP: None` is intentional or a misconfiguration against requirements.
2. Verify Pod labels match the Service selector, EndpointSlice addresses/conditions/`nodeName`, and DNS A/AAAA/SRV records.
3. Inspect readiness probes, app startup logs, and volume/database dependencies before touching DNS.
4. If stable peer DNS is required before Pods turn Ready, the StatefulSet owner evaluates `publishNotReadyAddresses`, cluster quorum/bootstrap state, security, and client retry behavior.
5. If DNS returns IPs yet TCP connections still fail, inspect `Pod IP:targetPort` and policies rather than searching for a nonexistent VIP.

**Post-verification:** An authorized client picks a ready Pod IP and reaches the right database endpoint; the client does not cling to stale addresses too long after Pod recreation. Never delete the StatefulSet or Service to "refresh DNS" before checking TTL/cache.

## 24. Case Study D — NodePort Allocated Yet Firewall Blocks External Sources

**Simulated context:** `api-node` has `type: NodePort` and `nodePort: 30080`; an in-cluster Pod calls `ClusterIP:80` for HTTP 200; internal Node A has `NodeIP 198.51.100.20`. An external VPN client times out calling `198.51.100.20:30080`.

### 24.1. Correlating Measurements

```text
Service:
  ClusterIP 10.96.42.10:80 -> 10.244.2.17:8080
  NodePort 30080/TCP
  externalTrafficPolicy: Cluster

Pod source:
  curl 10.96.42.10:80 -> HTTP 200

VPN client:
  SYN -> Node A:30080
  no SYN-ACK after retries

Node A external interface capture:
  SYN from client reaches Node A

Node A host/security policy:
  inbound policy denies TCP/30080 from VPN subnet (matched log)
```

Evidence shows the **client→NodeIP:NodePort** leg is denied by host/network ACLs while internal ClusterIP works. **Do not** change Pod `targetPort`, restart `kube-proxy`, or switch the Service to LoadBalancer when the ACL may be enforcing an intentional policy.

### 24.2. Security and Post-Verification

First confirm **whether the VPN subnet is supposed to access NodePort directly**. In many environments, NodePort is restricted to LB/ingress controllers rather than open to all users. If permitted, the owner updates the exact zone/source/port under change control. Verify `NodeIP/NodePort` from both permitted sources and **unauthorized sources**, plus the healthy ClusterIP/Pod path and TLS/HTTP. Never add `allow 0.0.0.0/0` just to make a timeout go away.

## 25. Case Study E — `externalTrafficPolicy: Local` Causes Only Some Nodes to Serve NodePort

**Simulated context:** Service `api-node` has `NodePort: 30080` and `externalTrafficPolicy: Local`. Both nodes are Ready, while the API Pod is scheduled only on Node A. Clients succeed calling Node A and time out calling Node B.

| Component | Node A | Node B |
|---|---|---|
| Node Ready | True | True |
| Local eligible API endpoint | Has Pod `10.244.2.17` | None |
| `NodeIP:30080` from valid client | HTTP 200 | FAIL |
| ClusterIP from Pod on corresponding node | May be OK | May be OK if internal policy allows remote |
| External traffic policy | Service-wide Local | Service-wide Local |

Failure on Node B **can be accurate under `externalTrafficPolicy: Local`**: the node is prohibited from forwarding external traffic to Pods on other nodes. Switching to `Cluster` enables cross-node forwarding yet alters **client IP preservation and topology**. Do not change it just to make every NodePort return 200 without evaluating source-IP/tracing requirements and LB health.

### 25.1. With a LoadBalancer in Front

If an LB sends traffic to both Node A and Node B without removing Node B from the target pool, clients see proportional errors. Inspect `healthCheckNodePort`/controller-specific checks, target registration, and Pod rollout draining/grace periods. A properly configured LB health check selects only nodes with local eligible endpoints. Scaling Pods from 2 down to 1 alters backend placement and legitimately removes one node from the healthy pool; do not call that "port randomly closes" under Local policy.

### 25.2. Strong Enough Evidence

Observe Service spec `Local`, EndpointSlice `nodeName`/conditions, Node A/B packet traces, and LB target health at matching timestamps. When all align, conclude **Node B does not serve NodePort due to lacking a local endpoint under Local policy**, rather than blaming CNI. Post-verify from eligible nodes, ineligible nodes, and public/private LB endpoints per design.

## 26. Case Study F — LoadBalancer `EXTERNAL-IP: <pending>`

**Simulated context:** Newly created Service `api-public` has `type: LoadBalancer`, ClusterIP works, and Pods are Ready, yet after some time ingress status remains empty or `<pending>`.

```text
kubectl -n demo get svc api-public:
  TYPE LoadBalancer
  CLUSTER-IP 10.96.42.30
  EXTERNAL-IP <pending>
  PORT(S) 80:30xxx/TCP (NodePort may appear depending on config)

kubectl -n demo describe svc api-public:
  Events may show LB provisioning failure / address pool exhaustion / quota

App Pods:
  Ready; EndpointSlice has TCP/8080 backends
  ClusterIP:80 from Pod -> HTTP 200
```

**Conclusion:** Internal Service backends may work fine, yet the **LB frontend address has not been allocated/recorded**. Probing a guessed VIP is invalid. Investigate the LB controller, cloud provider, MetalLB, address pool, quota/permissions, and Service annotations/class—not Pod labels or `targetPort` once those are already verified.

### 26.1. Checking Without Modifying Resources

```bash
kubectl -n demo get svc api-public -o wide
kubectl -n demo describe svc api-public
kubectl -n demo get events --sort-by=.lastTimestamp
```

Do not install an LB controller into the cluster, edit cloud annotations, change Service type, or declare `externalIPs` to simulate LoadBalancer provisioning. Those changes require the infrastructure owner, address pool policy, security review, and rollback. On an on-prem cluster lacking an LB controller, `<pending>` is architecturally expected.

### 26.2. Functional Post-Verification

Once the owner resolves provisioning, `status.loadBalancer.ingress` receives the right IP/hostname, LB listeners/health pass, authorized-network clients connect to TCP/LB port and business HTTP/TLS, and unauthorized sources remain blocked. Verify not only `EXTERNAL-IP` status, but also **LB backend registration and live traffic**.

## 27. Case Study G — LB Has VIP, Target Unhealthy, Proxy Returns 502

**Simulated context:** Service `api-public` has `EXTERNAL-IP 203.0.113.50`; Pod `toolbox` gets HTTP 200 from `ClusterIP:80`, yet external clients receive `HTTP 502` from the LB.

### 27.1. Identify Exact LB Type

- **L4 load balancers** mainly forward TCP/UDP: without healthy targets, clients time out, reset, or fail to connect; do not assume an L4 LB emits HTTP 502.
- **L7 load balancers/reverse proxies** speak HTTP and can emit 502/503/504 when upstream connections fail or hit protocol/timeout errors.

```text
External client -> LB VIP:80 -> HTTP 502 (gateway component)
Service EndpointSlice:
  10.244.2.17:8080 ready=true
Pod toolbox -> ClusterIP:80 -> HTTP 200
LB target pool:
  Node B unhealthy, incorrect health-check port/path
  or Node A/B selection wrong when externalTrafficPolicy=Local
```

**Conclusion:** The frontend TCP/HTTP LB answered, which does not prove the request reached the API Pod. Inspect request ID, LB listener/target registration/health logs, Service `externalTrafficPolicy`, node endpoint placement, network ACLs, and upstream port. LB health checks can use a different port/protocol/path than Kubernetes readiness probes, so "Pod Ready" does not guarantee "LB target healthy."

### 27.2. Post-Verification

Update health/target policy only with authorization—never skip checks or return a fake 200 to turn targets green. Afterward, verify authorized sources reach the VIP, backend request IDs appear, ClusterIP still works, and unauthorized sources stay blocked.

## 28. Case Study H — `internalTrafficPolicy: Local` Breaks ClusterIP on One Node

**Context:** A ClusterIP Service has `internalTrafficPolicy: Local`, and all Ready endpoints sit on Node A. Client Pods on Node A call the VIP successfully; client Pods on Node B time out even though `kubectl get pods` shows Ready backends on Node A.

| Data | Node A | Node B |
|---|---|---|
| Client Pod | Present | Present |
| Local Ready `api` endpoint | Present | Absent |
| `ClusterIP:80` | HTTP 200 | No eligible local endpoint found |
| Direct PodIP on Node A | May be OK per CNI/policy | May be OK per CNI/policy |

Local internal policy prevents the dataplane from picking backends **on another node**. This is enforced locality policy, not proof that CNI routing is broken.

**How to check:** Read `spec.internalTrafficPolicy`, source Pod node, EndpointSlice `nodeName`/conditions, direct PodIP tests, and NetworkPolicy; compare equivalent paths where policy applies. **Never** flip `Local` to `Cluster` just to test without workload owner approval regarding locality, cost, and SLOs. Re-verify whenever rollouts or rescheduling move backend nodes.

## 29. Case Study I — DNS, VIP, and EndpointSlice Are Correct Yet NetworkPolicy Blocks One Namespace

**Simulated context:** A Pod in namespace `demo` calls `api.demo.svc.cluster.local` for HTTP 200; Pod `frontend` in namespace `web` gets TCP timeout. DNS returns ClusterIP, API Pod is Ready, and EndpointSlice accurately lists `10.244.2.17:8080`.

```text
Source namespace demo -> VIP:80 = HTTP 200
Source namespace web  -> VIP:80 = timeout
NetworkPolicy selects api Pods:
  Ingress allowed only from matching namespace/pod labels
  web namespace/source not matched
```

Because NetworkPolicy is enforced by the CNI per cluster capability, the FAIL condition may be **intentional security design**. Inspect both **egress policy from client `web`** and **ingress policy on Pod `api`**, namespace/Pod labels, policy `port`/`targetPort`, and packet traces/policy logs. A TCP timeout **alone does not tell** whether ingress or egress dropped it.

**Do not do:** open `0.0.0.0/0` or delete NetworkPolicy just to make tests pass. If namespace `web` is authorized to call the API, the owner updates the allow policy scoped to the right source/port under change control; verify both permitted and denied sources.

## 30. Case Study J — Dual-Stack ClusterIP, LB Only Has IPv4 Ingress

**Simulated context:** Service `api` has both IPv4 and IPv6 ClusterIPs and matching EndpointSlices. Client Pod `curl -4` succeeds, `curl -6` fails; outside the cluster, LB `api-public` publishes only an IPv4 VIP.

### 30.1. Inspect Each Family at Every Layer

| Layer | IPv4 | IPv6 |
|---|---|---|
| Service DNS | A record/IPv4 VIP | AAAA record/IPv6 VIP if supported |
| EndpointSlice | IPv4 endpoints | Separate IPv6 endpoints per `addressType` |
| App socket | `AF_INET` or dual-mode | `AF_INET6`, bound to right Pod IPv6 address |
| CNI/node | IPv4 route/policy | IPv6 route, Neighbor Discovery/policy |
| LoadBalancer | IPv4 frontend | **Not automatically provisioned just because Service is dual-stack** |

If an IPv6 client has no route or the Pod listens only on `0.0.0.0:8080`, do not blame DNS. If `api-public` only has an IPv4 LB, IPv6-only Internet clients need a controller/architecture-supported public IPv6 frontend; editing EndpointSlices will not generate an external VIP.

Test `curl -4` and `curl -6` **on the same FQDN/SNI and authorized source**, recording remote IP and TCP/TLS/HTTP outcomes. With NAT64 or an IPv6→IPv4 proxy, a public endpoint can serve IPv6 even if the backend app listens only on IPv4; do not infer an `AF_INET6` socket from a single successful test.

## 31. Case Study K — Client Source IP and Session Affinity Cause Subset Failures

**Context:** An API performs IP-based audit/rate-limiting. When clients pass through LB/NodePort, backend logs show a node/proxy IP; some clients get HTTP 403/429 or stick to a bad Pod, while ClusterIP from `toolbox` works normally.

### 31.1. Factors to Separate

- `externalTrafficPolicy: Cluster` can change source IP via forwarding/SNAT depending on the dataplane.
- `externalTrafficPolicy: Local` normally helps preserve original source IP when LB/network does not SNAT, yet L7 proxies still overwrite source IP.
- `X-Forwarded-For`/`Forwarded` can carry client info via trusted proxies; **never trust arbitrary client-sent headers** without a trusted-proxy chain.
- `sessionAffinity: ClientIP` pins clients to the same backend; multiple users behind one public NAT IP share affinity and can fail as a group.
- Pod/endpoint rollouts and LB health changes shift backend selection; track timestamps, request IDs, and backend identity.

**Measurements:** collect matching request IDs at LB and Pod, remote peer IP, trusted forwarded headers, Service external policy/affinity, NodePort/LB forwarding mode, and per-endpoint health. Returning HTTP 403/429 is an application/policy response, not proof a Kubernetes port is closed.

Changing `externalTrafficPolicy` or affinity impacts endpoint reachability, source-IP logging, session state, and load balance. Make changes only under approved change control; post-verify across multiple clients/source IPs and rollout windows.

## 32. Twenty-Five Misconceptions to Avoid When Troubleshooting Kubernetes Services

1. **"ClusterIP must always be reachable from the Internet."** It is an internal VIP requiring separate routing/exposure design.
2. **"Service shows `Running` so the API is Ready."** A Service is not a Pod; check backend readiness, app health, and HTTP paths.
3. **"`kubectl get svc` shows a ClusterIP so endpoints exist."** Selectors may mismatch, Pods may be unready, or EndpointSlices may be empty.
4. **"Headless is a broken Service because `CLUSTER-IP=None`."** `None` is an intentional config for DNS to return Pod IPs.
5. **"Headless is DNATed by `kube-proxy` through a hidden VIP."** There is no default VIP; clients normally connect directly to endpoint IPs.
6. **"One headless DNS record proves all Pods are healthy."** Readiness, caching, endpoint selection, and app state vary.
7. **"Headless doesn't need EndpointSlices."** Selector-based headless Services rely on endpoints; selectorless ones rely on managed endpoints by design.
8. **"Service `port: 80` forces the Pod app to listen on TCP/80."** `targetPort` defines the backend port.
9. **"`containerPort: 8080` opens a socket."** Metadata does not start a listening process.
10. **"NodePort 30080 must be called via `ClusterIP:30080`."** NodePort is normally called via `NodeIP:30080`; ClusterIP uses the Service `port`.
11. **"NodePort missing from `ss LISTEN` means it's broken."** Kernel NAT/IPVS/eBPF forwards without a user-space listener.
12. **"Every NodePort on every node works at all times."** Local policy, `nodePortAddresses`, firewalls, routing, and endpoint placement restrict it.
13. **"`externalTrafficPolicy: Local` still forwards to remote-node Pods."** Local requires eligible local endpoints; other nodes can fail.
14. **"`externalTrafficPolicy: Cluster` always preserves client IP."** Forwarding/LB SNAT can rewrite the IP.
15. **"`internalTrafficPolicy: Local` is a NetworkPolicy."** It is a node-based backend selection policy, not a Pod peer ACL.
16. **"Type `LoadBalancer` guarantees a public IP already."** Requires LB controller/health/status; VIP may be private or pending.
17. **"LoadBalancer always uses NodePort."** Some LBs route directly to Pods and allocate no `nodePort`.
18. **"`EXTERNAL-IP <pending>` proves the Pod is broken."** Could be LB provisioning/quota/controller failure while ClusterIP backends are healthy.
19. **"LB having `EXTERNAL-IP` means traffic to the app definitely works."** Listeners, health checks, ACLs, routes, backends, and TLS still apply.
20. **"HTTP 502 from a proxy means no NodePort exists."** An HTTP responder answered; investigate proxy→upstream first.
21. **"Pod Ready means the client will definitely select the endpoint."** EndpointSlice conditions, selector/port, policy, terminating, and LB health can differ.
22. **"One empty EndpointSlice means the Service has no backends."** A Service can have multiple Slices; list all with the association label.
23. **"A successful `kubectl port-forward` proves the Service dataplane works."** Port-forward tunnels through API server/kubelet to a picked backend and **does not test ClusterIP/NodePort/LB paths**.
24. **"`ping ClusterIP` failing proves the TCP Service is dead."** VIPs normally do not serve ICMP Echo; test the real TCP/app port.
25. **"`kube-proxy` not running means all Services are broken."** CNI/eBPF may replace `kube-proxy`; verify the cluster's actual dataplane.

### 32.1. Why Is `port-forward` Only a Limited Control?

In an authorized environment, `kubectl port-forward svc/api 18080:80` creates a temporary forwarding tunnel from the operator machine via Kubernetes API/kubelet to a selected backend Pod. If `curl localhost:18080` then passes, you have proven a **debug access path** to one backend works; **you have not proven** that client-Pod-to-ClusterIP routing works, NodePort firewalls are open, or external LB health is valid.

Conversely, `port-forward` failing can stem from RBAC, API server/kubelet, Pod selection, or a local port conflict—do not conclude all Service networking is broken. Because `port-forward` opens a local listener and tunnel, run it only when permitted; never treat it as strictly read-only even though it does not edit the Service manifest.

### 32.2. A Service Fault Should Not Be Solved by Widening Exposure

Changing `type: ClusterIP` to `LoadBalancer` or exposing a public NodePort to fix Pod-to-Pod connectivity **alters the attack surface** without fixing a wrong selector, `targetPort`, or NetworkPolicy. Editing NetworkPolicy, `externalTrafficPolicy`, `ipFamilyPolicy`, `publishNotReadyAddresses`, Service type, LB annotations, or `kube-proxy` config requires **the right owner, access requirement, and rollback plan**.

## 33. Twenty Assessment Exercises with Answers

**Exercise 1.** Pod `frontend` in namespace `web` wants to call Service `api` in namespace `demo`. Which name is unambiguous and least dependent on namespace search?

*Answer:* `api.demo.svc.cluster.local` if the cluster domain is `cluster.local`. Check the actual DNS domain; short name `api` will search the current namespace.

**Exercise 2.** ClusterIP Service has `port: 80`, `targetPort: 8080`, Pod listens on `0.0.0.0:8080`. Which port should client Pods call via the Service FQDN?

*Answer:* `:80`, the Service port; the dataplane forwards to Pod `:8080`. Calling `Service:8080` will not work unless the Service exposes that port.

**Exercise 3.** `kubectl get svc api` shows a valid ClusterIP, yet `kubectl get endpointslices -l kubernetes.io/service-name=api` has zero Ready endpoints. First two hypotheses?

*Answer:* Service selector does not match Pods, or Pods are unready/terminating; also check RBAC, exact namespace, and endpoint controller.

**Exercise 4.** Headless Service has `clusterIP: None`. Should you ping a "Headless VIP" to test it?

*Answer:* No; Headless has no default VIP. Test DNS A/AAAA/SRV, endpoint `IP:port`, readiness, and client address selection.

**Exercise 5.** NodePort Service has `port: 80`, `targetPort: 8080`, `nodePort: 30080`. Where should external clients connect?

*Answer:* `NodeIP:30080` on an authorized node IP/source, not `NodeIP:80` or `NodeIP:8080`. Requires valid routing, firewall, and `externalTrafficPolicy`.

**Exercise 6.** `ss -lntp` on a node shows no `LISTEN :30080`, yet NodePort from clients works. Is this contradictory?

*Answer:* No. The Service dataplane can forward via iptables/IPVS/eBPF without a user-space socket on the node.

**Exercise 7.** Node A NodePort passes, Node B fails under `externalTrafficPolicy: Local`, and the API Pod runs only on Node A. Can this be by design?

*Answer:* Yes. Node B lacks an eligible local endpoint and cannot forward to Node A; inspect LB target health and policy before changing anything.

**Exercise 8.** An LB Service remains `EXTERNAL-IP: <pending>` while ClusterIP returns HTTP 200. Where should you look first?

*Answer:* LB provisioning/controller/cloud permissions/quota/address pool/annotations or class using Service events; there is no evidence of a backend Pod error.

**Exercise 9.** LoadBalancer has a public VIP, yet Internet clients time out while VPC clients pass. What must you verify first?

*Answer:* Whether the LB is public or private, IP/route exposure, security group/firewall allowlists, DNS view, source, and LB listener; never assume every ingress IP is Internet-reachable.

**Exercise 10.** L7 LoadBalancer returns HTTP 502 while in-Pod `curl ClusterIP` returns 200. Why not conclude the Service lacks endpoints?

*Answer:* HTTP 502 can stem from LB/proxy upstream health, routing, TLS, or timeouts; internal endpoints may be fine. Check LB target logs, request ID, and LB→node/Pod path.

**Exercise 11.** `internalTrafficPolicy: Local` and a client Pod runs on a node without an API endpoint; direct remote PodIP works, ClusterIP fails. Why?

*Answer:* Local internal policy picks eligible endpoints only on the same node. Direct PodIP skips Service backend selection and still routes; do not automatically call it a CNI bug.

**Exercise 12.** Client Pod in namespace `web` times out calling the Service while `demo` succeeds; both get the same VIP from DNS. Which hypotheses to check?

*Answer:* Ingress/egress NetworkPolicy matching namespace/Pod labels, CNI enforcement, source routing, and backend Pods; do not blame DNS when both DNS answers match.

**Exercise 13.** `targetPort: http` while the container declares named port `web` on 8080; EndpointSlice ports look wrong. Next step?

*Answer:* Cross-check `targetPort` name against named container ports and EndpointSlice port resolution—don't look only at `8080` in app logs. Update the spec via the owner and verify rollout.

**Exercise 14.** Headless DNS returns an old PodIP after recreation, and the app does not retry the new IP. Priority root cause area?

*Answer:* DNS caching/client endpoint selection and Pod lifecycle; check DNS TTL, new EndpointSlices, and app re-resolution/retries rather than looking for a ClusterIP VIP.

**Exercise 15.** Pods are `Ready=False`, yet a clustering startup needs peers to discover each other before readiness. Should you always enable `publishNotReadyAddresses`?

*Answer:* No. It has valid peer-discovery use cases, yet can route clients to unready Pods; use it only when StatefulSet/quorum design permits and client retries are controlled.

**Exercise 16.** Service has both IPv4 and IPv6 ClusterIPs, while external LB only advertises IPv4. Can the public LB be called dual-stack?

*Answer:* No. Internal dual-stack Services do not automatically provision an IPv6 LB frontend. Inspect LB ingress, IPv6 listener, node/Pod family routes, and DNS AAAA.

**Exercise 17.** Backend app logs Node IP instead of client IP via NodePort. Is `externalTrafficPolicy: Cluster` definitely the sole cause?

*Answer:* Not necessarily. SNAT at the LB/proxy/CNI, eBPF service forwarding, or trusted header handling can also change it. Correlate packet traces, backend remote peer/headers, Service policy, and LB mode.

**Exercise 18.** A client Pod reaches ClusterIP fine, yet machines outside the cluster cannot route to ClusterIP. Is Kubernetes cluster networking incomplete?

*Answer:* No. ClusterIP is normally internal; external clients need NodePort/LB/Gateway/Ingress or a dedicated network path rather than exposing Service CIDRs directly to the Internet.

**Exercise 19.** `kubectl port-forward svc/api 18080:80` passes; does that prove NodePort and LoadBalancer both work?

*Answer:* No. Port-forward uses a debug tunnel via API/kubelet to a backend and bypasses Service dataplane/NodePort/LB/firewalls. Test each real path separately.

**Exercise 20.** After fixing the selector, Pods are Ready yet Service traffic hits occasional 503s during rollouts. What must you inspect?

*Answer:* EndpointSlice `ready/serving/terminating` across the timeline, readiness transitions, stale LB targets, connection draining, session affinity, proxy upstream logs, and exact HTTP request IDs. Never let a post-error "Ready" snapshot rule out a rollout race.

### 33.1. Synthesis Question: Identifying the Non-Working Path

Suppose by design: `api.demo.svc.cluster.local:80` is ClusterIP, `api-headless.demo.svc.cluster.local` is Headless, `api-node` has `nodePort: 30080`, and `api-public` has a private LB. An Internet host times out calling ClusterIP, a VPC client reaches the private LB fine, and a client Pod gets two Pod IPs from headless DNS yet only one Pod accepts TCP.

*Suggested answer:* Internet→ClusterIP timeout may be **intended access scope**, not a failure. VPC→private LB succeeding confirms the LB reaches a responder on the permitted network, without exposing the Internet. Headless DNS returned two endpoints yet direct PodIP failed to one backend: inspect EndpointSlice readiness/conditions, Pod listener, NetworkPolicy, and cache/rollout for that specific Pod; headless uses no VIP load balancing to mask a bad backend.

## 34. Report Template: Investigating ClusterIP/Headless/NodePort/LoadBalancer

The template below shows how to record **the same incident hop by hop**, not real measurements from a live cluster. All addresses, times, and outputs in the table are illustrative.

| Field | Simulated Example |
|---|---|
| Ticket/owner team | INC-K8S-NET-005, application and Kubernetes platform |
| Time/timezone | 2026-12-08T09:00:00+07:00 to 09:15 |
| Symptom | External client fails reaching Node B NodePort; Node A OK |
| Application | `api`, namespace `demo`, HTTP `/health` |
| Kubernetes context/cluster | Context verified via `kubectl config current-context` |
| Service | `api-node`, type NodePort, selector `app=api` |
| Service ports | `port 80/TCP, targetPort 8080, nodePort 30080` |
| ClusterIP | `10.96.42.10`, used for internal path |
| External traffic policy | `Local` |
| Internal DNS | `api-node.demo.svc.cluster.local` returns right VIP, Pod client HTTP 200 |
| EndpointSlice | `10.244.2.17:8080` ready, `nodeName=Node A` |
| Pod readiness/socket | API Pod Ready, `0.0.0.0:8080 LISTEN` |
| Client/source | Authorized lab host, source IP and VPN/ACL recorded separately |
| Node A path | `NodeA-IP:30080` → HTTP 200 |
| Node B path | `NodeB-IP:30080` → timeout |
| Node placement | Node A has local endpoint; Node B has none |
| LB controller/target | N/A in this direct NodePort flow |
| Network policy/firewall | Checked per permissions and timestamp; no separate deny explaining it |
| TCP capture | Node B receives SYN but has no eligible local target under Local policy |
| App HTTP/TLS | Only Node A path reaches app; Node B fails at TCP before HTTP |
| Hypothesis A | Intentional Local external policy causes node difference |
| Hypothesis B | Node B firewall or dataplane differs from Node A, must exclude via logs/capture |
| Scoped conclusion | Node B does not serve NodePort due to missing local eligible endpoint in tested flow, consistent with `externalTrafficPolicy: Local` |
| Limitations | Have not tested all sources/CNI paths/IPv6; node placement may change on rollout |
| Proposed change | Do not change policy immediately; evaluate LB target health or whether app requires source IP vs. Pod spread |
| Change/owner/rollback | Record only with approval and rollback plan |
| Post-verification | Nodes with local endpoints OK, nodes without local excluded properly by LB; LB/ClusterIP business tests; denied sources stay blocked |

### 34.1. Clear Evidence-Based Conclusion Statement

> During 09:00–09:15, Service `api-node` had `externalTrafficPolicy: Local` with a Ready TCP/8080 backend on Node A only. An authorized client calling `NodeA-IP:30080` completed HTTP 200, while calling `NodeB-IP:30080` failed to establish TCP. EndpointSlices confirmed no eligible local endpoint on Node B; ingress/counter checks found no independent evidence requiring attribution to a Node B firewall. The observation pattern **matches Node B not serving NodePort under Local policy**; confirm LB target selection/health does not direct traffic to nodes lacking local backends. Do not propose changing `externalTrafficPolicy` before checking source-IP preservation and topology needs.

### 34.2. When Only One Client Times Out: Avoid Over-Concluding

> Client C cannot connect to `203.0.113.50:80`, while `kubectl get svc` shows the LoadBalancer ingress has a VIP. We do not yet have LB target health, packet captures from C or Node/Pod, or confirmation that the VIP has a public route for source C. **Insufficient data** to distinguish LB firewall, routing, unhealthy targets, Service dataplane, and Pod listener. Next steps: check LB public/private exposure and policy, verify source route, gather authorized events/health/logs, and then measure TCP from LB→backend.

Reports must separate **observation**, **consistent inference**, **missing evidence**, and **confirmed cause**. Never write "Kubernetes network bug" simply because a Pod is `Ready` while a client times out.

### 34.3. What to Retain for Reproducibility?

- `kubectl` context, namespace, Service name/type, resource generation/revision when needed; never store tokens/Secrets.
- Timestamped mappings for `ClusterIP:port`, `Headless DNS endpoint IP`, `NodeIP:nodePort`, and `LB VIP:port`.
- Selector and Pod labels, EndpointSlice `addressType`/ports/conditions/`nodeName`, Ready endpoint count.
- Source client/Pod/node, IP family, route/proxy/VPN, L4 protocol, TLS SNI, and HTTP Host/path.
- Packet captures at authorized vantage points, pre/post-NAT tuples, SYN/SYN-ACK/RST, timestamps, and capture limits.
- LB provisioning state, public/private mode, target health, health-check `nodePort`/path, security groups, and controller events.
- NetworkPolicy CNI enforcement, `externalTrafficPolicy`/`internalTrafficPolicy`, and source-IP handling.
- Backend request IDs/logs once TCP/TLS reaches HTTP, not just 502/503 codes.
- Approved change, rollback, and tests from both authorized and unauthorized sources.

### 34.4. Regression Verification Matrix Template

| Access Path | Before Change | Required After Change |
|---|---|---|
| Same-namespace Pod → ClusterIP FQDN:Service port | Record state and backend | Meets SLO, TCP/TLS/HTTP OK |
| Cross-namespace Pod → Full FQDN | Record source, policy | Only authorized namespaces OK |
| Pod → Headless DNS/direct endpoint | Record A/AAAA, endpoint selection | Ready endpoints reachable, retries on Pod change |
| Authorized client → `NodeIP:nodePort` | Record per-node and Local policy | Eligible nodes OK; do not expect all nodes if Local |
| Authorized client → LB VIP/hostname | Record public/private path and health | LB health/targets and app OK |
| Unauthorized client → NodePort/LB | Record policy | Remains blocked as designed |
| IPv4 and IPv6 (if supported) | Record each family | Does not break working family |
| Endpoint rollout/scale | Record Pod/EndpointSlice state | Clean drain and readiness, no error burst |
| Real HTTPS/gRPC/HTTP2/HTTP3 | Record L4/L7 protocol | Valid SNI/cert/Host/upstream, not just ping |

**A passing `curl PodIP:8080` does not replace the four paths in the table.** Conversely, an approved public LoadBalancer does not mean every namespace is allowed to call Pod IPs directly when NetworkPolicy restricts it.

## 35. Practical Checklist and Summary

- [ ] Locked **context, namespace, Service name, failure time, client source**, and IP family.
- [ ] Identified **intended access path**: ClusterIP, Headless direct endpoint, NodePort, or LoadBalancer.
- [ ] Did not probe ClusterIP/PodIP from the Internet and assume it is a cluster failure.
- [ ] For ClusterIP, verified Service DNS → `VIP:port` and dataplane → `PodIP:targetPort`.
- [ ] For Headless, verified `clusterIP: None` is intentional and DNS A/AAAA/SRV returns matching **endpoint IPs**.
- [ ] For Headless/StatefulSet, checked readiness, `publishNotReadyAddresses`, Pod lifecycle, and client DNS caching/retries.
- [ ] For NodePort, read **`NodeIP:nodePort`**, range/`nodePortAddresses`, and per-node reachability/firewalls.
- [ ] Did not treat `ss LISTEN` omitting NodePort as proof the dataplane failed.
- [ ] For LoadBalancer, checked ingress IP/hostname, LB controller, public/private mode, target pool, and health.
- [ ] If `EXTERNAL-IP <pending>`, checked provisioning/events/controller/quota/address pool; did not edit Pod port to force an IP.
- [ ] Separated `port`, `targetPort` (numeric or named), `nodePort`, and TCP/UDP protocol.
- [ ] Compared Service selector and Pod labels **in the same namespace**, beyond checking Pod `Running`.
- [ ] Listed **all EndpointSlices** associated with the Service, including `addressType`, ports, `ready/serving/terminating`, and node placement.
- [ ] Distinguished Pod readiness from app TCP listen, TLS/HTTP health, and LB target health.
- [ ] Checked `externalTrafficPolicy: Local/Cluster` and source IP without expecting nodes lacking local endpoints to always serve.
- [ ] Checked `internalTrafficPolicy` when ClusterIP fails only from certain nodes.
- [ ] Checked DNS namespace/search domain, CoreDNS, and per-family A/AAAA; did not conclude from a cross-namespace short name.
- [ ] Checked CNI/NetworkPolicy ingress and egress with exact source/target labels without blindly widening policies.
- [ ] Identified `kube-proxy` iptables/IPVS/nftables or eBPF service replacement rather than assuming one dataplane.
- [ ] On packet timeout, located how far SYN progressed across **client egress → LB/node → Pod ingress** and checked return path.
- [ ] On RST/refused, inspected `PodIP:targetPort` listener and active REJECT rather than only Service mapping.
- [ ] If TCP passes yet TLS fails, inspected cert/SNI/ALPN/termination; did not use `--insecure` to mark fixed.
- [ ] On HTTP 502/503/504, identified which component emitted the status and measured **LB/proxy→backend** instead of blindly blaming Pods.
- [ ] Tested IPv4/IPv6 separately for ClusterIP, Headless, NodePort, and LB when dual-stack is enabled.
- [ ] Noted `kubectl port-forward` tests only a debug tunnel and does not prove Service dataplane/NodePort/LB.
- [ ] Avoided altering Service type, `targetPort`, `externalTrafficPolicy`, `publishNotReadyAddresses`, NetworkPolicy, or LB config without evidence and approval.
- [ ] Report states **observation → hypothesis → evidence → scoped conclusion → owner/change/rollback**.
- [ ] Post-change verification covered all active access paths, authorized/denied sources, business TLS/HTTP, rollouts, and SLOs.

### Remember

**ClusterIP** sends internal clients to a dataplane-forwarded VIP; **Headless** lets DNS return endpoint IPs for direct client connection; **NodePort** exposes traffic via `NodeIP:nodePort`; **LoadBalancer** adds an infrastructure-provisioned frontend routing via nodes or Pods depending on the controller. None of these types automatically guarantees that **DNS, EndpointSlices, Pod sockets, routing, network policies, health checks, and HTTP/TLS** all work.

Sound diagnosis starts from the **client source and expected access path**, then checks **Service type and ports → DNS/VIP or endpoint IP → selector/EndpointSlice/ready → dataplane/LB/NodePort → Pod listener → TLS/HTTP and application**. **Never widen network exposure or modify configs by guesswork**; preserve hop-by-hop evidence, state unknowns, and verify both functionality and security after an approved change.
