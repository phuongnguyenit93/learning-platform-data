# Port, targetPort, and nodePort in Routing Traffic to Applications

A backend listens for HTTP on port **80** inside its container, yet operations wants in-cluster applications to call it via `http://web:8080`. At the same time, an external testing tool outside the cluster needs to reach the backend on node port **31xxx**. Kubernetes satisfies all three requirements through three fields inside `Service.spec.ports[]`: **`port`**, **`targetPort`**, and **`nodePort`**.

These port numbers look very similar, yet they mean completely different things. Confusing `port` with `targetPort` allows DNS to resolve the Service while requests never reach the listening process. Confusing `nodePort` with `containerPort` can unintentionally open a port on every node. Furthermore, a Service existing in the Kubernetes API **does not guarantee that Ready backend Pods are present**.

This lesson belongs to the **Services and DNS** chapter in the Kubernetes orchestration module covering Pods, Deployments, and Services through networking, storage, scheduling, RBAC, and autoscaling—deploying, monitoring, and troubleshooting under the **desired state** principle. We focus on the packet's routing path rather than merely memorizing three field names.

**After this lesson, you will be able to:**

- Distinguish `Service.port`, `Service.targetPort`, and `Service.nodePort` from `containerPort` and `hostPort`.
- Trace the paths **client Pod → ClusterIP:port → PodIP:targetPort** and **external client → NodeIP:nodePort → PodIP:targetPort**.
- Explain the differences among `ClusterIP`, `NodePort`, and `LoadBalancer`, and their relationship to Ingress/Gateway API.
- Use either numeric `targetPort` or **named ports** in a PodSpec, including when multiple Pod versions expose different port numbers.
- Understand Service selectors, EndpointSlices, readiness, and the role of the Service dataplane such as kube-proxy or alternatives.
- Distinguish DNS returning the **Service address** from packet forwarding to the **application port**.
- Analyze `externalTrafficPolicy: Cluster/Local`, NodePort exposure scope, and security risks.
- Practice in a test namespace, inspect ClusterIP, Pod IPs, and EndpointSlices, test valid/invalid ports, and optionally test NodePort safely.

> **Short Rule:** `port` is the port clients use when calling the **Service**; `targetPort` is the destination port the **backend Pod** must actually listen on; `nodePort` is the port opened on **node addresses** for NodePort Services or LoadBalancers that allocate NodePorts. These fields are not three sequential ports inside a single container.

## 1. One Diagram to Remember All Three Ports

Suppose:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 80
      nodePort: 31080
~~~

In-cluster and external call paths:

~~~mermaid
flowchart LR
    INSIDE["In-cluster client Pod"] -->|"ServiceIP:8080"| VIP["Service web ClusterIP"]
    OUTSIDE["Client with network path to node"] -->|"NodeIP:31080"| NP["NodePort listener/dataplane"]
    NP --> VIP
    VIP --> RULE["Service dataplane selects backend"]
    RULE -->|"PodIP_A:80"| P1["Pod web-a: app listens on 80"]
    RULE -->|"PodIP_B:80"| P2["Pod web-b: app listens on 80"]
~~~

This is a **logical diagram**. The actual dataplane may use iptables, IPVS, nftables, eBPF, direct handling, or a combination; packets do not necessarily "traverse" every rectangle as distinct physical hops. For a typical NodePort Service, traffic arriving on the `nodePort` ultimately selects a Pod endpoint and forwards to `targetPort`.

| Field | Example Value | Who Accesses It / Meaning | Must They Be Equal? |
| --- | ---: | --- | --- |
| `Service.spec.ports[].port` | `8080` | **Internal** clients call `web:8080` or `ClusterIP:8080` | No |
| `Service.spec.ports[].targetPort` | `80` | Dataplane sends traffic to `PodIP:80` | No |
| `Service.spec.ports[].nodePort` | `31080` | Clients with routes to a node call `NodeIP:31080` | No |
| `Pod.spec.containers[].ports[].containerPort` | `80` | Metadata describing container process port and enabling naming | Not required when `targetPort` is numeric |
| `Pod.spec.containers[].ports[].hostPort` | *Omitted* | If used, binds/maps a port at the node level per Pod/runtime networking | Unrelated directly to creating a NodePort Service |

**NodePort traffic does not automatically enter the container on `nodePort`.** Clients connect to `NodeIP:31080`, yet the backend still receives traffic on `PodIP:80` in this example. Port translation is performed by the Service dataplane.

### 1.1. Two Quick Check Questions

**Will a client inside a Pod call `http://web:80` or `http://web:8080`?**  
With the manifest above, the client must call `http://web:8080` because `Service.port=8080`. `targetPort=80` does not create a Service listener on port 80.

**Which port should the app inside the container listen on?**  
It must listen on **80** inside the Pod's network namespace, bound to an appropriate address such as `0.0.0.0:80` so other Pods can reach it. Binding only to `127.0.0.1:80` usually prevents traffic arriving at the Pod IP from reaching the listener.

## 2. Exact Definitions of port, targetPort, and nodePort

### 2.1. `port`: The Service's Logical Access Port

`port` is the port on the **Service** used by clients. For example, Service `web` with ClusterIP `10.96.120.40` and `port: 8080`:

~~~text
web.demo.svc.cluster.local:8080
10.96.120.40:8080
~~~

Kubernetes DNS returns the ClusterIP for a ClusterIP Service; it **does not append `:8080`** to the domain name. Client applications must specify the port in URLs or configuration, unless using a port-aware discovery mechanism such as DNS SRV records for named ports.

`port` may match the application port, though it does not have to. Many organizations standardize Service ports—for instance exposing `80` or `443` on the Service even when containers listen on `8080`.

### 2.2. `targetPort`: The Destination Port on Backend Pods

`targetPort` is the port the Service dataplane uses when forwarding traffic to a selected Pod endpoint. It can be a **number**:

~~~yaml
ports:
  - port: 80
    targetPort: 8080
~~~

or a **name**:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: web-http
~~~

With the name `web-http`, Kubernetes resolves the port number from the named port defined in each backend's PodSpec. A matching container port name is required; a wrong name can leave backends without a valid EndpointSlice port for the Service.

If **`targetPort` is omitted**, standard behavior defaults it to **equal `port`**. Thus, a Service with `port: 8080` and no `targetPort` forwards to port 8080 on backends; it does not read `containerPort: 80` to guess the app listens on 80.

### 2.3. `nodePort`: The Port Exposed on Node Addresses

