# Tracing the Path from Source Pod Through Service to Destination Pod

## Learning Objectives

In the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module, a common scenario is when Pod `web` calls `http://api:8080` and times out, while Pod `api` remains in the `Running` state. If an investigator only sees that the Service has a `ClusterIP` and concludes "the network is working," or only looks at the PodIP and blames the CNI, they have missed the core questions: **where does the packet originate, which endpoint is selected, which node does it traverse, and which socket does it actually reach?**

This lesson guides you through **tracing the path from a source Pod through a Service to a destination Pod** along the chain **DNS → Service ClusterIP:port → endpoint selection → PodIP:targetPort → application → reply**, along with verification using `kubectl`, logs, counters, TCP probes, and bounded packet captures. The goal is evidence-based fault isolation, without changing Kubernetes, DNS, CNI, or NetworkPolicy configurations by guesswork.

After this lesson, you will be able to:

1. Draw and annotate the **source Pod, namespace, source PodIP, Service name/ClusterIP/port, EndpointSlice, selected PodIP:targetPort, source/destination node, and reply path**.
2. Distinguish between the **control plane** (Service, selector, EndpointSlice, API Server, controller, agent) and the **data plane** (packets, forwarding, translation, and routing).
3. Accurately read `port`, `targetPort` (name/number), `selector`, labels, readiness, and EndpointSlice conditions.
4. Explain the common model where a **Service VIP is mapped to a backend PodIP:targetPort**, while recognizing that kube-proxy and CNI eBPF implementations can differ.
5. Distinguish **same-node**, **cross-node**, overlay/native routing, and hairpin paths.
6. Interpret the return path and cases involving conntrack/DNAT/SNAT/sidecar without assuming a single NAT mode is universal.
7. Use `kubectl get/describe/logs/exec` in the right namespace to inspect each hop, prioritizing low-impact operations.
8. Distinguish **DNS NXDOMAIN, no ready endpoints, port mismatch, NetworkPolicy, TCP refused/timeout, TLS, or HTTP/gRPC**.
9. Write an incident report with UTC timestamps, flow tuples, capture locations, what has been proven, and hypotheses still needing verification.

> **Principle:** `Service ClusterIP` is a **logical service destination address**, not necessarily an IP assigned to an interface or a process listening on a node. `Pod Running` does not mean the Pod is **Ready** or that the backend app is listening on the right port.

## 1. Overall Diagram: Control Path and Packet Path

Suppose in namespace `shop` there is source Pod `web-7a`, Service `api`, and two destination Pods `api-a` and `api-b`.

~~~text
             CONTROL PLANE: metadata, does not carry HTTP packets
  Kubernetes API / Service controller / EndpointSlice controller
                          |
               Service api, selector app=api
                          |
          EndpointSlices containing api-a and api-b
                          |
               kube-proxy or CNI agent
                          |
                    programs dataplane

              DATA PLANE: path of the TCP connection
 +-------------------+          +---------------------+
 | Pod web-7a        |          | Service api         |
 | IP 10.244.1.12    |          | ClusterIP           |
 | namespace shop    |          | 10.96.20.50:8080    |
 +-------------------+          +---------------------+
          |                                |
          | DNS lookup api.shop.svc...     |
          | TCP to VIP:8080                |
          +------------------------------->|
                                           | endpoint selection
                                           v
                               +-------------------------+
                               | Pod api-a               |
                               | 10.244.2.21:9090        |
                               | app accepts TCP on :9090|
                               +-------------------------+
~~~

The **logical** path consists of the following steps:

1. Pod `web-7a` needs to connect to `api.shop.svc.cluster.local:8080`.
2. Cluster DNS typically returns the Service **ClusterIP**, for example `10.96.20.50`.
3. The TCP socket in the source Pod initiates a connection to **ClusterIP:Service port**.
4. The dataplane, programmed from Service/EndpointSlice information, selects a backend, for example `10.244.2.21:9090`.
5. The packet is routed via CNI to the destination Pod, either on the same node or across nodes.
6. The process inside the destination Pod must actually be listening on the appropriate address/port.
7. The response returns to the client following the corresponding route and NAT/flow state so that the connection remains valid.

The IPs `10.244.1.12`, `10.244.2.21`, and `10.96.20.50` are **illustrative examples only**, not fixed Kubernetes CIDRs.

### 1.1. The Control Plane Is Not a Hop That Receives Packets

The **Service object** describes IPs/ports/selectors. The **EndpointSlice** describes backend endpoint addresses/conditions/ports. The **controller** updates EndpointSlices from Pod readiness/labels when the Service uses a selector. The **dataplane agent** programs forwarding. HTTP requests **do not pass through the API Server or EndpointSlice object** in the standard ClusterIP model.

### 1.2. Conventions to Record on Every Diagram

| Component | Evidence to Record |
| --- | --- |
| Source Pod | Namespace, Pod name, PodIP, node |
| DNS | Queried name, returned record, A/AAAA family |
| Service | `type`, ClusterIP, `port`, protocol |
| Backend list | All EndpointSlices, endpoint address, port, conditions |
| Selected endpoint | PodIP:targetPort and the basis for identifying it |
| Dataplane | kube-proxy mode or CNI/eBPF implementation |
| Node path | Same-node, cross-node, overlay/native routing |
| Reply | Source/dest, NAT/conntrack if any, source IP seen by backend |
| Application | Listener, TLS/HTTP/gRPC logs/request ID |

**Distinguish a logical arrow from an actually observed packet.** If there is no packet trace or flow log yet, label it "assumed from configuration," not "traversed Node B" as an observed fact.

## 2. The Objects: Pod, Service, and EndpointSlice

### 2.1. Pod and Network Namespace

Regular containers in the **same Pod** share a network namespace and PodIP; they can call each other over `localhost:port` if a listener exists. **Two different Pods** normally have different network namespaces, so `127.0.0.1` inside the source Pod does not point to the destination Pod.

A Kubernetes **namespace** such as `shop` is an organizational scope for names and resources, distinct from a Pod's **Linux network namespace**. Two Pods in different Kubernetes namespaces can exchange packets according to network and policy rules; they are not automatically firewall-isolated simply by being in different namespaces.

### 2.2. Service

A typical `ClusterIP` Service includes:

- `metadata.name` and `metadata.namespace`.
- `spec.type: ClusterIP`.
- `spec.clusterIP` / `spec.clusterIPs` for the VIP by address family.
- `spec.ports[].port`: the **Service port** used by clients.
- `spec.ports[].targetPort`: the **backend port** as a number or name.
- `spec.ports[].protocol`: TCP/UDP/SCTP depending on configuration.
- `spec.selector`: labels selecting Pods when the Service uses a selector.

A Service **does not start an HTTP server on its own**, does not guarantee endpoints exist, and does not guarantee the backend process is healthy.

### 2.3. EndpointSlice

An EndpointSlice is a metadata structure carrying **backend endpoint addresses, ports/protocol, addressType, readiness/serving/terminating conditions, and nodeName/topology hints when present**. It normally carries the label `kubernetes.io/service-name=api` to associate it with the Service.

