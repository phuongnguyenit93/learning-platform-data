# Identifying the Actual Service Forwarding Mechanism: kube-proxy or Alternative Dataplane

A user reports that `curl http://10.96.4.25:8080/health` from Pod A times out, while Pod B reaches `10.244.8.17:8080` directly. An engineer logs into a worker node, sees no `KUBE-SERVICES` chain in `iptables -t nat -S`, and concludes "`kube-proxy` isn't running"; a colleague sees a Pod named `kube-proxy` on another node and concludes "Services definitely go through iptables." **Both conclusions can be wrong**: the cluster may run `kube-proxy` in `nftables`/`ipvs` mode, deploy an eBPF replacement for `kube-proxy`, run the proxy on only a subset of nodes, have an agent whose config has not taken effect, or have multiple dataplanes coexisting. A `Running` `kube-proxy` Pod does not prove packets are forwarded by iptables, nor does the absence of iptables chains prove Services are broken.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module. Your task is to **identify which Service forwarding mechanism is actually serving a specific network flow**, from client Pod/host to ClusterIP, NodePort, or LoadBalancer and backend Pod, while checking DNS, IP addresses, routing, TCP/UDP, TLS/HTTP, packet captures, and logs. The approach is always **measure → correlate → bound → test hypothesis**, never altering rules, restarting agents, or changing network policies by guesswork.

> **Scope and safety:** Cluster, namespace, Service, Pod, node names, and addresses `10.96.4.25`, `10.244.8.17`, and `192.0.2.10` here are examples only. Operate strictly on clusters and nodes where you have permission. `kubectl get/describe`, `iptables -S`, `nft list`, `ipvsadm -Ln`, `bpftool ... show/dump`, and captures can expose topology or internal IPs; obey RBAC, host access rules, and retention/redaction policies. **Never** run `iptables -F`, `nft flush ruleset`, `ipvsadm -C`, `conntrack -F`, `bpftool map delete/update`, `kubectl delete/rollout restart`, or force-switch `kube-proxy` mode mid-diagnosis without approval.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **Service API object**, **EndpointSlice**, **Service VIP**, and the **packet forwarding mechanism** programmed on a node.
2. Identify common paths: `kube-proxy` `iptables`, `ipvs`, `nftables` (by version/config) and alternatives via eBPF/CNI/agents or external load balancers.
3. Determine configuration sources and **evidence levels**: `kube-proxy` Pod/ConfigMap/args, CNI agent status, kernel rules/mappings, counters, traces/captures, and per-request logs.
4. Inspect the **exact node where the client sends requests**, the exact network namespace, IP family, destination/port/protocol, and timestamp.
5. Recognize situations where **`kube-proxy` and another dataplane coexist**, agents are unevenly converged, traffic bypasses host proxies, or evidence is insufficient to identify what processed packets.
6. Read Service spec, selector, EndpointSlice `ready/serving/terminating`, traffic policies, session affinity, and NodePort/LoadBalancer/ClusterIP differences.
7. Separate **Service DNS resolution**, **VIP translation/load balancing**, **Pod networking/CNI routing**, **NetworkPolicy/firewalls**, and **TCP/TLS/HTTP backends**.
8. Use short-timeout TCP/UDP/HTTP probes, sockets/routes, conntrack, IPVS/nft/iptables/BPF observations, directional packet captures, and logs to isolate boundaries.
9. Handle special cases properly: headless Services, ExternalName, `hostNetwork`, eBPF socket load balancing, direct server return (DSR), IPv6/dual-stack, Local internal traffic policy, and NodePort external traffic policy.
10. Write an incident report with **conditional conclusions**, an accountable owner, and post-change verification steps.

## 2. Service API Is Not the Dataplane

A Kubernetes Service declares **intent**: name, namespace, type, `clusterIP`/`clusterIPs`, ports/`targetPort`s, selectors, `internalTrafficPolicy`, `externalTrafficPolicy`, `sessionAffinity`, and version-specific fields. Candidate backends appear in **EndpointSlices** (or appropriate controller/implementation sources). Yet a Service object **does not forward packets itself**: an implementation must translate packets addressed to the virtual IP:port into traffic toward backend endpoints.

| Layer | What Lives Here? | Question When Broken |
| --- | --- | --- |
| DNS discovery | `api.shop.svc.cluster.local` → IP or endpoint records by Service | Did name resolution return the right target? |
| API desired state | Service type, VIP, ports, policies, selectors | How are VIP/`targetPort`/protocol declared? |
| Endpoint discovery | EndpointSlice addresses, ports, conditions | Are there eligible backends under policy? |
| Node agent/controller | `kube-proxy` or replacement dataplane receives updates | Which agent owns Service forwarding on this node? |
| Kernel dataplane | iptables, IPVS, nftables, eBPF, vSwitch, or user-space forwarding | Which rule/map/virtual server matches the flow? |
| Node/Pod network | CNI routing, veth, overlay, host interfaces | Can packets reach the backend and return? |
| Backend app | TCP listener, TLS cert, HTTP/gRPC handler | Did the socket accept and reply properly? |

**Three distinct questions to answer separately:**

- *Is the Service configured properly?* — check API objects and EndpointSlices.
- *Which dataplane does this node use?* — check agent and kernel state for the **exact node and flow**.
- *Was the request served?* — check packets, conntrack/translation, backend listener, and app.

Saying "the Service exists" answers only the first question. "CNI is Running" answers neither the second nor the third.

## 3. Packet Path Diagram: Choose Before Investigating

```mermaid
flowchart LR
    C["Client Pod<br/>namespace A"] --> S["Service VIP:Port"]
    S --> K{"Actual dataplane on node"}
    K -->|kube-proxy| P["iptables / IPVS / nftables"]
    K -->|replacement| E["eBPF / CNI / LB program"]
    P --> R["Routing/conntrack/NetworkPolicy"]
    E --> R
    R --> D["Destination Pod IP:targetPort"]
    D --> APP["TCP/TLS/HTTP handler"]
    APP -. "Return path, possible NAT/reverse translation" .-> C
```

**This diagram is logical**—it does not promise every packet passes through every box. With eBPF socket-level Service translation, destination selection can happen at the `connect()` socket hook, so the app calls the VIP while packets on veth/host already carry only the backend IP; with IPVS/iptables/nftables, DNAT hooks differ for Pod-originated, host-originated, and external traffic. With L7 proxies, TLS/HTTP connections terminate and open new upstream connections that cannot be matched by TCP SEQ alone.

### 3.1. Service Types to Separate Up Front

| Type/Mode | Client Typically Calls | Possible Dataplanes Involved |
| --- | --- | --- |
| `ClusterIP` | In-cluster VIP:port | `kube-proxy`/node dataplane or replacement |
| `NodePort` | `nodeIP:nodePort` | NodePort handling, traffic policy, host firewall |
| `LoadBalancer` | External LB IP/DNS | **External/managed LB + NodePort/direct-to-pod + node dataplane**, per provider |
| `ExternalName` | DNS CNAME to external name | **DNS alias**, no standard Service VIP forwarding |
| Headless `clusterIP: None` | DNS returns endpoint IPs | Client normally calls Pod IPs directly, bypassing VIP LB |
| Service with zero eligible backends | VIP may exist yet requests fail | Endpoint selection/health/policy, not automatically a firewall |

A Service VIP **normally has no `LISTEN` socket on an interface**. Not seeing `10.96.4.25:8080` in `ss -lnt` does not prove the Service VIP is inactive: forwarding happens via kernel NAT/IPVS/eBPF.

## 4. Lock Context Before Inspecting Nodes

No single cluster-wide "`kube-proxy` setting" describes every request; **the source Pod might sit on a node using a different mode**, `hostNetwork` workloads take a different path, and Internet LB traffic enters different nodes than in-cluster requests. Record first:

```text
Incident ID / UTC time and time zone:
Cluster/context, namespace, Service name:
Source workload Pod/name, Pod IP, source node name, hostNetwork?:
Destination Service type, VIP/Node IP/LB IP, port/protocol/IP family:
DNS name used vs literal IP, actual resolved answer:
Expected backend Pod(s) and endpoint ports:
internalTrafficPolicy/externalTrafficPolicy/sessionAffinity:
Client transport TCP/UDP/SCTP, connection reuse/proxy:
TLS/HTTP/gRPC request outcome + deadline/request ID:
CNI agent installed? Kube-proxy on which nodes? Provider LB?:
Network namespace and capture points:
Source/reply routes, NAT/DSR possibilities:
Allowed tools/RBAC, read-only evidence plan:
```

**Two contrasting descriptions:**

- "Pod `web-0` on `worker-a` times out calling **IPv4 ClusterIP** `10.96.4.25:8080/TCP`." This is an **in-cluster VIP** problem from a source Pod.
- "External clients calling LoadBalancer `192.0.2.10:443` get 504 only on certain backend nodes." This involves **external LB, node ingress/traffic policy, and backend path**, not just internal Service VIPs.

Without knowing **client node, Service IP/port, protocol, and timestamp**, node checks remain detached from the flow.

## 5. Read Service and EndpointSlice: Check Desired State First

### 5.1. Read Only Relevant Objects

```bash
# All names are examples; use authorized namespace/cluster only.
kubectl config current-context
kubectl -n shop get svc api -o wide
kubectl -n shop get svc api -o yaml
kubectl -n shop describe svc api

# EndpointSlices linked to the exact Service in namespace:
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
```

**Never edit YAML** with `kubectl edit/patch` during investigation. `-o yaml` can contain annotations, internal addresses, topology hints, or sensitive metadata; share only needed fields. If a Service uses special labels or a custom controller, confirm EndpointSlice source/owner before claiming "the selector isn't working."

### 5.2. Fields to Record from Service

```yaml
# Illustrative snippet, DO NOT apply to cluster
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: shop
spec:
  type: ClusterIP
  clusterIP: 10.96.4.25
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8080
  selector:
    app: api
```

`port` is the port clients connect to at the Service VIP. `targetPort` is the backend Pod port traffic routes to; it can be numeric or named and must resolve cleanly via Pod container port/EndpointSlice. **Service 8080 → Pod 9090** is valid if configured. A wrong `targetPort` can cause TCP RST/timeout even when the dataplane translates VIP→Pod IP properly.

Other fields to check by type and Kubernetes version: `clusterIPs`/`ipFamilies`, `ipFamilyPolicy`, `sessionAffinity`, `internalTrafficPolicy`, `externalTrafficPolicy`, `externalIPs`, `loadBalancerIP` (if supported), `allocateLoadBalancerNodePorts`, `healthCheckNodePort`, and traffic distribution/topology hints where active. Do not assume defaults from another cluster.

### 5.3. EndpointSlice Readiness and Eligible Backends

EndpointSlices carry `addresses`, `ports`, `addressType`, `conditions.ready/serving/terminating`, `nodeName`, `zone`, and hints depending on version/controller. An EndpointSlice containing a Pod IP **does not guarantee that Pod will be picked**: readiness, traffic policies, topology, and terminating status govern eligibility. During draining, `serving`/`terminating` and `ready` semantics have cluster- and implementation-specific exceptions; do not oversimplify to "`ready=false` means every dataplane drops it immediately."

**Example check:**

```bash
kubectl -n shop get pods -l app=api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o json
```

Verify **Pod IP, endpoint port, readiness, endpoint node, address family, and timestamp**. Do not look only at the legacy `Endpoints` object; EndpointSlice is the primary source for Kubernetes Service discovery. A dataplane agent may still lag behind the latest API EndpointSlice—verify **agent sync and kernel programmed state**.

## 6. Why Checking the `kube-proxy` Pod Alone Is Insufficient

Standard Kubernetes supports `kube-proxy` as the node Service proxy, yet distributions/CNIs can replace part or all of it with eBPF or another mechanism. New nodes might lack the DaemonSet, Pods might be broken, a feature migration might be underway, stale **legacy rules** might remain on the host, or packets might be translated at an **eBPF socket hook** before ever reaching iptables.

| Single Observation | Valid Conclusion | What CANNOT Yet Be Concluded |
| --- | --- | --- |
| DaemonSet `kube-proxy` exists | Cluster has a `kube-proxy` manifest | Every node proxy is handling flows |
| Pod `kube-proxy` Running | Agent container is Running | Kernel rules/maps are accurate and active |
| No `kube-proxy` Pod | No agent by that name visible under RBAC | Cluster lacks a Service dataplane |
| `iptables` has `KUBE-SERVICES` | Compatible rules exist in inspected netns/host | This specific request hit that chain |
| `ipvsadm -Ln` shows VIP | IPVS holds a virtual service | Source traffic hits IPVS vs. stale rule |
| `nft list ruleset` has Service rules | nftables state exists | No BPF translation occurs before that hook |
| `bpftool map show` shows a BPF map | Kernel holds a BPF map | That BPF program/map serves this Service VIP |
| CNI agent logs "kube-proxy replacement enabled" | Desired/declared agent mode | Programs attached, maps synced, and packets hit them |

**Stronger evidence** combines: **Service/EndpointSlice → node agent config/runtime → programmed kernel state → packets/counters/traces on the exact path → backend response**.

## 7. Find the Exact Source Node and Potential Receiving Nodes

### 7.1. List Relevant Pods and Nodes

