# Comparing Same-Node and Cross-Node Connectivity to Isolate the CNI

An application in Kubernetes calls a backend on the same worker node and succeeds, yet calling a backend scheduled onto another worker node times out. Is the CNI broken, is DNS returning wrong answers, is the Service picking an unhealthy endpoint, is NetworkPolicy blocking it, or is the inter-node path suffering an MTU mismatch? Restarting CoreDNS, restarting the CNI DaemonSet, or relaxing firewalls immediately destroys evidence and risks a larger outage. We need **controlled same-node vs. cross-node comparisons**, keeping protocol, port, workload, and endpoint consistent wherever possible, and then trace the packet path.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module. The module goal is developing diagnostic rigor from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP—using measurements, packet captures, and logs to isolate faults rather than changing configuration by guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe **same-node** and **cross-node** Pod-to-Pod paths through the Kubernetes/CNI dataplane.
2. Verify exact source/destination Pods, PodIPs, nodes, namespaces, labels, NetworkPolicies, ports, and the actual destination address called.
3. Design a 2×2 source/destination control matrix across two nodes, test both directions, and isolate node-specific failures.
4. Separate **direct PodIP** from **Service ClusterIP/EndpointSlice/DNS** and understand `kube-proxy` or eBPF effects.
5. Use read-only `kubectl` commands and lightweight authorized TCP/HTTP probes from the exact Pod.
6. Interpret timeouts, refused/RST, no route, TLS/HTTP/gRPC errors, and unready applications.
7. Isolate underlay/overlay, MTU/PMTUD, routing/BGP, host firewalls, NetworkPolicy, `rp_filter`, and conntrack.
8. Run a safe two-node Pod-scheduling lab with baselines, cleanup, and negative controls.
9. Record packet flows across multiple vantage points and draw evidence-backed conclusions rather than inferring from a single ping.
10. Write an incident report, select narrowly scoped fixes, and verify both application functionality and network segmentation afterward.

Names `worker-a`/`worker-b`, namespace `cni-lab008`, and illustrative IPs are not real cluster resources. Commands that create Pods, capture packets, or modify policies must only be run in authorized clusters/labs; never restart CNI cluster-wide or open broad firewall rules to test.

## 2. Same-Node vs. Cross-Node Paths

### 2.1. Pod and CNI Networking Model

Each regular Pod has its own IP; containers within the **same Pod** share a network namespace and loopback, whereas **two distinct Pods**, even on the same node, do not share `127.0.0.1`. The CNI is the interface and set of network components used by the container runtime to configure Pod connectivity. Implementations may use veth/bridge, routing, VXLAN, Geneve, IP-in-IP, BGP, VPC-native IPs, or eBPF; **never assume every CNI uses VXLAN, a bridge named `cni0`, or `kube-proxy` iptables**.

~~~mermaid
flowchart LR
  subgraph NA["worker-a"]
    A1["src-a"]
    A2["echo-a"]
    DA["local dataplane A"]
    A1 --> DA --> A2
  end
  subgraph NB["worker-b"]
    B1["src-b"]
    B2["echo-b"]
    DB["local dataplane B"]
    B1 --> DB --> B2
  end
  DA <-->|"Underlay / overlay / VPC routing"| DB
~~~

**Same-node** traffic may traverse only veth/bridge/routing/eBPF within the same host, yet still passes through policy hooks, conntrack, and local routes. **Cross-node** traffic requires forwarding between nodes A and B over the underlay or encapsulation plus a return route. Cross-node failure raises suspicion on the inter-node path, yet **does not by itself prove the CNI plugin is broken**; cloud ACLs, node firewalls, NetworkPolicy, asymmetric routing, and server listeners can also cause it.

### 2.2. Direct PodIP Differs from Service

~~~mermaid
flowchart TD
  SRC["Client Pod"] --> C{"Target called"}
  C -->|"PodIP:containerPort"| DP["Pod-to-Pod dataplane"]
  C -->|"Service DNS"| DNS["Resolver/CoreDNS"]
  DNS --> SVC["ClusterIP or headless endpoints"]
  SVC --> LB["Service forwarding kube-proxy/eBPF"]
  LB --> DP
  DP --> DEST["Server Pod"]
~~~

Calling only `http://catalog:8080` fails to separate DNS, selector/EndpointSlice, Service LB, and CNI. First test directly against a **known destination PodIP** and exact container port; once direct passes, add a ClusterIP test, then DNS. With headless Services, DNS returns endpoint PodIPs instead of a ClusterIP.

### 2.3. A Request Requires Both Forward and Return Paths

TCP SYN travels from source Pod to destination; destination replies with SYN-ACK, and the client ACKs to complete the handshake. A source timeout can mean **SYN never arrived, SYN-ACK never returned, or the capture missed it**. Therefore, A→B failing while B→A passes is insufficient to conclude the A→B link is broken without inspecting packets on both nodes.

## 3. The 2×2 Source–Destination Control Matrix

Suppose node A hosts `src-a` and `echo-a`, and node B hosts `src-b` and `echo-b`; both `echo` Pods serve identical HTTP/8080 endpoints.

| Source | Target | Node Relation | Direct Test | Expected When Unblocked by Policy |
| --- | --- | --- | --- | --- |
| `src-a@A` | `echo-a@A` | Same-node A | `http://IP_ECHO_A:8080/` | HTTP 200 |
| `src-a@A` | `echo-b@B` | Cross-node A→B | `http://IP_ECHO_B:8080/` | HTTP 200 |
| `src-b@B` | `echo-b@B` | Same-node B | `http://IP_ECHO_B:8080/` | HTTP 200 |
| `src-b@B` | `echo-a@A` | Cross-node B→A | `http://IP_ECHO_A:8080/` | HTTP 200 |

Keep source image/labels/serviceAccount, namespace, destination listener/readiness, port, protocol, IP family, timeouts, attempt counts, timing proximity, and routing/security consistent. **Direct IP targets** prevent the Service from randomly picking a same-node vs. cross-node backend.

| Prominent Pattern | What to Inspect First |
| --- | --- |
| Same-node A/B pass; A→B and B→A fail | Underlay/overlay/node-to-node firewall/MTU/routes/per-node policy |
| Only A→B fails | Reverse path, firewall state, source identity, dest policy, Node B inbound |
| All sources to `echo-b` fail | `echo-b` listener/health, Node B dataplane, ingress NetworkPolicy |
| Only `src-a` fails to both | Source Pod CNI attachment, egress policy, Node A source side |
| Same-node fails while cross-node passes | Specific local forwarding/hairpin/policy/host dataplane issue |
| PodIP passes, ClusterIP fails | Service dataplane/selector/EndpointSlice/affinity |
| ClusterIP passes, Service DNS fails | CoreDNS/`resolv.conf`/search/DNS policy |
| TCP passes yet HTTP 503 | L7 application/upstream/backend; not a CNI failure yet |

This matrix is a **hypothesis map**, not an automatic root-cause lookup table.

## 4. Record Symptoms and Scope Before Testing

~~~text
Incident / UTC timestamp / cluster context / namespace:
Source Pod UID, nodeName, PodIP, image, labels, serviceAccount:
Destination Pod UID, nodeName, PodIP, readiness, port:
Destination called by app: PodIP, ClusterIP, headless Service, or DNS?
Protocol: TCP/UDP/HTTP/gRPC, IPv4/IPv6, TLS/mTLS:
CNI implementation, NetworkPolicy/sidecar, and node subnet:
Verbatim error: DNS, refused, timeout, TLS, HTTP status:
Occurred after reschedule, rolling update, node upgrade, or under load?
Actual selected endpoint if called via Service:
~~~

Do not use Pod name or replica labels instead of `spec.nodeName` as proof two Pods share a node. If an error reproduces only after rescheduling, record Pod UID/IP before and after; recreation changes IP/labels/readiness and invalidates direct comparisons.

## 5. Reading Pod Placement and Service Endpoints from the API

~~~bash
# Read-only; verify exact context and namespace.
kubectl config current-context
kubectl get nodes -o wide
kubectl -n inventory-prod get pods -o wide

# Extract name, nodeName, and IP from verified Pod names.
kubectl -n inventory-prod get pod api-abc -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.podIP}{"\n"}'
kubectl -n inventory-prod get pod catalog-def -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.podIP}{"\n"}'

# Dual-stack: inspect full PodIPs list if present.
kubectl -n inventory-prod get pod catalog-def -o jsonpath='{.status.podIPs[*].ip}{"\n"}'

# List Pods per node (substitute real node names).
kubectl -n inventory-prod get pods --field-selector spec.nodeName=worker-a -o wide
kubectl -n inventory-prod get pods --field-selector spec.nodeName=worker-b -o wide

# Read Service and its endpoints (if used).
kubectl -n inventory-prod get svc catalog -o wide
kubectl -n inventory-prod get endpointslices -l kubernetes.io/service-name=catalog -o wide
~~~

Names `api-abc`/`catalog-def`/`worker-a` are examples only. `spec.nodeName` is the scheduled node, and `status.podIP` is the Pod's current IP. If a Pod is Pending, lacks CNI attachment, or was just recreated, IP/Ready may still be settling. Record Pod UID/timestamp and pick **Ready** endpoints. EndpointSlices show endpoints/ports/readiness/topology; which backend a Service picks also depends on policies, session affinity, and the real dataplane.

To inspect events, policies, and full details:

~~~bash
kubectl -n inventory-prod describe pod catalog-def
kubectl -n inventory-prod get networkpolicies
kubectl -n inventory-prod get svc catalog -o yaml
kubectl -n inventory-prod get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

YAML/describe outputs can expose internal config or addresses; quote only relevant fields in tickets. If RBAC denies viewing nodes or policies, record the missing evidence; never escalate production permissions yourself.

## 6. Testing Order: Direct PodIP, ClusterIP, Then DNS

### 6.1. Three Probes Isolating Three Cause Groups

Inside the same source container and measurement window:

~~~text
1. GET http://<POD_IP_BACKEND>:8080/
   Baseline: pod-to-pod dataplane + policy + listener + HTTP
2. GET http://<CLUSTER_IP>:<SERVICE_PORT>/
   Adds: Service translation/forwarding and endpoint selection
3. GET http://catalog.inventory-prod.svc.cluster.local:<SERVICE_PORT>/
   Adds: name resolution and search domain/resolver policy
~~~