A Service can have **multiple EndpointSlices**; you must read all of them, not just one slice whose name looks similar to the Service. For a Service without a selector, EndpointSlices may be managed manually or by another controller; do not assume endpoints are always derived from Pod labels.

### 2.4. kube-proxy and CNI Implementations

Some clusters use **kube-proxy** with iptables/IPVS/nftables or another mode depending on the version. Other clusters may use a CNI/eBPF replacement for Service handling. Therefore:

- A Service VIP does not necessarily have a userspace socket in `LISTEN` state on the node.
- A fixed set of iptables chains does not have to exist on every node.
- Endpoint selection can occur at different hooks in the kernel or socket layer.
- NAT/conntrack can use different implementation mechanisms; **do not hardcode where DNAT happens** before verifying the dataplane.

The general model to remember is **logical service address → an eligible destination endpoint**.

## 3. YAML Reading Example: Service Port Differs from targetPort

This YAML is **for learning how to read configuration only**, not for deployment:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: web
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: app
          image: example.invalid/api:demo
          ports:
            - name: web
              containerPort: 9090
              protocol: TCP
~~~

Interpretation:

1. The source Pod calls `api:8080` because the **Service port is 8080**.
2. `targetPort: web` references the port name on the destination Pod; in this example, port `web` is **9090**.
3. The selected backend receives packets destined for **PodIP:9090**.
4. Declaring `containerPort: 9090` **does not open a socket automatically**. The application must actually listen on an appropriate address such as the PodIP or wildcard `0.0.0.0:9090`.
5. `selector app=api` matches Pod labels, but a **Running** Pod is not necessarily Ready/eligible.
6. The image `example.invalid/api:demo` is only an undeployable placeholder.

### 3.1. A Named targetPort Must Be Checked Against EndpointSlice Ports

When `targetPort` is a name, you need to inspect the actual Pod spec and EndpointSlice ports. Different Pods can resolve the same port name to different port numbers across rollouts or configurations. Do not conclude all backends use port 9090 from inspecting a single Pod.

### 3.2. Port Mismatch Causes TCP Refused/Timeout

If the EndpointSlice points to PodIP:8080 while the app only listens on 9090, Service DNS can still resolve perfectly and the VIP still exists; however, backend connections may be refused or time out depending on the dataplane and policy. This alone does not prove CNI routing is broken.

### 3.3. A Service Without a Selector Can Still Work

There are cases where a Service has no `selector` and is paired with separately managed endpoints. Therefore, the **absence of a selector** is not enough to conclude the Service has no backends; inspect the EndpointSlices and Service type first.

## 4. DNS and Namespace: Does the Name Resolve to the Service or Pod?

In a cluster with the assumed domain `cluster.local`:

~~~text
api                        # usually queried relative to the source Pod's namespace
api.shop                   # may be expanded via search paths
api.shop.svc.cluster.local # full Service name in the example domain
~~~

The cluster domain **does not have to be `cluster.local`**. `/etc/resolv.conf` inside the Pod and the DNS policy determine the actual nameserver, search domains, and `ndots`.

### 4.1. Distinguish the DNS Packet Flow from the API Flow

~~~text
Pod web:
  [1] DNS query: api.shop.svc.cluster.local
       -> cluster DNS resolver/CoreDNS
       <- A record: 10.96.20.50

  [2] TCP connect: 10.96.20.50:8080
       -> Service VIP mapping
       -> selected PodIP:9090
~~~

The DNS response **does not pass through the API Pod**; the DNS resolver only tells the source Pod the logical destination address. If DNS does not return the right IP, there is no reason yet to investigate backend TCP. If DNS returns the right ClusterIP but TCP fails, you should not conclude CoreDNS is broken.

### 4.2. A Pod in Another Namespace Using a Short Name Can Target the Wrong Service

A Pod in `billing` calling `api` will normally look for a Service named `api` in **billing** via the search path, rather than automatically pointing to Service `api` in `shop`. Use the explicit name `api.shop.svc.cluster.local` to rule out namespace confusion.

### 4.3. ClusterIP and Headless Services Return Different DNS Answers

A normal ClusterIP Service returns a **VIP A/AAAA** record. A headless Service (`clusterIP: None`) can return **endpoint addresses** (PodIP/backend IPs) directly instead of a VIP. Do not draw a VIP node for a headless Service.

### 4.4. Dual-Stack and DNS Cache

With a dual-stack Service, A/AAAA records can return IPs of different families. IPv4 and IPv6 clients can have different routes/sources, NetworkPolicies, CNI paths, and family-specific backends. DNS caching, Happy Eyeballs, and connection reuse can also cause real requests to pick a different destination than a one-off `nslookup`. Record the **actual remote IP** whenever possible.

## 5. Service VIP and Endpoint Selection

Assumed metadata:

| Component | Value | Role |
| --- | --- | --- |
| Source Pod | `web-7a`, `10.244.1.12` | Initiates connection |
| Service | `api` in `shop` | Logical name |
| ClusterIP | `10.96.20.50` | VIP |
| Service port | `TCP/8080` | Port used by client |
| EndpointSlice | One or more `api-...` | Backend metadata |
| Backend A | `10.244.2.21:9090` | Pod `api-a` |
| Backend B | `10.244.1.33:9090` | Pod `api-b` |
| Backend selection | Can vary per connection/policy | Needs evidence to determine |
| Reply | Backend→source | Appropriate route + translation/state |

### 5.1. Endpoint Selection Does Not Mean Every HTTP Request Alternates

In a standard L4 Service, endpoint selection is typically **per connection/flow**. HTTP/1.1 keep-alive, HTTP/2 multiplexing, and connection pooling can send many requests over the **same TCP connection to a single Pod**. Do not conclude "load balancing is broken" just because multiple HTTP requests on one connection all go to `api-a`.

### 5.2. Session Affinity and Topology

A Service may use `sessionAffinity: ClientIP`, topology hints, or cluster-specific locality/traffic distribution mechanisms. Do not claim a 50/50 load distribution across two Pods from a small sample. Inspect policies and observe multiple flows if distribution is actually the issue.

### 5.3. ClusterIP Is Not an Object to Ping Like a PodIP

`ping ServiceIP` is not guaranteed to succeed because Service routing typically applies to declared protocols/ports and does not promise ICMP Echo handling for the VIP. **A failed VIP ping does not prove a TCP Service is broken**; test DNS, endpoints, and a TCP connect to the permitted **ServiceIP:port**.

## 6. Same-Node vs. Cross-Node Pods: Two Data Paths

### 6.1. Backend on the Same Node as the Source Pod

~~~text
Node A:
  Pod web 10.244.1.12
      |
      v
  Service VIP:8080
      |
  Dataplane endpoint selection
      |
      v
  Pod api-b 10.244.1.33:9090
~~~

Packets may be forwarded internally within the node **without traversing the physical NIC**. Seeing no flow in a capture on the underlay NIC while the app still communicates successfully can be completely normal.

### 6.2. Backend on Another Node