```bash
# Client Pod and backend Pods:
kubectl -n shop get pod web-0 -o wide
kubectl -n shop get pods -l app=api -o wide

# Node metadata and IP addresses:
kubectl get nodes -o wide

# Service/EndpointSlices in the locked namespace:
kubectl -n shop get svc api -o json
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
```

Pod IPs/Service VIPs may be IPv4 or IPv6; a source Pod may share the host network namespace when `hostNetwork: true`. For **regular Pod → ClusterIP** traffic, paths traverse veth/host hooks or BPF socket/TC. For **node-host-originated traffic**, local `OUTPUT` hooks/paths differ. For **external LB ingress**, identify the **actual node receiving packets** (LB health status, source/dest IPs, NodePort, DSR), not only the backend's node.

### 7.2. Never Infer from an Unrelated Node

Suppose the source Pod runs on `worker-a` and the backend on `worker-b`, while you SSH into `worker-c`. Rules on `worker-c` may look healthy yet be **irrelevant to the timed-out packet**. During migrations or across mixed nodepools, `worker-a` might run `kube-proxy` while `worker-c` runs a replacement. Tag every observation with **node, time, source path, and kernel namespace**.

## 8. Identifying `kube-proxy` Agent and Mode via Kubernetes API

### 8.1. DaemonSet/Pods and Arguments

```bash
# Depending on distribution, kube-proxy may be managed differently.
kubectl -n kube-system get daemonset kube-proxy -o wide
kubectl -n kube-system get pods -l k8s-app=kube-proxy -o wide

# When RBAC permits, read configuration/arguments:
kubectl -n kube-system get daemonset kube-proxy -o yaml
kubectl -n kube-system get configmap kube-proxy -o yaml
```

Do not assume label `k8s-app=kube-proxy` or ConfigMap `kube-proxy` exists in every distribution. Some clusters run `kube-proxy` as a static/systemd process or managed add-on under different resources—or **run no `kube-proxy` due to a replacement**. If RBAC denies reading `kube-system`, record **ACCESS_DENIED** and ask the platform owner for evidence without changing RBAC.

### 8.2. Read Actual Mode/Config/Runtime Sources

In `kube-proxy` configuration (when used), `mode` and CLI flags can specify `iptables`, `ipvs`, or `nftables` depending on **Kubernetes/`kube-proxy` version and distro**. Defaults, legacy modes, and migration behaviors evolve; never guess mode from older docs or Pod image names. You must:

1. Read the **declared mode** from the live config/flags the agent actually boots with (not merely an existing ConfigMap).
2. Read proxy **startup/sync logs** to confirm the chosen runtime mode, initial sync errors, privileges, and kernel module support.
3. Read **programmed state** on the exact host node.
4. Prove with a **live traffic flow path** whenever multiple dataplanes might coexist.

```bash
# Example log command by namespace/labels if applicable; do not assume Pod names.
kubectl -n kube-system logs daemonset/kube-proxy \
  --since=15m --tail=200
```

`kubectl logs daemonset/...` and `--since` availability depend on `kubectl`/server and Pod/container selection; if unsupported, select the exact Pod name/node and collect bounded logs. Logs noting kernel/module errors or `"proxier mode chosen"` are **runtime evidence**, yet still do not prove this specific packet traversed that mechanism.

## 9. `kube-proxy` `iptables` Mode: Traces and Limits

In classic `iptables` mode, `kube-proxy` programs netfilter rules mapping Service VIP:port to backend endpoints. Depending on config and version, chains such as `KUBE-SERVICES`, `KUBE-SVC-*`, `KUBE-SEP-*`, `KUBE-NODEPORTS`, and `KUBE-POSTROUTING` appear. **Chain names are implementation details**, not stable API contracts, and do not apply to other modes or backends.

### 9.1. Controlled Rule Inspection

```bash
# On the exact worker node, host/root network namespace, when authorized.
sudo -n iptables -t nat -S
sudo -n iptables -t nat -L -n -v -x

# If system runs IPv6 Service paths via ip6tables backend:
sudo -n ip6tables -t nat -S

# Check wrapper/backend without editing rules:
iptables --version
```

If `iptables --version` contains `nf_tables`, it is normally the **`iptables-nft` compatibility frontend**, meaning rules are stored in the nftables kernel subsystem. If it says `legacy`, it is the legacy iptables backend. Still, **`iptables-nft` compatibility frontend does not mean `kube-proxy` is running native `nftables` mode**; both use kernel nftables infrastructure, yet **rule structures and ownership differ**.

### 9.2. Where Is the VIP Forwarded?

A Pod calling `10.96.4.25:8080/TCP` initiates a connection targeting the VIP. In iptables mode, netfilter NAT hooks DNAT it to endpoint `10.244.8.17:8080`, while **conntrack** records the mapping for replies. Packets captured **before vs. after the DNAT hook** show different destinations depending on the vantage point.

```mermaid
flowchart LR
    P["Client Pod<br/>dst 10.96.4.25:8080"] --> H["Node netfilter NAT"]
    H -->|DNAT| B["Backend Pod<br/>10.244.8.17:8080"]
    B -. "Conntrack reverse translation" .-> P
```

For node-originated traffic, the local `OUTPUT` path differs from packets entering via veth; local vs. remote backends, hairpin, and source SNAT also behave differently. **Do not inspect only `PREROUTING`** for host-originated requests, and **do not inspect only `OUTPUT`** for Pod/external requests.

### 9.3. When Chains Exist Yet Counters Stay Zero

Possible reasons traffic missed those counters:

- Traffic hit a different node or network namespace than you inspected;
- Traffic is IPv6 while you checked IPv4 rules;
- eBPF socket load balancing already translated VIP→backend before netfilter hooks;
- Conntrack handled packets along an existing keep-alive socket you reused;
- Traffic used NodePort or a non-ClusterIP path;
- Traffic was filtered or dropped at an earlier stage;
- Rules are stale/owned by an agent not matching the live Service.

**Counter = 0 only proves no hits were recorded in that counter/epoch/scope**—never that the Service is idle. When testing, open a **new TCP connection**/flow and record source node, IP family, and backend mapping; never flood requests just to watch counters move.

## 10. `kube-proxy` `ipvs` Mode: Virtual Services and Real Servers

When `kube-proxy` runs `ipvs` mode on supported versions/distributions, it programs Linux kernel **IP Virtual Server** tables, usually paired with iptables/ipset rules for masquerading, NodePort, and edge behavior. IPVS manages virtual services and real servers—**do not equate IPVS with a simple Linux bridge or TCP user-space listener**.

### 10.1. Inspecting IPVS State

```bash
# On the exact node/host namespace, read-only (if ipvsadm is installed).
sudo -n ipvsadm -Ln
sudo -n ipvsadm -Ln --stats
sudo -n ipvsadm -Ln --rate

# Some setups create a dummy interface holding Service addresses:
ip -d link show
ip addr show dev kube-ipvs0
```

`kube-ipvs0` is common in IPVS `kube-proxy` implementations, yet **not guaranteed in every setup**. Absence of that interface, missing `ipvsadm`, or unloaded modules in a snapshot **does not rule out** IPVS on other nodes, namespaces, or implementations. Cross-check `kube-proxy` runtime mode, Service VIP/port, real-server set, IPVS counters, and live packets.

### 10.2. Annotated Reading Example

```text
TCP  10.96.4.25:8080 rr
  -> 10.244.8.17:8080     Masq 1 0 0
  -> 10.244.9.21:8080     Masq 1 0 0
```

Assumed data: **TCP virtual service VIP:8080** has two real servers. Scheduler `rr`, forwarding method, and weight show **IPVS** state on that node. Do not assume the current request must hit the first backend; session affinity, connection state, topology policy, health, another node, or IPVS bypass can steer it. `--stats`/`--rate` help correlate aggregate load, not per-request tracing.

### 10.3. IPVS Can Coexist with iptables

Seeing `iptables` NAT/filter rules does not disprove IPVS mode; IPVS modes commonly maintain supporting rules for masquerade, NodePort, or corner cases. Never say "seeing a `KUBE` chain means 100% iptables mode" when the active config is IPVS. Also note support/deprecation status and defaults for IPVS vary by Kubernetes release; **check version and distribution** before proposing mode changes.

## 11. `kube-proxy` `nftables` Mode: Native Rules Differ from `iptables-nft`

Kubernetes/`kube-proxy` builds supporting the **native `nftables` proxier** program nftables tables, chains, and maps directly. Its footprint appears in `nft list ruleset` rather than `iptables -t nat`. **Do not assume native `nftables` proxier just because `iptables --version` prints `(nf_tables)`**: the `iptables-nft` frontend also writes to kernel nftables objects, yet uses a different API and ownership structure.

### 11.1. Inspecting nftables Ruleset and Ownership

```bash
# Read-only on exact node, subject to host permissions:
sudo -n nft -a list ruleset

# Kernel namespaces and table families can vary:
sudo -n nft list tables
```

Look for proxy-managed tables/chains matching the **actual version/mode**, Service VIP, TCP/UDP port, NodePort ranges, and backend DNAT expressions. Exact table names vary by implementation/version; never hardcode one name as a "sole check."

### 11.2. Pitfalls When Analyzing Native nftables

- An `accept` in one base chain does not bypass other base chains registered on the same hook with different priorities; a host firewall chain can still drop the packet.
- Native nftables proxier uses sets/maps/chains instead of thousands of linear per-Service iptables rules.
- `nft list ruleset` shows **both host firewalls and multiple agents**—not every table belongs to `kube-proxy`.
- Leftover tables/rules from migrations can be stale; correlate kernel map contents, timestamps, agent sync, and live flow evidence.
- BPF programs at cgroup/socket/TC hooks can translate the Service before packets ever reach nftables hooks.

**Principle:** confirm `kube-proxy` mode via **runtime config + logs**, check **native nftables objects matching the VIP/port**, and tie to a live flow. If `iptables` is empty while `nft` holds maps and Services work, that can be a healthy design—not an outage.

## 12. Alternative Dataplanes: eBPF/CNI Service Load Balancing

Some CNI/platform agents replace `kube-proxy` for Service forwarding. Commonly, **eBPF programs** attach to socket/cgroup, TC, XDP, or other hooks (per implementation/config), paired with BPF maps storing service/backend mappings and conntrack/NAT state—seen in Cilium or eBPF modes of other network platforms. **"Uses eBPF" does not automatically mean "replaced `kube-proxy`":** a CNI may use eBPF strictly for NetworkPolicy or observability while `kube-proxy` still handles Service LB.

### 12.1. Three Layers to Verify Separately

1. **Declared replacement mode:** CNI/runtime config specifies whether `kube-proxy` is replaced wholly or partially, covering NodePort, socket LB, DSR, and external traffic.
2. **Attached programs and populated maps:** kernel actually has BPF programs/map entries on that node, on the right hooks, matching the Service VIP/port/backend and IP family.
3. **Observed flow:** where the request actually traverses, where the backend is picked, whether wire packets carry the VIP or backend IP leaving the node, and how replies return.

If (1) exists without (2), agent startup/config sync may be broken; if (2) exists without (3), maps may be stale or flows take another path.

### 12.2. Node-Level Signals to Read

```bash
# Host kernel BPF inventory; requires appropriate host privileges.
# Read-only; never attach/detach/update/delete.
sudo -n bpftool prog show
sudo -n bpftool map show
sudo -n bpftool net show

# Some cgroup program attachments can be viewed as permitted:
sudo -n bpftool cgroup tree
```

`bpftool` **does not know "this is a Kubernetes Service" solely from a map name**. Maps may belong to network policy, telemetry, socket redirection, or unrelated agents. A BPF map named similarly to `service` does not prove requests hit it; cross-check the implementation's Service maps, hook attachments, counters/traces, and VIP→backend entries. Kernel programs and maps can reveal sensitive IPs/connections—never share full dumps outside authorized scope.

### 12.3. Agent-Specific Examples: Do Not Assume Identical CLIs Across Clusters

In Cilium-based clusters where operators have access, inspect agent/Service LB state via the **Cilium CLI/agent tools matching the installed release**:

```bash
# Run only on clusters running Cilium, if commands/binaries exist:
kubectl -n kube-system get pods -l k8s-app=cilium -o wide

# CLI/agent commands vary by version and packaging.
# Example inside an authorized agent Pod:
kubectl -n kube-system exec <cilium-pod> -- cilium-dbg status
kubectl -n kube-system exec <cilium-pod> -- cilium-dbg service list
```

**Do not assert `cilium-dbg` exists in every Cilium release.** Some versions use `cilium` CLI, status/ConfigMaps, agent APIs, or Hubble; use the **platform-approved tool/version**, recording command errors rather than blaming the agent if a binary name differs. Read Service frontends/backends and per-node mode, comparing VIP/protocol/port against EndpointSlices and live flows. For Calico eBPF or other dataplanes, use their matching tools—never run Cilium commands on a non-Cilium cluster.

## 13. Socket Load Balancing: "No VIP on veth" Does Not Mean Packet Loss

In some eBPF Service implementations, socket hooks translate the destination during `connect()` or `sendmsg()` before packets hit the veth interface. When the app calls Service `10.96.4.25:8080`, a pcap on veth may show **destination backend `10.244.8.17:8080`**, with zero VIP packets in the IP header.