In step 1, **avoid using `localhost`** because it targets the source Pod's own network namespace. A direct PodIP path can still pass through a sidecar or mesh interception; if present, document it rather than claiming the test bypasses all L7 layers.

### 6.2. Verify Actual Ports and Selected Endpoint

Service `port` can differ from the container's `targetPort`. For example, Service TCP/80 forwards to backend TCP/8080. When testing direct PodIP, use **8080**; when testing ClusterIP/DNS, use **80**. Mixing up the two ports creates false `Connection refused` errors and unfairly blames the CNI.

Services can use `sessionAffinity: ClientIP`, `internalTrafficPolicy: Local`, topology hints, or proxy policies. Under **`Local`**, a ClusterIP request from a node lacking local endpoints may **intentionally not forward** per contract, even while cross-node direct PodIP succeeds. That does not prove inter-node Pod-to-Pod networking is broken.

### 6.3. EndpointSlice Does Not Replace Route Verification

EndpointSlices hold endpoint addresses, conditions, and ports. If one Pod dropped from EndpointSlices because it turned unready, the Service picks another backend while direct PodIP to the unready Pod fails. For fair comparisons, confirm both `echo` Pods serve **identical content**, are Ready, and avoid testing a terminating Pod against a stable one.

### 6.4. Headless Services

With `clusterIP: None`, DNS returns endpoint Pod IPs instead of an intermediate ClusterIP. When a DNS lookup returns multiple A/AAAA records, record which IP the app chose. If the FQDN returns multiple PodIPs, one HTTP success does not prove every endpoint is reachable.

## 7. Debug from the Exact Source Pod, Not the Admin Workstation

### 7.1. Prefer Probing from the Failing Network Namespace

~~~bash
# On a client Pod with wget/curl already installed.
kubectl -n inventory-prod exec api-abc -- \
  wget -qO- -T 5 http://10.244.2.18:8080/

# If image has curl, do not infer kubelet behavior from curl on the host.
kubectl -n inventory-prod exec api-abc -- \
  curl -sS --connect-timeout 2 --max-time 5 -v http://10.244.2.18:8080/

# If route tools exist in the image:
kubectl -n inventory-prod exec api-abc -- ip route
~~~

Pod names and IPs above are illustrative. `wget` flags differ between GNU Wget and BusyBox; consult the image's exact binary and `--help`. Never pass `-k` on HTTPS tests just to skip certificate verification. App requests may pass through a sidecar, and `kubectl exec` commands may still hit Pod interception while differing in process identity; note this clearly.

### 7.2. Distroless Images Lacking a Shell Are Not a Network Failure

Minimal images may lack `sh`, `curl`, `wget`, `ping`, or `ip`. `exec: "sh": executable file not found` simply means no shell binary exists. Safe options in order:

1. Application telemetry/logs showing actual IP, port, timeout, and tracing.
2. Existing binaries inside the container/Pod if safe for the running process.
3. A dedicated debug Pod in the namespace with **matching labels/SA/policy**, noting it is not identical to the app Pod.
4. An approved ephemeral debug container attached to the failing Pod if cluster and RBAC permit; it shares the Pod network namespace, yet differs in image tools, Linux capabilities, and process identity—do not assume it bypasses mesh or NetworkPolicy.

**Never** use a privileged debug Pod or `hostNetwork: true` as evidence for a normal Pod's path, since routing and access permissions differ completely.

### 7.3. Namespace, Labels, and ServiceAccount Affect Policy

NetworkPolicy selectors rely on namespace labels and Pod labels. If a debug Pod carries `app=debugger` while the app Pod carries `app=api`, they can hit different policies even on the same node. Do not conclude "CNI cross-node works" from a permissive debug Pod when the real workload is denied.

To isolate **node placement**, check labels, ServiceAccount, mesh annotations, and policy applicability across both sources. If you cannot reproduce every workload attribute, state the limitation and rely on live Pod telemetry.

## 8. Controlled Lab: Four Pods Across Two Worker Nodes

### 8.1. Preparation and Prerequisites

This lab requires a Kubernetes cluster where you are **authorized to create namespaces/Pods** and at least two schedulable worker nodes. Pick real node names from `kubectl get nodes -o wide`; verify `Ready`, taints, resources, and active NetworkPolicies. Operate strictly inside the test namespace; never alter CNI configs, cloud firewalls, or `kube-system` resources.

Baseline condition for comparing same-node vs. cross-node: the lab namespace **has no NetworkPolicy blocking** test traffic, or TCP/8080 is explicitly permitted among the four Pods. If external namespace policies or global CNI policies exist, document them instead of trying to bypass them.

~~~bash
# Only in an authorized test cluster; never in unapproved production.
kubectl create namespace cni-lab008

# Read-only node names to substitute NODE_A and NODE_B in the YAML.
kubectl get nodes -o wide
~~~

Do not modify cluster-wide node labels just to test. The lab uses `nodeSelector: kubernetes.io/hostname` based on **real label values** on the nodes; if the cluster lacks this label, use another scheduler/policy-permitted pinning method rather than forcing changes.

### 8.2. Four-Pod Manifest

Create a manifest file **only inside your lab workspace** with the contents below. `NODE_A` and `NODE_B` **must be replaced** with real `kubernetes.io/hostname` values from two different nodes before applying. This is a documentation example, not an action already run on a cluster.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: src-a
  namespace: cni-lab008
  labels:
    app: tcp-probe
    role: source
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_A
  containers:
    - name: tools
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: src-b
  namespace: cni-lab008
  labels:
    app: tcp-probe
    role: source
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_B
  containers:
    - name: tools
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: echo-a
  namespace: cni-lab008
  labels:
    app: tcp-echo
    role: destination
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_A
  containers:
    - name: http
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          mkdir -p /www
          printf 'ok-from-echo\n' > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: echo-b
  namespace: cni-lab008
  labels:
    app: tcp-echo
    role: destination
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_B
  containers:
    - name: http
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          mkdir -p /www
          printf 'ok-from-echo\n' > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
~~~

Because the four Pods serve simple probing, no Service, NodePort, or LoadBalancer is needed. Use an approved BusyBox `httpd`/`wget` image version matching registry policy and architecture; if a Pod fails to start due to image pull, that is **`ImagePullBackOff`/scheduling**, not CNI data yet.

Do not expose host ports, alter global daemons/CNI, or run bandwidth tests saturating links.

### 8.3. Create Pods and Verify Actual Placement

~~~bash
kubectl apply -f cni-lab008.yaml
kubectl -n cni-lab008 wait --for=condition=Ready pod/src-a --timeout=120s
kubectl -n cni-lab008 wait --for=condition=Ready pod/src-b --timeout=120s
kubectl -n cni-lab008 wait --for=condition=Ready pod/echo-a --timeout=120s
kubectl -n cni-lab008 wait --for=condition=Ready pod/echo-b --timeout=120s

kubectl -n cni-lab008 get pods -o wide
~~~

If a Pod stays Pending, inspect `kubectl describe pod` and events for node selectors, taints, quota, image pull, or admission policy. **Never remove taints or relax cluster policies** just to force the lab to run. If the Pods do not land on two different nodes, do not label subsequent tests cross-node.

### 8.4. Fetch Pod IPs Dynamically Without Hardcoding

~~~bash
kubectl -n cni-lab008 get pod echo-a -o jsonpath='{.status.podIP}{"\n"}'
kubectl -n cni-lab008 get pod echo-b -o jsonpath='{.status.podIP}{"\n"}'

kubectl -n cni-lab008 get pod src-a -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n cni-lab008 get pod src-b -o jsonpath='{.spec.nodeName}{"\n"}'
~~~

Record `IP_ECHO_A` and `IP_ECHO_B` from **this exact lab run**. After recreation, IPs can change; never copy addresses from an earlier run.

## 9. Execute the Lab Matrix and Read Results

### 9.1. Direct IP Tests with Short Timeouts

Use `wget` inside both client Pods with the real IPs from step 8.4:

~~~bash
# src-a -> echo-a (same-node A)
kubectl -n cni-lab008 exec src-a -- \
  wget -qO- -T 5 http://IP_ECHO_A:8080/

# src-a -> echo-b (cross-node A -> B)
kubectl -n cni-lab008 exec src-a -- \
  wget -qO- -T 5 http://IP_ECHO_B:8080/

# src-b -> echo-b (same-node B)
kubectl -n cni-lab008 exec src-b -- \
  wget -qO- -T 5 http://IP_ECHO_B:8080/

# src-b -> echo-a (cross-node B -> A)
kubectl -n cni-lab008 exec src-b -- \
  wget -qO- -T 5 http://IP_ECHO_A:8080/
~~~

`IP_ECHO_A`/`IP_ECHO_B` are placeholders to replace with real IPv4 literals. For IPv6 URLs, use bracket notation and verify BusyBox supports IPv6. Never assign the same IP to both Pods.

### 9.2. Save the Evidence Matrix

~~~text
Test time UTC | Source Pod/Node | Target Pod/Node | Target IP | TCP/HTTP result
09:00:00      | src-a/A         | echo-a/A         | IP_A      | 200 body ok
09:00:05      | src-a/A         | echo-b/B         | IP_B      | timeout
09:00:10      | src-b/B         | echo-b/B         | IP_B      | 200 body ok
09:00:15      | src-b/B         | echo-a/A         | IP_A      | timeout
~~~

This table **simulates an incident**, not real lab output. To rule out one-off startup hiccups or transient drops, run a small permitted number of trials (e.g., 3 per cell), logging exit codes, stderr, and latencies; never run an infinite connection loop. If a request fails with HTTP 404 yet gets a TCP/HTTP response, distinguish it clearly from a TCP timeout.

### 9.3. Clean Up Test Resources Properly

~~~bash
# Delete only the objects created in the lab namespace.
kubectl delete -f cni-lab008.yaml

# Delete the lab namespace only after confirming no other resources remain.
kubectl delete namespace cni-lab008
~~~

Do not run label-based bulk Pod deletes in `kube-system` or production. If others share the lab namespace, never delete the namespace without approval. Avoid `--force --grace-period=0` unless justified and authorized.

## 10. Reading TCP/HTTP Errors by Layer