`nodePort` applies to `NodePort` Services and, depending on configuration, `LoadBalancer` Services. Kubernetes allocates a port from the cluster's configured NodePort range; the common default is **30000–32767**, though clusters can configure another range.

~~~yaml
spec:
  type: NodePort
  ports:
    - port: 8080
      targetPort: 80
      nodePort: 31080
~~~

Clients can then call `<NODE_REACHABLE_IP>:31080` from wherever **network routing and firewalls permit**. NodePort does not automatically create public DNS, public IPs, or a cloud load balancer. If nodes only have private IPs, Internet clients may be unable to reach them. Having an allocated NodePort also does not guarantee Ready backend Pods exist.

If you choose `nodePort` manually, it must fall within the cluster's allowed range, not conflict with another Service, and satisfy admission policies. In labs, **omit `nodePort`** so Kubernetes allocates one automatically and avoids port collisions.

### 2.4. Do Not Confuse with `containerPort`

`containerPort` documents the port a container listens on, is used by controllers/tooling, and enables **named `targetPort`** resolution. It **does not make a process open a port**. If no process is listening, declaring:

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

will not make port 8080 work. Conversely, with a **numeric** `targetPort`, an app listening on 8080 can receive Service traffic even if `containerPort: 8080` is missing from the PodSpec; declaring `containerPort` remains good practice for documentation and tooling.

### 2.5. Do Not Confuse with `hostPort`

`hostPort` requests mapping a port from the node's network namespace to a container as supported by the runtime/plugin. It is tied to the **node where the Pod runs**, which easily creates scheduling conflicts if multiple Pods request the same `hostPort` on the same node.

`nodePort` belongs to a Service and is implemented across eligible nodes through the **Service dataplane**, independent of whether a backend Pod is scheduled onto the exact node receiving client connections.

| Aspect | `hostPort` | `nodePort` |
| --- | --- | --- |
| Where configured? | PodSpec container port | ServiceSpec port |
| Scope | Specific Pod on one node | Service reachable on dataplane-served nodes |
| Depends on Pod on receiving node? | Typically yes | With `externalTrafficPolicy: Cluster`, can forward to another node's backend |
| Used for Service DNS access? | Not directly | Not directly; Service DNS normally uses `port` |
| Risks | Host port collisions, tighter Pod–node coupling | Opens port across nodes, exposure surface and firewall considerations |

## 3. Service Type Changes the Entry Path, Not targetPort Meaning

Kubernetes Services have several types. Three key types for this lesson:

| `spec.type` | Primary Entry Point | Has ClusterIP? | Has NodePort? | Use Case |
| --- | --- | --- | --- | --- |
| **ClusterIP** (default) | `ClusterIP:port` or Service DNS name | Yes | No | Internal cluster traffic |
| **NodePort** | `NodeIP:nodePort`; `ClusterIP:port` also works | Normally yes | Yes | Exposing L4 port on nodes on reachable networks |
| **LoadBalancer** | Provider-assigned external LB address/hostname; usually with ClusterIP | Normally yes | **Normally yes** by default; can be disabled in compatible configs | External cluster entry point via LB |

Another type is **ExternalName**: the Service maps a DNS name to another name (CNAME per configuration), **has no ClusterIP or normal Endpoints**, and does not forward packets to Pods. Headless Services set `clusterIP: None`, carrying different DNS/endpoint semantics from standard ClusterIP.

### 3.1. ClusterIP Is Usually the Internal Application Entry Point

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api-internal
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Internal client Pods call `http://api-internal:80`; if backend Pods listen on 8080, packets are forwarded to `PodIP:8080`. No NodePort is created.

### 3.2. NodePort Adds Entry Through Nodes

With a NodePort Service, the cluster normally provides **both `ClusterIP:port` and `NodeIP:nodePort`**. That does not mean the `nodePort` is Internet-accessible: reachability still depends on node addressing, host/cloud firewalls, routing, and network policies.

### 3.3. LoadBalancer Does Not Always Require NodePort in Every Implementation

With `type: LoadBalancer`, Kubernetes/providers can provision an external load balancer. The default model typically **allocates a NodePort** as the LB's node entry path, forwarding onward to endpoints. However, LB implementations supporting direct-to-Pod routing or alternative paths can use:

~~~yaml
spec:
  type: LoadBalancer
  allocateLoadBalancerNodePorts: false
~~~

Disabling NodePort allocation **is appropriate only when the LB implementation does not require NodePorts**. Never copy this setting assuming every cloud load balancer will continue working. For a Service that already had a NodePort, changing the field does not necessarily release previously allocated `nodePort` values automatically; check and handle per API/provider procedures.

LoadBalancers may require a cloud-controller-manager, operator, MetalLB, or other infrastructure. Seeing `EXTERNAL-IP: <pending>` in `kubectl get svc` does not prove `port`/`targetPort` mappings are wrong; check the controller, quotas, permissions, and LB infrastructure.

### 3.4. Ingress and Gateway API Operate at a Higher Layer

Ingress/Gateway resources typically use hostnames, HTTP paths, and TLS, routing to a **Service name + Service port**:

~~~text
HTTPS client → Gateway/Ingress listener :443
  → HTTPRoute/Ingress backendRef: Service web, port 8080
  → Service dataplane / EndpointSlice
  → PodIP:targetPort 80
~~~

In Ingress/Gateway backend declarations, the port is normally the **Service port** (or Service port name per API), **not the `nodePort`** and not necessarily the `containerPort`. Some controllers route directly to endpoints instead of hopping through ClusterIP, yet at the API level, backends are still referenced via Service and Service port.

## 4. What Happens When Calling ClusterIP:port?

Suppose Deployment `web` has two Ready Pods:

~~~text
Service web:
  ClusterIP 10.96.120.40
  port 8080
  targetPort 80

Pod web-a: 10.244.1.17:80
Pod web-b: 10.244.2.19:80
~~~

A client opens TCP to `10.96.120.40:8080`. The Service dataplane uses Service and endpoint state to select a backend, such as `10.244.2.19:80`. Packets are translated/routed to the target Pod accordingly, and responses return to the client.

~~~mermaid
sequenceDiagram
    participant CL as Client Pod
    participant DNS as CoreDNS
    participant DP as Service dataplane
    participant EP as Backend Pod
    CL->>DNS: Resolve web.demo.svc
    DNS-->>CL: ClusterIP 10.96.120.40
    CL->>DP: TCP to ClusterIP:8080
    DP->>EP: Select endpoint PodIP:80
    EP-->>CL: TCP response via dataplane path
~~~

### 4.1. A Service Is a Stable Address, Not a "Listening" Process