~~~text
Node A                                               Node B
+------------------------------+            +-----------------------------+
| Pod web 10.244.1.12          |            | Pod api-a 10.244.2.21      |
|      |                       |            |              ^              |
|  Service selection           |            |              |              |
|      |                       |            |        CNI forwarding        |
|      v                       |            |              ^              |
| CNI route/overlay egress     |===========>| CNI ingress                  |
+------------------------------+            +-----------------------------+
            \__________________ inter-node network ________________/
~~~

The CNI may implement **VXLAN, Geneve, IP-in-IP, native routed PodCIDRs, cloud-native VPC routing, or eBPF**. Do not automatically assume every cluster uses `docker0`, VXLAN/UDP4789, or iptables DNAT. Confirm the network plugin and node path before specifying which interface or tunnel to capture.

### 6.3. If Same-Node Is OK and Cross-Node Times Out

Hypotheses to check: **inter-node PodCIDR routes, CNI agent, underlay connectivity, node-to-node firewall, overlay encapsulation, MTU/PMTU, policy enforcement**, and source/reply addressing. Service DNS may still be working fine. Separate tests to a **same-node backend PodIP** and a **cross-node backend PodIP** when permitted.

### 6.4. Captures Before and After Translation Can Show Different Tuples

- Inside the source Pod: destination **ServiceIP:8080**.
- After Service mapping: destination **PodIP:9090**.
- On an underlay tunnel: outer IPs are typically **node IPs**, while inner IPs are **Pod IPs**.
- Inside the destination Pod: the request arrives at PodIP:9090; the source may keep the source PodIP or have been SNATed along the path.

To correlate the same flow, you need **NAT/tunnel mappings, connection timestamps, and packet markers**, not just an unchanged 5-tuple string.

## 7. Return Path, DNAT, Conntrack, and Hairpin

Common logical **DNAT-style** model:

~~~text
Application opens socket in Pod web:
  10.244.1.12:53000  --->  10.96.20.50:8080

After Service endpoint mapping:
  10.244.1.12:53000  --->  10.244.2.21:9090

Backend replies:
  10.244.2.21:9090  --->  10.244.1.12:53000

Reverse translation/state as needed:
  Client observes connection to 10.96.20.50:8080
~~~

**This is an illustrative model**, not a description of every hook in every CNI. An implementation may perform translation at the socket layer/eBPF, forward differently than iptables, or insert a proxy/sidecar. What matters is that **the client-side connection remains consistent** even when the actual backend has a different IP/port from the VIP.

### 7.1. A SYN Arriving at the Backend Does Not Prove the Return Path Works

If the destination Pod sees the SYN but the source Pod times out:

- Did the destination Pod send a SYN-ACK?
- Does the SYN-ACK route back to the right source address over the PodCIDR route?
- Did conntrack/reverse-NAT or the equivalent mechanism handle the flow properly?
- Is a host/network firewall, CNI policy, or overlay blocking the return direction?
- Did the backend receive the SYN on a listening port, or did it return RST?

Do not look only at an ingress pcap and say "the server received it, so the network is fine." TCP requires **both the forward and return paths**.

### 7.2. The Source IP Seen by the Destination Pod May Differ from the Source PodIP

For internal ClusterIP Pod→Service traffic, the source is often the **source PodIP** in many implementations, but there are cases where **SNAT/masquerade, hairpin, proxy, or service mesh** changes the source address seen by the backend. NetworkPolicy, allow-lists, and app audits can depend on the actual source IP; check the **backend** socket/logs against the dataplane implementation.

### 7.3. Hairpin: A Pod Can Call a Service That Points Back to Itself

~~~text
Pod api-a (10.244.2.21) calls api:8080
      |
      v
Service VIP
      |
Dataplane selects api-a:9090 itself
      |
      v
Pod api-a receives traffic via hairpin path
~~~

This is not the same as the Pod calling `127.0.0.1:9090` or `10.244.2.21:9090` directly. Bridge configuration, NAT/hairpin handling, or CNI implementation can affect it. When only a **self-call through the Service** fails, compare these three paths instead of concluding cluster-wide DNS is broken.

### 7.4. Conntrack Is Not an HTTP Request Log

Conntrack/connection tables track network flows/state/translations; they do not know whether the application completed an HTTP/gRPC request, which SNI was chosen, or what HTTP status was returned. An `ESTABLISHED` flow does not prove a request succeeded.

## 8. Endpoint Readiness and Selector: Why Does a VIP Exist While Requests Fail?

### 8.1. Running Is Not Ready

- **Running**: The Pod is in the running phase; the container process is not necessarily healthy.
- **Ready**: The outcome of readiness conditions, relevant readiness probes/gates; used to include the Pod in the eligible endpoints list in the standard model.
- **EndpointSlice ready**: Endpoint condition, with nuances around terminating and `publishNotReadyAddresses`.
- **Serving/terminating**: Metadata representing whether a backend is serving or terminating; check the Kubernetes version and implementation.

**Do not treat Ready=True as proof that the HTTP/gRPC application is completely healthy.** A probe may only check local health while another DB query or API method still fails.

### 8.2. Service Selector Does Not Match Pod Labels

~~~yaml
# Service selects:
selector:
  app: api

# Pod actually has:
labels:
  app: backend
~~~

When selectors do not match and there are no manually managed endpoints, the Service may have **no backends** even though DNS still returns a ClusterIP. That is a **Service-to-Pod selection/configuration** error, not a CoreDNS error.

### 8.3. Pod Has the Right Labels but Is Not Ready

During a rolling update, a new Pod has the right labels, but readiness fails because the app has not finished starting, lacks a dependency, or has a misconfigured probe. The EndpointSlice may not mark it ready/available yet. Inspect **Pod conditions, readiness probe, events, and container logs**; do not toggle `publishNotReadyAddresses` just to force traffic to an unready Pod.

### 8.4. An EndpointSlice Is Not a Static List

As scaling, restarts, rescheduling, rollouts, and readiness change, endpoints and PodIPs also change. A Service/EndpointSlice snapshot at T+5 minutes **is not guaranteed to match the state at T0** when the user reported the error. Record UTC timestamps and observe in sequence.

### 8.5. Named targetPort and Endpoint Ports

If the Service specifies `targetPort: web`, the EndpointSlice records the resolved numeric port. Compare the **exact protocol, port name, and addressType**. In a multi-container Pod or one with an nginx sidecar, the `containerPort` declaration is metadata; the actual socket may be owned by a different process.

## 9. NetworkPolicy: Ingress, Egress, and Where Policy Is Enforced

~~~text
Pod web
  |
  | Egress policy selecting source Pod
  v
Service VIP / endpoint mapping
  |
  | Ingress policy selecting destination Pod
  v
Pod api-a:9090
~~~

Kubernetes NetworkPolicy has **additive** semantics when policies select Pods/directions; by default, when no policy selects a Pod for a given direction, it is not isolated by standard NetworkPolicy, though a cluster may also have **global policies/CNI-specific rules** outside standard Kubernetes NetworkPolicy.

For a connection to be permitted under the standard model, **source egress** and **destination ingress** must both allow it if that side is isolated by policy. NetworkPolicy only takes effect if the **CNI implements enforcement**.

### 9.1. What Questions Should You Ask?