```mermaid
flowchart LR
    A["App connect(10.96.4.25:8080)"] --> S["Socket BPF Service lookup"]
    S -->|Backend select| D["Socket peer 10.244.8.17:8080"]
    D --> V["veth / host routing"]
    V --> B["Backend Pod"]
```

This creates two common traps:

- `tcpdump host 10.96.4.25` captures **0 packets** even while the Service request succeeds.
- iptables/nft/IPVS counters for the VIP stay at zero while CNI eBPF replacement forwards traffic properly.

**How to verify:** correlate **original app destination**, CNI Service BPF frontend/backend maps, socket-level/agent traces (if authorized), actual backend IP in pcap, and request result. Implementations may also enable socket LB selectively for host namespaces, Pod namespaces, or specific workloads—**never generalize cluster-wide from one hook**.

## 14. TC/XDP Service Translation and DSR: Return Paths Can Be Asymmetric

Alternative dataplanes can translate at TC ingress/egress, XDP, or other hooks. Some support **direct server return (DSR)** for certain traffic types: backends send replies directly per design instead of routing back through the initial load-balancing node. Exact DSR, SNAT, source-preservation, and encapsulation behavior **depends on config, CNI version, and network topology**.

| Design | What Client Sees | Captures Needed |
| --- | --- | --- |
| NAT-based Service LB | Original VIP via NAT/conntrack, backend IP on internal segment | Pre-/post-translation, conntrack/BPF CT |
| Socket-level LB | App calls VIP, packets carry backend IP early | Socket/agent traces + veth capture |
| DSR | Request reaches backend via LB path; reply takes another route | LB/node ingress, backend egress, and client return |
| Overlay/tunnel | Outer node IPs differ from inner Pod/Service IPs | Pre-/post-encapsulation, tunnel metadata |
| `hostNetwork` client | Local host path/hooks differ from Pod veth | Host socket, `OUTPUT`/cgroup, kernel dataplane |

**Do not conclude "SYN-ACK was lost" just because replies skip the node you expected**, when DSR or asymmetric routing is active. Verify at backend egress and client ingress with aligned NAT/tuple representations and clocks.

## 15. Service Proxy vs. CNI Pod Networking

CNI normally handles **Pod addressing, routing, encapsulation, policy**, and potentially Service load balancing if integrated. Traditional `kube-proxy` handles Service VIP/NodePort forwarding without establishing inter-node Pod-to-Pod routes itself.

```text
Source Pod → Service VIP → [Service translation] → Backend Pod IP
                                 |
                         [Pod routing/CNI]
                                 |
                         Backend socket/application
```

If Pod A also fails reaching **direct Pod IP**, suspect Pod networking/CNI/firewalls/MTU/backend before blaming the VIP proxy. If **direct Pod IP succeeds yet VIP fails**, prioritize Service/EndpointSlice/policy/proxy programming. Still, Pod IP and VIP tests can differ in **SNAT, policy, port, or session affinity**; keep source node, destination port, protocol/IP family, and time window matched.

### 15.1. Separating NetworkPolicy from VIP Load Balancing

NetworkPolicy normally evaluates ingress/egress by Pod selectors, namespace labels, IP blocks, and ports per CNI; enforcement can run before or after Service translation, seeing either the original VIP or backend IP depending on implementation. A policy deny can cause VIP failures even while the **dataplane picked the right backend**. When policy tools expose flow verdicts/drop reasons, pair them with Service maps/conntrack rather than creating allow-all rules to "test."

## 16. Quick Comparison: Declared Mode vs. Real State

| Signal | `kube-proxy` iptables | `kube-proxy` IPVS | `kube-proxy` nftables | eBPF replacement |
| --- | --- | --- | --- | --- |
| `kube-proxy` runtime mode | `iptables` | `ipvs` | `nftables` if supported | `kube-proxy` may be absent/disabled or coexist |
| Typical kernel objects | iptables-compatible NAT chains | IPVS virtual services/real servers + helper rules | Native nftables tables/chains/maps | Attached BPF programs, LB/CT maps |
| Read-only tools | `iptables-save -t nat`, `iptables -t nat -S` | `ipvsadm -Ln --stats`, network state | `nft -a list ruleset` | `bpftool prog/map/net show`, agent CLI |
| Does `Pod Running` prove mode works? | No | No | No | No |
| Can VIP be absent in veth pcap? | Post-DNAT depending on hook | Post-load-balancing | Post-map/rule translation | Can be absent from socket hook onward |
| Special caveat | `iptables-nft` frontend ≠ native `nft` proxier | IPVS can still leave iptables rules | Verify table/hook ownership | BPF for policy ≠ BPF service replacement |

This table **does not claim all modes exist on every Kubernetes version**. Modes, flags, chains, and tool names shift across distributions; verify **agent/kernel versions** instead of blindly following an undated runbook.

## 17. Ranking Conclusion Certainty Levels

Classify evidence into four levels:

1. **Level A — Declared:** ConfigMap shows `mode: iptables` or CNI sets `replacement=true`. Supports only **intended mode**.
2. **Level B — Agent runtime:** Pod/process Running, startup logs confirm mode and sync succeeded. Supports **the agent runs in that mode**, not yet which flow hits it.
3. **Level C — Dataplane programmed:** rules/IPVS virtual service/nft maps/BPF Service entries match exact VIP:port/protocol/IP family on the target node/namespace. Supports **kernel holds matching state**.
4. **Level D — Flow verified:** packets/traces/counters at exact hooks or backend selection, request logs, and reply/HTTP outcomes align in time, with alternate dataplanes checked. Provides the strongest evidence of **which path handled this flow**.

In reports, write "Node `worker-a` runs `kube-proxy` `iptables` and holds NAT rules for the VIP" when you only have A+C; **never write "100% of flows use iptables"** if an eBPF socket LB could intercept earlier. When lacking host/BPF read access, mark **unverified** rather than assuming no mechanism exists.

## 18. Service Paths Differ by Packet Origin

Before capturing packets, classify the **flow origin**:

| Request Source | Destination | Hooks/Paths Potentially Involved |
| --- | --- | --- |
| Regular Pod → ClusterIP | `10.96.4.25:8080` | Pod veth, host netfilter `PREROUTING`, CNI TC/socket LB per dataplane |
| Node host process → ClusterIP | VIP | Local `OUTPUT`/cgroup socket hook, host routing, may skip Pod veth |
| Pod on node A → Pod IP node B | `10.244.8.17:8080` | CNI/overlay/routing/NetworkPolicy, **no Service VIP translation needed** |
| External client → NodePort | `NodeIP:nodePort` | Host ingress, NodePort rule/BPF lookup, policy/SNAT, backend |
| External client → LoadBalancer | `LBIP:443` | External LB/frontend, health/routing, node/Pod/backend path per provider |
| Pod → Service name | `api.shop.svc...` | DNS resolution **then** one of the VIP/direct endpoint paths |
| Pod → headless name | Pod IP records | Client picks endpoint and uses CNI routing, bypassing VIP proxy |

### 18.1. Do Not Capture One Hook and Generalize to All Request Types

In `kube-proxy` iptables mode, rules separate network-arriving **`PREROUTING`** traffic from host-local **`OUTPUT`** traffic. In eBPF replacements, socket hooks handle host and Pod processes while TC hooks handle forwarded packets. Therefore:

- Host `curl VIP` passing **does not prove the Pod veth→VIP path works**.
- Pod `curl VIP` passing **does not prove the external NodePort path works**.
- Direct Pod IP passing **does not prove Service endpoint selection/proxy works**.
- Healthy CNI Pod networking **does not prove Service VIPs are programmed**.

## 19. NodePort: Frontend on Node, Backend Potentially on Another Node

NodePort accepts traffic on node IPs at the allocated/declared port; the Service dataplane selects backends by endpoints and traffic policy. With `externalTrafficPolicy: Cluster`, traffic can be forwarded to backends on other nodes. With `externalTrafficPolicy: Local`, standard implementations select only **eligible local endpoints** for external ingress, preserving source IP in many setups and avoiding extra cross-node hops; edge cases/draining semantics depend on implementation and version.

```yaml
# Read-only example, DO NOT apply.
apiVersion: v1
kind: Service
metadata:
  name: api-public
  namespace: shop
spec:
  type: NodePort
  externalTrafficPolicy: Local
  selector:
    app: api
  ports:
    - port: 8080
      targetPort: 8080
      nodePort: 31080
      protocol: TCP
```

### 19.1. Why Does NodePort Fail Only on Certain Nodes?

Suppose `worker-a` has no local backend while `worker-b` does. Under `externalTrafficPolicy: Local`, external requests hitting `worker-a` not reaching Pod B can be **by design**. Check endpoint placement, `ready`/`serving` conditions, external LB target selection, and health checks.

```bash
kubectl -n shop get svc api-public -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api-public -o wide
kubectl -n shop get pods -l app=api -o wide

# Host node A (if authorized), verify exact IP/nodePort:
ip -br addr
sudo -n nft -a list ruleset
sudo -n iptables -t nat -S
```

The last commands are **dataplane-dependent**; if NodePort runs via BPF Service LB, reading only iptables misses it. When a node lacks local endpoints, never call the system broken before checking whether the LB **should exclude that node** per policy/health.

### 19.2. Do Not Assume Source IP Preservation Solely from One Flag

`externalTrafficPolicy: Local` aims to preserve client source IP for external traffic in standard dataplanes, yet the actual source seen by the backend still depends on **external LB SNAT/proxy protocol, CNI NAT/DSR, tunnels, and firewalls**. Verify the real source via captures at external LB, NodePort, and backend plus trusted forwarding headers; never blindly trust `X-Forwarded-For` from the Internet.

### 19.3. NodePort Addresses and Localhost

NodePort behavior is not identical on `127.0.0.1`, all node interfaces, IPv6, or across `kube-proxy` backends. `nodePortAddresses` and localhost NodePort handling **depend on mode/version/config**. If `curl 127.0.0.1:31080` from the node fails while external clients reach `NodeIP:31080` fine, do not declare NodePort broken; inspect configured bound/accepted node addresses and dataplane behavior.

## 20. LoadBalancer: Multiple Chained Load-Balancing Layers May Exist

Service `type: LoadBalancer` is an API declaration. Whether the LB is cloud-managed, a bare-metal controller, an external appliance, an eBPF BGP-announced VIP, or software **depends on the platform**. Paths can look like:

```mermaid
flowchart LR
    C["External client"] --> L["Cloud / metal / announced VIP LB"]
    L --> N{"Node frontend / target type"}
    N -->|NodePort| P["Node Service dataplane"]
    N -->|Direct Pod target| B["Backend Pod"]
    P --> B
    B -. "Return path may be NAT/DSR/overlay" .-> C
```

**Do not assume every LoadBalancer Service traverses NodePort:** some integrations target Pod IPs directly, disable NodePort allocation, or run custom LB controllers. Read:

- `spec.type`, `status.loadBalancer.ingress`, and related events.
- `allocateLoadBalancerNodePorts`, `nodePort` fields if present, and `externalTrafficPolicy`.
- LB target groups, health probes, and status from the provider if authorized.
- Which nodes or Pod targets actually receive SYN/UDP and NAT/source rewrites.
- Node dataplane if LB hits NodePort; CNI/Pod ingress if LB routes direct-to-Pod.

### 20.1. When LB Reports Healthy Yet a Client Still Times Out

Health checks typically test only **one port/path/protocol, node, or backend set**. They may miss real request attributes, mTLS, large URLs, gRPC methods, or client source restrictions. Healthy LB targets do not prove every request succeeds. Separate **LB frontend received**, LB forwarded to target, node dataplane picked Pod, and Pod app answered using aligned traces/metrics.

## 21. ClusterIP and `internalTrafficPolicy`

`internalTrafficPolicy: Cluster` or `Local` shapes backend eligibility for **internal Service traffic** per implementation semantics. With `Local`, traffic originating on a node lacking local eligible endpoints can fail instead of forwarding across nodes. This is easily mistaken for a broken Service proxy when comparing two different nodes.

| Scenario | Observation | Question to Answer |
| --- | --- | --- |
| Client Pod node A fails, node B works | Backends sit on node B only; policy Local | Does node A have an eligible local endpoint? |
| Local endpoint exists yet unready | Service skips it | Do `ready`/`terminating`/`serving` conditions exclude it? |
| Direct Pod IP works, Local VIP fails | Service policy blocks remote pick | Is this intentional configuration? |
| Mid-rollout/draining | Endpoint changes align in time | Agent sync, endpoint conditions, conntrack age? |

`internalTrafficPolicy` and `externalTrafficPolicy` do not apply identically across every type/flow; record **Service type, traffic origin, and version**. Never switch `Local` to `Cluster` hastily on seeing a timeout; changing `Local→Cluster` can break locality optimization, alter source/routing, or violate compliance.

## 22. EndpointSlices, Rollouts, and Backend Selection

### 22.1. An Endpoint Being Listed Does Not Mean It Is Active in Dataplane

When backend Pods turn unready or Terminating, EndpointSlice conditions update; node agents must receive API watch events and reprogram rules/IPVS/BPF maps. A node partitioned from the API server can serve stale programmed state temporarily. Therefore **compare three layers**:

1. **EndpointSlice API:** desired backend set at time T.
2. **Agent watch/sync:** did the node agent receive event T and reconcile cleanly?
3. **Kernel programmed state:** do exact backend IPs, ports, weights, and conditions appear in the node dataplane?