A Service has a **virtual IP** and port; there is no application container inside the Service object running a listener. Some implementations program network rules to handle traffic; others use eBPF or integrated dataplanes. Consequently, tools like `ss -lnt` on a node may **show no process LISTENing on `ClusterIP:port` or `nodePort`** even while the Service works normally. Never conclude "the port isn't open" solely because no userspace listener appears on the node.

### 4.2. Who Selects Backend Pods?

A Service specifies a `selector` (e.g., `app: web`) so controllers maintain **EndpointSlices** containing endpoint addresses, ports, and serving conditions. The dataplane watches Services/EndpointSlices per its implementation and forwards traffic to eligible endpoints.

Kubernetes does not require Pods to share names or nodes. When a Deployment rollout creates new Pods and deletes old ones, the Service retains `web:8080` while the endpoint list updates with Ready Pods.

### 4.3. CNI Role Differs from Service Dataplane Role

The CNI/networking solution allocates Pod IPs and provides Pod-to-Pod connectivity. The Service dataplane translates **Service IP:port** to an eligible backend **Pod IP:targetPort**. Both layers may be implemented by the same product, yet they must not be conflated:

- Cross-node Pod IP traffic fails: inspect CNI routes/overlay, policies, MTU, node firewalls.
- Pod IP traffic works, Service VIP fails: inspect selector, EndpointSlice, Service port, kube-proxy/eBPF service translation.
- VIP by IP works, Service name fails to resolve: inspect DNS/CoreDNS and egress NetworkPolicies to DNS.

## 5. Numeric vs. Named `targetPort`

### 5.1. Numeric targetPort

~~~yaml
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Every eligible endpoint of this Service receives traffic on port **8080**, regardless of whether the PodSpec declares `containerPort`. The application must actually listen on that port.

### 5.2. Named targetPort

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: web-http
~~~

Pod version A:

~~~yaml
containers:
  - name: app
    image: example.invalid/web:v1
    ports:
      - name: web-http
        containerPort: 8080
        protocol: TCP
~~~

Pod version B:

~~~yaml
containers:
  - name: app
    image: example.invalid/web:v2
    ports:
      - name: web-http
        containerPort: 9090
        protocol: TCP
~~~

*`example.invalid` is an illustrative domain, not a deployable image.* If both versions match the selector labels and are Ready, Service `port: 80` can route to endpoint A on `:8080` or B on `:9090`, because each Pod defines the same port name `web-http` mapped to its respective port number. EndpointSlices may reflect different endpoint/port groups.

This is a major advantage during rolling updates that change an application's listening port without forcing clients to change `Service.port`. However, omitting the proper `containerPort.name` prevents the system from resolving the named `targetPort` per Pod. The app must still be configured to listen on the declared port.

### 5.3. Multi-Port Services

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api
spec:
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http-app
    - name: metrics
      protocol: TCP
      port: 9090
      targetPort: metrics-app
~~~

When a Service has multiple ports, **name every port** so APIs, controllers, and operators can distinguish them. Named `targetPort` values must match backend container port names. Two Service ports can forward to two different containers **in the same Pod**, because containers within a Pod share a network namespace.

### 5.4. Protocol Is Also Part of the Port Definition

Service ports carry a `protocol` such as `TCP` or `UDP`, and some cluster/network implementations support `SCTP` under appropriate conditions. TCP 53 and UDP 53 are neither the same socket nor testable in the same way.

~~~yaml
ports:
  - name: dns-udp
    protocol: UDP
    port: 53
    targetPort: 5353
  - name: dns-tcp
    protocol: TCP
    port: 53
    targetPort: 5353
~~~

Never use HTTP/TCP `curl` to claim a UDP Service is broken, and never expect a NetworkPolicy specifying `protocol: TCP` to automatically allow UDP on the same port number. Dual-stack, mixed-protocol, or SCTP setups require compatibility checks for your cluster and dataplane version.

## 6. Where Does a NodePort Actually Accept Traffic?

A typical NodePort Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-external
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 80
      nodePort: 31080
~~~

Under common Service dataplane defaults, clients can connect to `NodeIP:31080` on **any node with an appropriate network path**, not only the node running a `web` Pod. The dataplane on the receiving node can forward traffic to an endpoint on that node or on another node.

### 6.1. Is nodePort Exposed on Every Interface of a Node?

It depends on Service proxy/dataplane configuration. Default implementations typically serve NodePorts on multiple node addresses; settings such as `nodePortAddresses`/`--nodeport-addresses` (or equivalents) can restrict which node addresses accept NodePort traffic. Host firewalls, cloud security groups, routing, and infrastructure policies still determine who can actually reach them.

**Never claim NodePorts are always reachable from the Internet.** Private node IPs, blocking firewalls, proxy policies, or address restrictions can limit a NodePort to internal networks. Conversely, on nodes with public IPs and permissive firewalls, NodePort can **unintentionally expose endpoints widely**.

### 6.2. Why Does Every Node Expose the NodePort Even When Backends Run Elsewhere?

With `externalTrafficPolicy: Cluster`, the receiving node's dataplane can select an endpoint on a different node. This makes NodePort convenient behind an external LB that only needs routes to nodes.

~~~text
Client 203.0.113.10
    ↓ TCP node-b:31080
Node B: NodePort Service dataplane
    ↓ selects endpoint on Node A
Pod web-a on Node A:80
    ↓ response via dataplane and reverse NAT if applicable
Client
~~~

These addresses illustrate the flow, not real cluster networking. Source NAT may prevent the backend from seeing the original client IP depending on the mode/implementation.

### 6.3. What If nodePort Is Omitted?

On a `type: NodePort` Service, you may omit `nodePort`:

~~~yaml
ports:
  - name: http
    port: 8080
    targetPort: 80
~~~

The API server selects an available port from the allowed range and populates `spec.ports[].nodePort`. **Read the Service back** to see the allocated port. Never guess that the API will pick 31080 or any fixed number.

In shared clusters, **avoid requesting a fixed `nodePort`** unless necessary. When a stable port is required for firewalls or LBs, allocate it through a port-ownership process to avoid colliding with other Services and manage changes/rollbacks properly.

### 6.4. NodePort Remains an L4 Entrypoint

NodePort serves the Service's protocol and port; by itself it **does not route by HTTP hostname, URL path, JWT identity, or TLS certificate**. L7 needs require Gateway/Ingress, an application reverse proxy, or an appropriate solution. An open NodePort does not imply traffic is encrypted or authenticated.

## 7. externalTrafficPolicy: Cluster and Local