| Symptom | Evidence Already Present | What Must Be Verified |
| --- | --- | --- |
| DNS NXDOMAIN/timeout | No valid IP returned by lookup | CoreDNS/search/DNS policy; do not jump straight to CNI |
| `No route to host` / `network unreachable` | Stack lacks usable route or received ICMP unreachable | Pod routes, node routes, IPv4/IPv6, ICMP/host policy |
| TCP `Connection refused` | Peer/middlebox rejected TCP (usually RST) | Pod listener bind, container port, firewall REJECT |
| TCP `i/o timeout` | Handshake did not finish before deadline | SYN/SYN-ACK, forward/return drops, MTU, conntrack |
| TCP connected, TLS alert/cert error | Transport reached a TLS endpoint | SNI/cert/trust/ALPN/mTLS, service mesh |
| HTTP 404/403 | An HTTP responder replied; likely route/ACL | Host/path, L7 policy, app logs |
| HTTP 502/503/504 | Proxy/upstream/health errored or unavailable | Endpoint selection, backend logs, Service/L7 routing |
| gRPC deadline/non-zero status | RPC failed per gRPC semantics | HTTP/2 ALPN, trailers, backend, deadline |

When HTTP GET returns 200, you have evidence of an **end-to-end app path for that request**; it still does not prove other traffic, other TCP ports, the other IP family, or high-load behavior are healthy.

## 11. NetworkPolicy: Inspect Both Ingress and Egress on Each Pod

### 11.1. Policy Selects Identity, Not Directly the Node

Standard Kubernetes NetworkPolicy applies to Pods by `podSelector`, `namespaceSelector`, port, and ingress/egress direction. When source or destination is selected by a policy, a flow must be allowed by active policies for **source egress** and **destination ingress**. An ingress allow rule on the backend does not override an egress deny on the client.

Different CNIs add global/cluster-wide policies, host endpoints, and L7/FQDN rules. Never look at an empty `kubectl get networkpolicies` output and claim the cluster has no network policies: cross-namespace defaults, plugin-specific policies, mesh policies, and cloud firewalls may exist.

### 11.2. Sample Ingress Policy to Read

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-http-probe
  namespace: cni-lab008
spec:
  podSelector:
    matchLabels:
      app: tcp-echo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: tcp-probe
      ports:
        - protocol: TCP
          port: 8080
~~~

This is a **study example**, not an applied config. `from.podSelector` here matches Pods in the **same namespace**; matching another namespace requires an explicit `namespaceSelector`. NetworkPolicy enforcement depends on the networking provider; if the CNI lacks support, the object existing does not prove dataplane enforcement.

### 11.3. Why Can Same-Node PASS / Cross-Node FAIL Still Be Policy?

Standard Kubernetes NetworkPolicy does not filter by node name. However, Pods on two nodes may differ in labels, namespace, or sidecar, a CNI agent on one node may be out of policy sync, or host/cloud policies based on node subnets can cause differences. With extended plugins, node/host policies carry distinct semantics.

Checks required:

- Do labels, namespaces, and ServiceAccounts match across both source Pods and both destination Pods?
- Does the namespace have default-deny ingress/egress or custom policies?
- Are global policies, host endpoints, service mesh identities, or mTLS active outside NetworkPolicy?
- What flow verdicts/drop reasons appear in CNI agent logs for the exact source, destination, port, and timestamp?
- If routed via a Service, does SNAT alter the source IP/identity compared with direct PodIP?

**Do not delete NetworkPolicy or spawn privileged debug Pods** just to force cross-node traffic through without approval, as doing so can expose databases or secrets.

## 12. Underlay and Overlay: Understanding Inner/Outer Packets

### 12.1. Multiple CNI Implementation Models

| Type | Typical Cross-Node Path | Where to Read Evidence |
| --- | --- | --- |
| Native/direct routing | Underlay/VPC routes to Pod IP or PodCIDR | Routes/BGP/VPC, node uplinks, ACLs |
| VXLAN/Geneve overlay | Inner PodIP packet wrapped in UDP tunnel between node IPs | CNI tunnel state, underlay UDP, MTU |
| IP-in-IP | Inner IP packet inside outer IP | Routes, IP protocol firewall, MTU |
| Cloud-native VPC IP | Pod IPs allocated/routed via VPC/ENI/subnet | VPC route tables/security groups, IPAM, node interfaces |
| eBPF dataplane | Forwarding/policy/service maps in kernel hooks | Agent maps/counters, route and policy telemetry |
| Hybrid | Direct within same zone, tunneled across subnets | Node/subnet/AZ placement and active mode |

Do not assume every overlay uses VXLAN/UDP 4789 or Geneve/UDP 6081 even though those are common defaults. Check port and encapsulation mode on the **actual CNI deployment**, rather than guessing from plugin name or a generic diagram.

### 12.2. Packet Traversing Two Nodes

~~~mermaid
sequenceDiagram
  participant P as Pod src-a
  participant A as Node A dataplane
  participant U as Underlay/VPC
  participant B as Node B dataplane
  participant Q as Pod echo-b
  P->>A: TCP SYN inner PodIP->PodIP
  A->>U: Routable packet or outer tunnel
  U->>B: Node-to-node transit
  B->>Q: Deliver TCP SYN
  Q-->>B: TCP SYN-ACK
  B-->>U: Reverse transit
  U-->>A: Return packet
  A-->>P: SYN-ACK
~~~

Same-node traffic may **bypass the node-to-node underlay**, so broken SGs/NACLs/routes/tunnels between nodes appear only on cross-node paths. Local paths still pass through network policies and conntrack.

### 12.3. PodCIDRs and Node Routes

Assumed example:

~~~text
worker-a NodeIP: 192.0.2.11
worker-b NodeIP: 192.0.2.12
PodCIDR A: 10.244.1.0/24
PodCIDR B: 10.244.2.0/24
src-a PodIP: 10.244.1.12
echo-b PodIP: 10.244.2.18
~~~

With native routing, node A needs a usable route to PodCIDR B and node B needs a return route to PodCIDR A. Routes may live in kernel tables, policy routing, BGP, cloud VPC, or eBPF—**not necessarily as a static host route in `ip route`**.

Read-only on an authorized node:

~~~bash
ip -4 route
ip -6 route
ip route get 10.244.2.18
ip rule show
ip -d link show
ip -s link show
~~~

`ip route get` in the host namespace may not reflect Pod routing when policy routing, eBPF, or VRFs are used. Never add manual routes in production to test before checking which plugin manages routing.

### 12.4. Cross-AZ and Subnet Boundaries

If same-node and same-AZ cross-node pass while cross-AZ fails, inspect underlay routing, cloud ACLs/security groups, MTU/VPN, node subnet policies, overlay tunnels/firewalls, and BGP peers. Never label it an AZ outage from a single Pod pair: test multiple pairs with identical endpoints/labels and measure traffic per subnet.

## 13. MTU/PMTUD: Small Packets Pass, Large Transfers Time Out

### 13.1. Encapsulation Consumes MTU

Outer tunnel headers add bytes, reducing effective MTU below underlay MTU. Never assume `1450` fits every plugin: overhead depends on VXLAN/Geneve/IPIP, IPv4/IPv6, encryption/VLANs, and features.

Typical symptom:

~~~text
Pod-to-Pod TCP SYN: PASS
Small GET /health: PASS
Large payload transfer: retransmissions/timeout
Same-node large payload: PASS
Cross-node via tunnel: FAIL
~~~

This points to a PMTU black hole, overlay MTU mismatch, fragment drops, or receiver/app stalls under large payloads. Run controlled tests and check packets/ICMP rather than calling it a DNS failure.

### 13.2. PMTUD Relies Critically on ICMP/ICMPv6

In IPv4, intermediate routers may send **ICMP Fragmentation Needed** for DF packets exceeding MTU; in IPv6, **ICMPv6 Packet Too Big** is essential for PMTUD. A firewall dropping these control messages can let **small TCP handshakes pass while large data transfers stall**.

In an authorized lab, where image/tools support it:

~~~bash
# Linux ICMP Echo; -s is payload size, not full IP packet size.
ping -c 3 -M do -s 1300 192.0.2.12

ip link show
ip route get 10.244.2.18
~~~

Do not treat a passing ping as proof TCP MSS/data paths work; ICMP policies may differ. `ping -M` is Linux `iputils` syntax and does not apply unchanged to BusyBox/Windows. For IPv6, account for IPv6 headers and family-specific routes.

### 13.3. Beware NIC Offloading in Captures

TSO/GSO/GRO/LRO and checksum offloading can make host PCAPs display skbs larger than wire MTU or incomplete checksums. Before concluding MTU is wrong, compare captures at source, destination, and underlay alongside CNI MTU config, SYN MSS, and PMTU error packets. Never disable offloading or lower node MTUs without evidence and rollback.

## 14. Node Firewalls, Cloud ACLs, and Return Routing

### 14.1. Does Policy See Inner Pod IP or Outer Node IP?

Over an overlay, underlay firewalls may see only **outer node IPs and UDP tunnel headers**. With direct routing, firewalls see **Pod IPs**. A security group allowing TCP/8080 to PodIPs does not automatically permit UDP tunnel traffic between node IPs, and vice versa. Verify the real packet shape at each enforcement point.

Stateless NACLs, stateful security groups, host `iptables`/`nftables`, and eBPF policies have distinct semantics. Never open `all/any` to "test" without determining real ports, protocols, addresses, and blast radius.

### 14.2. SYN Arrives Yet SYN-ACK Never Returns

~~~text
Pod src-a: sends SYN to Pod echo-b
Node A uplink: outer packet leaves node
Node B: receives SYN in Pod echo-b
Pod echo-b: sends SYN-ACK
Node A/source: never sees returning SYN-ACK
~~~

Top suspects are **return routing, firewall state, asymmetric routing**, or an incomplete capture—not a dead listener if `echo-b` already sent SYN-ACK. Attribute to firewall F only with matched drop verdicts/flow logs and tuple correlation.

### 14.3. Reverse-Path Filtering

Linux `rp_filter` can drop packets whose reverse route fails to match the incoming interface, especially with asymmetric routing, tunnels, and multi-homed nodes. Read-only check when authorized:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
~~~

Per-interface values and effective calculation also matter; compare real interfaces, ingress/egress routes, kernel logs, and CNI mode. **Never** set `rp_filter=0` node-wide by guesswork: weakening security posture can mask a real routing bug.

### 14.4. Two-Way TCP Differs from One-Way Packets

A→B succeeding requires SYN A→B and SYN-ACK B→A, whereas B→A opens a connection with **reversed client/server roles and a different 5-tuple**. A→B failing while B→A passes can reflect source/dest port policy, conntrack state, identity, or path asymmetry—not automatically a one-way physical link break.