If API lists A/B yet node IPVS/BPF maps hold only A, suspect **node programming lag**, Local/topology filtering, or a state bug. Before calling it "lag," verify policy, address family, and ports.

### 22.2. Named `targetPort` and Port Mismatch

Suppose a Service sets `targetPort: http`, while Pods define containerPort `http` with **different port numbers**. EndpointSlice resolved ports can differ across backend groups/EndpointSlices; cross-check actual EndpointSlice ports and server listeners instead of reading Service `port` alone. A Service VIP can DNAT to backend `10.244.8.17:9090` while Service port is `8080`; seeing the port change is **expected when declared `targetPort=9090`**.

### 22.3. Multiple EndpointSlices and Address Families

A Service can span **multiple EndpointSlices**; never read only the first slice and treat it as complete. In dual-stack, IPv4/IPv6 endpoints normally live in slices with distinct `addressType`s, and the agent programs each family separately. If only IPv4 endpoints exist while clients hit the IPv6 VIP, inspect spec/`ipFamilyPolicy`/controller readiness rather than assuming eBPF is broken.

## 23. Headless and ExternalName: Where There Is No VIP to Forward

### 23.1. Headless Service

Headless `clusterIP: None` normally lets DNS return **endpoint records** instead of a proxied ClusterIP. Client resolvers receive one or more Pod IPs and handle connection selection; failures can stem from DNS caching, client load balancing, endpoint readiness, or CNI routing—**not `kube-proxy` Service VIPs**.

```bash
kubectl -n shop get svc api-headless -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api-headless -o wide
```

**Do not look for a VIP in `KUBE-SERVICES`/BPF maps** when a headless Service has no VIP. Both `clusterIP: None` and `clusterIP: "None"` in YAML require checking semantics rather than guessing type from the resource name.

### 23.2. ExternalName Service

`ExternalName` provides a DNS alias (CNAME) to an external name rather than standard Service VIP translation. If `curl http://external-alias...` fails, check DNS resolution, target domain, TLS certificate/SNI/HTTP Host, external networking, policies, and proxies. **Do not treat missing NodePort/IPVS/nft VIP state as an error**, as no VIP exists here.

## 24. Session Affinity, Traffic Distribution, and Endpoint Selection

In a Service spec, `sessionAffinity: ClientIP` can pin connections from the same client source to a consistent backend for the configured timeout. Features such as topology-aware hints, traffic distribution, `Local` policies, and backend readiness also shape eligible backends. Exact behavior depends on Kubernetes/agent/CNI versions.

**One backend receiving 90% of requests does not prove LB is broken:**

- Test clients reuse **a single TCP keep-alive connection**.
- Session affinity pins by source IP (and multiple clients may share one IP after SNAT).
- One node has only a local endpoint under `Local` policy.
- A subset of backends are `ready=false`/terminating.
- Topology hints favor one zone.
- Clients multiplex over HTTP/2 or gRPC on one persistent connection.
- Replacement dataplane uses consistent hashing or connection stickiness as configured.

### 24.1. Controlled Verification

When investigating backend distribution, record **per-request identity, source tuple, connection ID, backend Pod name/IP, timestamp, session affinity, and eligible endpoint set**. Open a **bounded** number of new connections in an authorized lab; never flood a Service just to force a "50/50" split. Existing flows can keep hitting an old backend via conntrack or connection reuse even after EndpointSlices update.

## 25. Conntrack, Flow Stickiness, and Forwarded Packets

iptables/nftables/IPVS rely on conntrack or connection state so packets of a flow hit the same backend; eBPF implementations may use dedicated conntrack maps or kernel conntrack by design. For TCP, backend selection is normally **per connection**, not re-randomized per segment.

### 25.1. Kernel Conntrack Inspection Commands When Appropriate

```bash
# On exact node/host netns, with approved permissions.
sudo -n conntrack -S
sudo -n conntrack -L -p tcp \
  --orig-dst 10.96.4.25

# Gauge entry count and limit:
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

Filtering by `--orig-dst`/port must match tool version and traffic, because the original tuple may **already be the backend IP** if BPF socket translation occurred before kernel conntrack. Absence of the VIP in conntrack **does not rule out Service LB**. `conntrack -L` can reveal sensitive connection metadata; filter narrowly and never paste whole tables into tickets.

### 25.2. Traps of Stateful Forwarding

- A/AAAA updates yet an old TCP connection stays alive and does not rebalance immediately.
- Backend Pod dies while old conntrack/IPVS entries retain state; retrying on a new connection may pick a healthy backend.
- UDP flow timeouts differ from TCP; a dropped UDP/RTP stream is not automatically an EndpointSlice error.
- A nearly full conntrack table can drop new flows while existing TCP sessions continue cleanly.
- SNAT/DSR return-path mismatches can lose SYN-ACKs after the backend already received SYN.
- Reused source tuples / NAT collisions can mislead flow correlation if you match only IPs without ports, protocol, and timestamps.

**Never flush conntrack to test:** doing so severs established connections across the node. Test fresh flows with bounded requests/new connections, recording original/reply tuples and runtime state.

## 26. Dual-Stack Services and Family Differences

A Kubernetes cluster can run IPv4, IPv6, or dual-stack; Service `clusterIPs` can hold both families per configuration. Dataplanes maintain family-specific entries across iptables/ip6tables, IPv4/IPv6 IPVS, nft `ip`/`ip6`/`inet` tables, or eBPF maps. **Checking one family never validates the other.**

```bash
kubectl -n shop get svc api -o json
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o json

# On node, read-only routing and IPv6 state:
ip -4 route show table all
ip -6 route show table all
sudo -n nft -a list ruleset
```

When an app resolves a hostname with A/AAAA, it may prefer IPv6 or run Happy Eyeballs/fallback per client implementation. "Intermittent timeouts" can be a broken IPv6 endpoint/route/neighbor/PTB path while IPv4 stays healthy. Run controlled per-family probes (when supported by endpoints) and record the actual resolved peer.

**IPv6 does not require IPv4-style MASQUERADE:** many Kubernetes/CNI setups route IPv6 directly or configure NAT differently. Do not project IPv4 `iptables -t nat` expectations onto IPv6, and never disable IPv6 cluster-wide to test.

## 27. Comparing Pod IP Path vs. VIP Path: The Most Important Test Pair

To separate Service translation faults from CNI/backend faults, run from the **same source Pod** with the same protocol and target port:

```text
A. Client Pod → Service VIP:8080
B. Client Pod → selected backend PodIP:8080
C. Client Pod → another backend PodIP:8080
D. Node host-originated → Service VIP:8080
E. Other client Pod on another node → Service VIP:8080
```

**Conditional interpretation:**

| VIP | Direct PodIP | Priority Direction |
| --- | --- | --- |
| Fail | Success | Service frontend/endpoint selection/policy/dataplane programming |
| Fail | Fail | CNI route/NetworkPolicy/backend listener/MTU or common source issue |
| Success | Fail | Direct-IP policy/route/different Pod; VIP may be picking another backend |
| Success on node A | Fail on node B | Node-local agent/policy/Local endpoint/topology, not automatically cluster-wide |
| One VIP family OK | Other family fails | Family-specific endpoint/routing/firewall/dual-stack state |

**Important caveat:** direct PodIP may face different policies than VIP, `targetPort` can differ from `port`, tests may hit an unready backend, and VIP routing may apply SNAT or session affinity. Treat this as a **controlled contrast**, not absolute proof.

## 28. Workflow to Identify the "Real Mechanism" Without Altering the Cluster

Structure the investigation as eight sequential questions:

```mermaid
flowchart TD
    A["A request to Service is slow/failing"] --> B{"Does Service have a VIP?"}
    B -->|"Headless / ExternalName"| C["DNS/direct endpoint path; do not look for VIP proxier"]
    B -->|"Has VIP"| D["What are source Pod/node/family/port/policy?"]
    D --> E["Service + all EndpointSlices + eligible backends"]
    E --> F["Agent config/runtime on exact node"]
    F --> G{"Where is VIP programmed state?"}
    G -->|"iptables"| H["NAT chains + conntrack"]
    G -->|"IPVS"| I["Virtual service + real servers"]
    G -->|"nftables"| J["Native nft maps/rules"]
    G -->|"eBPF/other"| K["Attached programs + LB maps + agent status"]
    H --> L["Probe/capture/trace on exact flow"]
    I --> L
    J --> L
    K --> L
    L --> M{"Backend received SYN/UDP and replied?"}
    M -->|"No"| N["Isolate LB/CNI/policy/route/return"]
    M -->|"Yes"| O["Check TLS/HTTP/gRPC/app, record evidence"]
```

**Decision question:** do not merely ask "is `kube-proxy` running?", ask **"at timestamp T, for a request from Pod X on node Y to Service VIP:port in family F, which hook/dataplane translated it, which backend actually received it, and what runtime/kernel/packet evidence proves it?"**

### 28.1. Evidence Sources in Priority Order

1. **Client/app:** verbatim error, timeout, exit code, request ID, source Pod/node, actual remote address (if logged).
2. **Kubernetes API:** Service, EndpointSlices, Pods/nodes, policies, and resource versions/timestamps.
3. **Agent runtime:** `kube-proxy` mode/logs/sync; CNI replacement status/config and node distribution.
4. **Kernel state:** iptables/IPVS/nft/BPF maps, conntrack, routing, counters, capture hooks.
5. **Backend app:** listener, Pod IP, logs, TLS/HTTP/gRPC status, and timeline.
6. **Noise to exclude:** DNS caching, TCP connection reuse, endpoint rollouts, NAT/DSR, sampling/capture drops, unsynchronized node clocks.

## 29. Building a Per-Node Evidence Matrix

A useful table for an incident ticket:

| Node | Source/Dest Pod | Declared Agent | Kernel State for VIP | Observed Flow | Conclusion |
| --- | --- | --- | --- | --- | --- |
| `worker-a` | Source `web-0` | `kube-proxy` iptables | VIP rule present | Flow not yet captured | Mode programmed, path unverified |
| `worker-b` | Backend `api-1` | eBPF replacement | BPF service/backend entry | Backend received SYN | Backend path evidenced, LB source unknown |
| `worker-c` | External NodePort target | Agent errored | No VIP/NodePort state seen | WAN SYN arrived, Pod none | Suspect node programming failure; check logs/hooks |

This illustrates a **potentially mixed-state cluster**, not a recommendation to deploy mixed modes. Even in homogeneous clusters, per-node tracking catches partial rollouts or upgrade drift. Where agents coexist, determine **actual steering order/hook priority** rather than saying "both agents handle the packet."

## 30. Probing from an Authorized Pod Without Creating New Debug Workloads

If the client Pod has `getent`/`ip`/`curl`/`ss` and you hold `pods/exec` permission, you can run **read-only/safe endpoint checks**. `kubectl exec` spawns a process inside the container, so follow production debug rules; minimal images lack binaries. Never use `kubectl run`, `kubectl debug`, or privileged containers without approval, as those **create or mutate workloads**.

```bash
# Source Pod container already has tools; namespace/Pod names are illustrative.
kubectl -n shop exec web-0 -- ip -4 route show
kubectl -n shop exec web-0 -- ip -6 route show
kubectl -n shop exec web-0 -- ss -tn

# Single bounded GET against an approved read-only endpoint.
kubectl -n shop exec web-0 -- curl -sS \
  -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'http://api.shop.svc.cluster.local:8080/health'
```

**Key points to remember:** `curl` `time_appconnect` is 0 on plaintext HTTP—do not interpret that as "fast TLS." `time_*` values are cumulative milestones, not intervals to sum. `http_code=000` or nonzero exit status means no HTTP response arrived, not HTTP 500. `remote_ip` may be a proxy if `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` or sidecar interception applies. One successful `curl` does not prove **all RPC/HTTP methods** succeed.

### 30.1. Should You Use `curl --resolve`?

In an **authorized lab or permitted endpoint**, `curl --resolve host:port:ip` preserves hostname/SNI/Host while pinning the Service/backend IP for HTTPS tests. However:

- For cluster Service DNS, hostname and port must match.
- For direct backend IP, bypassing the Service can **change routing and NetworkPolicy**.
- The endpoint may lack a matching TLS certificate if tested with the wrong SNI.

Never use `-k`/`--insecure` just to "prove TCP is fine"; if only testing TCP reachability, state that scope and use connect checks or packet captures instead of disabling TLS validation.

## 31. Capturing Packets at Boundaries: Where Is Pre- vs. Post-Translation?

```mermaid
flowchart LR
    C["Client app: VIP"] --> S["Socket/cgroup hook?"]
    S --> V["Pod veth"]
    V --> H["Host netfilter / TC / BPF / IPVS"]
    H --> R["Node routing/overlay"]
    R --> B["Backend Pod"]
    B -. "NAT/DSR/conntrack return" .-> C
```

Choose capture points according to the **identified dataplane**, avoiding capturing on host veth and declaring VIP packets lost when a socket hook already rewrote the IP.

### 31.1. Bounded Capture Example in a Lab/Maintenance Window

```bash
# On exact authorized node; substitute real IP/iface and cap at 50 packets.
# Captures headers; -s 160 may truncate complex tunnel headers.
sudo timeout -s INT 15s tcpdump -i any -nn -s 160 -c 50 \
  'tcp port 8080 and (host 10.96.4.25 or host 10.244.8.17)'