`spec.externalTrafficPolicy` controls how a NodePort or LoadBalancer Service handles **external traffic**. Two common values:

| Policy | When External Packet Arrives at a Node | Advantages | Risks or Trade-Offs |
| --- | --- | --- | --- |
| **Cluster** (common default) | Can select any eligible endpoint across the cluster | Uses all Ready backends; does not require receiving node to have a local Pod | May add cross-node hop; source IP may be SNATed/masked depending on dataplane |
| **Local** | Uses only **local endpoints on the receiving node** | Often preserves client source IP and avoids cross-node hop at Service layer | Nodes without local endpoints typically drop/refuse traffic; LB must target right nodes |

### 7.1. Cluster Example

~~~mermaid
flowchart LR
    CLIENT["External client"] --> NB["Node B : nodePort"]
    NB -->|"Cluster policy may select cross-node"| NA["Node A"]
    NA --> PA["Pod web-a:targetPort"]
~~~

Node B does not need a local `web` Pod to forward traffic to the `web` Pod on Node A when dataplane/routing allows.

### 7.2. Local Example

~~~mermaid
flowchart LR
    CLIENT["External client"] --> NB["Node B : nodePort"]
    NB --> CHECK{"Does Node B have a local Ready endpoint?"}
    CHECK -->|"Yes"| PB["Pod web-b on Node B"]
    CHECK -->|"No"| DROP["Does not serve Service traffic on Node B"]
~~~

With `Local`, if backend Pods run only on Node A while a client hits `NodeB:nodePort`, requests can fail even though `NodeA:nodePort` works. This is **expected policy behavior**, not a CNI bug.

### 7.3. Limitations of Client IP Preservation

In many implementations, `Local` lets backends see the original client source IP because cross-node SNAT is avoided. However, the IP seen by the backend still depends on upstream LBs, reverse proxies, CDNs, tunnels, NAT devices, and dataplane support. If traffic arrives through an HTTP LB, the TCP socket IP may be the LB's address; handle trusted headers like `X-Forwarded-For` within a defined trust boundary rather than trusting arbitrary client-sent headers.

### 7.4. External Load Balancer Health Checks

When `type: LoadBalancer` and `externalTrafficPolicy: Local` are used, Kubernetes/providers can expose `healthCheckNodePort` so the LB detects which nodes have ready local endpoints. `healthCheckNodePort` **is not the app's `targetPort`** and does not automatically create health checks for plain NodePort Services. Exact behavior depends on the cloud controller/LB implementation.

Do not copy a fixed `healthCheckNodePort` number into every Service. In many cases the system allocates it automatically; check API, provider, and Service constraints.

### 7.5. Which Policy Should You Choose?

Choose `Cluster` when you prioritize cluster-wide backend utilization, accept an extra hop, and want NodePort working across reachable nodes. Consider `Local` when preserving client source IP matters and your LB/node routing knows **which nodes host local endpoints**. When Deployment replicas are fewer than cluster nodes, `Local` leaves some nodes unable to serve external traffic; design health checks, node selection, and replica counts accordingly.

## 8. EndpointSlice, Selectors, and Readiness: Why Right Ports Still Fail

A Service does not contain the application itself. It **selects backends** via `spec.selector`, and controllers maintain EndpointSlices describing observed endpoints.

Example:

~~~yaml
metadata:
  labels:
    app: web
---
spec:
  selector:
    app: web
~~~

If Pods carry `app: frontend` while the Service selector requires `app: web`, Kubernetes will not add those Pods as endpoints for the Service. DNS may still return the ClusterIP, yet no valid backends exist to serve requests.

### 8.1. Inspecting EndpointSlices

~~~bash
kubectl -n <NAMESPACE> get service <SERVICE_NAME> -o yaml
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> describe service <SERVICE_NAME>
~~~

EndpointSlice shows endpoint addresses, port/protocol, and conditions such as `ready`, `serving`, and `terminating` depending on version and Service type. Never rely solely on Pod `Running`: a Pod that is not `Ready` may be excluded from normal traffic endpoints.

### 8.2. How Readiness Probes Affect Endpoints

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
~~~

If the probe points to a nonexistent path (HTTP 404) or the app is not ready yet, the Pod becomes `Ready=False`; the Service will not send new traffic to unready endpoints in the default model. Misconfigured readiness can leave **the entire Service without backends** even while containers are Running.

Options like `publishNotReadyAddresses` or endpoint `serving/terminating` fields have specialized semantics, particularly for stateful apps or graceful termination. Never enable `publishNotReadyAddresses` just to "quiet DNS errors" without understanding the impact of sending traffic to unready Pods.

### 8.3. Named targetPort Can Produce Different Endpoint Port Groups

If a Service has `targetPort: web-http`, one Pod defines `web-http:8080`, and another defines `web-http:9090`, the controller can create EndpointSlices with each Pod's respective port. Conversely, omitting the port name on a newer Pod version can prevent traffic from routing as intended to new replicas.

### 8.4. Selectorless Services Are an Advanced Case

Kubernetes permits a Service without `selector`, in which case EndpointSlices **are not auto-populated from Pod labels**. Operators or controllers must supply appropriate endpoints while obeying address and permission rules. Never delete a production Service's selector to experiment, as it alters discovery and routing.

## 9. DNS: Which Address Does a Service Name Resolve To?

For a ClusterIP Service:

~~~text
Short name in namespace:   web
Namespaced name:           web.demo
Full Service name:         web.demo.svc.cluster.local
A/AAAA record:             ClusterIP per matching IP family
Service HTTP port:         8080 (chosen by client, not included in A record)
~~~

The `cluster.local` suffix is a **common example** and may differ on real clusters. Pod resolvers use `/etc/resolv.conf`, `dnsPolicy`, search domains, and cluster DNS. When calling from another namespace, use a namespaced name such as `web.demo` to avoid accidentally resolving a same-named Service in the caller's namespace.

### 9.1. DNS Does Not Translate port to targetPort

~~~text
Client resolves web.demo.svc → 10.96.120.40
Client connects              → 10.96.120.40:8080
Dataplane forwards           → 10.244.1.17:80
~~~

CoreDNS normally returns IP/DNS records; forwarding to backends is the Service dataplane's job. If DNS resolves correctly yet the Service returns connection refused or timeouts, inspect Service/EndpointSlice/app before restarting CoreDNS.

### 9.2. DNS SRV Records for Named Ports

For a Service with a **named** port like `name: http`, DNS can serve an SRV record:

~~~text
_http._tcp.web.demo.svc.cluster.local
~~~