## 15. Conntrack, NAT, and Per-Node State

### 15.1. PodIP and ClusterIP Can Traverse Different State Tables

Calling **direct PodIP** skips standard Service backend selection, yet can still pass through conntrack, NAT, policy hooks, proxies, or eBPF depending on CNI and architecture. Calling ClusterIP selects an endpoint, translates addresses, and tracks flow state per `kube-proxy`/eBPF implementation.

If a node has conntrack exhaustion, stale translations, or eBPF CT map pressure, new connections can time out while established ones survive. **Do not assume every CNI plugin uses Linux `nf_conntrack` identically**, as some store state in eBPF maps or custom tables.

### 15.2. Signals Suggesting State Exhaustion

- New TCP connection failures rise with load while existing connections stay largely intact.
- Node A fails far more than Node B, showing pressure/drop counters on Node A.
- Symptoms coincide with rolling deploys, connection churn, or SNAT port exhaustion.
- Agent/kernel logs show conntrack table full, map allocation errors, or invalid flow state.
- Direct PodIP passes while ServiceIP fails on one node despite healthy endpoints.

Correlate signals by **UTC window, node, 5-tuple, and dataplane type**. Never run `conntrack -F`, wipe eBPF maps, or restart CNI/`kube-proxy` cluster-wide in production to "reset state," as that can drop thousands of live sessions.

### 15.3. Service SNAT and Reverse Routing

Service flows can rewrite source/destination per `internalTrafficPolicy`/`externalTrafficPolicy`, masquerading, node locality, and implementation. A destination Pod seeing a different source IP may apply different policies, auth, or allowlists than direct PodIP. When comparing direct vs. Service, record both original and translated tuples at every measurement point. Never misdiagnose "CNI cross-node failure" when the request was actually rejected by a source-IP policy post-SNAT.

## 16. `kube-proxy`, eBPF, and Service-Only Failures

### 16.1. Three Separate Questions

1. Does **direct PodIP to a specific endpoint** succeed from that source Pod?
2. Does **`ClusterIP:servicePort`** succeed and select the right backend/`targetPort`?
3. Does the **Service DNS name** resolve to the expected address and hit the right Service?

Results help isolate causes:

| PodIP | ClusterIP | DNS Name | Priority |
| --- | --- | --- | --- |
| Pass | Pass | Fail | Resolver/CoreDNS/search/DNS NetworkPolicy |
| Pass | Fail | Fail | Service translation, endpoints, ClusterIP route, `kube-proxy`/eBPF |
| Fail | Pass | Pass | Service may pick another healthy backend; check exact endpoint |
| Pass | Pass | Pass | Tested path healthy; inspect workload/latency/specific timing |
| Cross-node fail | Fails when remote picked | Service path to remote Pod likely broken; identify backend |

### 16.2. `kube-proxy` Is Not Always Running

`kube-proxy` supports multiple dataplane modes depending on version/config; some Kubernetes clusters replace it entirely with eBPF Service load balancing. **Never inspect iptables for `KUBE-SVC` and declare `kube-proxy`/CNI dead** if the cluster does not run iptables mode.

Check actual implementation, endpoint selection, NAT/CT counters, and vendor-supported errors. Host tables/maps require explicit authorization. Never change `kube-proxy`/eBPF mode in production as an initial test.

### 16.3. Locality and Topology Policies

`internalTrafficPolicy: Local` restricts internal Service traffic to node-local endpoints. If node A lacks a local backend, Service calls from A fail by design even while direct PodIP to node B passes. Topology-aware routing, traffic distribution, `sessionAffinity`, or mesh policies can also bias endpoint selection, making Service tests **non-random**.

Inspect `Service.spec`, EndpointSlice hints/conditions, and actual selected endpoints; never use a passing `curl ClusterIP` to claim PodIPs on all nodes work.

### 16.4. Hairpin, NodePort, and LoadBalancer Differ from Direct PodIP

A Pod calling a Service that routes back to itself uses hairpin/NAT paths; NodePort/LoadBalancer traverses host/ingress paths distinct from direct PodIP. Same-node failing while cross-node passes can indicate a hairpin or Service policy fault rather than healthy inter-node CNI everywhere.

## 17. CNI Agent Health, Routes, and Control-Plane Convergence

### 17.1. Agent Ready Does Not Guarantee Dataplane Convergence

Many CNIs deploy per-node DaemonSet agents. Agent Pods can report `Running/Ready` while control-plane routes, tunnel peers, BGP state, policy programs, or IPAM mappings remain missing or out of sync; the dataplane may keep forwarding existing flows while the agent is degraded.

Read-only commands when RBAC permits:

~~~bash
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get events -n kube-system --sort-by=.lastTimestamp
~~~

**Never assume every CNI lives in `kube-system`**, or uses fixed agent Pod names. Read approved deployment details; compare logs/counters on the **failing node vs. a control node** over the same UTC window. Never restart DaemonSets arbitrarily.

### 17.2. CNI Fault Categories Worth Checking

| Component | Possible Sign | Bounded Verification |
| --- | --- | --- |
| Pod attachment/IPAM | Pod lacks IP, sandbox creation errors | Pod events, CNI/runtime agent logs |
| Host routes/BGP | Node A lacks route to remote PodCIDR | Routing table/BGP status and underlay path |
| Overlay tunnel | Outer packets dropped/misrouted, stale tunnel endpoint | Uplink vantages on both nodes, tunnel counters |
| Policy enforcement | Matching deny verdict or missing policy map | CNI policy monitor by flow tuple/time |
| eBPF maps/programs | Map pressure, lookup failure, program load error | Vendor monitor/status, kernel logs |
| Host interface/NIC | RX/TX drops, MTU mismatch, link errors | NIC and qdisc counters, controlled PCAP |
| Encryption | Tunnel/WireGuard/IPsec peer mismatch/handshake errors | Authorized plugin-specific peer state/logs |

Tool names and metrics vary by plugin (Calico, Cilium, Flannel, Antrea, OVN-Kubernetes, cloud-native CNI, etc.). Never run `calicoctl` on Cilium or vice versa without confirming the plugin. Vendor diagnostics may need elevated permissions; protect cluster security and stay read-only without change approval.

### 17.3. Node Readiness and Sandboxes

Node `Ready` reflects node-level health checks, **not a synthetic mesh test across every PodIP**. If kubelet reports sandbox creation failures or CNI ADD timeouts, the Pod has no usable IP yet; do not record that as a cross-node TCP failure. Check scheduling/Pod phases and network initialization first.

## 18. Packet Capture by Vantage Point, Not Just One Interface

### 18.1. Required Vantage Points

~~~mermaid
flowchart LR
  S["Source Pod namespace"] --> A["Node A local dataplane"]
  A --> U["Node A uplink / underlay"]
  U --> V["Node B uplink / underlay"]
  V --> B["Node B local dataplane"]
  B --> D["Destination Pod namespace"]
~~~

Select vantages by hypothesis:

- **Source Pod:** did TCP SYN leave from the right process and IP/port?
- **Node A egress:** was the packet routed/encapsulated off the node?
- **Node B ingress:** did the expected inner/outer packet arrive on Node B?
- **Destination Pod:** did SYN enter the namespace, and did the listener reply SYN-ACK or RST?
- **Reverse:** through which points did SYN-ACK return in order?

A packet absent from `eth0` does not prove it never reached the node: the plugin may use another interface, decapsulation, SR-IOV, XDP/eBPF redirect, or hardware-offload stages unseen by the capture tool. Verify the real dataplane first.

### 18.2. Narrowly Scoped Capture Filters

Example **read-only packet captures in an authorized lab**, requiring host/netns capture privileges:

~~~bash
# Observe inner TCP/8080 if the vantage sees Pod packets.
tcpdump -ni any 'host 10.244.1.12 and host 10.244.2.18 and tcp port 8080'

# Observe between two node IPs on uplink; do not assume inner TCP appears unencapsulated.
tcpdump -ni eth0 'host 192.0.2.11 and host 192.0.2.12'
~~~

Addresses and interfaces are illustrative. With VXLAN/Geneve, `eth0` shows **outer UDP tunnel** headers rather than inner TCP; with native routing, Pod IPs appear directly. Never filter only `tcp port 8080` on the uplink and claim no flow exists when packets are encapsulated.

### 18.3. Two Traces That Separate the Failing Hop

**Simulated trace 1:**

~~~text
Source Pod: sends SYN to remote PodIP
Node A uplink: outer tunnel packet leaves Node A
Node B uplink: no matching outer packet observed
Destination Pod: no SYN observed
~~~

Suggests underlay path/ACL/tunnel drop **or an incomplete capture**. Verify flow logs, matched firewall verdicts, interface, and timestamps rather than immediately blaming Node B's application.

**Simulated trace 2:**

~~~text
Destination Pod: receives SYN, replies SYN-ACK
Node B: sees return packet leave node
Source Pod: receives no SYN-ACK, retransmits SYN
~~~

Prioritize reverse path, conntrack, asymmetric routing, or capture completeness. Once the destination sent SYN-ACK, tweaking the listener will not help. With Service/NAT, correlate pre-/post-translation 5-tuples rather than matching raw IPs blindly.

### 18.4. Timestamps, Checksums, and Data Access

Two PCAPs with clock skew cannot yield accurate one-way delay by subtracting raw timestamps; rely on NTP/PTP evidence or RTT at a single vantage. TSO/GSO/GRO/checksum offload can make host PCAPs differ from wire frames. PCAPs contain Pod addresses, metadata, tokens, or cleartext; capture only the target flow and store/share per internal security policy.

## 19. DNS, IP Family, and Application-Level Path

### 19.1. DNS Success Does Not Prove Remote Pod Reachability

A Pod calling `catalog.namespace.svc.cluster.local` can receive a ClusterIP or Endpoint IPs even when cross-node routing or NetworkPolicy is broken. Test DNS separately (if tools exist) and then direct PodIP:

~~~bash
# Inside a client Pod with nslookup, if namespace DNS policy permits.
kubectl -n inventory-prod exec api-abc -- \
  nslookup catalog.inventory-prod.svc.cluster.local

# Then probe target PodIP on exact port, independent of DNS.
kubectl -n inventory-prod exec api-abc -- \
  wget -qO- -T 5 http://10.244.2.18:8080/
~~~