# Prefer a specific interface once host veth/overlay interface is known.
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 10.244.8.17 and tcp port 8080'
```

`-i any` can produce **duplicate packet views across interfaces**, altered ordering/encapsulation, and incomplete L2 headers. `tcpdump` inside a Pod requires net-admin/capture rights; never grant `--privileged` just to capture. Filter IPs are illustrative: when BPF socket LB rewrites VIP to backend, **do not filter only the VIP**. If `targetPort` differs from Service port, filter **both Service port and `targetPort`**. Over encrypted overlays/tunnels, outer packets show node IPs and encapsulation; capture at an authorized inner vantage when possible.

### 31.2. Correlate Milestones for the Same Connection

```text
T1 Client app calls: VIP 10.96.4.25:8080
T2 Client node:  backend-selected destination 10.244.8.17:8080
T3 Backend node: SYN arrives at 10.244.8.17:8080
T4 Backend: SYN-ACK or error/reset
T5 Client: received reply or timed out?
```

At T2, destination already appears as **PodIP** in many dataplanes—not seeing the VIP does not prove failure. At T3, the backend may see a SNATed source IP; rely on conntrack/BPF maps or original traces to correlate. Align UTC/clock offsets across two-node captures; **sequence numbers and connection tuples** help match flows unless a proxy terminated and reopened TCP.

### 31.3. Signs Packets Were Lost in the Capture Itself

- Capture kernel reports dropped packets (collector overloaded).
- BPF filter matches only VIP while BPF/iptables already DNATed it.
- Captured only one node while LB chose another node.
- Filtered only one direction (e.g., `dst port 8080` drops replies on `src port 8080`).
- NIC offload/TSO/GRO alters segment sizes/packet counts.
- Host veth/overlay outer IPs differ from Pod IPs due to encapsulation.

**Never divide raw packet counts across two pcaps to claim a loss percentage** without unique sequence/flow correlation and eliminating capture drops and duplicate views.

## 32. Checking Routes, CNI, and Overlays When VIP Translation Is Accurate

If kernel state or traces confirm the Service selected `10.244.8.17:8080` yet packets **never reach the backend**, inspect pod networking:

```bash
# On an authorized Linux host node, read-only:
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
ip -d link show
ip -s link show
tc -s qdisc show
```

Specifically check:

- Is there a route/tunnel/BGP/overlay path to the remote PodIP on the other node?
- Does NetworkPolicy source egress or destination ingress drop the flow?
- Does a node firewall/host anti-spoofing rule block Pod CIDRs or NodePorts?
- Do VXLAN/Geneve overhead and PMTU cause large packets to fail?
- Does IP route lookup match the right source/VRF/policy routing table?
- Does the CNI agent handle only eBPF policy/routing while `kube-proxy` handles Service proxying?

If **direct PodIP also fails**, investigate CNI routing, endpoints, firewalls, and listeners instead of focusing exclusively on the Service virtual IP.

## 33. NetworkPolicy and Host Firewalls: Traffic Can Still Drop After Valid Dataplane Mapping

A CNI can perform Service LB before evaluating NetworkPolicy, or evaluate policy on endpoint identities/post-translation addresses per implementation. Therefore, "BPF Service map is right" **does not rule out** a NetworkPolicy drop.

### 33.1. Bounded Sources to Read

```bash
kubectl -n shop get networkpolicy -o wide
kubectl -n shop describe networkpolicy
kubectl -n shop get pods -l app=api --show-labels

# Some CNIs use custom NetworkPolicy CRDs:
# Inspect only resources that actually exist and you have access to view.
```

Standard Kubernetes NetworkPolicy declares intent; enforcement and visibility depend on the CNI. Clusters may also enforce cross-namespace/global policies, cloud security groups, or service meshes—never run `kubectl get netpol` alone and declare no firewall exists. When CNI observability exposes flow verdicts/drop reasons, correlate source identity, destination backend, policy ID, and timestamp.

**Never add an allow-all NetworkPolicy** or toggle agents off to test in production. Modifying rules/selectors can accidentally expose traffic between tenants.

## 34. DNS and Service Names: Failures Before Packets Reach the VIP

Kube DNS (normally CoreDNS or an alternative) resolves Service names, while the Service dataplane forwards packets to backends. These are two separate stages.

```bash
# Read DNS Service/deployment only when those names exist in the cluster.
kubectl -n kube-system get svc
kubectl -n kube-system get pods -o wide

# From exact client Pod when permissions and binaries exist:
kubectl -n shop exec web-0 -- cat /etc/resolv.conf
kubectl -n shop exec web-0 -- getent ahosts \
  api.shop.svc.cluster.local
```

When `getent ahosts` returns an IP mismatching Service `clusterIP`, inspect DNS caches, search domains, Service families, ExternalName, or headless config—do not blame `kube-proxy`. When DNS matches and client SYNs to VIP time out, move to the **Service dataplane/backend path**. If the DNS Service VIP itself fails, troubleshooting may require probing a CoreDNS PodIP to separate DNS Service forwarding from the DNS server.

### 34.1. Do Not Confuse Discovery Issues with Forwarding Issues

- **NXDOMAIN**: check name, namespace, and search policy; do not assume IP networking failed.
- **DNS timeout**: check UDP/TCP 53 queries/replies, DNS Pod endpoints/Service path, and policies.
- **A succeeds, AAAA fails**: check family-specific routes, endpoints, and policies.
- **Headless/ExternalName DNS**: do not look for a ClusterIP proxy for those Services.
- **DNS returns right VIP** yet connect fails: failure occurs post-DNS; inspect VIP mapping and backends.

## 35. TLS, HTTP/2, and gRPC: Once TCP Already Succeeded

A completed TCP SYN/SYN-ACK proves only TCP connect; **it does not guarantee TLS handshake, certificate validation, HTTP status, or gRPC status**.

| Symptom | What to Check | Do Not Blame Hastily |
| --- | --- | --- |
| TCP connect OK, TLS cert fails | SNI, hostname, trust chain, clock, mTLS secret | `kube-proxy` dropping packets |
| TLS OK, HTTP 403 | Auth/WAF/gateway/backend policy, request ID | iptables DNAT |
| HTTP 502/504 at ingress | Upstream attempts, retries, backend health/timeouts | Missing Service VIP rule |
| HTTP/2 `:status=200` yet RPC fails | `grpc-status` trailers, deadline/cancel, app logs | TCP ACK/Service IP |
| Long-lived stream resets during rollout | Endpoint drain, keep-alive, proxy idle, conntrack, shutdown | Random packet loss |
| Direct PodIP OK, VIP fails | Service policy/programming/eligibility, source difference | Simple TLS cert (also check SNI) |

When testing HTTPS against a backend PodIP instead of Service name, **SNI and certificate validation** can fail even on a healthy data path. Use host-based names or predefined TCP-specific probes rather than `-k` to skip verification and declare "app healthy."

## 36. Pre-/Post-Test Evidence Plan

A controlled small probe needs snapshots of the **same node, same source Pod/connection class, and same configuration**. Data to capture:

```text
BEFORE:
  UTC/boot ID/node/agent version + proxy mode/replacement status
  Service spec and all EndpointSlices (resource versions)
  iptables/IPVS/nft/BPF service entries for VIP:port
  routes/NetworkPolicies/conntrack summaries
  selected interface/hook counters; start capture

PROBE:
  one authorized request, source Pod/node, actual DNS answer
  protocol, VIP/NodePort, port, timeout, peer/trace ID
  client stderr/exit code/TCP-TLS-HTTP timing
  per-flow packet/trace at selected hooks if authorized

AFTER:
  same agent/programmed state and endpoint eligibility
  selected counters and flow lookup; end capture
  backend log/request result and return-path observations