SRV records describe the **Service port** and target host per Service type; for a ClusterIP Service, they reference the Service name and declared port, such as 8080—**they do not automatically return `nodePort`**. For a headless Service, records can point to eligible endpoint/Pod names. Most HTTP clients do not query SRV records automatically, so applications still configure `:8080` or select the port explicitly.

### 9.3. Headless Services Differ from ClusterIP Services

With `clusterIP: None`, Service DNS can return individual endpoint/Pod addresses instead of a virtual ClusterIP. Clients/applications may have to pick endpoints and manage connections themselves; `port` and `targetPort` semantics still matter, yet **you must not apply the VIP DNAT diagram verbatim** to headless Services.

### 9.4. Separate DNS Checks from HTTP Checks

~~~bash
kubectl -n <NAMESPACE> exec <CLIENT_POD> -- nslookup <SERVICE_NAME>
kubectl -n <NAMESPACE> exec <CLIENT_POD> -- cat /etc/resolv.conf
~~~

Successful name resolution verifies only DNS; still test TCP/HTTP to the Service port. Conversely, if `Pod→PodIP` succeeds while Service name resolution fails, check CoreDNS, resolver config, or egress NetworkPolicies blocking DNS rather than CNI Pod routing.

## 10. Pitfalls with Multi-Port Design and Rolling Updates

### 10.1. Mismatch Between Service Port and App Port

~~~text
App listens on:               PodIP:8080
Service port:                 80
Service targetPort:           9090  ← wrong
Client calls ServiceIP:80:    DNS OK, Service object OK,
                              yet endpoints receive traffic at PodIP:9090
                              where nothing is listening
~~~

Fix **`targetPort`** to match the real app port or update app configuration. Do not change `port` "just to match `containerPort`" if clients already depend on a stable Service port.

### 10.2. Image Update Changes the App's Listening Port

Version A listens on 8080; version B listens on 9090. If the Service hardcodes `targetPort: 8080`, Pod B may appear Ready (if its readiness probe checks the new port) while receiving Service traffic on the wrong port. Better practices:

- Keep the listening port stable, or
- Use a consistent **named `targetPort`** (`targetPort: web-http`) and have Pod A/B declare their respective `containerPort` numbers, or
- Plan Service/endpoint transitions explicitly and test before rollout.

### 10.3. Adding a Metrics Port Does Not Mean Exposing It Externally

If a container exposes `metrics: 9090`, create a separate internal **ClusterIP Service** for metrics rather than adding a public NodePort or LoadBalancer. Exposing unauthenticated metrics via NodePort can leak workload and infrastructure details.

### 10.4. One NodePort for Multiple Hostnames?

NodePort at L4 cannot distinguish `Host: a.example.com` from `Host: b.example.com`. To share a single entrypoint across hostnames or paths, use Gateway/Ingress or a reverse proxy supporting HTTP/TLS routing, routing onward to the respective **Service ports**.

### 10.5. Session Affinity Does Not Pin a Backend Forever

Services support `sessionAffinity: ClientIP` and `sessionAffinityConfig.clientIP.timeoutSeconds`. This can influence backend selection for client flows, yet it does not replace data persistence, authentication sessions, or absolute sticky routing across endpoint churn, NAT, or proxied client IPs. Never use it in place of a centralized session store or StatefulSet identity.

## 11. Lab: Observing port and targetPort on a ClusterIP Service

This lab uses a dedicated namespace **`service-ports-lab`** and does not open a NodePort by default. The Nginx app listens on **80**; the internal Service exposes **8080**; the BusyBox client calls `web:8080`. No changes to node networking, CNI, or system namespace Services are required.

### 11.1. Prerequisites and Preflight

You need a test cluster, `kubectl`, and permissions to create namespaces/Deployments/Services/Pods. Nodes must be able to pull Nginx/BusyBox images or an appropriate registry mirror. On clusters with strict PodSecurity/NetworkPolicy, use approved images and `securityContext` settings; **never relax cluster-wide policies just to run a lab**.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace service-ports-lab
~~~

Before executing commands, verify this is a **dedicated lab namespace** and not a production context.

### 11.2. Create the Deployment, Service, and Client

Save as `service-ports-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: service-ports-lab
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
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http-app
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http-app
            periodSeconds: 5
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
  namespace: service-ports-lab
  labels:
    app: web
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http-app
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: service-ports-lab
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

Note that the Service's `targetPort: http-app` is the **Pod port name** (`containerPort: 80`); clients must still call **Service port 8080**.

~~~bash
kubectl apply -f service-ports-lab.yaml
kubectl -n service-ports-lab rollout status deployment/web --timeout=180s
kubectl -n service-ports-lab wait --for=condition=Ready pod/client --timeout=180s
kubectl -n service-ports-lab get deployments,services,pods -o wide
~~~

If the rollout times out, inspect `kubectl describe pod` and Events before assuming the Service port is wrong while the app is not yet Ready.

### 11.3. Inspect Service Ports and Backend EndpointSlices

~~~bash
kubectl -n service-ports-lab get svc web \
  -o custom-columns='NAME:.metadata.name,TYPE:.spec.type,CLUSTERIP:.spec.clusterIP,SVC_PORT:.spec.ports[*].port,TARGET:.spec.ports[*].targetPort,NODEPORT:.spec.ports[*].nodePort'

kubectl -n service-ports-lab get pods -l app=web -o wide
kubectl -n service-ports-lab get endpointslices \
  -l kubernetes.io/service-name=web -o yaml
~~~

Expected:

~~~text
Service web:
  type       = ClusterIP
  port       = 8080
  targetPort = http-app
  nodePort   = none

EndpointSlice web:
  addresses  = IPs of Ready web Pods
  port       = 80 (resolved from name http-app)
~~~

Unready Pods, terminating Pods, or special policies may alter endpoint conditions at a given moment. Inspect `conditions` and Deployment `readyReplicas`.

### 11.4. Test DNS and the Correct Port

~~~bash
kubectl -n service-ports-lab exec client -- nslookup web
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- http://web:8080/
~~~

Expected: default Nginx HTML. This test verifies the path:

~~~text
client → DNS web → ClusterIP:8080 → endpoint PodIP:80 → Nginx
~~~

**You do not need** to open a NodePort for internal Pods to call the Service.

### 11.5. Test the Wrong Service Port

~~~bash
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- http://web:80/
~~~

Because the lab Service only exposes `port: 8080`, requests to `web:80` **normally fail** since no Service listener exists on port 80. Exact failure mode (timeout or connection refused) depends on the dataplane. This demonstrates that **Service DNS only returns an address; it does not forward arbitrary ports on the ClusterIP to backends**.

### 11.6. Compare Against Direct Pod IP

Using a Bash/Unix shell, pick one backend:

~~~bash
WEB_POD=$(kubectl -n service-ports-lab get pods \
  -l app=web -o jsonpath='{.items[0].metadata.name}')
WEB_IP=$(kubectl -n service-ports-lab get pod "$WEB_POD" \
  -o jsonpath='{.status.podIP}')

echo "Selected backend Pod: $WEB_POD"
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"
~~~

Expected: direct `PodIP:80` succeeds because Nginx listens on 80. Comparing this with `Service:8080` highlights **two different port numbers reaching the same backend**.

If the cluster is dual-stack and `PodIP` is IPv6, URLs require square brackets around IPv6 literals; the Bash commands above assume IPv4 `PodIP`. In PowerShell, adjust variable syntax and line continuations accordingly.

### 11.7. Optional Lab: Create a Service with a Wrong targetPort for Diagnosis

Do not modify the working `web` Service. Create a **separate Service** `web-wrong-port` in the lab namespace:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-wrong-port
  namespace: service-ports-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: 9999
~~~

Save as `wrong-port.yaml`, then:

~~~bash
kubectl apply -f wrong-port.yaml
kubectl -n service-ports-lab get endpointslices \
  -l kubernetes.io/service-name=web-wrong-port -o wide
kubectl -n service-ports-lab exec client -- \
  wget -T 5 -qO- http://web-wrong-port:8080/
~~~

EndpointSlice contains **Pod addresses with port 9999**, because the selector is still valid; Nginx does not listen on 9999, so requests fail under normal lab conditions. This is a `targetPort` error, not DNS or missing Pod IPs.

~~~bash
kubectl -n service-ports-lab delete service web-wrong-port
~~~

## 12. Optional Lab: NodePort Only on an Isolated Cluster Permitted to Open Ports

**This step is optional.** NodePort can open access to applications on nodes, so **run it only on a test cluster you administer and where you understand firewall/network exposure**. If your environment forbids NodePort, skip this entire section; the ClusterIP lab is sufficient to understand `port` and `targetPort`.

### 12.1. Create a Separate NodePort Service

Save `web-nodeport.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-nodeport
  namespace: service-ports-lab