If DNS fails while direct PodIP passes, suspect DNS/Service discovery; if DNS passes while cross-node direct PodIP fails, focus on dataplane, routing, policy, or target listener. **Missing `nslookup` in the image is not DNS failure evidence.**

### 19.2. Dual-Stack and Separating IPv4/IPv6

Pods can hold both IPv4 and IPv6 addresses in dual-stack clusters; routes and NetworkPolicies/host firewalls can differ per family. If an FQDN picks AAAA and fails while direct IPv4 passes, do not lump it into an IPv4 CNI fault. Test A and AAAA/PodIPs separately, checking source family and destination listener/routing. For IPv6 PMTUD, never block all ICMPv6 since Packet Too Big and Neighbor Discovery are essential.

### 19.3. Service Mesh and TLS/mTLS

With a sidecar or ambient mesh, HTTP/gRPC may encounter identity policies, mTLS, L7 routes, SNI/ALPN, and proxy retries/timeouts. Direct PodIP TCP from a differently labeled debug Pod might pass while the mTLS app fails. Correlate proxy logs, traces, and identity policies on the real path rather than disabling the mesh to evaluate raw CNI.

### 19.4. HTTP 503/502 Is Not Equivalent to DNS Timeout

Receiving HTTP 503 from a proxy with a request ID proves an L7 responder is active. Cross-node CNI could still cause the proxy→backend upstream connect failure, so **test PodIP from the actual proxy/source**, check selected backend/Node, TCP outcome, and HTTP logs. Never assume every 503 is networking.

## 20. Latency and Performance: PASS May Not Be Enough

### 20.1. Same-Node Being Faster Than Cross-Node Is Normal Within Bounds

Cross-node paths over underlay/tunnels add hops, encapsulation, firewalls, and queues, so higher RTT is expected. **A few milliseconds' difference is not a CNI bug by itself**; check SLO baselines, network topology, load, packet loss, and application impact.

### 20.2. Time-Aligned Measurements

~~~text
Source   Target  Relation   TCP connect  HTTP total   HTTP result
src-a    echo-a  local A    2 ms         5 ms         200
src-a    echo-b  cross A-B  14 ms        25 ms        200
src-b    echo-b  local B    3 ms         6 ms         200
src-b    echo-a  cross B-A  15 ms        26 ms        200
~~~

These numbers are assumed. Comparing one idle local request against one overloaded remote request is invalid. Gather bounded samples, p50/p95, retransmissions, queues, CPU, and app processing times. An HTTP 200 taking 10 s still breaches SLO even though transport completed.

### 20.3. Avoid High-Load `iperf` Without Authorization

This lesson focuses on connectivity isolation, so do not saturate cross-node links with `iperf3` in production. If throughput/MTU testing is needed, get lab/rate-cap/canary scope and network owner approval, recording CPU/host resources, Pod limits, CNI encapsulation overhead, and packet drop counters.

## 21. Mistakes That Produce False CNI Conclusions

### 21.1. Using a Service to Infer Same-Node

If a source calls `http://catalog:8080`, the Service can pick any endpoint. Without knowing which endpoint served the request, you cannot label a sample same-node or cross-node just because one backend Pod sits on the same node. **Conclusions require direct PodIP tests or trace-verified selected endpoints.**

### 21.2. Using a Debug Pod with Different Policy

A debug Pod in `default` with different labels/mTLS or `hostNetwork: true` can follow a different path/policy than the failing app Pod. A passing `curl` from that debug Pod proves connectivity only for **that debug Pod**, not that the app is free of NetworkPolicy or mesh blocks.

### 21.3. Testing TCP/80 When the App Uses UDP/53 or gRPC/8443

Protocols and ports receive distinct policy and dataplane treatment. When the real protocol is gRPC over TLS/HTTP2, plain HTTP/8080 GET is not equivalent. When DNS UDP/53 fails, TCP/443 passing proves nothing about DNS routing. Match **the exact protocol and port** for baselines; use ICMP/UDP/health probes strictly as secondary controls.

### 21.4. Failing to Wait for Pod Ready or Confirm Node Placement

Pods Pending from taints, quota, `ImagePullBackOff`, or volume errors are not CNI TCP failures. A rescheduled Pod gets a new node/IP, so re-read `spec.nodeName` and `status.podIP` before each test round; otherwise samples no longer represent the intended same-node/cross-node pair.

### 21.5. Measuring One Direction and Blaming Node B for Dropping Traffic

A source TCP timeout can be SYN-ACK lost on the return path. A source PCAP cannot tell whether the server received SYN; obtain destination evidence and node uplink flows. Avoid claims like "Node B firewall dropped it" without matched logs.

### 21.6. Looking Only at CNI DaemonSet Ready

Agent Ready does not prove routes, BGP, or tunnel maps are complete. Node Ready does not test every cross-node PodIP. Compare agent logs, metrics, routes, and live traffic between the failing node and a healthy control node at the same UTC time.

### 21.7. Flushing All Policies or Conntrack to Test

Flushing state, restarting network agents, disabling `kube-proxy`, altering MTU, or opening all ports can disrupt the cluster and erase evidence. Make only the **smallest reversible change**, after saving packet/log evidence and receiving owner approval.

## 22. Investigation Workflow from Symptom to Conclusion

### Step 1 — Lock Error Class and Scope

Record verbatim client/request error, source Pod/node, target Pod/IP/Service, namespace, port, TCP/UDP/TLS/HTTP, UTC window, and count of affected replicas/worker nodes. Separate DNS failures, TCP refused, TCP timeouts, TLS alerts, and L7 HTTP 503; they point to different layers.

### Step 2 — Lock CNI Topology

Confirm networking implementation, network mode, node subnets/AZs, PodCIDRs, network policies, service proxy (`kube-proxy` vs. eBPF), overlay/direct routing, encryption, and mesh interception. Never assume unverified plugin defaults from its name.

### Step 3 — Pick an Exact, Ready Target PodIP

Read backend `spec.nodeName`/`status.podIP`/readiness from the API and check EndpointSlices. If the app uses a Service, identify the selected backend or test direct PodIP to remove selection variance.

### Step 4 — Build the 2×2 Matrix

From sources A/B, probe targets A/B in the same namespace/labels/port/protocol/IP family and close in time. Where policy intentionally denies, mark expected-deny as **Policy PASS**, not a CNI bug.

### Step 5 — Analyze TCP and L7

For each cell: DNS (if used), source PodIP, target PodIP, attempt duration, SYN/SYN-ACK/RST, HTTP status/payload, or `grpc-status`. TCP connected does not prove business success; no reply does not automatically mean missing routes.

### Step 6 — Separate PodIP, ClusterIP, and DNS

If direct PodIP fails cross-node, inspect dataplane/policy/routing. If direct passes while ClusterIP fails, inspect Service endpoint selection/translation. If ClusterIP passes while DNS fails, inspect CoreDNS/resolver/DNS NetworkPolicy. With mesh/sidecars, confirm the actual path.

### Step 7 — Isolate Node and Direction

Compare A→B vs. B→A, adding another Pod on Node B if authorized. Record node NIC/qdisc stats, underlay flows, tunnels or routes, host firewalls, and conntrack/map pressure. Evidence must match the same flow and UTC window.

### Step 8 — Choose Packet Capture Vantages

Place vantages at least at source Pod → Node A egress → Node B ingress → destination Pod and return path if needed. Overlay captures must separate outer NodeIP/tunnel traffic from inner PodIP/TCP. Do not mistake missing `tcp/8080` on a physical uplink for a drop if packets are encapsulated.

### Step 9 — Verify Policy and CNI State

Read ingress/egress NetworkPolicies, plugin global rules, cloud SGs/NACLs, CNI agent/BGP/tunnel logs, MTU/PMTUD, `rp_filter`, and conntrack telemetry. Name a component root cause only with matched packet/deny/error evidence or convincing controls.

### Step 10 — Apply Narrow Fix and Post-Verify

Fix the exact route/ACL, node peer, MTU, policy, Service config, or app readiness backed by evidence, with canary, stop criteria, rollback, and negative controls. Verify **all four 2×2 cells**, Service/DNS, live TLS/HTTP/gRPC, and confirm out-of-scope traffic stays restricted.

## 23. Quick Isolation Matrix

| Same-Node | Cross-Node | Direct PodIP | Service/DNS | Priority Direction |
| --- | --- | --- | --- | --- |
| Pass | Fail both ways | Remote fails | May fail | Inter-node route/tunnel/underlay/host firewall/policy |
| Pass | Fails A→B | Pod B fails from A | Indeterminate | Node B ingress, reverse route, source identity, ACL |
| Pass | Pass | All pass | ClusterIP fails | Service proxy, EndpointSlices, `port`/`targetPort`, affinity |
| Pass | Pass | All pass | DNS fails | CoreDNS/resolver/DNS NetworkPolicy/search domain |
| Pass | Fails on large payload | Small SYN/GET pass | Depends | MTU/PMTUD, encapsulation, ICMP/ICMPv6 filtering |
| Fails to one destination | Fails to same destination | Dest PodIP fails | Service may pass via another Pod | Destination app health/listener/policy |
| Fails from one source | Fails from same source | Source fails | Depends | Source Pod route/egress label/mesh/node dataplane |
| Intermittent | Under high load only | New flows fail | Mixed | Conntrack/map pressure, drops, queues, resources |
| Same fails | Cross passes | Local path fails | Depends | Local forwarding/hairpin/host policy/Service selection |
| Pass | Pass | TCP/HTTP pass | gRPC fails | TLS/ALPN, mesh auth, streams/backends, L7 |
| Pass within AZ | Fails cross-AZ | Remote zones fail | Depends | Cloud underlay, SG/NACL, subnet routes, tunnel peers |
| Insufficient data | Unclear | Pod lacks IP/Ready | — | Scheduling/CNI ADD/init, not a valid transport test yet |

**Warning:** this table guides **verification order**, not automatic root-cause attribution. Patterns can stem from multiple concurrent causes; conclusions require matching packet/log/policy data.

## 24. Scenario A — Both Local Paths Healthy, Cross-Node Tunnel Blocked

**Assumed context:** Two worker nodes A/B in a VPC; CNI uses overlay tunneling. Direct TCP/8080 lab test:

~~~text
src-a -> echo-a (A-local) : 200
src-b -> echo-b (B-local) : 200
src-a -> echo-b (A->B)    : timeout
src-b -> echo-a (B->A)    : timeout
~~~

**Additional data gathered:**