```

**Conditional counter deltas:** counters in iptables/IPVS/nft/BPF maps can reset when rules/maps are replaced, nodes reboot, agents roll out, or BPF programs reattach. If `after < before` or service map IDs/handles changed, record `DELTA_INVALID` and verify epochs before subtracting. A cluster-wide node Service hit counter incrementing does not prove **your single test request** hit it while other Pods use the same VIP concurrently.

### 36.1. Confidence Levels in Practice

| Level | Evidence Available | Permitted Conclusion |
| --- | --- | --- |
| Configuration | Service, agent mode | Design intent |
| Programmed state | VIP entry/backend map/rule | Dataplane holds the entry |
| Packet path | SYN/UDP at frontend and backend | Forwarding/selection occurred at observed hooks |
| Return path | SYN-ACK/response at backend and client | Proves two-way transport |
| Application outcome | HTTP/gRPC status and request ID | Proves transaction per app definition |

**Never alter configuration** merely because a dashboard flags "VIP error": declare a root cause only after ruling out competing boundaries.

## 37. Scenario A — No `kube-proxy` Pod Yet Services Are Healthy

**Assumed facts:** Cluster runs a CNI supporting `kube-proxy` replacement. `kubectl -n kube-system get daemonset kube-proxy` returns `NotFound`; from a source Pod on `worker-a`, `curl` to Service VIP `10.96.4.25:8080` returns HTTP 200; backend Pod logs record the matching request ID. Agent config shows replacement enabled, and the node's Service map contains the frontend VIP and two eligible backends.

**Inference:** Absence of `kube-proxy` is **by design**. Inspect the agent's BPF Service maps/attachments and observed request path; **do not deploy a new `kube-proxy` DaemonSet** merely because the Pod is absent.

**Verification steps:** Confirm actual replacement mode per agent version, frontend/backend maps on source node, agent health/sync, packets at source veth/selected backend, and response status; record certainty level. Investigate replacement programming only if the VIP is missing from maps and requests fail.

## 38. Scenario B — `kube-proxy` Running Yet BPF Socket Hook Handles Traffic First

**Facts:** `kube-proxy` Pod is Running on `worker-a`, `KUBE-SERVICES` iptables NAT has the VIP, yet rule counters do not increment on a fresh GET. The CNI agent has socket LB enabled; the app calls `10.96.4.25:8080`, veth pcap sees SYN destined for `10.244.8.17:8080`, and the backend responds HTTP 200.

**Inference:** `kube-proxy` and its rules being present **does not prove** that path handled the request. Socket-level translation prior to veth explains it well, though you should still verify exact BPF hooks, agent maps, and source process.

**Verification steps:** Inspect Service frontend/backend maps, socket/cgroup attachments, agent traces, and a fresh connection with request ID; do not call stationary iptables counters a packet drop.

## 39. Scenario C — `iptables -t nat` Shows No VIP Due to Native nftables

**Facts:** Cluster uses `kube-proxy` `nftables` mode on a supported node pool. `iptables -t nat -S` shows no legacy chains; `nft -a list ruleset` shows nft tables/chains/maps programming Service `10.96.4.25:8080`. `kube-proxy` runtime logs confirm native nftables proxier, and VIP→backend succeeds.

**Inference:** Absence of `KUBE-SERVICES` does not mean missing Service forwarding. **Native `nftables` proxier differs from the `iptables-nft` compatibility frontend.** Do not propose switching `kube-proxy` back to iptables just for familiar commands.

**Verification steps:** Verify runtime mode on the exact node, nft tables/hooks/priorities, matching VIP/port/backends, and packet/counter evidence on a fresh connection; note `kube-proxy` version as feature support varies by release.

## 40. Scenario D — IPVS Virtual Service Retains Stale Backend

**Facts:** Service EndpointSlices list `10.244.8.17` and `10.244.9.21`. On `worker-a`, IPVS virtual service `10.96.4.25:8080` still lists deleted backend `10.244.7.30` and lacks `10.244.9.21`; some connections time out. `kube-proxy` logs on `worker-a` report sync errors.

**Inference:** **Programmed state on a node can drift from desired EndpointSlices.** Before declaring stale state, rule out `Local`/topology policies, endpoint readiness, and IP family/`targetPort`; a real server absent from the "first" EndpointSlice is not necessarily stale if multiple slices exist.

**Verification steps:** Check IPVS config/stats on the source node, all slices, runtime sync timestamps/logs, live client→backend picks, and endpoint presence; do not run `ipvsadm -C` or restart `kube-proxy` as a default diagnostic step.

## 41. Scenario E — Service Has VIP Yet EndpointSlice Is Empty

**Facts:** `kubectl get svc api` shows a ClusterIP and port 8080, yet selector `app: api` fails to match newly deployed Pods labeled `app: backend`; EndpointSlices have zero eligible endpoints. `curl` VIP times out or gets rejected depending on the dataplane.

**Inference:** Failure sits in **Service backend discovery/selector readiness**, not necessarily `kube-proxy`. A Service VIP cannot invent backend apps.

**Verification steps:** Compare Service selectors vs. Pod labels, Pod readiness, EndpointSlice owner/conditions, and app listener port; if the selector changed during deployment, coordinate through owner/change control with rollback. Never create fake endpoints or disable readiness just to give the Service backends.

## 42. Scenario F — `internalTrafficPolicy: Local` Causes Failure on Backendless Client Node

**Facts:** `api` sets `internalTrafficPolicy: Local`, and all eligible backend Pods sit on `worker-b`. Source Pod on `worker-a` times out calling the VIP; source Pod on `worker-b` succeeds. Direct PodIP from `worker-a` to `B` succeeds when policy permits.

**Inference:** Under `Local` policy, excluding remote endpoints can be **intended semantics**, not broken kernel NAT. VIP state is programmed, yet the eligible backend set differs per node.

**Verification steps:** Check Service policy, EndpointSlice `nodeName`/conditions, source node, and programmed backend sets per node. Switching `Local→Cluster` changes traffic architecture and needs owner review; never hotfix because a test ran from a non-local node.

## 43. Scenario G — `externalTrafficPolicy: Local` and NodePort on Backendless Node

**Facts:** LB sends some external requests to NodePort on `worker-c`. Service has `externalTrafficPolicy: Local`; `worker-c` has no local backend while `worker-b` does. Traffic via `worker-b` succeeds while `worker-c` fails; LB health probes still target `worker-c` due to mismatched health/target config (assumed).

**Inference:** Separate **LB target selection/health** from **Service Local endpoint eligibility**. This points to a mismatch between LB targeting and Service policy rather than random firewall drops.

**Verification steps:** Identify which node receives external SYNs, Service policy, eligible local endpoints, NodePort/`healthCheckNodePort` per provider, LB target health pool, and return path/source preservation. Do not deploy unmanaged temporary backends or change `externalTrafficPolicy` Service-wide without approval.

## 44. Scenario H — Headless Service Has No IPVS/iptables VIP

**Facts:** Service `db-headless` has `clusterIP: None`, and DNS returns StatefulSet Pod IPs. An investigator cannot find a "`db-headless` VIP" in `ipvsadm -Ln` and files a `kube-proxy` bug.

**Inference:** A headless Service **has no ClusterIP VIP for `kube-proxy`/IPVS to balance like a standard Service**. Clients receive endpoint IPs and connect directly; errors can lie in DNS, readiness, client-side pooling, Pod routing, or TLS/app.

**Verification steps:** Inspect Service type/spec, EndpointSlices, actual DNS A/AAAA answers, destination Pod IP in requests, CNI policies, server listeners, and client retry logic. Never allocate a VIP just to make an `ipvsadm` entry appear.

## 45. Scenario I — ExternalName Misdiagnosed as ClusterIP

**Facts:** Service `payments-external` has `type: ExternalName` and `externalName: payments.demo.example`. DNS returns a CNAME; HTTPS requests fail with certificate hostname mismatch. No `payments-external` entry appears in NAT/IPVS/BPF Service VIP maps.

**Inference:** `ExternalName` is **DNS indirection**, not a proxied Service VIP. TLS clients still validate hostname/SNI against server certificates per app rules; a DNS alias can resolve to the target yet **never guarantees the certificate matches the alias**.

**Verification steps:** Inspect Service spec, DNS CNAME/A/AAAA, actual TLS SNI/cert/HTTP Host, and external proxies/routes. Never disable TLS validation or add manual NAT rules to mask naming mismatches.

## 46. Scenario J — CNI eBPF Picks Right Backend Yet NetworkPolicy Drops

**Facts:** Egress from source Pod hits a valid Service BPF frontend→backend map. CNI monitor/flow records on the backend node report `Policy denied` for `source identity→backend port 8080`; backend app sees no TCP SYN. Direct PodIP also fails with matching source/port.

**Inference:** Service selection **already succeeded**, while policy enforcement blocked traffic at another boundary. Never say "`kube-proxy` didn't pick an endpoint" solely because the app times out when kernel LB maps are valid.

**Verification steps:** Inspect policy selectors/labels, flow verdict/source/dest identities, direction/hook, relevant cluster-wide policies, backend receive captures, and request IDs. Only the owner modifies policy with narrow scope and security regression tests; never add allow-all.

## 47. Scenario K — Backend Selected, Inter-Node Pod Routing Broken

**Facts:** Service endpoint map on source node A selects backend `10.244.8.17` on node B. Source veth/TC trace shows SYN to backend IP, yet backend node ingress sees none; direct PodIP also times out. Node A routes to Pod CIDR B over an overlay interface whose tunnel health logs report errors.

**Inference:** Focus on **CNI pod-to-pod routing/overlay/underlay** instead of the Service proxy. Service forwarding picks the endpoint; CNI still has to transport packets to the remote PodIP. If tunnel MTU/bandwidth differs, UDP and large TCP responses can fail by size.

**Verification steps:** Check source/backend node IPs/routes, CNI health, overlay/BGP/VXLAN/Geneve, network policies, tunnel encapsulation/PMTU, and two-node packet captures; never edit EndpointSlices because node routing is down.

## 48. Scenario L — DSR Reply Takes Another Route, Missing from LB Node Capture

**Assumed facts:** External request enters NodePort/LB node A; eBPF dataplane selects backend on node B and uses DSR per config. An investigator capturing on node A sees inbound SYN/forwarded traffic without returning SYN-ACKs, yet the client gets HTTP 200 and backend B egress captures show direct replies.

**Inference:** Missing reply packets on node A is **expected DSR behavior**, not packet loss, since the client received valid tuples/responses. Confirm DSR mode/encapsulation and return path before blaming conntrack.

**Verification steps:** Check agent mode, Kubernetes Service entry, backend IP/port, node B egress, client ingress/HTTP logs, source-IP preservation, and packet direction. Isolate the return boundary only when clients actually miss replies.

## 49. Scenario M — Rollout: Old Connections Still Hit Old Backend

**Facts:** Deployment rolls from Pod A to Pod B; new EndpointSlice lists only Pod B eligible. An earlier long-lived HTTP/2 gRPC connection keeps hitting Pod A during termination grace while new connections pick B. Investigator claims "`kube-proxy` isn't syncing endpoints."

**Inference:** Existing TCP connections and conntrack/connection state **do not immediately rebalance** when EndpointSlices change. Pod A continuing to handle bytes on old connections reflects graceful termination and connection draining, not automatically stale Service state.

**Verification steps:** Correlate TCP connection creation timestamps, EndpointSlice resource versions/conditions, Pod termination grace, new vs. existing connection backend selection, and proxy/CNI programmed state. Suspect sync/state bugs only if **new connections still pick removed endpoints** against policy.

## 50. Scenario N — Stale Conntrack or BPF CT State Causes Timeout After Failover

**Facts:** A node was upgraded or its CNI dataplane swapped; Service VIP maps and EndpointSlices show the new backend, yet a subset of existing UDP/TCP flows time out. New TCP connections mostly succeed. Old-flow CT/map entries still point to the old backend or lack return mappings (assuming logs/traces confirm this).

**Inference:** This can be a **state/lifecycle mismatch**; do not inspect only current Service maps and assume LB is healthy for every active flow. For UDP, examine conntrack timeouts and tuple reuse separately.

**Verification steps:** Separate old vs. new 5-tuples, kernel/BPF CT owners, node/agent restart timelines, original/reply translations, and backend logs. Never flush node-wide CT/BPF maps to test; doing so risks dropping massive numbers of live sessions.

## 51. Scenario O — IPv4 ClusterIP Works, IPv6 Family Fails

**Facts:** Dual-stack Service holds IPv4/IPv6 ClusterIPs. Source Pod succeeds calling IPv4 VIP yet times out on IPv6; EndpointSlice `addressType: IPv6` lists valid backends, while source node programmed state has only IPv4 frontends (or host IPv6 routing/policy fails).

**Inference:** **Each IP family has its own proxy/routing/policy entries.** Never declare all of `kube-proxy` broken when IPv4 succeeds. Separate missing IPv6 programmed state from post-selection IPv6 Pod reachability failure via direct IPv6 PodIP tests (where architecture permits).

**Verification steps:** Service `ipFamilies`/`clusterIPs`, IPv6 EndpointSlices, agent v6 mode/sync, `nft`/`ip6tables`/IPVS/BPF v6 entries, host routes/ND/ICMPv6 PTB, and policies. Never disable IPv6 cluster-wide to hide an incident.

## 52. Scenario P — TCP Reaches Backend Cleanly Yet HTTP/gRPC Fails

**Facts:** Source Pod calls ClusterIP, dataplane traces show frontend→backend `10.244.8.17:9090` cleanly; backend ingress pcap shows SYN, TCP handshake completes, and TLS succeeds. gRPC returns `grpc-status: 14` or ingress/gateway returns HTTP 503, and backend logs record upstream dependency timeouts.

**Inference:** Evidence shows Service forwarding and transport **worked for the flow**; failure lies in application/dependencies, gateway retries, or backend business logic. **HTTP/2 `:status=200` does not mean gRPC succeeded** when `grpc-status` trailers are non-zero; still less can TCP ACK prove RPC success.

**Verification steps:** Request ID/spans, `grpc-status` trailers/deadlines, backend app CPU/DB/dependencies, proxy access/upstream logs, and live HTTP/2 streams. Do not change `kube-proxy` mode or flush NAT once the fault is isolated to backend processing.

### 52.1. Summary Table of 16 Cases

| Case | Fault or Exception | Evidence to Gather |
| --- | --- | --- |
| A | No `kube-proxy` yet eBPF replacement valid | CNI Service maps + flow + HTTP |
| B | `kube-proxy` present yet BPF socket LB picks backend earlier | Socket hooks/map + backend IP in veth |
| C | Native nftables mistaken for empty iptables | Runtime mode + nft tables/maps |
| D | IPVS real servers lag behind EndpointSlice | Endpoint API vs. programmed IPVS + sync logs |
| E | No eligible endpoints | Selector, Pod labels/readiness, EndpointSlice |
| F | Internal Local policy lacks local backend | Source node + endpoint node/conditions |
| G | External Local + LB picks node without local endpoints | NodePort/LB health/target set + policy |
| H | Headless has no VIP | DNS endpoint records + direct PodIP |
| I | ExternalName is DNS alias, TLS mismatch | CNAME, SNI/cert/Host |
| J | Policy drops after Service selection | BPF flow verdict + policy identity |
| K | Cross-node CNI routing broken | Direct PodIP + tunnel/underlay capture |
| L | DSR reply bypasses LB node | Backend egress + client ingress |
| M | Old connection keeps pre-rollout backend | CT/connection age + new flow |
| N | Stale CT/BPF state after failover | Flow tuple + state mapping/agent logs |
| O | Dual-stack one family fails | Per-family VIP/backend maps/routes |
| P | Service/transport OK yet gRPC/app fails | Backend trace + `grpc-status`/HTTP status |

## 53. Synthesis Lab: Proving Which Mechanism Actually Forwarded the Service

### 53.1. Lab Context and Permissions

Assume a Kubernetes lab with:

- Namespace `shop`, Service `api`, `ClusterIP=10.96.4.25`, `port=8080/TCP`.
- Source Pod `web-0` on `worker-a`, with authorized shell/`curl`/iproute2.
- Two backend Pods: `api-0=10.244.8.17:8080` on `worker-b` and `api-1=10.244.9.21:8080` on `worker-c`.
- **Read-only** permissions to API objects, agent logs, and programmed state on `worker-a`; header capture permitted within the lab/maintenance window.
- Do not assume `kube-proxy`/ipvs/iptables/eBPF, and never apply/edit any manifests.

Addresses and names are illustrative. **Lab goal:** move from "Pod times out calling VIP" to "source node programmed dataplane X, backend selection Y, packet last observed at Z; here is what remains uncertain."

### 53.2. Step 1 — Freeze Test Context

```text
run_id=K8S-SVC-TEST-001
namespace=shop; service=api; VIP=10.96.4.25:8080/TCP
source=web-0 on worker-a; source_ip=record actual IP
target=GET /health (read-only, approved)
max_requests=1; connect_timeout=3s; total_timeout=12s
ip_family=IPv4; DNS=record whether name or literal VIP
proxy/sidecar=record if present
backend_set=from all EndpointSlices, record conditions + nodeName
clock=UTC, note node offsets; capture limit=15s/50 packets
change_policy=NO CHANGES
```

Record exact **Service `port`/`targetPort`**, Service type, EndpointSlice addresses/`ready`/`serving`/`terminating`/`nodeName`, and `Local`/`Cluster` policy. Do not run a TCP probe to a different endpoint and claim identical Service behavior.

### 53.3. Step 2 — Snapshot Service + Endpoints

```bash
kubectl config current-context
kubectl -n shop get svc api -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
kubectl -n shop get pod web-0 -o wide
kubectl -n shop get pods -l app=api -o wide
```

Record timestamps. During live rollouts, EndpointSlices can shift between commands; record `resourceVersion`/observed generation/Pod conditions so you never compare mismatched snapshots.

### 53.4. Step 3 — Identify Service Programming Source on `worker-a`

The lab follows one of two branches:

**Branch I (`kube-proxy`):** read `kube-proxy` runtime mode/logs on `worker-a`, matching kernel rules (iptables/IPVS/native nftables), and VIP/port/backend entries.

**Branch II (replacement):** read CNI/agent Service replacement mode, BPF socket/TC/XDP programs, and Service frontend→backend maps on `worker-a`. Not every cluster ships identical agent CLIs; note unread fields/commands if RBAC restricts access.

**Key question:** "Does an entry for VIP:8080 exist on `worker-a`? If so, **in which mechanism, with which backends, and with what node/timestamp evidence?**"

### 53.5. Step 4 — One GET with Clear Application Result

```bash
# Run only when workload/endpoint permits and Pod includes curl:
kubectl -n shop exec web-0 -- curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} local=%{local_ip} http=%{http_code} tcp=%{time_connect}s total=%{time_total}s\n' \
  'http://10.96.4.25:8080/health'