1. Which namespace/Pod is the **source**, and which egress policies select it?
2. Which namespace/Pod is the **destination**, and which ingress policies select it?
3. Do `podSelector`, `namespaceSelector`, and labels match?
4. Is the protocol/port under evaluation **Service port 8080** or **backend targetPort 9090**? Trace policy at the endpoint leg, noting that **whether policy is applied before or after NAT depends on the CNI**.
5. Is the source Pod allowed egress to the **DNS Service**?
6. Are there CNI/global policies, service mesh authorizations, or cloud firewalls that also apply?

### 9.2. Do Not Assume Every NetworkPolicy Is Applied After DNAT

In some dataplanes, applying policy before vs. after Service translation can differ. From an arbitrary NetworkPolicy YAML alone, you cannot assert whether the TCP packet will be matched against VIP:8080 or PodIP:9090 without knowing the CNI. Read the CNI policy docs/telemetry or cluster logs when authorized.

### 9.3. DNS Timeout Differs from Backend TCP Timeout

If looking up `api.shop.svc` fails, check the resolver, cluster DNS, and DNS egress. If the lookup returns the right VIP but TCP times out, check EndpointSlices, policies, the dataplane, and the listener. Do not arbitrarily raise `ndots` or restart CoreDNS when DNS already returns the correct IP.

## 10. Different Service Types Require Different Diagrams

| Service or Access Path | Logical Diagram | Key Considerations |
| --- | --- | --- |
| Regular `ClusterIP` | Pod→VIP:port→selected endpoint | Has a virtual Service IP |
| `Headless` (`clusterIP: None`) | DNS→endpoint addresses→PodIP | No ClusterIP-style DNAT VIP |
| `ExternalName` | DNS CNAME→external name | No local selector-based Service-to-Pod load balancing |
| `NodePort` | Client→NodeIP:NodePort→backend | Adds node ingress/NAT/firewall/source IP considerations |
| `LoadBalancer` | External LB→nodes/gateway→backend | LB health, target registration, cloud routing |
| `Selectorless Service` | VIP→manually/controller-managed endpoints | Backends may not be Pods matched by a selector |
| Direct PodIP | Source→PodIP:port | Bypasses Service VIP; PodIP can change |
| Ingress/Gateway | Client→HTTP/TLS router→Service/backend | Layer 7 routing, SNI, Host, path, gateway config |

### 10.1. Headless: DNS Can Return Multiple PodIPs

With a headless Service, the client can receive a list of endpoints and choose to connect directly. **Do not draw a ClusterIP** in the data path if `spec.clusterIP=None`. Client-side address selection, DNS caching, and readiness semantics can all affect behavior.

### 10.2. NodePort/LoadBalancer Is Not the Same as Pod→ClusterIP

For inbound external traffic, `externalTrafficPolicy`, external LB health checks, node locality, and SNAT can change **the path and the source IP seen by the backend**. Do not infer NodePort behavior solely from an internal Pod-to-Service-VIP test; add the external hops to your diagram.

### 10.3. ExternalName Normally Has No Pod Endpoints of Its Own

`ExternalName` is a DNS abstraction pointing to an external name; it does not perform Service VIP forwarding to Pods on its own. If the HTTP Host or TLS certificate does not match the external target, routing/DNS can look normal while HTTP/TLS fails.

## 11. Service Mesh or Sidecar Adds Connections/Hops

~~~text
App web
  |
  v
Outbound sidecar / eBPF/ambient dataplane (if present)
  |
  v
Service selection / backend path
  |
  v
Inbound sidecar / policy enforcement (if present)
  |
  v
App api:9090
~~~

Variations:

- An outbound proxy intercepts the connection to the Service and opens a separate connection upstream.
- A mesh has mTLS identity/policies, TLS handshakes, and timeouts distinct from the app's socket.
- An HTTP 503/504 can come from the proxy lacking a healthy upstream or authorization rather than a broken Service ClusterIP.
- The backend may see the proxy's source or the PodIP depending on the implementation.
- Mesh traffic may bypass or redefine part of the normal CNI path.

**Do not disable sidecar injection, mTLS, or policy just to "test."** When a mesh is present, add the proxy's position and its logs/metrics to your diagram.

## 12. Read-Only kubectl Commands to Assemble the Real Diagram

**Prerequisites before observing:** confirm the Kubernetes context, namespace, RBAC permissions, target source/destination addresses, and protect sensitive information. The commands below read resources in the example namespace `shop` without using `apply`, `delete`, `rollout restart`, or `edit`.

### 12.1. Confirm Cluster Context and Namespace

~~~bash
# Does not create or modify resources.
kubectl config current-context
kubectl config view --minify -o jsonpath='{..namespace}'

# Only view Pods/Services in the permitted namespace.
kubectl -n shop get pods -o wide
kubectl -n shop get svc -o wide
~~~

**Note:** `kubectl config view` queries your local kubeconfig; extract only minimal fields and **do not share full kubeconfigs, certs, or tokens**. If the default namespace is empty, it is usually `default`; specify `-n shop` explicitly to avoid targeting the wrong namespace.

### 12.2. Read Service, Selector, ClusterIP, and Port Mapping

~~~bash
kubectl -n shop get svc api -o yaml
kubectl -n shop describe svc api

# Common columns; does not modify the object.
kubectl -n shop get svc api -o wide
~~~

When reading the YAML, focus on `spec.type`, `spec.clusterIP`, `spec.ipFamilies`, `spec.ports`, `spec.selector`, `sessionAffinity`, and any topology/traffic policy fields if present.

**Do not mistake the PORT(S) column for what the app is listening on.** That column shows Service configuration, not the process socket.

### 12.3. Read All EndpointSlices Associated with the Service

~~~bash
# Label selector used by Kubernetes to associate EndpointSlices with a Service.
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide

# Details of slices with the same label; output can be long.
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
~~~

Verify `addressType`, `ports` (name, protocol, port), `endpoints[].addresses`, `conditions`, and `nodeName`. **A single Service can span multiple EndpointSlices.** Avoid relying solely on `kubectl get endpoints` because EndpointSlice is the modern backend model and the legacy Endpoints object has representation limits.

### 12.4. Compare Selector with Pod Labels and Readiness

~~~bash
# Assuming the Service's actual selector is app=api.
kubectl -n shop get pods -l app=api -o wide --show-labels

# Read the specific target Pod if known, including conditions/ports/events.
kubectl -n shop describe pod api-a
kubectl -n shop get pod api-a -o yaml
~~~

`kubectl describe` is helpful for seeing probe failures and events, though some events may have expired past retention. Pod names can change during rollouts; **replace `api-a` with the real name**. Do not dump entire Pod specs or environment variables containing sensitive data into unauthorized channels.

### 12.5. Read NetworkPolicy and Bounded Logs

~~~bash
# Only inspect policies in permitted source/destination namespaces.
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy

# Destination Pod logs from the last 10 minutes, max 100 lines.
kubectl -n shop logs api-a --since=10m --tail=100
~~~

If the Pod has multiple containers, specify the corresponding `-c CONTAINER_NAME`. `kubectl logs` can contain secrets or request payloads; collect minimally, keep secure, and avoid unbounded `-f` streaming when unnecessary.