spec:
  type: NodePort
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http-app
      # Omit nodePort: the API server allocates an available port.
~~~

~~~bash
kubectl apply -f web-nodeport.yaml
kubectl -n service-ports-lab get service web-nodeport -o wide
kubectl -n service-ports-lab get service web-nodeport \
  -o jsonpath='{.spec.ports[0].nodePort}{"\n"}'
~~~

Suppose Kubernetes returns `nodePort=31234` (illustrative only). Then:

~~~text
In-cluster:  http://web-nodeport:8080/
Via node:    http://<NODE_REACHABLE_IP>:31234/
Backend:     Pod web-<suffix> running Nginx on port 80
~~~

**Do not hardcode 31234** into runbooks: read the actual `nodePort` assigned to your Service.

### 12.2. Test NodePort from an Authorized Network

Identify a node and an address that your **test machine is allowed** to reach:

~~~bash
kubectl get nodes -o wide
kubectl -n service-ports-lab get pods -l app=web -o wide
~~~

If the test machine has `curl` and network reachability to the node, use the actual address and port:

~~~bash
# Replace both placeholders with a reachable node address and allocated nodePort.
curl --connect-timeout 5 "http://<NODE_REACHABLE_IP>:<ALLOCATED_NODEPORT>/"
~~~

If the request fails, do not immediately assume the Service is broken: the test machine may lack a route to the NodeIP, firewalls/security groups may block it, `nodePortAddresses` may restrict listeners, `externalTrafficPolicy: Local` may lack a local endpoint, or backends may not be Ready. **Never open public firewalls or assign public IPs** just to make an example pass.

### 12.3. Do Not Confuse Three Different Test Paths

| Test Method | Address | What It Verifies |
| --- | --- | --- |
| From client Pod | `http://web-nodeport:8080` | ClusterIP Service port and backend targetPort |
| From machine with route to node | `http://NodeIP:AllocatedNodePort` | NodePort ingress, firewall/routing, Service backend |
| From client Pod to Pod IP | `http://PodIP:80` | Pod-to-Pod connectivity and app listening port |

Do not use `kubectl port-forward` as proof that a NodePort is permitted through firewalls: port-forward tunnels through the API/kubelet connection, which is a **different path** from `NodeIP:nodePort`.

### 12.4. Clean Up NodePort Immediately After Learning

~~~bash
kubectl -n service-ports-lab delete service web-nodeport
kubectl -n service-ports-lab get services
~~~

Confirm the NodePort Service is gone before finishing. Deleting the Service releases its Kubernetes `nodePort` allocation; however, any external firewall rules created by an administrator **are not automatically cleaned up**. This lab does not require modifying firewalls.

## 13. Troubleshooting Along the Packet Path

Safe read-only commands:

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get services -o wide
kubectl -n <NAMESPACE> describe service <SERVICE_NAME>
kubectl -n <NAMESPACE> get pods --show-labels -o wide
kubectl -n <NAMESPACE> get endpointslices \
  -l kubernetes.io/service-name=<SERVICE_NAME> -o wide
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

### 13.1. Symptom Table

| Symptom | Common Cause | Investigation Path |
| --- | --- | --- |
| `nslookup web` returns no IP | Wrong namespace/name, DNS/CoreDNS, or NetworkPolicy blocking DNS | `/etc/resolv.conf`, Service name, CoreDNS |
| DNS returns ClusterIP but HTTP to Service fails | No Ready endpoints, wrong Service port, `targetPort`, app listener, or dataplane | `get svc/endpointslices`, direct Pod IP |
| Direct `PodIP:80` works, `ServiceIP:8080` fails | Selector/EndpointSlice, Service port/protocol, service proxy/eBPF | Check each port, readiness, dataplane |
| Service port 80 fails, port 8080 works | Client using wrong `Service.port` | `kubectl get svc -o yaml` |
| Endpoints show port 9999 while app listens on 80 | Wrong numeric `targetPort` | Fix `targetPort`, observe EndpointSlice |
| EndpointSlice is empty | Selector mismatch, no matching Pods, or selectorless Service | Pod labels, Service selector, and conditions |
| Endpoints have addresses with `ready=false` | Readiness failing, Pod terminating, or special policy | `describe pod`, probes, and EndpointSlice conditions |
| Named `targetPort` fails to resolve | Pod missing `containerPort` name or protocol/name mismatch | PodSpec per version and EndpointSlice ports |
| NodePort works on node A, fails on node B | `externalTrafficPolicy: Local` lacking local endpoint, or route/firewall/node dataplane | Policy, Pod node placement, node conditions |
| NodePort unreachable from Internet | Private Node IP, firewall/SG blocking, no external routing | Check network path; do not expose publicly carelessly |
| NodePort allocated yet cluster has no Ready Pods | Scheduler/probes/image/runtime failure | Deployment Ready, Events, endpoint conditions |
| `type: LoadBalancer` EXTERNAL-IP Pending | LB/cloud controller, quota, policy/provider error | Service events, cloud/LB operator logs |
| App loses original client IP | `externalTrafficPolicy: Cluster`/SNAT/LB proxy | Packet path, proxy headers, and trust policy |
| Failures occur only on large packets | MTU/CNI path or TLS/proxy | Direct cross-node PodIP, MTU, and dataplane |
| App rollout port change breaks Service intermittently | Old numeric `targetPort` or inconsistent port names | PodSpec per version, named ports, EndpointSlice |