~~~text
Node A: source SYN leaves Pod, outer tunnel packet leaves Node A uplink
Node B: no outer tunnel packet arrives from A
Node B: likewise B->A never reaches Node A
Matched cloud flow log: node subnet ACL DENY on tunnel traffic
CNI config: overlay protocol/port verified from deployment
~~~

**Analysis:** Same-node skips that node-to-node underlay segment, so local success and remote failure match a blocked tunnel/underlay. A matched cloud deny on the exact outer node IP/protocol/port provides strong localization beyond a raw TCP timeout.

**Do not do:** open `0.0.0.0/0` across all ports VPC-wide or switch overlay modes during production hours. Also never assume UDP/4789 if the plugin uses a different mode or port.

**Controlled fix:** Network/CNI owner updates the exact node-to-node rule for intended overlay traffic across node subnets/security groups under change control. **Post-verification:** all four direct PodIP cells pass, Service/DNS work, out-of-group negative controls remain denied, and tunnel/drop counters stabilize.

## 25. Scenario B — Missing Route to Node B PodCIDR

**Assumed context:** Cluster uses native routing; Node B just joined a new node pool. Same-node direct PodIP succeeds; A→B remote fails. Cloud route tables/BGP lack the route to Node B's PodCIDR.

~~~text
Node A: PodCIDR A = 10.244.1.0/24
Node B: PodCIDR B = 10.244.2.0/24
Source Pod A: 10.244.1.12
Destination Pod B: 10.244.2.18
Routing evidence: no usable route to 10.244.2.0/24
CNI agent: peer/route programming errors in the same window
~~~

**Analysis:** Direct-routing implementations require underlay/host routing to forward PodCIDR B to Node B and return PodCIDR A to Node A. Seeing `kubectl get nodes` Ready is insufficient; local Pod traffic works even while route advertisements have not converged.

**Verification:** Compare route tables and control-plane peers on a healthy node vs. failing node, outbound packets with `dst PodIP`, and network flow logs. If Node A lacks the route while Node B has it, failure can appear asymmetric.

**Fix:** Restore route/BGP/VPC mapping via the active CNI's mechanism. Never add permanent manual `ip route add` entries when the CNI manages routing. **Post-verification:** A→B/B→A TCP/HTTP succeed, routes persist across node reboots, and unwanted routes stay closed.

## 26. Scenario C — Pods A and B Differ in Policy Identity, Not a Tunnel Bug

**Assumed context:** Source Pod `src-a` carries `role=api`, `src-b` carries `role=debug`; destination NetworkPolicy allows only `role=debug` in that namespace. The debug Pod on Node B connects to `echo-b`, while the app Pod on Node A fails connecting to `echo-b`. Operators blame cross-node CNI.

**Evidence:**

~~~text
src-a label role=api; node A; TCP->echo-b timeout
src-b label role=debug; node B; TCP->echo-b pass
Policy ingress matchLabels role=debug, port 8080
CNI policy verdict on exact 5-tuple src-a -> echo-b: DENY
~~~

**Analysis:** The two sources **are not label-equivalent**, making this an invalid node comparison. NetworkPolicy acts on identity, not node placement. The matched DENY identifies policy as the direct cause.

**Check:** Test with matching source identities/namespaces on both nodes in an authorized lab, or inspect policy selectors and app logs without dropping policy. If `role=api` legitimately needs backend access, owner/security approve scoped ingress/egress allow rules for that exact identity/port.

**Post-verification:** Authorized apps connect across nodes, debug/unapproved Pods remain denied per design, and CNI tunneling remains untouched.

## 27. Scenario D — Small SYN Passes, Large Overlay Transfer Hits PMTU Black Hole

**Assumed context:** Cross-node TCP connect and 100-byte health GET succeed, yet multi-MiB uploads stall; same-node large uploads work cleanly. Underlay MTU, tunnel overhead, and ICMP rules changed during a recent upgrade.

~~~text
Direct TCP connect A->B: success
Small HTTP GET A->B: HTTP 200
Large payload A->B: retransmissions / stall
Local A->A large payload: success
Node/tunnel MTU: mismatched in live config
ICMP PMTU errors: likely blocked along path
~~~

**Analysis:** This is not DNS, and saying "TCP/8080 is open" is insufficient. Outer encapsulation requires adequate MTU; dropping ICMP Fragmentation Needed / Packet Too Big breaks PMTUD. Also rule out application payload limits or TLS/HTTP timeouts via logs.

**Checks:** Measure Pod/netdev MTU, SYN MSS, tunnel overhead, size-dependent failures, packet captures, and PMTU errors at both ends, factoring in NIC offloading before reading frame sizes.

**Fix:** Adjust MTU, PMTUD/ICMP policy, or tunnel configuration **per exact implementation** with canary and rollback, rather than blindly lowering node MTU to a guessed number. **Post-verification:** small/large transfers, same-node/cross-node, TCP retries, p95, and IPv4/IPv6 all meet targets.

## 28. Scenario E — SYN-ACK Blocked on Return Path

**Assumed context:** A Pod on Node A calls a Pod on Node B over TCP/8080 and times out. On Node B, logs show SYN reached the listener and Node B emitted SYN-ACK. Node A never receives SYN-ACK due to asymmetric return routing or stateful firewall rules.

~~~text
Node A Pod src-a: SYN src=10.244.1.12:53000 -> 10.244.2.18:8080
Node A egress: SYN left node over underlay/tunnel
Node B ingress: SYN arrived
Pod echo-b: SYN arrived; TCP stack sent SYN-ACK
Node B egress: SYN-ACK left node
Node A ingress: no matching SYN-ACK observed
Matched flow log: return packet DROP/out-of-state at an ACL
~~~

**Analysis:** From source timeouts alone it is easy to assume Node B never received the request. Destination captures prove SYN arrived and the stack replied. A matched return-path drop provides narrow localization; never assume all B→A flows fail since a fresh B→A connection uses different ports, identities, and state.

**Check:** Pre-/post-NAT 5-tuples, node IPs if tunneled, forward/return routes, cloud stateful/stateless filters, `rp_filter`, and clock synchronization. If flow logs do not match the 5-tuple, keep hypotheses open.

**Fix:** Repair the exact return route, stateful inspection, or ACL under approved policy—**never** open `any/any` and never alter a working listener. **Post-verification:** complete SYN/SYN-ACK/ACK in both matrix directions, HTTP 200 from the exact source Pod, and out-of-scope traffic still denied.

## 29. Scenario F — Service Has `internalTrafficPolicy: Local`

**Assumed context:** Node A has no backend Pod for Service `catalog`; Node B hosts one backend. The namespace has Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: inventory-prod
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
  internalTrafficPolicy: Local
~~~

**Observations:**

~~~text
From Pod on node A:
  GET http://10.244.2.18:8080/     -> 200 (direct PodIP cross-node)
  GET http://CATALOG_CLUSTER_IP:80/ -> fail/no local endpoints

From Pod on node B:
  GET http://CATALOG_CLUSTER_IP:80/ -> 200 (local backend)
~~~

**Analysis:** Cross-node Pod-to-Pod **is working**. ClusterIP on Node A excludes the Node B endpoint because the Service enforces a local traffic policy. This is configured locality behavior, **not proof of a broken inter-node CNI**. Exact failure behavior depends on implementation and EndpointSlice conditions; read the spec and endpoints rather than guessing.

**Verification:** Compare Service YAML, ready endpoints/nodes, source node, direct PodIP, ClusterIP, and service proxy/eBPF logs. Do not tweak CNI MTU or underlay when direct PodIP already passes.

**Change:** If business requirements need cross-node access, the owner evaluates `internalTrafficPolicy: Cluster` or local backend scheduling per architecture. Changes affect latency and traffic locality and require canary/rollback. **Post-verification:** Service meets SLO and policy while direct PodIP stays healthy.

## 30. Scenario G — Conntrack/eBPF State Pressure on One Node Only

**Assumed context:** On `worker-A`, batch jobs constantly open short-lived TCP connections. Client Pods on A intermittently time out on new connections to remote Pods, while clients on B are stable. Most established gRPC streams stay alive.

~~~text
A-local tests: mostly PASS with spikes
A->B new TCP: intermittent timeout during high connection churn
B->A new TCP: noticeably steadier
Node A telemetry: conntrack/map allocation pressure, drops
App errors: concentrated on new connections, not existing streams
~~~

**Analysis:** Pressure on per-node state tables can drop new connections while the underlying network path works. Still verify **implementation**: Linux `nf_conntrack` metrics do not cover all eBPF CT maps, and drop counters must align with load and UTC window. Never conclude Node A is healthy solely from `kubectl get nodes` Ready.

**Verification:** Probe the same IP/port/protocol from clients on A and B, collect node counters, flow logs, and retransmission timelines, and compare low load vs. safe higher load. Test Service and direct PodIP separately since Service translation can use distinct state.

**Fix:** Identify the cause of connection churn/limits, leaks, or NAT/policy capacity on the exact dataplane. Apply per-node/rollout fixes with approval rather than flushing conntrack or eBPF maps cluster-wide. **Post-verification:** new connection failure rate drops, established sessions stay intact, and CPU/memory/latency plus negative controls show no regression.

## 31. Scenario H — CNI Agent or Route Peer on One Node Has Not Converged

**Assumed context:** Node B was just replaced by autoscaling; Pod `echo-b` is Ready and same-node clients on B reach `echo-b` cleanly. Pods on A time out reaching `echo-b`, while cross-node traffic to other nodes passes.

~~~text
Node B recently joined cluster
echo-b PodIP assigned, application listens TCP/8080
src-b@B -> echo-b@B: 200
src-a@A -> echo-b@B: timeout
src-a@A -> echo-c@C: 200
CNI agent/route telemetry: B peer/tunnel/prefix not yet updated or errored
Node-level route/flow evidence: packets from A never delivered to B Pod
~~~

**Analysis:** The fault correlates with Node B and its join time, not the entire cross-node fabric. Suspect unconverged routing/BGP, stale tunnel endpoint, cloud IPAM/ENI attachment, policy maps, or a host firewall on the new node—while still ruling out readiness and security group/node pool mismatches.

**Check:** `kubectl get pod -o wide`/Pod UID, CNI agent logs on B, peer/route/tunnel state on A and B, node subnet/AZ, and packet path. Comparing with Node C is a **useful negative control**, though not a substitute for matching source/dest tests.