```

Record **exit code**, TCP connect timing, and HTTP status. For gRPC/TLS apps, use matching request methods/trailers and SNI; never treat a plain HTTP GET as proof production gRPC is healthy. If `kubectl exec` returns RBAC Forbidden or the Pod lacks `curl`, **never spawn an unauthorized privileged debug Pod**.

### 53.6. Step 5 — Packet/Trace at the Exact Vantage Points

Once the agent is confirmed, pick:

- **Client socket/agent tracing** if eBPF socket LB translates before veth.
- **Source veth/host hooks** to verify whether VIP or backend IP leaves.
- **Backend node ingress/Pod listener** to confirm selection.
- **Return path at backend/client** to separate forward vs. return faults.
- **Conntrack/BPF CT** to distinguish stale vs. fresh mappings after rollouts.

Capture concurrently, bounding headers/size/count/duration, checking capture-dropped packets, NAT tuples, Pod IPs/Node IPs vs. encapsulation. Never inspect full TLS payloads unnecessarily.

### 53.7. Sample Data for Learner Interpretation

Suppose the lab uses **eBPF socket LB replacement** on `worker-a` with these observations:

```text
Service API:
  VIP 10.96.4.25:8080, targetPort 8080, TCP
  Backend endpoints:
    10.244.8.17:8080, ready=true, node=worker-b
    10.244.9.21:8080, ready=true, node=worker-c

On worker-a:
  kube-proxy DaemonSet absent in this node pool by design
  CNI agent replacement mode enabled
  BPF Service frontend 10.96.4.25:8080/TCP
      → backend IDs 10.244.8.17:8080, 10.244.9.21:8080
  socket LB/cgroup hooks attached

Client:
  user configured destination 10.96.4.25:8080
  new TCP connection succeeds
  HTTP GET /health returns 200 in 0.083s

Packet capture:
  source Pod veth SYN dst=10.244.8.17:8080, not VIP
  backend node worker-b receives SYN
  backend responds SYN-ACK; client receives response