### 13.2. Inside-Out Verification Workflow

1. **Application:** Is Nginx/API listening on the right port and bind address? Any errors in logs/probes?
2. **Pod IP:** Does the Pod have an IP, is it Ready, and does direct `PodIP:targetPort` succeed?
3. **Service selector and EndpointSlice:** Are there Ready endpoints with the right port/protocol and expected backends?
4. **Service port:** Are clients calling the right `ClusterIP:port` or `service-name:port`?
5. **DNS:** Does the Service name resolve to the expected address/namespace? If direct VIP works while the name fails, focus on DNS.
6. **NodePort/external policy:** If accessed externally, do routes to NodeIP, firewalls, and `nodePort` match? Is policy `Cluster` or `Local`?
7. **LoadBalancer/Ingress/Gateway:** If present, check health checks, listeners, backend Service port routing, and TLS/HTTP policies.
8. **Re-verify after changes:** Confirm Ready backends, error rate, latency, multi-node routing, and no leftover NodePorts.

### 13.3. Do Not Use Only ping to Test TCP Ports

ICMP may be blocked by firewalls/NetworkPolicies or handled differently from TCP traffic; a Pod may drop ping while HTTP works fine. Test with the application's actual **protocol + IP + port**, such as HTTP via `wget`/`curl`. Also, an HTTP 404/503 indicates the connection reached an app or proxy, unlike a TCP timeout.

### 13.4. Do Not Judge from Node LISTEN Sockets Alone

NodePort/ClusterIP Services can be implemented via iptables/IPVS/nftables/eBPF without any userspace process binding the NodePort. Thus `netstat`/`ss` on a node is not a definitive test of Service functionality. Prefer the Service/EndpointSlice APIs, real path connectivity tests, and logs of the active dataplane.

## 14. Security When Exposing NodePort/LoadBalancer

NodePort can expand the attack surface because a Service is exposed across reachable nodes. For production applications:

- **Expose only when needed:** internal apps should default to ClusterIP and Service DNS.
- **Define trust boundaries:** private/public NodeIPs, routing, firewalls/security groups, VPNs, `nodePortAddresses`, and allowed clients.
- **Do not treat open ports as auth:** apps still need authentication, authorization, and TLS/mTLS per data sensitivity.
- **Do not use NodePort as a WAF/Gateway:** for HTTP hostname/path/TLS policies, use an appropriate application-layer controller.
- **Restrict traffic:** ingress/egress NetworkPolicies if CNI enforces them; do not confuse NetworkPolicy with host firewalls or cloud security groups.
- **Manage TLS explicitly:** `Service port: 443` is just a number; **it does not enable TLS**. Terminate TLS at the app, proxy, or Gateway/Ingress per architecture.
- **Isolate metrics/admin ports:** never expose unprotected admin, debug, or metrics ports on a public NodePort.
- **Protect `kube-system`:** never edit or delete `kube-proxy` or CNI DaemonSets to "reset Services" without an infrastructure runbook.
- **Audit changes:** review Service `type`, `nodePort`, `externalTrafficPolicy`, `externalIPs`, and LB annotations in GitOps/admission controls.
- **Plan capacity:** `Local` requires local endpoints and LB health checks; `Cluster` can add cross-node hops affecting source IP and latency.

### 14.1. externalIPs Is Not NodePort

`spec.externalIPs` lets a Service accept traffic on one or more external IPs **if the cluster network already routes those IPs to nodes**. Kubernetes does not allocate or advertise `externalIPs` the way an LB controller can. This field can introduce routing or tenant isolation vulnerabilities if unguarded by admission control; do not use it arbitrarily as a substitute for NodePort or LoadBalancer.

### 14.2. Dual-Stack and IPv6 Addresses

Services can support IPv4, IPv6, or dual-stack per `ipFamilyPolicy`/`ipFamilies` and cluster capabilities. Clients calling an IPv6 literal must enclose it in brackets in URLs, e.g., `http://[2001:db8::10]:8080/`. NodePort, firewalls, DNS A/AAAA, CNI, and dataplane must all support the chosen IP family. Do not assume IPv6 works simply because IPv4 NodePort works.

## 15. Case Study: Service DNS Works, NodePort Fails on One Node

**Context:** Deployment `checkout` has two replicas, both scheduled on node A due to Pod node affinity or resources. Service `checkout` is NodePort, `port: 8080`, `targetPort: 8081`, `nodePort: 31500`, `externalTrafficPolicy: Local`.

Symptoms:

~~~text
Backend Pods:
  checkout-a → node A, listens 8081, Ready=True
  checkout-b → node A, listens 8081, Ready=True

Service:
  ClusterIP:8080 → OK inside cluster
  NodeA:31500    → OK
  NodeB:31500    → TIMEOUT / unserved
~~~

### Analysis

DNS and ClusterIP work, `targetPort` points to the right process on 8081, and EndpointSlice has Ready backends. `externalTrafficPolicy: Local` prevents node B from **selecting endpoints on node A**. With no local backend, NodePort on B will not serve traffic; this is the expected policy behavior.

**Remediation options depending on goals:**

1. If source IP preservation is not required, consider `externalTrafficPolicy: Cluster` so traffic entering B can reach backends on A, after assessing SNAT and cross-node hops.
2. If `Local` is required, spread replicas across all LB-targeted nodes and configure LB health checks to avoid nodes lacking local endpoints.
3. Do not change `nodePort` or `targetPort` when the cause is **no local endpoints on B**.
4. Verify with `get pods -o wide`, EndpointSlices, Service policy, and connectivity from the actual entry point; observe real source IPs at the app/proxy.