### 12.6. Gather Pod/Node Info to Draw Both Nodes

~~~bash
kubectl -n shop get pod web-7a api-a api-b -o wide

# Only when permitted to view relevant node metadata.
kubectl get node NODE_A NODE_B -o wide
~~~

Pod `NODE` shows scheduling placement. It **does not by itself tell you** whether the CNI uses overlay or native routing; check the corresponding dataplane/network plugin telemetry if the issue lies in cross-node transport.

## 13. In-Pod Observations and Probes from the Right Source

If a Pod is already running, you have permission, and the image contains a shell/tools, `kubectl exec` can run **read-only** commands in the right Pod netns. Note: `kubectl exec` spawns a short-lived process inside the container and requires RBAC, so **do not use it if your organization forbids it**.

### 13.1. Check DNS Settings and Routes in the Source Pod

~~~bash
# Read DNS config and addresses/routes.
kubectl -n shop exec web-7a -- cat /etc/resolv.conf
kubectl -n shop exec web-7a -- ip -br addr
kubectl -n shop exec web-7a -- ip route

# DNS lookup if the image has getent.
kubectl -n shop exec web-7a -- \
  getent hosts api.shop.svc.cluster.local
~~~

If `getent` is missing, `executable file not found` only means **the image lacks the tool**, not a DNS error by itself. **Do not install tools, attach a privileged debug Pod, or alter the Pod spec** just to get a quick command without authorization.

### 13.2. Check the Right Service Port

~~~bash
# A bounded health GET to an authorized endpoint.
kubectl -n shop exec web-7a -- \
  curl -4 --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  http://api.shop.svc.cluster.local:8080/health
~~~

`curl` generates real traffic; pick a safe health endpoint and never use GET against an endpoint with side effects. **Remote IP** from curl is normally the **VIP the socket connected to**, not necessarily the selected backend PodIP; use backend logs or flow telemetry to identify the endpoint.

### 13.3. Test Directly to Endpoint PodIP:targetPort When Authorized

~~~bash
# Bypass Service VIP and DNS to test TCP/HTTP to a specific destination Pod.
kubectl -n shop exec web-7a -- \
  curl -4 --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code} total=%{time_total}\n' \
  http://10.244.2.21:9090/health
~~~

**Comparing these two tests is meaningful only when the real endpoint has that IP/port and policy permits it.** Some meshes, authorization rules, proxies, or TLS routing depend on Host headers or SNI, making a **direct PodIP connection behave differently from going through the Service hostname**. Thus, direct-PodIP failure **does not always** prove a CNI issue, and direct-PodIP success **does not always** prove the Service dataplane is broken; correlate app/mesh logs and endpoint identity.

### 13.4. Check the Listener Inside the Destination Pod

~~~bash
# Only when ss is present in the image and permissions allow.
kubectl -n shop exec api-a -- ss -lnt

# If there are multiple app containers, kubectl exec may need -c <name>.
# Read application logs before requesting debug changes.
~~~

If the backend only listens on `127.0.0.1:9090`, requests from the source Pod to PodIP:9090 will not reach that listener even if Service endpoints match. Within the same Pod, containers share loopback, but the source Pod is a **different Pod** in a different netns.

### 13.5. Do Not Turn Troubleshooting into a Load Test

A single bounded curl request may be enough to separate DNS/TCP/HTTP. Do not start port scans, `while true` loops spawning thousands of connections, or `iperf3` runs saturating cross-node links without authorization and test scope. Precise hop-by-hop probes are usually far more valuable than high-volume traffic.

## 14. Verifying the Packet Path at the Right Vantage Points

Service/EndpointSlice state describes **configuration**, not direct proof that packets traversed every hop. When you need to locate TCP SYN/SYN-ACK/RST, map out the inspectable points:

~~~text
Pod web socket
   |
   v
Pod web network namespace
   |
   v
Source node: Service dataplane / routing / policy
   |
   +---- same-node endpoint ---> Pod api-b
   |
   +---- cross-node endpoint --> Node underlay/tunnel
                                     |
                                     v
                                Dest node CNI
                                     |
                                     v
                                Pod api-a
                                     |
                                     v
                                App listener
                                     |
                                     v
                                  Reply
~~~

### 14.1. Packet Tuples Change by Capture Point

| Measurement Point | Addresses You May See | Do Not Conclude |
| --- | --- | --- |
| Pod web egress | Source PodIP → ClusterIP:8080 | Every CNI always shows the VIP at the same hook |
| After Service translation | Source PodIP → Dest PodIP:9090 | Source was definitely not SNATed |
| Underlay with tunnel | Outer NodeIP → NodeIP, inner PodIPs | Filtering only PodIP on the physical NIC is enough |
| Pod api-a ingress | PodIP:9090 and actual source | Source is always the original PodIP |
| Pod web receiving reply | Tuple matching socket opened to VIP | Reply needs no state/translation |

Depending on the implementation, eBPF may translate at socket/cgroup/tc/XDP hooks, so captured packet shapes will not match the classic iptables model. With a proxy/mesh, there may be multiple independent TCP connections.

### 14.2. Capture Only Briefly with Explicit Authorization

On a Linux node where observation is authorized, **after identifying the real interface and dataplane**:

~~~bash
# Example; eth0 may not be the right interface in your real cluster.
# Bounded to 10 seconds or 150 packets.
sudo timeout -s INT 10 tcpdump -ni eth0 \
  -c 150 -s 128 \
  'host 10.244.1.12 or host 10.244.2.21'
~~~

This command is only meaningful if the capture point actually sees those addresses. If the CNI uses VXLAN/Geneve/IP-in-IP, the underlying NIC may only see **outer NodeIPs**; use appropriate authorized filters and interfaces. Never run unbounded node-wide captures or collect TLS traffic secrets.

### 14.3. Capture Loss Is Not Network Loss

`tcpdump` can report `packets dropped by kernel`, and the NIC/driver/SPAN can also drop copies before the capture buffer. **Not seeing SYN-ACK in an incomplete pcap does not prove a firewall or underlay dropped SYN-ACK.** Record duration, BPF filter, snaplen, collector drops, and UTC timestamps.

### 14.4. Do Not Look for iptables Rules in an eBPF-Only Cluster

The absence of `KUBE-SVC-` chains in iptables **does not prove** Service routing was not programmed. The cluster may use a different kube-proxy mode or an eBPF CNI replacement. Confirm the plugin/dataplane first and use the authorized health/flow telemetry.

### 14.5. A TCP Packet Capture Does Not Prove TLS/HTTP Succeeded

If the TCP three-way handshake succeeds but TLS certificate verification fails, HTTP returns 503, or gRPC hits a deadline, investigate SNI/ALPN, sidecar, upstream, and app logs. Do not change CNI routes simply because the application layer returned an error after TCP connect.

## 15. Hop-by-Hop Diagnostic Workflow with Minimal Impact

### Step 1 — Lock Down the Question