**Fix:** Use the approved CNI/cloud node lifecycle procedure to reconcile peer/routing/config on that specific node; avoid restarting the entire DaemonSet or deleting PodCIDR assignments manually. **Post-verification:** A→B/B→A, cross-traffic to other nodes, Service DNS, and fresh Pod creation all pass.

## 32. Self-Check Exercises and Answers

### Exercise 1 — Does Same-Node Mean Same Network Namespace?

Two Pods sit on the same node, and Pod A calls `localhost:8080` to reach Pod B. Does this test Pod-to-Pod networking?

**Answer:** No. Separate Pods normally have distinct network namespaces even on the same node; `localhost` stays inside Pod A. Call **B's PodIP** and right port instead. Exceptions where containers share a Pod or specific `hostNetwork` modes must be noted explicitly.

### Exercise 2 — Why Not Test Only One Pair of Pods?

A source Pod on A times out calling a backend on B, while source A succeeds calling a different backend on A. Is that enough to prove cross-node CNI is broken?

**Answer:** Not yet. The two backends can differ in readiness, labels, port, namespace, or policy. You need a 2×2 matrix with equivalent sources/destinations and direct PodIPs, testing both A→B and B→A.

### Exercise 3 — Four-Cell Matrix

`src-a→echo-a` and `src-b→echo-b` both return HTTP 200; `src-a→echo-b` and `src-b→echo-a` both time out. Name three areas to investigate first.

**Answer:** Inter-node underlay/tunnel or direct PodCIDR routing; node/cloud firewalls/ACLs or per-node network policy enforcement; MTU/PMTU/conntrack/CNI agent state. These are priority hypotheses, not conclusions yet.

### Exercise 4 — A→B Fails, B→A Passes

Can you assert the physical link is broken solely in the A→B direction?

**Answer:** No. Every TCP connection needs packets both ways and reverses **client/server roles, source ports, and policy identities**. Trace SYN/SYN-ACK, NAT, ingress/egress policies, return routing, and conntrack.

### Exercise 5 — All Sources Fail Reaching `echo-b`

When both `src-a` and `src-b` fail reaching `echo-b` while `echo-a` passes, what are the top suspects?

**Answer:** `echo-b` health/listener/port, ingress policy matching destination labels, or Node B's dataplane. Check Pod status/readiness, listener, and captures into Pod B before blaming the whole cluster.

### Exercise 6 — Only One Source Fails

`src-a` fails reaching all targets while `src-b` reaches all targets. Should you inspect the source's routing/policy first?

**Answer:** Yes. Check source Pod CNI attachment, source namespace/labels/egress policy, sidecar/mTLS, and Node A dataplane. Do not blame all B nodes.

### Exercise 7 — Direct PodIP Passes, ClusterIP Fails

With the same source and a healthy backend Pod, direct PodIP returns HTTP 200 yet Service ClusterIP fails. What do you inspect first?

**Answer:** Service `port`/`targetPort`, selector/EndpointSlice, endpoint readiness, locality/affinity, and `kube-proxy` or eBPF Service LB/conntrack; DNS is not the main suspect when testing a literal ClusterIP.

### Exercise 8 — ClusterIP Passes, FQDN Fails

Where do you focus hypotheses?

**Answer:** Resolver/CoreDNS, search suffixes, namespace, DNS UDP/TCP 53 policy, DNS cache, or chosen IP family. Compare `nslookup` from the source Pod with literal ClusterIP rather than assuming cross-node underlay is broken.

### Exercise 9 — Is PodIP Cross-Node Proven When Calling Through a Service?

A Service has backends on both A and B. Client A calls the Service three times and all three succeed. Is the cross-node path to B proven healthy?

**Answer:** No. The Service may pick endpoint A via session affinity, topology hints, or `internalTrafficPolicy`. Test direct PodIP B or verify via traces that endpoint B was actually hit.

### Exercise 10 — `internalTrafficPolicy: Local`

Node A has no local backend. `internalTrafficPolicy: Local`; direct PodIP to Pod B passes while ClusterIP from A fails. Is this a CNI bug?

**Answer:** This can be properly configured Service locality behavior rather than a cross-node PodIP dataplane failure. Read Service spec and EndpointSlices; change policy only if business needs require cross-node routing and approval is granted.

### Exercise 11 — NetworkPolicy Ingress/Egress

Ingress allows TCP/8080 from the selected source, yet the source has egress default-deny. Will the connection definitely pass?

**Answer:** No. Both source egress and destination ingress must allow it when both sides are isolated. Standard NetworkPolicy also relies on CNI enforcement, and global/host policies exist outside the standard API.

### Exercise 12 — What Is Node Placement?

In `kubectl get pod -o yaml`, which fields hold the assigned node and Pod IP?

**Answer:** `spec.nodeName` and `status.podIP` (plus `status.podIPs` for multi-IP). Pair with Pod UID/readiness so stale Pod data after recreation is not reused.

### Exercise 13 — Does Node Ready Guarantee Networking?

`kubectl get nodes` shows both Ready. Can you skip checking CNI tunnel routes?

**Answer:** No. Node readiness is not a synthetic probe across all PodIPs; CNI peers, BGP routes, policy maps, and underlay links can still fail independently.

### Exercise 14 — Pod Unready and Has No IP

A Pod is Pending due to `ImagePullBackOff` or sandbox creation failure and lacks a usable PodIP. Is that a cross-node TCP timeout?

**Answer:** Not a valid transport test yet. Diagnose scheduling/image/network-setup events first instead of marking a 2×2 cell failed.

### Exercise 15 — Is a Debug Pod on the Same Node Sufficient?

A debug Pod on Node A uses `hostNetwork: true`, while the app uses normal Pod networking. The debug Pod connects to B—does that prove the app's A→B CNI path is healthy?

**Answer:** No. `hostNetwork` has different routing, policy, and namespace. Test from the actual app Pod or a debug Pod with matching network identity/policy, and document limitations.

### Exercise 16 — VXLAN and TCP/8080 on the Uplink

Pod A→B traverses a VXLAN tunnel. `tcpdump -ni eth0 'tcp port 8080'` shows zero packets. Can you conclude the flow never left A?

**Answer:** No. The uplink carries **outer UDP tunnel packets** encapsulating inner TCP/8080. Verify mode/port/vantage and correlate Pod-namespace captures with decapsulated views.

### Exercise 17 — Direct Routing Missing a Route

Node A lacks a usable route to PodCIDR B under native routing. Same-node passes, cross-node fails. What should you inspect?

**Answer:** Node routing/BGP/VPC routes, return route on B, node uplink packets, and CNI agent logs; only add manual host routes if approved with clear CNI ownership and rollback.

### Exercise 18 — TCP Handshake Passes yet Large Payloads Fail

Name two hypotheses to test before touching DNS.

**Answer:** Encapsulation/tunnel MTU/PMTUD black hole with blocked ICMP/ICMPv6 errors; plus app/TLS payload limits or server processing stalls. Measure SYN MSS, interface MTUs, large-packet retransmissions, and PMTU errors on the exact path.

### Exercise 19 — Is MTU 1450 Always Right?

Across all overlay CNIs, can you safely set Pod MTU=1450 without checking the underlay?

**Answer:** No. Overhead depends on plugin, encapsulation, options, encryption, IPv4/IPv6, underlay MTU, and NIC features. Calculate and measure against the real implementation; apply narrow changes with verification.

### Exercise 20 — `rp_filter`

Source SYN arrives on Node B yet never enters Pod B on a multi-homed or asymmetrically routed node. Why check `rp_filter`?

**Answer:** Reverse-path filtering can drop packets whose reverse route to the source disagrees with the incoming interface/mode. Inspect ingress captures, routing, policy routing, kernel drop stats, and effective sysctls; never disable `rp_filter` host-wide by guesswork.

### Exercise 21 — Conntrack Pressure

New TCP connects fail under high load while existing gRPC streams keep running; one node reports map drops. What could it be?

**Answer:** Per-node state/conntrack/eBPF map pressure, SNAT port exhaustion, or churn; correlate counters with timestamps and flows. Never flush all CT tables/maps and avoid declaring certainty without full data.

### Exercise 22 — TLS Alert After TCP

Cross-node TCP handshakes succeed, yet gRPC fails on mTLS identity. Should you edit CNI routes?

**Answer:** Not yet. Transport reached the TLS peer; inspect SNI/cert/trust/mesh identity, HTTP/2 ALPN, and `grpc-status`/logs. Investigate CNI only if separate packet evidence warrants it.

### Exercise 23 — HTTP 503 from Service

Service ClusterIP returns HTTP 503 while direct PodIP to one backend returns 200. Possible causes?

**Answer:** Service picked another unhealthy backend, proxy/mesh had no healthy upstream, selector/endpoint mismatch, or the app returned 503. Check selected endpoint, EndpointSlice/`targetPort`, and request IDs before blaming CoreDNS or routing without a trace.

### Exercise 24 — CNI DaemonSet Ready

CNI agent Pods are Running/Ready yet cross-node tunnels lost a peer. Is this contradictory?

**Answer:** No. Agent containers can pass liveness/readiness probes while route/tunnel/policy maps fail to converge. Inspect dataplane metrics and actual peer/route state, not just Pod phase.

### Exercise 25 — Cross-AZ Fails While Same-AZ Cross-Node Passes

What should you observe first?

**Answer:** Underlay routing, VPC SGs/NACLs, node subnet policies, tunnel/encryption peers, inter-zone MTU differences, and CNI route advertisements. Gather enough node/Pod samples with matching labels before declaring an AZ outage.

### Exercise 26 — Source Pod Gets HTTP 200 Yet p99 Spikes

Same-node p95=5 ms, cross-node p95=250 ms during backup load. Can you conclude CNI is dropping packets?

**Answer:** Not yet. Queueing/bufferbloat, policy inspection, CPU contention, proxy/server wait, bandwidth limits, or retransmissions can all raise tail latency. Measure RTT/tail latency, qdisc/NIC drops, TCP state, and app timings at matching load and endpoints.

### Exercise 27 — ICMP Ping Fails, TCP/HTTP Passes

If cross-node ping fails while cross-node HTTP/8080 returns 200, do you need to change the CNI?

**Answer:** Not on that evidence. ICMP may be filtered or rate-limited. Verify connectivity using the **application protocol**; never treat ICMP as mandatory for HTTP.

### Exercise 28 — DNS Resolves Differently for IPv4/IPv6