### Another Case: targetPort Mismatch During Rolling Update

A Service has `port: 8080, targetPort: 8081`; app v1 listens on 8081, while v2 moves to 9090. While both v1 and v2 are Ready, clients see **intermittent failures** whenever v2 backends are chosen. Defining a consistent container port name `app-http` and using `targetPort: app-http` resolves this if controllers/EndpointSlices and apps are configured properly. Even then, readiness probes must genuinely verify each version's listener.

## 16. Self-Check Questions

**1. A Service has `port: 8080`, `targetPort: 80`; which port do internal clients call?**  
Call **8080** on the Service name or ClusterIP. Backends receive traffic on Pod IP port 80.

**2. Does NodePort 31080 mean the app must listen on 31080 inside the container?**  
No. External clients call `NodeIP:31080`, while backends receive traffic on `targetPort`, e.g., 80.

**3. Does declaring `containerPort: 9090` automatically make the app listen on 9090?**  
No. It is metadata and port naming for mapping; the process itself must bind and listen.

**4. If a Service omits `targetPort`, what is the default destination?**  
Normally **equal to `port`**. It does not automatically switch to `containerPort` if the numbers differ.

**5. Does a NodePort Service still have a ClusterIP for internal Pods?**  
Normally yes. Pods call `ServiceIP:port`, while clients with routes to nodes call `NodeIP:nodePort`.

**6. Does DNS lookup of `web` return the `nodePort` number?**  
No. ClusterIP Service A/AAAA DNS records return addresses. SRV records for named ports describe the Service port, not a default NodePort.

**7. Why does `kubectl get svc` still show a ClusterIP when the Service selector is wrong?**  
The ClusterIP belongs to the Service object; a wrong selector yields zero matching endpoints without removing the Service IP.

**8. Is a Pod that is Running with Ready=False guaranteed to be selected as a Service backend?**  
No. Under default semantics, readiness controls EndpointSlice endpoint readiness; special policies like `publishNotReadyAddresses` behave differently.

**9. What is `targetPort: web-http` used for?**  
Kubernetes resolves the container port name `web-http` on each backend Pod to its port number; different Pod versions can use different numbers under the same name.

**10. With `externalTrafficPolicy: Local`, does NodePort work on a node without a local backend Pod?**  
Normally it does not serve traffic for that Service. The LB must send traffic only to nodes with local endpoints, or switch policies per goals.

**11. Does `externalTrafficPolicy: Cluster` guarantee backends always see the original public client IP?**  
No. Packets may traverse SNAT/LB/proxies that alter the source IP depending on the dataplane.

**12. Must a LoadBalancer Service always have a NodePort?**  
No. By default NodePorts are usually allocated, yet some implementations support `allocateLoadBalancerNodePorts: false` when the LB does not need NodePorts.

**13. Why does `kubectl port-forward service/web 8080:8080` not prove NodePort works?**  
Port-forward tunnels through the API/kubelet, bypassing the `NodeIP:nodePort`, firewall, and external policy path.

**14. An HTTP app listens on 80, the Service has `port: 8080, targetPort: 9999`, and EndpointSlice shows Pod addresses. Will requests succeed?**  
Normally no, because the dataplane sends traffic to `PodIP:9999` where nothing listens. A matching selector cannot rescue a wrong `targetPort`.

**15. Why shouldn't metrics/admin endpoints be exposed directly via NodePort?**  
It can expose endpoints on nodes beyond the intended network scope; use ClusterIP, RBAC/auth, policies/firewalls, and proper access architecture.

**16. An HTTPRoute/Gateway backend references port 8080 on a Service while the app listens on 80. Should `backendRef` specify 8080 or 80?**  
Per the Service port API contract, specify **8080**. The Service maps it onward to `targetPort: 80`.

## 17. Checklist and References

| Item to Check | Field / Command / Principle |
| --- | --- |
| Service port used by internal clients | `Service.spec.ports[].port` |
| Port used by backend Pods | `Service.spec.ports[].targetPort` |
| Port used by clients reaching nodes | `Service.spec.ports[].nodePort` when applicable to Service type |
| App port name inside Pod | `Pod.spec.containers[].ports[].name` |
| Port documented in PodSpec | `containerPort` does not create a listener |
| Node port bound to one Pod | `hostPort`, distinct from NodePort |
| Auto-allocated NodePort | `kubectl get svc -o jsonpath='{.spec.ports[0].nodePort}'` |
| Which backends are serving | `EndpointSlice` filtered by label `kubernetes.io/service-name` |
| Which Pods match selector | `Service.spec.selector` compared with Pod labels |
| Service DNS | `service.namespace.svc` and cluster DNS |
| DNS SRV port | Named Service ports; not NodePort |
| Endpoint conditions | Pod readiness, EndpointSlice `conditions` |
| External traffic scope | `externalTrafficPolicy: Cluster/Local` |
| NodePort address restriction | `nodePortAddresses` / dataplane configuration |
| Inspect Service | `kubectl get/describe svc` |
| Test Pod directly | `PodIP:targetPort` using protocol-appropriate tool |
| Inspect load balancer | Service events, LB controller/provider health |
| Safe default for internal apps | `type: ClusterIP`; avoid unnecessary NodePorts |

Official documentation to cross-check against your Kubernetes version and actual Service dataplane:

- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service types, `port`, `targetPort`, `nodePort`, named ports, and load balancers.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint IP/port, conditions, and controller integration.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — A/AAAA, SRV, namespaced names, and headless Services.
- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service virtual IP/dataplane, kube-proxy modes, and NodePort considerations.
- [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — backend Service ports and L7 routing.
- [Gateway API](https://gateway-api.sigs.k8s.io/) — Gateway/HTTPRoute and Service `backendRefs`.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — controlling ingress/egress by Pod/protocol/port.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — how readiness and graceful termination affect endpoint availability.

**Conclusion:** `port` is the port clients call on the **Service**, `targetPort` is the port on the **application inside Pods** receiving forwarded traffic, and `nodePort` is the port on **nodes** receiving external traffic when the Service type and dataplane permit. Safe operations require verifying **app listener → Pod IP → EndpointSlice/readiness → Service port → DNS → NodePort/LB/Gateway**, while controlling firewalls, exposure, and `externalTrafficPolicy`. Understanding each layer enables evidence-based deployment, updates, monitoring, and troubleshooting without opening unintended ports.