Record the exact verbatim error (DNS NXDOMAIN, TCP refused/timeout, TLS alert, HTTP 502/504, gRPC deadline), URI/IP:port, **source Pod/namespace/node**, UTC timestamp, and scope of affected users. Define the specific packet or event you are looking for—for example, "Does SYN from web reach api-a:9090?" rather than "Does Kubernetes have packet loss?"

### Step 2 — Check Context, Namespace, and DNS

Read the current Kubernetes context, source Pod namespace, resolver/search domains, and DNS answer. If the Pod is in `billing` and the Service is in `shop`, use the FQDN. If DNS already returns the right VIP, move on to Service/endpoints; do not restart CoreDNS as a test.

### Step 3 — Read Service Type, Port, targetPort, and Selector

Confirm ClusterIP/headless/ExternalName, TCP/UDP protocol, Service port, and numeric/named targetPort. If Service port is 8080 and targetPort is 9090, clients connect to **VIP:8080** while backends need **PodIP:9090**. Do not use a `containerPort` declaration as proof a socket is listening.

### Step 4 — Collect All EndpointSlices

Filter by `kubernetes.io/service-name` in the Service's namespace; record addressType, endpoint addresses, resolved ports, ready/serving/terminating, and nodeName. If there are no ready endpoints, inspect selector/Pod labels, readiness probes, and rollouts. If endpoints exist with the wrong port, inspect named targetPorts and Pod specs.

### Step 5 — Check the Backend Listener and Logs

Collect app startup logs and `ss -lnt` inside the destination Pod if tools/permissions exist, checking whether it binds `0.0.0.0:9090`/PodIP or only `127.0.0.1:9090`. Another source Pod cannot reach a listener bound only to loopback in the destination Pod.

### Step 6 — Compare the VIP Path and the Direct Endpoint Path

Run bounded probes to the health endpoint via **Service hostname:port** and **PodIP:targetPort**. If direct PodIP works while VIP fails, investigate Service mapping/dataplane/policy, keeping in mind that direct PodIP can differ in Host header, SNI, mesh/authorization behavior; do not base a final conclusion on a single test.

### Step 7 — Check Policies and Node Path

Inspect source egress / destination ingress policies along with CNI enforcement. Separate same-node from cross-node: if only remote-node endpoints fail, investigate Pod routing, tunnel/underlay, MTU/PMTU, firewalls, and the return path. When wire proof is needed, choose the right capture points and record capture quality.

### Step 8 — Isolate Application Layer and Report by Evidence

If TCP succeeds but HTTP/TLS/gRPC fails, check sidecar/proxy/upstream application logs, request IDs, and deadlines. Do not modify routes, DNS, CNI, or NetworkPolicy, restart deployments, or run privileged debug Pods on your own. Any proposed change requires an owner, baseline, approval, canary, and rollback.

## 16. Drawing an Evidence-Annotated Map

To make the diagram useful in an incident review, place each value beside its arrow and record **source + time**:

| Element to Draw | Example Value | Evidence |
| --- | --- | --- |
| Source Pod/namespace | `shop/web-7a` | Pod status/log |
| Source PodIP/node | `10.244.1.12`, Node A | `kubectl get pod -o wide` |
| DNS name and result | `api.shop.svc...` → `10.96.20.50` | Lookup in source Pod |
| Service type/port | ClusterIP, TCP/8080 | Service spec |
| Selector | `app=api` | Service spec |
| EndpointSlice | api-a/api-b, ready conditions | All slices |
| Actual selected backend | Unknown or `api-a` | Flow trace/request ID |
| Destination PodIP:port | `10.244.2.21:9090` | EndpointSlice/Pod |
| Backend node | Node B | Pod status |
| Listener | `0.0.0.0:9090` | ss/app startup logs |
| Dataplane implementation | kube-proxy/CNI/eBPF | Cluster config/agent |
| NetworkPolicy | Rules and policy enforcement | API/CNI telemetry |
| Reply | TCP tuple and actual source IP | Capture/connection logs |

### 16.1. Three Labels to Prevent Guesswork

- **O — Observed:** Real DNS reply, connection log, listener, or packet observed with UTC timestamp.
- **C — Configured:** Service VIP, port/targetPort, selector, EndpointSlice, and policy as declared.
- **H — Hypothesis:** Expected path, selected endpoint, drop hop, or suspected cause not yet proven.

Example:

~~~text
[O] web DNS lookup returned 10.96.20.50 at 02:10:10Z
[C] Service api TCP/8080 -> targetPort 9090
[C] EndpointSlice api-a: 10.244.2.21 ready=True
[H] Connection selected api-a
[O] Backend api-a logged request ID=xyz at 02:10:11Z
[H] Underlay firewall dropped reply  (unproven)
~~~

The `api-a` log with the request ID confirms the request reached **application api-a**, but does not by itself prove which hop is responsible if the reply failed.

### 16.2. Branching When a Service Has Multiple Backends

~~~text
             Service api 10.96.20.50:8080
                           |
              +------------+------------+
              |                         |
              v                         v
       api-b Node A               api-a Node B
       10.244.1.33:9090           10.244.2.21:9090
              |                         |
       [listener/log]            [listener/log]
              |                         |
       [route/policy]            [route/policy]
~~~

Do not bold "actual endpoint received traffic" just because it has `ready=True`. To confirm endpoint selection, use backend request IDs, flow logs, or equivalent observation.

## 17. Fourteen Diagnostic Scenarios with Solutions

### Scenario A — Pod Uses Short Name in Wrong Namespace

**Facts:** Service `api` is in namespace `shop`. A source Pod in namespace `billing` calls `api:8080` and gets NXDOMAIN, while `api.shop.svc.cluster.local` has a DNS record.

**Interpretation:** The short name is expanded using the source Pod's DNS search path, likely pointing to namespace `billing`. Verify the FQDN, resolver, and actual lookup first. No need to edit backend NetworkPolicy or restart CoreDNS yet.

### Scenario B — ClusterIP Exists but EndpointSlices Are Empty

**Facts:** DNS returns `10.96.20.50`; Service selector is `app=api` while the backend Pods carry label `app=backend`. No matching endpoints exist.

**Interpretation:** A Service VIP and DNS record can exist even with no selected Pods. This is a **selector/labels mismatch** or a different endpoint design, not automatically an IP routing fault. Identify the configuration owner before fixing.

### Scenario C — Pod Running but Not Ready

**Facts:** Pod `api-a` is Running, but its readiness probe fails; the EndpointSlice marks `ready=False`. Pod `api-b` is Ready.

**Interpretation:** Normal routing typically avoids unready endpoints. Check probe config, process startup, dependencies, and rollout/events; do not set `publishNotReadyAddresses` to force traffic before understanding the impact.

### Scenario D — Service Port and Backend targetPort Do Not Match Listener

**Facts:** Service TCP `port=8080` → `targetPort=9090`; EndpointSlice correctly shows `:9090`, but `ss -lnt` in the backend only shows a `:8080` listener.

**Interpretation:** Packets are directed to a port with no listening process; TCP refused/timeout is expected. Compare Deployment/Service/application configs instead of deleting the ClusterIP or changing CoreDNS.

### Scenario E — Application Listens Only on Localhost in Destination Pod