Backend FQDN has A and AAAA; IPv4 direct passes while IPv6 fails. Can you label it a DNS bug?

**Answer:** No. DNS can return valid addresses while IPv6 routing, NetworkPolicy, listener binding, or PMTUD fails. Test each address family and selected PodIP separately, inspecting IPv6 source and backend bindings.

### Exercise 29 — One-Way Packet Capture

Source PCAP sees three SYN retransmissions with no server capture. Is it certain Node B's firewall dropped them?

**Answer:** Not yet. Packets may be lost on Node A, the underlay, Node B, or the returning SYN-ACK—or missed by the capture. Gather source/Node A/Node B/destination vantages and matched flow logs.

### Exercise 30 — Narrow Fix Verification

All four 2×2 cells pass after a node firewall fix, yet Service DNS still fails. Can you close the incident?

**Answer:** No, if business flows rely on DNS. Verify Service ClusterIP, DNS, selected endpoints, TLS/HTTP/gRPC SLOs, negative controls, and unrelated traffic. Document cross-node PodIP success separately from the remaining DNS/Service fault.

## 33. Same-Node vs. Cross-Node Investigation Report Template

This template prevents shallow reports like "same-node Pod pings, cross-node doesn't, so CNI is broken" before confirming actual endpoints, NetworkPolicies, and packet paths.

~~~text
INCIDENT:
Ticket / owner / UTC window / impact / SLO:
Verbatim error, frequency, reproduction time:
Cluster context / namespace / Kubernetes version:
Application request, method/path, TCP/UDP/TLS/HTTP/gRPC:
Why suspect same-node vs. cross-node? Baseline?
Recent changes: Node rotation, CNI upgrade, MTU, route, policy, AZ:

SOURCE:
Source Pod name + UID + image/version + readiness:
Source namespace/labels/serviceAccount/mesh:
Source spec.nodeName, status.podIP/podIPs:
Source network namespace, route/interface (if available):
Source app actual URL, selected IP, port, timeout:
Source identity/egress policy, NAT/SNAT if any:

DESTINATION:
Destination Pod name + UID + image/version + readiness:
Destination namespace/labels/serviceAccount/mesh:
Destination spec.nodeName, PodIP, listener bind:
Actual container port/protocol, app/health status:
Applicable ingress NetworkPolicy/host/global policy:
If using Service: ClusterIP, port, targetPort, internalTrafficPolicy:
EndpointSlice addresses/conditions, actual selected endpoint:

CNI / NODE CONTEXT:
CNI provider/version/dataplane mode, native routing vs. tunnel:
Service forwarding kube-proxy/eBPF, policy engine:
Node A/B addresses, subnet/AZ, PodCIDRs:
Route/overlay/tunnel peers, encryption, and underlay path:
Firewall/SG/NACL/host policy in both directions:
Pod/underlay MTU, PMTU/ICMPv6, NIC/offload:
Conntrack/eBPF state/queue counters, CNI agent logs:
Pod sandbox events, node readiness, recent node lifecycle:

CONTROLLED MATRIX (direct PodIP, same protocol/port):
A src-a -> echo-a A : UTC / srcPodIP / dstPodIP / result:
A src-a -> echo-b B : UTC / srcPodIP / dstPodIP / result:
B src-b -> echo-b B : UTC / srcPodIP / dstPodIP / result:
B src-b -> echo-a A : UTC / srcPodIP / dstPodIP / result:
Trial count, timeout, protocol family, payload size:
Are source labels/identity and target readiness truly equivalent?
Was direct PodIP tested separately from Service?
Was actual selected endpoint identified when testing ClusterIP?

LAYER RESULTS:
Direct PodIP TCP/SYN/SYN-ACK/RST:
Direct PodIP HTTP/gRPC status and request ID:
Service ClusterIP result, selected endpoint, affinity:
DNS query/response/name/selected A/AAAA:
TLS SNI/certificate/ALPN if used:
Cross-node vs. same-node p50/p95 latency / error rate:
Any NetworkPolicy deny verdicts by 5-tuple/UTC?

PACKET PATH EVIDENCE:
Source Pod capture: frame/UTC/5-tuple:
Node A local/uplink: inner/outer packet, interface:
Underlay/cloud flow logs: route/allow/deny:
Node B uplink/local: ingress/decapsulation:
Destination Pod capture: SYN seen, ACK/RST sent:
Return SYN-ACK path, reverse route/rp_filter:
NAT/Service translation mapping, clock offset, capture drops:
Verified underlay tunnel port/protocol (not guessed default):
Missing vantages or uncertainty:

HYPOTHESES / CHANGE:
First failing boundary per evidence:
Priority hypothesis and eliminated hypotheses:
Matched CNI/underlay/policy/firewall error evidence:
Have DNS, Service, Pod path, and app been separated?
Owner/security approval, minimal scope, blast radius:
Canary workload/node, stop criteria, rollback:
Negative controls (out-of-scope sources/ports/networks still denied):

POST-CHANGE:
2×2 matrix with same source/target/protocol/time/load:
Direct PodIP + ClusterIP + DNS tests:
TLS/HTTP/gRPC business result and SLO:
Node-to-node tunnels/routes, policy verdicts/drop counters:
MTU large payload, IPv4/IPv6 if applicable:
No regression on other namespaces/services/flow types:
Follow-up window, ownership, outstanding unknowns:
~~~

### 33.1. Example Insufficient Assessment

"`src-a` calling `echo-b` timed out while calling `echo-a` succeeded. Because same-node works and cross-node fails, we must restart the CNI DaemonSet."

**Missing:** no B→A test, no verified PodIP/Node/Ready, labels/policy, Service selected endpoint, TCP SYN path, or CNI logs. Restarting CNI is an unsubstantiated change.

### 33.2. Example Evidence-Based Assessment

"During 09:00–09:10 UTC, the four-cell direct PodIP TCP/8080 matrix yielded: A→A and B→B HTTP 200; A→B and B→A TCP timeouts. All four Pods share the same image/labels/serviceAccount, are Ready, and reside on the verified nodes; source Pod captures show SYN sent, node uplinks show outer tunnel packets leaving nodes, and cloud flow logs record matched DENYs on exact outer node IPs and UDP tunnel protocol/port in both directions. Results support an underlay policy failure between node subnets rather than CoreDNS or backend listeners. Proposed change: add the exact node-to-node tunnel allow rule via owner/security, verify negative controls, and retest 2×2, ClusterIP, DNS, and HTTP health."

This statement is **valid only with real logs/captures** matching the same 5-tuple, UTC window, and vantage. Without matched verdicts, write "suspected" rather than "proven."

## 34. Verification Checklist

- [ ] Verified **cluster context**, namespace, Node/Pod placement, and actual app/target.
- [ ] Recorded Pod UID, PodIP/IP family, `spec.nodeName`, labels/serviceAccount, readiness, and timestamp.
- [ ] Separated **same-node** from **same Pod/network namespace**; never tested another Pod via `localhost`.
- [ ] Kept source/destination image, port, protocol, policy identity, test window, and payload equivalent.
- [ ] Completed direct PodIP **A→A, A→B, B→B, B→A** matrix rather than a single pair.
- [ ] Confirmed Pods did not reschedule/recreate mid-test and IPs are not stale.
- [ ] Evaluated cross-node strictly across two API-verified distinct nodes.
- [ ] Separated DNS, Service translation, PodIP dataplane, TCP, TLS, and HTTP/gRPC faults.
- [ ] When using Services, checked `port`/`targetPort`, EndpointSlice, readiness, session affinity, and traffic policy.
- [ ] Did not assign a Service request to a node without identifying the actual selected endpoint.
- [ ] Verified `kube-proxy`/eBPF mode without assuming iptables chains always exist.
- [ ] Understood direct PodIP does not automatically bypass NetworkPolicy, sidecars, or conntrack.
- [ ] Read destination ingress **and** source egress, plus plugin-specific/global/host policies if present.
- [ ] Confirmed debug Pods had matching network identity/policy or recorded differences.
- [ ] Verified CNI implementation (native routing/overlay/VPC/eBPF) rather than assuming VXLAN by default.
- [ ] Checked underlay node IPs, tunnel port/protocol, PodCIDR routes/peers, and return paths on cross-node failures.
- [ ] Evaluated SG/NACL/host firewalls against actual inner/outer packets and translated source/dest.
- [ ] For A→B timeouts, checked destination SYN arrival and SYN-ACK return before blaming the forward leg.
- [ ] Checked MTU/PMTUD, SYN MSS, and ICMP/ICMPv6 when small payloads pass and large payloads fail.
- [ ] Checked CNI agent/control-plane convergence, recognizing Node Ready is no substitute for dataplane tests.
- [ ] Checked conntrack/eBPF map pressure and connection churn when errors rise with load.
- [ ] Captured PCAPs/logs at right vantages accounting for encapsulation, not just `eth0 tcp port 8080`.
- [ ] Checked capture gaps, offloading, NAT mapping, and clock skew before declaring packet drops.
- [ ] Did not use ICMP ping/traceroute as sole proof for TCP/8080 or gRPC.
- [ ] Did not confuse TCP connected with TLS/HTTP/business success; collected app status and request IDs.
- [ ] If Pods were Unready/Pending, separated scheduling/image/CNI ADD faults from transport tests.
- [ ] Avoided destructive commands like flushing conntrack, pruning CNI, restarting DaemonSets, or opening `any/any` just to probe.
- [ ] Secured approval, blast radius, canary, stop criteria, and rollback for every change.
- [ ] Positive tests passed for **exact source–dest–node–protocol**; negative controls confirmed network segmentation held.
- [ ] Post-verified direct PodIP, ClusterIP, DNS, TLS/HTTP/gRPC, latency/error rates, and peer workloads.
- [ ] Report clearly separates **observed facts, conditional inferences, and unproven items**.

**Core principle:** **To isolate CNI issues, vary node placement deliberately while holding DNS, Service endpoints, and the application constant.** Verify real nodes and PodIPs, test all four direct Pod-to-Pod directions on the same protocol/port, then cross-check Service/DNS and trace SYN/SYN-ACK plus logs along source Pod → Node A → underlay/tunnel → Node B → destination Pod → return path. Same-node PASS / cross-node FAIL is a **hypothesis guiding investigation**; only packet, counter, and policy evidence paired with post-fix business verification elevates it to a confirmed cause—never editing CNI or firewalls by guesswork.