```

**Solution:** `kube-proxy` being absent **is not an incident** in this topology. Service selection occurred prior to veth via socket-level BPF per agent state, so seeing no VIP on veth pcap is expected. You have Level D evidence: the client called VIP, BPF maps hold frontend/backends, packets reached the selected backend, and HTTP 200 returned. Still, **do not generalize across every Service or node**: repeat bounded checks on other source nodes and modes if the investigation is cluster-wide.

### 53.8. Variant: Anomalous Data Requiring Root-Cause Analysis

Suppose API/EndpointSlice lists `api-1`, yet maps on `worker-a` show only `api-0`; GET to VIP succeeds intermittently.

**Answer these:**

1. Could `Local` policy, topology hints, or affinity legitimately exclude `api-1`?
2. Is EndpointSlice `api-1` `ready=true`, matching family/`targetPort`, and already observed by the agent?
3. Do runtime logs show API watch/sync errors?
4. Is the BPF map stale, or did live traffic hit the old backend via connection reuse?
5. Which certainty level (A/B/C/D) is justified?

**Guided answer:** A single map differing from the API is not enough to declare stale state. First eliminate legitimate candidate filtering and verify timestamp, agent revision, and fresh-connection backend selection. If at the **same version and policy conditions**, the entry is absent alongside clear agent sync errors, the programming-lag hypothesis becomes strong.

### 53.9. Safe Lab Checklist

- Never apply new resources, nor delete/edit `Service`/`EndpointSlice`/`NetworkPolicy` to "test."
- Read only authorized namespaces, nodes, and network resources.
- Never inspect CNI BPF maps exposing flows/identities of unrelated out-of-scope workloads.
- Never run `bpftool prog detach`, `iptables -F`, `ipvsadm -C`, `nft flush`, `conntrack -F`, or restart agents.
- Never leave packet captures running unbounded or paste TLS data/secrets into tickets.
- Base conclusions on **the exact tested request and source node's programmed state**, without extrapolating to the entire cluster.

## 54. Exercises with Answers

### Exercise 1 — What Does a Missing `kube-proxy` Pod Mean?

`kubectl get daemonset kube-proxy` returns `NotFound`, yet Service VIPs work. **Answer:** You cannot conclude Services lack forwarding; the cluster may run a CNI/eBPF replacement or manage `kube-proxy` differently. Check agent runtime, programmed state, and flow on the exact node.

### Exercise 2 — Does `kube-proxy` Running Confirm `iptables` Mode?

**Answer:** No. Running Pod does not reveal proxier mode; it could be iptables, IPVS, native nftables, or failing sync. Verify config/flags, logs, kernel state, and then flow.

### Exercise 3 — `iptables --version` Prints `nf_tables`; Is It Native nftables Proxier?

**Answer:** No. `iptables-nft` is a compatibility frontend; native nftables `kube-proxy` mode is a separate implementation. Read `kube-proxy` runtime mode and nft table/rule ownership.

### Exercise 4 — `ipvsadm -Ln` Shows VIP Yet Requests Time Out

**Answer:** An IPVS virtual service existing does not prove real servers are eligible or packets hit IPVS. Check backends, connection stats, Local policy, source node, routing/NetworkPolicy, and two-way pcaps.

### Exercise 5 — Not Seeing `kube-ipvs0` Proves IPVS Is Absent?

**Answer:** No. That interface commonly appears in IPVS mode, yet depends on implementation/namespace. Verify runtime mode, IPVS virtual service list, and observed flows.

### Exercise 6 — No `KUBE-SERVICES` Yet `nft` Holds Service Maps

**Answer:** Likely native nftables proxier or another dataplane—not automatically broken. Check agent config, nft table/hook/owner, and VIP→backend flow.

### Exercise 7 — Does Any Existing BPF Map Prove `kube-proxy` Replacement?

**Answer:** No; a BPF map can belong to NetworkPolicy, telemetry, or routing. Verify CNI replacement mode, frontend/backend Service maps matching VIP/port, attached programs, and live flows.

### Exercise 8 — CNI Agent Reports Replacement Enabled; What Else Is Needed?

**Answer:** Attached socket/TC/XDP programs, populated Service maps matching node/family/protocol, healthy agent sync, and packet/trace/backend results for the flow.

### Exercise 9 — App Calls VIP Yet veth Sees Only Backend IP

**Answer:** BPF socket load balancing may have rewritten the destination before veth. Check socket hooks/agent maps, actual app destination, and backend requests; do not call this VIP packet loss.

### Exercise 10 — `ss -lnt` Shows No `VIP:port`

**Answer:** Service VIPs are normally forwarded in the kernel dataplane with no user-space socket bound to the VIP; insufficient to claim an error.

### Exercise 11 — Service Has Backend Pod Yet EndpointSlice `ready=false`

**Answer:** Endpoint may be ineligible for forwarding per conditions/traffic policy. Inspect `ready`/`serving`/`terminating`, `targetPort`, rollouts, and agent selection; having an IP does not mean it is selected.

### Exercise 12 — Service `port: 8080`, `targetPort: 9090`

**Answer:** Clients call `VIP:8080`, and dataplane forwards to backend `PodIP:9090`. Port translation matches the spec; check EndpointSlice ports and Pod listener.

### Exercise 13 — Two EndpointSlices Exist, One Has Zero Endpoints

**Answer:** Do not declare the Service has no backends if the other slice contains eligible endpoints. Read **all slices** matching the Service label, family, and conditions.

### Exercise 14 — `internalTrafficPolicy: Local` and Node A Has No Local Backend

**Answer:** Pods on Node A calling ClusterIP may intentionally not forward to Node B endpoints under Local policy. Verify source node and eligible endpoints; do not alter policy by guesswork.

### Exercise 15 — NodePort Fails Only on Node A, `externalTrafficPolicy: Local`

**Answer:** Node A may lack eligible local endpoints; inspect LB health/target selection and NodePort path. Node B with a local backend can stay healthy under the exact same dataplane mode.

### Exercise 16 — Does `externalTrafficPolicy: Local` Guarantee Backend Sees Client Public IP?

**Answer:** Not absolutely; an external LB/ingress proxy may SNAT, or DSR/CNI paths differ. Verify with packet captures and LB config.

### Exercise 17 — Does a LoadBalancer Definitely Require NodePort?

**Answer:** Not on every provider/implementation; it can target Pods directly or disable/skip NodePort allocation. Check provider LB target type and Service spec.

### Exercise 18 — Headless Service Has No IPVS Virtual Service

**Answer:** Expected when `clusterIP: None` and clients use DNS endpoint records; there is no VIP for IPVS to proxy like ClusterIP. Investigate DNS, PodIP/CNI, and app.

### Exercise 19 — ExternalName Has No BPF Service VIP Entry

**Answer:** Completely expected because ExternalName is a DNS CNAME alias, creating no regular VIP forwarding. Check CNAME, actual remote, and SNI/cert.

### Exercise 20 — Same Source IP Always Hits One Backend

**Answer:** Could be `sessionAffinity: ClientIP`, TCP connection reuse, HTTP/2 multiplexing, locality policy, or SNAT aggregating multiple clients; do not claim LB algorithm is broken from a small sample.

### Exercise 21 — BPF Socket LB Map Right Yet Policy Drops

**Answer:** Service selection succeeded while NetworkPolicy enforcement dropped traffic beside/after translation. Inspect CNI flow verdicts, policies, source identity, and backend captures instead of arbitrarily changing Service selectors.

### Exercise 22 — Both VIP and Direct PodIP Fail

**Answer:** Prioritize CNI routing/Pod networking, backend listener/NetworkPolicy/MTU, or a shared fault; Service dataplane could still have an issue, yet there is no evidence distinguishing it yet.

### Exercise 23 — VIP Fails While Direct PodIP Passes on Same Port/Source/Node

**Answer:** Focus on Service proxy state, EndpointSlice eligibility, Local policy, and eBPF/iptables/IPVS/nft programming, while still checking NAT/policy/connection-state differences.

### Exercise 24 — Backend TCP Reply Skips Initial LoadBalancer Node

**Answer:** Expected with DSR or asymmetric routing; capture backend egress and client ingress and confirm dataplane mode before reporting packet loss.

### Exercise 25 — Existing TCP Connection Still Hits Old Pod After Rollout

**Answer:** Conntrack, connection reuse, and draining can keep existing connections on the old backend; test **new connections** and check EndpointSlices/agent maps before calling it stale.

### Exercise 26 — Kernel Conntrack Has No Original Destination VIP

**Answer:** If socket-level BPF translates VIP→backend before conntrack, the original tuple in kernel CT shows only the backend IP. Combine BPF Service/CT maps with app destination; never use kernel CT alone to deny proxy activity.

### Exercise 27 — IPv4 VIP Works, IPv6 VIP Fails

**Answer:** Check family-specific Service `clusterIPs`, EndpointSlice `addressType`, `kube-proxy`/BPF v6 programming, host routes/ND/firewalls/PTB, and actual AAAA/source. Never disable cluster IPv6 by guesswork.

### Exercise 28 — DNS Resolves Right VIP, TCP Connect Times Out

**Answer:** DNS returned the IP per measurement; the fault lies in Service translation, policy, CNI routing, backend, or return path. Contrast VIP vs. PodIP and capture rather than blaming DNS simply because a hostname was used.

### Exercise 29 — TCP Handshake Completes, gRPC Returns `grpc-status=14`

**Answer:** This is a transport/application RPC error (unavailable); do not assume `kube-proxy` is broken once SYN/SYN-ACK reached the backend and TLS/HTTP/2 ran. Inspect request IDs, gRPC deadline/status trailers, and proxy/backend traces.

### Exercise 30 — iptables Rule Counter Stays Zero During an HTTP Request

**Answer:** The request may have reused an existing TCP connection, used IPv6, hit another node, used eBPF socket LB prior to iptables, used another path/port, or crossed a counter epoch. Never say "rule isn't working" before tracing the flow.

### Exercise 31 — `kube-proxy` Running, EndpointSlice Updated, Node Map Stale

**Answer:** Confirm programmed state truly lacks the revision after ruling out Local/topology/affinity, endpoint conditions, IP family, and old-flow reuse; inspect agent sync errors. Never restart nodes or the whole DaemonSet as a first step.

### Exercise 32 — `bpftool map show` Shows a Map Named `service`

**Answer:** That is only inventory; to claim the map serves the VIP, verify pin location/owner, frontend/backend key/value semantics, attached programs, and observed flows. Never dump or modify out-of-scope BPF maps.

### Exercise 33 — Node A Runs IPVS, Node B Runs BPF Replacement

**Answer:** Can be an active migration or mixed nodepool state. Never inspect Node B and assume requests from a Pod on Node A used BPF. Record per-node agent/runtime/programmed maps and source placement.

### Exercise 34 — VIP Has Backends Yet Backend App Returns 503

**Answer:** An HTTP response came from a component; inspect backend/ingress identity, request ID, status source, upstream attempts, and DB dependencies. VIP mapping succeeding does not prove app health, nor does app 503 prove the Service proxy is broken.

### Exercise 35 — `kubectl get netpol` Returns No Policies

**Answer:** Insufficient to rule out network restrictions: CNI CRDs/global policies, host firewalls, cloud security groups, or L7 proxies may apply. Consult exact owners/policy sources and flow verdicts along the path.

### Exercise 36 — BPF Service Map Counter Increments by 100 in 10 Seconds

**Answer:** May reflect aggregated clients, counter resets, or map replacement. Do not attribute 100 hits to your single test GET without per-flow correlation/epoch checks. Record source node, map ID, timestamps, and request ID.

### Exercise 37 — `tcpdump -i any` Shows Every Packet Twice

**Answer:** Capturing across multiple Linux interfaces/hooks creates duplicate views; do not treat double-seen packets as application duplicates or loss. Pick a specific interface and track TCP SEQ/flow/NAT tuples.

### Exercise 38 — LB Healthy Yet Clients Time Out on HTTP

**Answer:** Health probes differ in scope from live requests; separate external LB frontend, target node/Pod, Service dataplane, TLS/HTTP backend, and return path.

### Exercise 39 — Concluding Mode Without Host Permissions

RBAC permits only `kubectl get svc` and reading CNI ConfigMaps. **Answer:** You have only **desired state/declared mode** evidence; mark programmed state and flow as unverified, and ask the owner for read-only node agent/kernel evidence. Never assume BPF is absent just because you cannot run `bpftool`.

### Exercise 40 — After Fix, One GET Succeeds; Is the Entire Cluster Fixed?

**Answer:** Not yet; verify across source nodepools/modes, IP families, protocols, NodePort/ClusterIP/external paths, backend selection, error rates/tail latency, rollback readiness, security regression tests, and repeated bounded probes within scope. Never declare cluster-wide recovery from one request.

## 55. Common Operational FAQs

### 55.1. Does a Kubernetes Service Actually Have a "Load Balancer"?

Kubernetes Services provide **service discovery and forwarding/load balancing** for specific Service types, yet "load balancer" is overloaded: `kube-proxy` rules/IPVS/nftables, CNI eBPF Service LB, external cloud LBs, and HTTP ingress/service meshes are **distinct layers**. An external LoadBalancer VIP can traverse multiple tiers; identify which tier handles each part of the request.

### 55.2. Does Healthy `kubectl get svc` Mean a Healthy Dataplane?

No. API objects can be valid in etcd while a node agent fails to sync, kernel maps/rules drift, CNI routing fails, or NetworkPolicy blocks traffic. Always verify **Service + EndpointSlice + agent runtime + programmed state + packet/app outcome**.

### 55.3. Does a Running `kube-proxy` Pod on a Node Guarantee Pod Traffic Uses It?

No. CNI eBPF socket LB may translate Services prior to netfilter while `kube-proxy` remains during a migration, for compatibility, or for select traffic only. Check live hooks and flows, not just Pod state.

### 55.4. If `kube-proxy` Is Absent, Should You Reinstall It?

Not before checking. Clusters intentionally use replacements. Deploying `kube-proxy` alongside a replacement can cause **rule/Service-selection conflicts, altered SNAT/return behavior, or security exposure**. Confirm architecture and owner first.

### 55.5. Why Does VIP `10.96.4.25` Not Show Up on Any Interface?

A Service ClusterIP is normally a **virtual address handled in the dataplane**, not an interface IP or bound socket. IPVS mode may create a dummy interface like `kube-ipvs0`; other modes need not. Never use `ip addr | grep VIP` as a sole health check.

### 55.6. Does an Empty `iptables -t nat -S` Prove No Service Forwarding Exists?

No. The node may run `kube-proxy` native nftables, IPVS, eBPF replacement, another iptables namespace/backend, or you are on the wrong node. Read the matching mode/runtime/kernel state—never inject custom iptables rules into production.

### 55.7. Does a CNI Using eBPF Mean Every Service Goes Through BPF?

No. eBPF may handle only policy, a subset of Service/NodePort paths, one IP family, or one nodepool; replacement mode depends on config/version/hooks. Check per-Service frontend maps and per-flow traces.

### 55.8. When Can You Consider a Request to Have Actually Traversed the Service?

When you have verified **original app destination was the Service name/VIP**, matching Service IP/port/protocol, node agent/kernel programmed mapping, actual selected backend, and packet/HTTP outcome. Seeing packets only at PodIP could mean the client bypassed the Service; link app config or socket/agent traces.

### 55.9. Why Does `tcpdump` Inside the Pod Not Show the VIP Even When the App Called the VIP?

BPF socket LB may rewrite the destination before packets traverse veth; a proxy/sidecar can also open a new connection. Inspect app peer/socket traces, agent Service maps, Pod veth packets, and sidecar configs to avoid false negatives.

### 55.10. Some Pods Reach the VIP While Others Fail; What Do You Prioritize?

Record **source nodes**, NetworkPolicy source identities, `internalTrafficPolicy`/`externalTrafficPolicy`, backend locality, CNI agent versions, per-node programmed state, IP families, and DNS/proxy differences. "Same namespace" does not mean same network path.

### 55.11. Should You Use `kubectl debug node` to Check?

`kubectl debug` **creates ephemeral Pods/containers** and can grant host access depending on invocation—it is not strictly read-only. Use it only with owner/cluster policy approval, vetted images, and explicit scope/cleanup/retention. In this lesson, prefer existing authorized tools and read-only telemetry.

### 55.12. Why Can NetworkPolicy Still Drop Traffic When the Service Map Is Right?

Service translation selects the destination/backend; policy can evaluate source/destination identities at another hook, including post-DNAT. Valid node agent maps do not guarantee policy allows the flow. Check CNI verdicts, policy selectors, packet arrivals, and backend app logs.

### 55.13. Should You Reset Conntrack or BPF Maps When a Service Times Out?

**No** as a routine diagnostic step. That state may carry thousands of active TCP/UDP connections; wiping it can widen an outage and erase evidence. Identify stale state via flow tuples, timestamps, and map IDs, then coordinate a fix/rollback plan with the owner.

### 55.14. Can You Determine iptables vs. eBPF Solely from `tcpdump` Packet Counts?

No. Captures at different hooks see post-translation targets, duplicate views, offloading, capture drops, and DSR reply bypasses. Quantify using **unique flows/sequences, programmed agent state, and exact hook vantages**.

### 55.15. When Should You Request Additional Permissions?

When current evidence stops at Service API/agent ConfigMaps while the remaining question is "which kernel program picked the backend?" Request **narrow read-only access** to node agent/kernel Service maps/counters/logs or ask the owner to run the read commands; never escalate RBAC, `CAP_SYS_ADMIN`, or deploy privileged debug workloads yourself.

## 56. Service Forwarding Incident Report Template

```text
Incident ID / timestamp UTC / timezone / reporter role:
Cluster context, Kubernetes version/distribution if known:
Namespace/Service, API resourceVersion, Service type:
VIP(s), protocol, Service port, targetPort, NodePort/LB IP if any:
Selector, all EndpointSlices, addressType, nodeName:
Endpoint ready/serving/terminating and eligible set:
internalTrafficPolicy/externalTrafficPolicy/sessionAffinity:
Source Pod/host/external client, source node, IP family, network namespace:
Destination DNS name, answer, actual VIP/peer, proxy/sidecar:
Test scope, max requests, timeout, read-only approval, app request ID:
Node receiving traffic (source node or LB target):
Runtime owner: kube-proxy mode OR CNI replacement agent:
Agent version/config/logs and current sync health:
Kernel state: iptables/IPVS/nft/BPF frontend/backend entries (node-specific):
Relevant hook priorities/attach points/namespace:
IP route/CNI overlay/NetworkPolicy/host firewall:
Conntrack or BPF CT mapping and state, if needed:
New vs existing connection, original and translated tuples:
Capture points, filters, timestamps/clock offset, capture drops:
Frontend packet, selected backend, backend ingress/egress:
Return path: reverse NAT/DSR/overlay, client reply received?:
TCP connect/TLS/HTTP/gRPC status, logs and trace IDs:
Config/EndpointSlice/agent state comparison by time:
Claim level (A declared / B runtime / C programmed / D flow-verified):
Last point packet was observed, next point it was not:
Evidence limitations, alternate hypotheses and missing access:
Responsible owner, allowed intervention, risk and rollback plan:
Post-change verification by node, IP family, protocol and Service path:
```

### 56.1. Bounded and Confidence-Tagged Conclusion Example

> "In run `K8S-SVC-TEST-001`, client Pod `web-0` on `worker-a` called `10.96.4.25:8080/TCP` over a new connection. Service spec and both EndpointSlices show ready endpoints `10.244.8.17:8080` and `10.244.9.21:8080`. The agent on `worker-a` declares and runs `kube-proxy` replacement; the node's BPF Service map holds the frontend VIP/port and two backend entries, with socket hooks confirmed attached. Packet capture on the source veth sees SYN to `10.244.8.17` (selected backend), backend `worker-b` receives SYN, and HTTP response 200 carries the matching request ID. Thus we have Level D evidence that **this flow was handled by the BPF agent's Service LB prior to veth**, even though iptables VIP counters stayed at zero. Conclusion applies only to the measured source node, IP family, and new connection; NodePort, IPv6, and other nodepools remain unverified."

### 56.2. Inadequate Conclusion Example

> "`kubectl get pods kube-proxy` shows nothing, so Services are broken. Redeploy `kube-proxy` or run `iptables -F` to fix it."

Wrong because it failed to check design/replacement mode, failed to inspect programmed state, tested zero requests, and proposed hazardous edits that can break the dataplane or host firewalls.

### 56.3. Handing Off to the Right Owner

- **Service/EndpointSlice mismatch:** workload controller or platform API owner.
- **Agent runtime/programming lag:** `kube-proxy`/CNI dataplane owner.
- **CNI Pod route/overlay:** CNI/network infrastructure owner.
- **NetworkPolicy/policy identity:** security/CNI policy owner.
- **NodePort/LoadBalancer health/target:** ingress/cloud LB owner.
- **DNS discovery:** DNS/platform owner.
- **TLS/HTTP/gRPC/DB:** edge/ingress/application owner.

A strong report states **the evidence gathered** and specific technical questions for the owner, rather than sending "network is unstable" to every team. **Lesson status WRITTEN** only means the Markdown/YAML file has been authored—not that it has passed academic QA or been published to a learning environment.

## 57. Completion Checklist

An investigation into "**Does the Service forward via `kube-proxy` or an alternative dataplane?**" meets quality standards when:

1. **Locked target and flow:** cluster/namespace/Service, source Pod/node, destination VIP:port, protocol, IP family, timestamp, type, and exact error.
2. **Read Service desired state** and **all EndpointSlices**: ports/`targetPort`s, labels/selectors, conditions, `addressType`, nodes/zones, and traffic policies.
3. **Did not assume from a single `kube-proxy` Pod**: verified daemon/runtime mode and node-level CNI replacement config, distribution/version, and agent health.
4. **Picked the right dataplane tool:** iptables chains, IPVS virtual services, native nftables tables/maps, or BPF attachments/Service maps; never confused `iptables-nft` with native `nft` proxier.
5. **Separated intended/runtime/programmed/flow-verified** and recorded Level A/B/C/D plus unverified items.
6. **Matched node and hook:** Pod origin differs from host origin; BPF socket LB can rewrite VIP before veth; external LB/NodePort uses a different path than ClusterIP.
7. **Matched family and Service type:** dual-stack IPv4/IPv6, headless, ExternalName, Local policies, session affinity, NodePort, LoadBalancer, and DSR.
8. **Contrasted VIP vs. direct PodIP** with identical source/port/protocol/time to separate Service selection from CNI routing/backends, noting source-policy differences.
9. **Captured flows under control**: source/translated tuples, selected endpoint, backend SYN/UDP, return packets, conntrack/CT state, and capture drops/offload/clock offsets.
10. **Did not equate kernel counters with a single request**: avoided stale rules/maps, resets, aggregate hits, connection reuse, or capturing at the wrong hook.
11. **Checked competing layers**: DNS, NetworkPolicy, CNI overlay/PMTU, firewalls, conntrack, TLS certificate/SNI, HTTP/gRPC status, and backend dependencies.
12. **Ran safe probes only**: single bounded/read-only GET, read-only API/counters, authorized capture with snaplen/time/packet budgets; never stressed production.
13. **Preserved state and boundaries**: never flushed rules/CT/BPF maps, restarted `kube-proxy`/CNI arbitrarily, edited Local policies, or spawned privileged debug Pods by guesswork.
14. **Reproducible report**: timestamps, source node, Service/EndpointSlice revisions, agent mode, matching frontends/backends, hook/capture vantages, and last-seen boundary.
15. **Verified post-approved-fix**: old and new sources/destinations/modes/families, request outcomes, backend selection, error rates, security policies, and rollback.

**Key takeaway:** the name `kube-proxy`, the presence of chain `KUBE-SERVICES`, or a single eBPF map **is never the final answer**. The valuable answer is: *on a specific node, IP family, and timestamp, which mechanism translated Service VIP:port to which backend, backed by what runtime/kernel/packet evidence, and did the response return to the client?* **Identify the real dataplane first**, then bound packets sequentially from DNS → Service selection → Pod networking → TCP/TLS → HTTP/gRPC; that is how you troubleshoot Kubernetes incidents without changing configuration by guesswork.