**Facts:** Inside `api-a`, `curl 127.0.0.1:9090` returns 200; from `web` to PodIP:9090 is refused. The backend listener only binds `127.0.0.1`.

**Interpretation:** Two Pods do not share a network namespace. Traffic to PodIP does not match a loopback-only listener. Propose an appropriate listener bind after reviewing exposure policy; do not bind wildcard in production on your own.

### Scenario F — Only Cross-Node Endpoints Time Out

**Facts:** `web` is on Node A; direct connection to `api-b` on Node A succeeds, while `api-a` on Node B times out. Both have `ready=True` endpoints and the right listener.

**Interpretation:** Prioritize checking cross-node PodCIDR routing, CNI tunnel/underlay, node firewall, MTU/PMTU, and the reply path. Do not blame DNS or Service selector simply because the Service intermittently picks the Node B backend.

### Scenario G — Egress NetworkPolicy Blocks Cluster DNS

**Facts:** Pod `web` cannot resolve `api.shop.svc`. Its egress policy only allows TCP/8080 to the backend and does not allow the DNS path to the resolver.

**Interpretation:** DNS is a separate flow and must be allowed by policy if the source Pod is egress-isolated. Check whether the CNI enforces policy and verify the real cluster DNS endpoint/port. Do not open all egress just to fix one missing permission.

### Scenario H — Policy Confuses Service Port and targetPort

**Facts:** Service port 8080 → Pod port 9090, and ingress NetworkPolicy is configured only for TCP/8080; DNS/EndpointSlices are correct.

**Interpretation:** Verify ingress policy for **destination Pod:9090** and where the CNI enforces policy. Do not assume all dataplanes filter pre-/post-DNAT at the same hook; inspect flow logs and policy specifics.

### Scenario I — Direct PodIP Works, Service VIP Times Out

**Facts:** Source Pod HTTP GET to `10.244.2.21:9090` gets 200, while calling `10.96.20.50:8080` times out.

**Interpretation:** Suspect Service VIP mapping, protocol/port, a different selected endpoint, policy applied to Service traffic, or the CNI dataplane. However, direct PodIP may bypass Host/SNI/mesh, so compare matching requests and endpoints before blaming kube-proxy.

### Scenario J — No KUBE-SVC Chain in iptables

**Facts:** Services work, yet host nodes lack `KUBE-SVC-` iptables chains mentioned in older docs.

**Interpretation:** A CNI eBPF kube-proxy replacement or another kube-proxy mode may be handling Services. Absence of a chain **does not prove routing rules are missing**. Confirm the actual dataplane.

### Scenario K — Sidecar Returns HTTP 503

**Facts:** DNS/VIP are fine, EndpointSlices have ready endpoints, TCP to the sidecar succeeds; Envoy logs `no healthy upstream`.

**Interpretation:** This could be discovery, authorization, mesh cluster health, or mTLS/upstream failure. Service routing is only one piece; inspect sidecar logs, endpoint selection, app readiness, and request IDs.

### Scenario L — VIP Drawn Mistakenly for Headless Service

**Facts:** Service `db` has `clusterIP: None`; DNS returns two PodIPs. The investigator drew a nonexistent ClusterIP between client and Pods.

**Interpretation:** Correct the diagram to **DNS → endpoint addresses → client selects PodIP directly**. For headless Services, do not apply the regular ClusterIP DNAT pattern.

### Scenario M — IPv4 Succeeds, IPv6 Fails

**Facts:** A dual-stack Service has A/AAAA records; IPv4 clients connect, while IPv6 times out. One node lacks the appropriate IPv6 Pod path route/policy.

**Interpretation:** Draw **two separate family paths**: IPv4 VIP/endpoints/source and IPv6 VIP/endpoints/source. Do not declare the entire Service broken; inspect DNS, IPv6 Pod routing, NetworkPolicy, and reply paths.

### Scenario N — Self-Call Through Service Hairpin Fails

**Facts:** Pod `api-a` calls `127.0.0.1:9090` and PodIP:9090 successfully, but calling `api:8080` fails while `api-a` itself is the only available endpoint.

**Interpretation:** This may involve hairpin Service mapping/bridge/NAT, self-flow policy, or mesh handling. Do not change the app listener when direct PodIP already works; verify CNI/dataplane hairpin handling and flow evidence.

## 18. Investigation Report Template for Pod → Service → Pod Path

~~~text
Incident ID, author, UTC time:
Symptom, verbatim HTTP/TLS/gRPC/TCP/UDP error:
Source: cluster/context, namespace, Pod name/UID:
Source PodIP, source node, source network policy:
Original FQDN/URL, actual DNS answers from source Pod:
Kubernetes cluster domain and resolver/search path:
Service namespace/name, Service type:
ClusterIP/clusterIPs, ipFamilies, Service port/protocol:
Numeric/named targetPort and Pod container ports (metadata):
Service selector and Pod labels:
All EndpointSlices associated with Service:
Endpoint addressType, address, port, protocol:
Endpoint conditions ready/serving/terminating:
Backend PodIP, namespace, node, readiness:
Backend application listener IP:port:
Dataplane implementation kube-proxy/CNI/eBPF:
Topology same-node/cross-node, overlay/native routing:
NetworkPolicy egress + ingress/CNI enforcement:
Sidecar/mesh/proxy present?; logs:
NAT/conntrack/actual source address seen at backend:
DNS/Service VIP/PodIP-direct test results:
Request ID, response status, timing:
Packet capture point, BPF filter, duration, capture drops:
Observed (O), Configured (C), Hypothesis (H):
Which endpoints actually received requests:
Low-impact follow-up checks, authorized permissions:
Recommended change, owner, approval, canary, rollback:
Evidence-bounded conclusion and remaining unknowns:
~~~

### 18.1. Example Evidence-Based Conclusion

> At 02:10 UTC, Pod `shop/web-7a` on Node A resolved `api.shop.svc.cluster.local` to `10.96.20.50`. The Service has TCP port 8080 → targetPort 9090; EndpointSlices show `api-b` on Node A and `api-a` on Node B are both `ready=True`. A bounded GET to `api-b` PodIP:9090 succeeded, whereas `api-a` PodIP:9090 timed out. These observations **support the hypothesis of an issue on the cross-node path or policy to the Node B endpoint**, though the specific hop/router/CNI component is not yet identified. Next step is to correlate CNI flow logs, ingress SYN, and reply SYN-ACK across both nodes in the same window, without restarting kube-proxy or changing the Service selector.

Conclusions must distinguish **metadata showing a backend is declared** from **packets actually arriving** and **HTTP requests actually being processed**.

## 19. Self-Assessment Exercises with Answers

### Exercise 1 — Define the Path

Pod `web` calls `api.shop.svc.cluster.local:8080`, Service targetPort 9090. State the hops.

**Answer:** DNS → Service VIP:8080 → dataplane endpoint selection → backend PodIP:9090 → application listener → properly routed/translated reply.

### Exercise 2 — Does EndpointSlice Carry HTTP Packets?

Do HTTP packets pass through the API Server or the EndpointSlice object?

**Answer:** No. Those are metadata/control plane. The dataplane handles packets according to programmed rules/implementation.

### Exercise 3 — Is ClusterIP a Process Listener?

Service has `10.96.20.50`. Is a node definitely listening on a socket on that VIP?

**Answer:** No. A Service VIP is a logical address forwarded by the dataplane to backends; a userspace process does not have to listen on that IP.

### Exercise 4 — Port vs. targetPort

Service `port=8080` and `targetPort=9090`. Which ports do the client and backend need to use?

**Answer:** Client connects to Service:8080; backend app must listen on PodIP:9090 or an appropriate bind address.

### Exercise 5 — Does containerPort Create a Listener?

Pod declares `containerPort: 9090`. Does that prove a process is listening on 9090?

**Answer:** No. You need socket/app logs or a TCP probe.

### Exercise 6 — Running vs. Ready?

Pod is Running but Ready=False. Can it be excluded from normal Service endpoint selection?

**Answer:** Yes, unready endpoints are normally excluded; check EndpointSlice conditions, `publishNotReadyAddresses`, and terminating nuances.

### Exercise 7 — Short-Name DNS Across Namespaces

Pod in `billing` calls `api`, while the Service is in `shop`. Which name should be tested?

**Answer:** `api.shop.svc.cluster.local` or the FQDN matching the actual cluster domain, while also checking the actual resolver search path.

### Exercise 8 — Does DNS Return PodIP or VIP?

For a regular ClusterIP Service, does DNS normally return two PodIPs because there are two endpoints?

**Answer:** No. DNS normally returns the VIP A/AAAA; the dataplane picks the backend. A headless Service can return endpoint addresses.

### Exercise 9 — Pinging VIP Gives No Reply

Does a failed `ping ClusterIP` prove TCP/8080 is broken?

**Answer:** No. A Service VIP is not required to answer ICMP Echo; use authorized TCP/application probes and endpoint evidence.

### Exercise 10 — Same-Node Pods Show No Packets on Physical NIC

HTTP succeeds, yet `tcpdump` on the underlay NIC shows no flow. Does this prove the capture is broken?

**Answer:** No. Same-node traffic can stay completely internal to the host/CNI.

### Exercise 11 — Same-Node OK, Cross-Node Fails

Three key suspect areas?

**Answer:** PodCIDR/CNI routing, overlay/underlay transport/MTU, and node firewall/NetworkPolicy plus the return path.

### Exercise 12 — Policy Ingress Port

Service 8080 → targetPort 9090, yet ingress policy only allows TCP/8080. Could that be enough?

**Answer:** Not necessarily. You must allow the backend port according to where policy is enforced and how the CNI handles Service translation.

### Exercise 13 — kube-proxy Chains Missing

No `KUBE-SVC-` chains appear in iptables. Is the Service definitely unprogrammed?

**Answer:** No. CNI eBPF or another kube-proxy mode may be handling it.

### Exercise 14 — HTTP/2 Multiple Requests to Same Pod

100 requests over one TCP connection all hit `api-a`. Is Service load balancing definitely broken?

**Answer:** No. L4 Services typically select backends per flow; HTTP/2 streams reuse the connection.

### Exercise 15 — Backend Sees a Different Source IP Than Source Pod

Backend logs show NodeIP as the source instead of the source PodIP. Does this prove packet spoofing?

**Answer:** No. SNAT/masquerade, hairpin, proxy, or mesh can explain this. Inspect the dataplane and NAT/flow logs.

### Exercise 16 — TCP OK but HTTP 503 from Mesh

Should you fix the Service ClusterIP first?

**Answer:** Not yet. Check mesh discovery/health/mTLS/authorization/upstream logs; TCP connect success does not prove application success.

### Exercise 17 — Headless Service

Service `clusterIP: None` has DNS returning PodIPs. Should you draw VIP→DNAT?

**Answer:** No. Draw DNS→endpoint addresses→client selects PodIP.

### Exercise 18 — Hairpin

A Pod can call PodIP:9090 on itself, but calling Service:8080 fails while the Service only selects that same Pod. What is the suspect?

**Answer:** Hairpin forwarding/NAT/bridge/CNI policy or mesh handling—do not automatically conclude the app listener is broken.

## 20. Checklist Before Concluding Kubernetes Networking Is Broken

- [ ] Record the verbatim error, UTC timestamp, source Pod/namespace/node, and destination URL/IP:port.
- [ ] Confirm the right cluster/context, namespace, and read permissions.
- [ ] Distinguish Kubernetes namespace from Pod Linux network namespace.
- [ ] Record hostname/FQDN and DNS result inside the source Pod, including address family.
- [ ] Do not treat DNS returning a VIP as proof the backend received packets.
- [ ] Identify Service type: ClusterIP, headless, ExternalName, NodePort, or LoadBalancer.
- [ ] Record ClusterIP, ipFamilies, Service port/protocol, and targetPort.
- [ ] Compare Service selector with Pod labels.
- [ ] Inspect **all EndpointSlices**, not just one object.
- [ ] Record endpoint addresses, ready/serving/terminating, nodeName, and ports.
- [ ] Do not treat Pod Running as Ready or as a successful process listener.
- [ ] Verify the app listener binds PodIP/wildcard, not only loopback.
- [ ] Distinguish VIP:ServicePort from PodIP:targetPort.
- [ ] Do not use ping ClusterIP to conclude a TCP Service is broken.
- [ ] Check `sessionAffinity`/connection reuse/topology if backend distribution looks skewed.
- [ ] Mark which backend **actually received** the request using logs/traces.
- [ ] Record same-node vs. cross-node, PodCIDR routing, CNI dataplane, and tunnel if any.
- [ ] Do not assume every cluster uses iptables or VXLAN.
- [ ] Check reply routing, conntrack/NAT, source IP, and hairpin when relevant.
- [ ] Read ingress/egress NetworkPolicy and confirm CNI enforcement.
- [ ] Account for service mesh/sidecars if deployed.
- [ ] If capturing, record vantage point, filter, duration, snaplen, and capture drops.
- [ ] Distinguish DNS NXDOMAIN, TCP timeout/refused, TLS, and HTTP/gRPC errors.
- [ ] Do not launch load tests, privileged debug Pods, CNI/kube-proxy restarts, or policy edits on your own.
- [ ] Ensure owner, approval, baseline, canary, and rollback before any change.
- [ ] Label diagrams with **O (observed), C (configured), H (hypothesis)** and do not assert unmeasured claims.

**Lesson takeaway:** To **trace the path from a source Pod through a Service to a destination Pod**, start from the DNS answer inside the source Pod, identify the Service VIP and port, inspect **all EndpointSlices** and eligible backend PodIP:targetPort entries, and then document the node path and return path. Kubernetes Service/EndpointSlice are metadata; the kube-proxy/CNI/eBPF dataplane along with routing, policy, and proxies (if any) move the packets. Finally, the backend process must listen on the right port and the application must respond. Checking each hop with `kubectl`, sockets, logs, and bounded captures isolates DNS, readiness, port mapping, CNI, NetworkPolicy, TLS, and HTTP **without changing configuration by guesswork**.
