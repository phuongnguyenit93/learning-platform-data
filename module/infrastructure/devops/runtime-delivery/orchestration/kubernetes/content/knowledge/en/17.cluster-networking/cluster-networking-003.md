# Distinguishing a Pod's Network Namespace from Node Networking

## 1. One `localhost` Address, Many Different Network Spaces

Suppose an HTTP container is running in Pod `catalog-abc` on node `worker-1`. You enter the container with `kubectl exec`, call `http://127.0.0.1:8080`, and receive a response. Yet when you log into node `worker-1` itself and call `http://127.0.0.1:8080`, the connection fails. Meanwhile, a sidecar container in the **same Pod** can access that address.

These results are not contradictory. On Linux, a **network namespace (netns)** separates the network address space of a group of processes from processes in other namespaces. Kubernetes typically creates **a dedicated network namespace for each Pod**. All regular application containers in the Pod share that netns, whereas **the Pod's netns is distinct from the node's network netns**.

Understanding this boundary answers key operational questions:

- Why can two containers in the **same Pod** talk over `localhost`, while two Pods on the **same node** normally cannot?
- Why does a Pod have a **Pod IP**, a node have a **Node IP**, and a Service have a **ClusterIP**?
- Why can an application that binds only to `127.0.0.1` run inside a container yet be unreachable via a Service?
- Why does `hostNetwork: true` alter port usage, IP addresses, and access to services on the host?
- When Pods on different nodes cannot reach each other, at which layer should you inspect netns, CNI, routes, Service, DNS, or NetworkPolicy?

This lesson belongs to the **Cluster Networking** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It forms the foundation for deploying, updating, monitoring, and troubleshooting Kubernetes workloads from Pods, Deployments, and Services to networking, RBAC, and scheduling, following **desired state and safe operations** principles.

After this lesson, you can:

1. Distinguish network interfaces, IPs, loopback, routes, sockets, and ports inside a Pod netns from the node's network space.
2. Explain why containers in a single Pod share a netns while separate Pods normally have separate netns.
3. Describe the role of CNI and packet paths between Pod–Pod, Pod–Service, and Pod–external.
4. Distinguish `hostNetwork`, `hostPort`, `NodePort`, and `kubectl port-forward`.
5. Use safe `kubectl` commands to prove the difference between `127.0.0.1` and Pod IP, and diagnose common networking errors.

## 2. What Does a Linux Network Namespace Actually Isolate?

A **network namespace** provides an isolated logical network space for processes. Components typically separated per netns include:

| Component | Inside a Regular Pod's Netns | Inside the Node's Netns |
| --- | --- | --- |
| Network interfaces | Usually `lo` and an interface like `eth0`; additional interfaces may exist depending on CNI | Physical/virtual host interfaces, bridges/veths, tunnels, or CNI-managed interfaces |
| IP addresses | Pod IP assigned to the Pod interface | Node IP and addresses of host interfaces |
| Loopback `127.0.0.1` / `::1` | Refers only to **that specific Pod's netns** | Refers only to **the host's netns** |
| Routing table | Pod internal routes, default route via CNI infrastructure | Routes to node network, Pod CIDR, gateway, and external networks per CNI |
| Sockets and listening ports | Containers in the **same Pod** share/compete for the address/protocol/port tuple | Host processes and `hostNetwork` Pods share the host port space |
| Some netfilter rules, network sysctls | Can be isolated per netns where supported by kernel/cluster | Node has its own packet processing and is affected by CNI/dataplane |

A netns **does not mean having a separate kernel**. Pods and nodes still share the node's Linux kernel, physical network bandwidth/devices, packet processing capacity, and many system resource limits. NetworkPolicy, container `securityContext`, cgroups, and RBAC are separate mechanisms and do not arise automatically just because a Pod has its own netns.

### 2.1. Loopback Is Local to a Namespace, Not a Physical Machine

Imagine:

```text
NODE worker-1                     Host network namespace
  lo: 127.0.0.1                   (host process A listening on :8080)
  node IP: 192.0.2.10              (illustrative address)
  |
  +-- POD api-0                    Pod network namespace X
  |     lo: 127.0.0.1             (container web listening on :8080)
  |     eth0: 10.244.1.5
  |     web + sidecar share X
  |
  +-- POD api-1                    Pod network namespace Y
        lo: 127.0.0.1             (not api-0's loopback)
        eth0: 10.244.1.6
```

The same string `127.0.0.1` in three namespaces can reach **three different processes listening on port 8080**, or a namespace with nothing listening at all. From container `api-1`, calling `127.0.0.1:8080` does **not** forward requests to `api-0`, even when both Pods are on the same node.

IP addresses in the diagram are illustrative only and **do not represent configurations for every cluster**. Kubernetes can use IPv4, IPv6, or dual-stack; exact interfaces/routes depend on the network plugin.

### 2.2. "Same Pod" Shares Networking, Not Everything by Default

Regular containers in the **same Pod**:

- Share the same **Pod IP**, TCP/UDP port space, loopback, and routes.
- Can talk over `127.0.0.1` if the target process listens on loopback or all interfaces.
- Cannot simultaneously bind the same **IP address + protocol + port** combination normally. Two containers both attempting to listen on `0.0.0.0:8080/TCP` will conflict.

However, those containers **do not share the same filesystem by default**, nor do they share the PID namespace unless configured with options like `shareProcessNamespace`. Mounting a shared volume is a different mechanism from sharing a netns.

Example of a sidecar sending requests to a main container:

```text
Pod web-stack
  container nginx: listen 127.0.0.1:8080
  container proxy: connect 127.0.0.1:8080

=> Succeeds because both containers share the same network namespace.
```

However, if you create **two independent Pods** with one container each, `localhost` inside the client Pod is **not** the server Pod. In that case, you must use the **Pod IP**, Service name, or another routable endpoint.

## 3. Who Creates the Netns and Pod IP? The Role of Kubelet and CNI

In common Linux Kubernetes deployments, kubelet works with the container runtime via CRI to create the **Pod sandbox**. The runtime sets up the required Pod environment; a small infrastructure container often called the **pause container** may hold the network namespace open for the Pod's lifetime. This is a **common implementation**, not a requirement that every runtime expose a visible `pause` process.

When configuring sandbox networking, the runtime/kubelet interacts with the cluster networking mechanism, typically via the **Container Network Interface (CNI)** and related plugins. CNI is responsible for attaching interfaces, allocating/configuring IPs and routes, and establishing connectivity so the Pod joins the cluster network.

```mermaid
flowchart LR
    API["API: Pod created"] --> S["Scheduler selects node"]
    S --> K["Kubelet on node"]
    K --> CRI["Runtime: creates Pod sandbox/netns"]
    CRI --> CNI["CNI: interface/IP/route/connectivity"]
    CNI --> N["Pod netns: lo + eth0 + Pod IP"]
    N --> C1["Container web"]
    N --> C2["Container sidecar"]
```

### 3.1. Veth and Packet Paths

A common Linux pattern uses a **virtual Ethernet (veth) pair**:

```text
Pod network namespace                           Node network namespace
┌───────────────────────┐                        ┌────────────────────────────┐
│ lo 127.0.0.1          │                        │ host NIC / bridge / routes │
│ eth0 10.244.1.5       │                        │ veth peer                  │
│   │                   │                        │   │                        │
└───┼───────────────────┘                        └───┼────────────────────────┘
    └───────────── veth pair ────────────────────────┘
                           ↓
                    CNI dataplane
                   route/bridge/overlay/eBPF
```

One end of the veth sits in the Pod netns, and the other sits in the host netns or related infrastructure. Packets from the Pod's `eth0` cross this link and enter the network plugin's routing/forwarding mechanism.

**This is only a common architecture**, not a mandatory diagram for every CNI. Plugins may use bridges, overlay encapsulation, direct routing, eBPF, virtual devices, or cloud-native mechanisms. Therefore:

- Do not assume every Pod has default gateway `10.244.1.1`.
- Do not assume the host must have interfaces named `cni0`, `flannel.1`, or `vxlan.calico`.
- Do not edit production node iptables/nftables, routes, or CNI interfaces just to run a lab.
- Whether Pods are on the same node or different nodes affects packet paths, but it **does not change** the per-netns `localhost` rule.

### 3.2. Node IP and Pod IP Have Different Roles

| Address | Belongs To | Used For | Permanent Forever? |
| --- | --- | --- | --- |
| **Node IP** | Node interface, such as InternalIP/ExternalIP | Kubelet, routing, node access, NodePort or `hostNetwork` per config | Can change when nodes/cloud instances/networks are replaced |
| **Pod IP** | Regular Pod's network namespace | Direct communication between Pods and network endpoints | Usually changes when a Pod is replaced; should not be hard-coded |
| **ClusterIP** | Logical Service address | Clients calling a stable Service to reach Ready backend Pods | Stable for the Service's lifetime unless recreated or specially reconfigured |
| **Loopback IP** | A specific netns | Communication within that namespace itself | Same string `127.0.0.1`, but **does not point to the same place** across netns |

Pods managed by a Deployment can be replaced during rollouts/scheduling, receiving new UIDs and Pod IPs; a Service keeps a suitable DNS name/VIP for clients. A Pod managed by a StatefulSet has a stable ordinal name, yet its **Pod IP is not guaranteed to remain constant either**.

## 4. Network Paths: Same Pod, Different Pod, Cross-Node, and Service

### 4.1. Container A → Container B in the Same Pod

If container B binds `127.0.0.1:8080`, container A in the same Pod can call:

```bash
wget -q -O - http://127.0.0.1:8080/
```

The request does not need a Service to find container B. Both share the loopback namespace. This is useful for proxy sidecars, log forwarders, local agents, or tightly coupled multi-container apps.

### 4.2. Pod A → Pod B by Pod IP

Pod A cannot use `127.0.0.1` to reach Pod B. It needs a routable address for Pod B, e.g., `http://10.244.2.7:8080`. For the connection to succeed:

1. Application B must **listen on the Pod IP or `0.0.0.0`** (not just loopback) on the right port.
2. CNI must provide a path to Pod B (same-node or cross-node).
3. NetworkPolicy, firewalls, security policies, and routing must allow the traffic.
4. Pod B/its container must actually be running and serving on that port.

The Kubernetes Pod networking model aims for Pods to communicate via Pod IPs without manually creating port mappings for every Pod pair; details of encapsulation, external boundary NAT, and filtering policies depend on the environment. **Having a Pod IP does not mean every packet is permitted past NetworkPolicy.**

### 4.3. Pod A → Service → Pod B

A `ClusterIP` Service creates a stable virtual address/DNS name and selects backends by selector, EndpointSlice, and readiness state:

```text
Pod client
   |
   | DNS: web.netns-lab.svc.cluster.local
   v
Service ClusterIP : 8081
   |
   | cluster dataplane (kube-proxy or alternative)
   v
EndpointSlice -> Ready web Pod, Pod IP : 8081
   |
   v
HTTP server inside Pod netns
```

A Service **does not turn the client's localhost** into the server's localhost. It steers traffic to a Pod endpoint through cluster infrastructure. With some eBPF solutions, Service processing can replace part or all of `kube-proxy`; do not assume every cluster uses iptables.

If a Service exists yet lacks Ready endpoints or has a wrong `targetPort`, requests will still fail. Therefore, when debugging, separate **DNS → Service → EndpointSlice → Pod IP/port → listening process**.

### 4.4. Pod → Outside the Cluster

A Pod can reach an external address via its default route and CNI dataplane. At the egress boundary, the cluster/cloud may apply **SNAT/masquerade**, a NAT gateway, an egress gateway, or another mechanism. External servers may see the **Node IP or egress IP** instead of the Pod IP, depending on architecture.

Do not infer that because an outbound request to the Internet succeeds, that Pod IP can be called directly from external devices. **Inbound** traffic requires routing, firewalls, and proper service exposure, typically through Ingress/Gateway/LoadBalancer/NodePort rather than direct Pod IP.

## 5. Bind Address and Port: Distinguishing `127.0.0.1`, `0.0.0.0`, and Pod IP

An HTTP application can bind to several addresses:

| Server Bind | Other Container in Same Pod Calls `127.0.0.1:8080` | Other Pod Calls `POD_IP:8080` | Node Calls `127.0.0.1:8080` |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Usually **works** | **Fails** via standard Pod IP path | **Fails** for separate Pod netns |
| `0.0.0.0:8080` | Usually **works** | Works if CNI/policy/routing allow | **Fails** because host loopback is in a different netns |
| `POD_IP:8080` | Does not necessarily work via `127.0.0.1` | Works if routed/allowed | Does not go via host loopback |

These outcomes reflect a **Linux Pod with its own network namespace**, a running application, and the corresponding port. `0.0.0.0` is the wildcard address **binding all IPv4 interfaces in the current netns**, not "listening on every node in the cluster." For IPv6, the corresponding wildcard is `::`, and dual-stack behavior depends on socket/runtime settings.

### 5.1. Why Do Readiness Probes Sometimes Fail?

For default `httpGet`/`tcpSocket` probes, kubelet typically connects to the **Pod IP and configured port**, rather than entering the container to use Pod loopback like an `exec` command. Thus, if a server only listens on `127.0.0.1:8080` inside the Pod netns, it may answer `kubectl exec` calling localhost while **failing to answer probes sent to `PodIP:8080`**.

Example of a suitable readiness probe when the server listens on all IPv4 interfaces:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
```

This YAML only illustrates the probe; `/ready` must actually exist and reflect the application's ability to serve. If you need to check a service **used only internally inside the Pod over loopback**, consider an appropriate `exec` probe instead of trying to trick `httpGet.host` with `127.0.0.1`; the `host` field in a probe is evaluated from kubelet's perspective, not automatically inside the Pod netns.

### 5.2. Port Collision Inside a Pod

Suppose two containers in the same Pod both run servers configured to listen on `0.0.0.0:8080`. Because they **share a netns**, the second bind normally fails with an error like `address already in use`. Meanwhile, two separate Pods on the same node can both listen on `0.0.0.0:8080` **inside their respective netns**, provided neither uses `hostNetwork`/`hostPort` or other conflicting node bindings.

The `containerPort` field in a Pod template mainly supplies port metadata for other configurations to reference; **declaring `containerPort: 8080` does not force the app to listen on that port** and does not expose it outside the cluster.

## 6. `hostNetwork: true`: When a Pod Uses Node Networking

Normally Pods have separate netns. When configured with:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: host-network-example
  namespace: demo
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

A `hostNetwork: true` Pod on Linux **uses the node's network namespace** instead of an isolated Pod netns. This is an **illustrative manifest for reading only**, not to be applied in the lab: it lacks full resource limits/security configurations per cluster policy and may be rejected by Pod Security Admission.

### 6.1. Key Consequences of `hostNetwork`

- The Pod typically displays an IP matching the **Node IP** rather than a separate Pod IP; check `kubectl get pods -o wide` and the actual node.
- `127.0.0.1` for processes in the Pod is now the **node's loopback**. A server in the Pod binding a port on the host namespace can collide with node daemons or other `hostNetwork` Pods.
- The Pod can access services listening on the host loopback if other process/network policies allow. This is a significant attack surface to evaluate.
- It does not automatically share the **PID namespace** or host filesystem just because `hostNetwork` is enabled; `hostPID`, `hostPath`, and other privileges are separate settings.
- For cluster DNS, `dnsPolicy: ClusterFirstWithHostNet` is typically considered so the `hostNetwork` Pod still resolves Kubernetes service DNS as intended; verify the actual plugin, DNS config, and policies.
- NetworkPolicies for `hostNetwork` Pods may be handled **differently from regular Pods** by the CNI; do not treat Pod policies as a guarantee of host traffic isolation.

**Risk:** `hostNetwork` weakens the network isolation boundary between Pod and node. Use it only for components that genuinely need node network access, such as certain CNI/monitoring agents, after reviewing Pod Security Admission, RBAC, `securityContext`, host access, and rollout procedures. Never turn on `hostNetwork` just to "fix a Service connection error" without understanding the root cause.

### 6.2. Is `hostPort` the Same as `hostNetwork`?

**No.** On a Pod with its own network namespace, `hostPort` can ask the CNI/dataplane to forward traffic from a node port to a container port **without putting the container into the host netns**. Example container snippet:

```yaml
ports:
  - containerPort: 8080
    hostPort: 18080
    protocol: TCP
```

This means opening a path to the container port via the corresponding node port if the environment supports it and scheduling permits. Using `hostPort` can cause **port contention on the same node** and restrict placement. It does not turn `127.0.0.1` inside the Pod into the node's loopback.

### 6.3. `NodePort` Is a Service Feature, Not a Pod Feature

A `type: NodePort` Service exposes a port on nodes to forward traffic to the Service's backends. This is a different resource/mechanism from `hostPort` and `hostNetwork`:

| Mechanism | Where Configured? | Changes the Pod's Netns? | When to Consider? |
| --- | --- | --- | --- |
| Default Pod networking | `spec.hostNetwork` not enabled | Pod has its own netns | Most applications running in the cluster |
| `hostNetwork: true` | Pod spec | **Yes**: uses host networking | Agents that must operate on host networking, security reviewed |
| `hostPort` | Container port in Pod spec | **No** | A Pod needing direct node port mapping for a specific requirement |
| `NodePort` Service | Service spec | **No** | Exposing a Service on node ports within an appropriate architecture |
| `kubectl port-forward` | CLI command creating temporary tunnel | **No** | Temporary debugging/access from an operator machine, RBAC controlled |

`kubectl port-forward` via API/kubelet can reach a port inside a Pod without proving that **Pod IP → Pod IP**, **Service → endpoint**, or external cluster access paths work. This is why `port-forward` should not be used as the sole network test.

## 7. Security Boundaries: Netns Differs from NetworkPolicy and Host Privileges

**A network namespace separates network stacks**, but it does not enforce a list of "who may connect to whom." On a cluster with a routing CNI, Pods can communicate with other Pods by default unless blocked by NetworkPolicy or firewalls.

### 7.1. What Does NetworkPolicy Do?

NetworkPolicy uses selectors to describe allowed ingress/egress flows for selected Pods. For example, a policy restricting web Pods to accept HTTP only from approved namespaces/clients can reduce exposure, yet it **requires a CNI supporting NetworkPolicy enforcement**. If the cluster lacks policy enforcement, creating a NetworkPolicy object **is not enough** to block traffic.

When a Pod is isolated by policy, traffic over Pod IP or Service can be blocked even though routes are valid. Thus, a timeout error is not necessarily caused by netns or CNI failing to assign an IP.

NetworkPolicy does not replace:

- RBAC granting permissions to read/modify the Kubernetes API.
- Pod Security Admission/`securityContext` restricting privileged mode, host namespaces, and host mounts.
- Firewalls/node protections, especially for `hostNetwork` Pods or host traffic paths.
- TLS, service authentication, secret encryption, and data authorization.

### 7.2. Caution with Node Debugging Privileges

Tools like `nsenter`, `tcpdump`, `iptables`, `nft`, and `ip netns` on nodes help specialists inspect the dataplane, but they may require root/`CAP_NET_ADMIN` or broad host privileges. **Do not run commands altering node routes, netfilter, interfaces, or network namespaces in production** for demonstration. The lab below uses only `kubectl get`, `kubectl exec` in test Pods, `wget`, and `ip` in **read-only** mode; it requires neither privileged Pods nor SSH into nodes.

## 8. Lab: Proving Shared Loopback Within a Pod While Isolated from Other Pods and Nodes

### 8.1. Objectives and Constraints

The lab creates:

1. **ConfigMap** holding a simple HTML page with no credentials.
2. **Pod `shared-netns`** with two containers: `web` running two HTTP listeners and `peer` used to call localhost.
3. **Pod `other-netns`** acting as an independent client with a different network namespace.
4. **Service `netns-web`** pointing to the HTTP port accepting traffic on the Pod IP.

Container `web` runs simultaneously:

- HTTP on **`127.0.0.1:8080`**: only processes in **Pod `shared-netns`'s netns** can access it via localhost.
- HTTP on **`0.0.0.0:8081`**: listens on all IPv4 interfaces of the Pod; other Pods can call it via **Pod IP** or Service.

Expected results distinguish **loopback-only listeners**, **Pod IP listeners**, **Service frontends**, and **node network namespaces**. The lab does not enable `hostNetwork`, `hostPort`, `privileged`, mount `hostPath`, or modify node routes/CNI.

**Run only on kind/minikube or a test cluster you are permitted to operate on**. `LAB_CONTEXT` is a placeholder to replace after verifying the context. Do not apply to production or namespaces containing other people's workloads.

### 8.2. Verify the Environment

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace pod-netns-lab
```

If the namespace does not exist yet, `NotFound` is normal. If `pod-netns-lab` is already in use, pick your own namespace, update manifests/commands consistently, and do not overwrite existing resources. A Linux cluster with CNI, CoreDNS, and permissions to create Namespaces, ConfigMaps, Pods, Services plus `get/list`, `pods/log`/`pods/exec` is required.

### 8.3. Complete Manifest for Two Pod Network Namespaces

Save the following as `pod-netns-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-netns-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: netns-page
  namespace: pod-netns-lab
data:
  index.html: |
    response-from-shared-netns
---
apiVersion: v1
kind: Pod
metadata:
  name: shared-netns
  namespace: pod-netns-lab
  labels:
    app: netns-web
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          httpd -p 127.0.0.1:8080 -h /site
          exec httpd -f -p 0.0.0.0:8081 -h /site
      ports:
        - name: http-podip
          containerPort: 8081
          protocol: TCP
      volumeMounts:
        - name: page
          mountPath: /site
          readOnly: true
      readinessProbe:
        tcpSocket:
          port: http-podip
        periodSeconds: 3
        timeoutSeconds: 2
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
    - name: peer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: page
      configMap:
        name: netns-page
---
apiVersion: v1
kind: Pod
metadata:
  name: other-netns
  namespace: pod-netns-lab
  labels:
    app: netns-client
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: netns-web
  namespace: pod-netns-lab
spec:
  type: ClusterIP
  selector:
    app: netns-web
  ports:
    - name: http
      port: 8081
      targetPort: http-podip
      protocol: TCP
```

**Key points explained:**

- Both `web` and `peer` containers in `shared-netns` **share the same netns and Pod IP**, needing no shared volume mount for `peer` to call `web` over HTTP.
- `httpd -p 127.0.0.1:8080` starts a listener on the **Pod's** loopback. `httpd -p 0.0.0.0:8081` starts a listener on all IPv4 interfaces of the **same Pod**.
- ConfigMap `netns-page` contains only non-secret return content. Neither container has API permissions, runs as root, or needs host networking.
- The readiness probe checks **port 8081** from kubelet via the Pod IP; it does not check loopback port `8080`.
- Service `netns-web` exposes only port **8081** and selects Pod `shared-netns` via label `app: netns-web`. It does not expose loopback port 8080.
- Pod `other-netns` has a separate netns, even if the scheduler happens to place it on the same node as `shared-netns`.

BusyBox `httpd` in the sample image supports `-p [IP:]PORT`; the first command runs a background listener by default, and the second uses `-f` to run in the foreground. If your image/runtime behaves differently, check `web` container logs and Events before evaluating networking results.

### 8.4. Apply Manifest and Wait for Pods Ready

```bash
kubectl --context LAB_CONTEXT apply -f pod-netns-demo.yaml
kubectl --context LAB_CONTEXT -n pod-netns-lab wait --for=condition=Ready pod/shared-netns --timeout=120s
kubectl --context LAB_CONTEXT -n pod-netns-lab wait --for=condition=Ready pod/other-netns --timeout=120s
kubectl --context LAB_CONTEXT -n pod-netns-lab get pods,services -o wide
kubectl --context LAB_CONTEXT -n pod-netns-lab get endpointslices -l kubernetes.io/service-name=netns-web
```

Expected: both Pods Ready, each with an observable `POD IP` and `NODE`. If both land on the same node, that does **not** mean they share a network namespace. If a Pod is not Ready, use:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab describe pod shared-netns
kubectl --context LAB_CONTEXT -n pod-netns-lab logs pod/shared-netns -c web --tail=80
kubectl --context LAB_CONTEXT -n pod-netns-lab get events --sort-by=.metadata.creationTimestamp
```

Do not turn on `hostNetwork` or `privileged` if the lab hits image/CNI/scheduling errors.

### 8.5. Observe IPs, Loopback, and Routes Inside Pods

Inspect IP and route tables from the `peer` container:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/shared-netns -c peer -- ip addr
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/shared-netns -c peer -- ip route
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- ip addr
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- ip route
```

BusyBox `ip` supports basic read commands on many images; if an image lacks syntax support or the binary, use `cat /proc/net/route`/`ifconfig` if available rather than installing tools with host privileges. Cross-check the Pod IP values with:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab get pod shared-netns -o jsonpath='{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT -n pod-netns-lab get pod other-netns -o jsonpath='{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT get nodes -o wide
```

Expected: each Pod has `lo` and a CNI-configured network interface with its own Pod IP under the default network model. Nodes have Node IPs with a different role. **There is no single mandatory default gateway, Pod CIDR, interface name, or route pattern** across all clusters.

### 8.6. Test 1 — Same Pod Can Call Its Own Loopback

`peer` and `web` are in Pod `shared-netns`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/shared-netns -c peer -- wget -q -T 3 -O - http://127.0.0.1:8080/
```

Expected output:

```text
response-from-shared-netns
```

**Explanation:** `peer` runs no HTTP server; it calls the `web` container's listener via the **same Pod network namespace**. This directly tests the container–netns relationship without Service or DNS.

### 8.7. Test 2 — Another Pod's `localhost` Is Not Pod `shared-netns`

Inside Pod `other-netns`, call the **exact same address string**:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -T 3 -O - http://127.0.0.1:8080/
```

**Expected: connection fails** (typically `connection refused`) because `other-netns` has its own loopback and no server running on that port. A non-zero exit code from this command is the **correct test outcome**. Do not remove NetworkPolicies or touch CNI trying to "fix" this localhost failure.

### 8.8. Test 3 — Another Pod Can Call the Listener on Pod IP

Retrieve the **actual Pod IP** of `shared-netns`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab get pod shared-netns -o wide
```

Replace `WEB_POD_IP` in the next command with the `IP` column value of Pod `shared-netns`; **do not use the Node IP**:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -q -T 3 -O - http://WEB_POD_IP:8081/
```

Expect `response-from-shared-netns`. The app listens on `0.0.0.0:8081`, so traffic sent to the Pod IP and port 8081 can enter. If the Pods were placed on different nodes by the scheduler, this same test also traverses the cross-node CNI path. If on the same node, it still proves **two separate netns can communicate via Pod IP**, without sharing loopback.

Run a control test against **loopback port 8080 via Pod IP**:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -T 3 -O - http://WEB_POD_IP:8080/
```

Expect the connection to fail because the server on port 8080 binds only `127.0.0.1` inside `shared-netns`, not the Pod IP. This test separates **application bind address issues** from **CNI routing issues**: on the same Pod IP, port 8081 succeeds while port 8080 fails.

### 8.9. Test 4 — Service Works Without Changing Pod Netns

Call the Service from `other-netns`:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- wget -q -T 3 -O - http://netns-web:8081/
kubectl --context LAB_CONTEXT -n pod-netns-lab get service netns-web -o wide
kubectl --context LAB_CONTEXT -n pod-netns-lab get endpointslices -l kubernetes.io/service-name=netns-web -o yaml
```

Expect HTTP to return the same content as Pod IP port 8081. The name `netns-web` is resolved by namespace DNS to the Service, and the dataplane delivers the request to a Ready backend Pod.

**A Service does not create a new netns for Pods, does not change the client's `127.0.0.1`, and does not move in-Pod apps onto host networking.** If DNS or EndpointSlices do not match, debug layer by layer per section 9.

### 8.10. Lab Cleanup

Delete only if `pod-netns-lab` **was created solely by you and holds no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace pod-netns-lab
kubectl --context LAB_CONTEXT -n pod-netns-lab get pods,services,configmaps
kubectl --context LAB_CONTEXT delete namespace pod-netns-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/pod-netns-lab --timeout=120s
```

If using a shared namespace, delete only `shared-netns`, `other-netns`, Service `netns-web`, and ConfigMap `netns-page` **from this lab** after verifying ownership; do not delete the whole namespace. The lab touches no node network settings and creates no `hostPort`/`hostNetwork` or cloud LoadBalancers; no interface/iptables edits are needed for cleanup.

## 9. Runbook: Analyzing Networking Errors by Namespace Boundary

### 9.1. First Identify Which Connection Path Is Failing

**A. Container A → container B in the same Pod via `localhost`**

Check if container B is Running, listening on the right port/protocol and address, crashing, or hitting a port collision with container A. No Service or CNI changes are needed to fix an unstarted in-Pod server.

**B. Pod A → Pod B by Pod IP**

Check that the server binds `0.0.0.0`/Pod IP on the right port, Pod B is Ready/Running, and check CNI routes and NetworkPolicy. If the port runs only on loopback `127.0.0.1`, Pod IP connections will fail even when CNI works.

**C. Pod A → Service B**

Check DNS, Service selector and `port/targetPort`, EndpointSlice, readiness, and then backend Pod IP/port. If Pod IP works while Service does not, focus on Service/DNS/dataplane rather than concluding netns is wrong.

**D. Host → Pod or Pod → host**

Do not assume one side's `localhost` is the other's. Identify Node IP, Pod IP, host firewall, CNI routes, and policies. For `hostNetwork` Pods, behavior differs and `securityContext`/port conflicts must be checked separately.

**E. Pod → Internet**

Check Pod DNS, egress network policy, default route, SNAT/NAT gateway, proxy, firewall, and the external endpoint. Do not conclude the cluster internal network is broken just because Internet access is intentionally blocked.

### 9.2. Read-Only Commands to Identify Root Cause

In the lab namespace, these commands modify nothing:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n pod-netns-lab get pods -o wide
kubectl --context LAB_CONTEXT -n pod-netns-lab describe pod shared-netns
kubectl --context LAB_CONTEXT -n pod-netns-lab logs pod/shared-netns -c web --tail=100
kubectl --context LAB_CONTEXT -n pod-netns-lab get service netns-web -o yaml
kubectl --context LAB_CONTEXT -n pod-netns-lab get endpointslices -l kubernetes.io/service-name=netns-web -o yaml
kubectl --context LAB_CONTEXT -n pod-netns-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT get nodes -o wide
```

Additional commands when cluster permissions allow:

```bash
kubectl --context LAB_CONTEXT -n pod-netns-lab get networkpolicies
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- ip route
kubectl --context LAB_CONTEXT -n pod-netns-lab exec pod/other-netns -c client -- nslookup netns-web
```

`nslookup` requires a working DNS service and the binary inside the image. If DNS errors occur, check Service/CoreDNS, DNS egress policy, and `dnsPolicy`; do not conclude Pod IP routing is broken solely from a DNS failure.

### 9.3. Symptom Distinction Table

| Symptom | High Probability | Evidence to Check |
| --- | --- | --- |
| Same-Pod localhost works, other-Pod localhost fails | **Normal:** each Pod has its own loopback | Pod identity, `exec` command, and listener |
| `Pod IP:8080` fails while `localhost:8080` inside Pod works | App binds only `127.0.0.1` or policy/different port | Start command, socket listener, compare ports 8080/8081 |
| Two containers in the same Pod cannot both bind `0.0.0.0:8080` | Socket/port collision in the same netns | `address already in use` logs, declared ports, and processes |
| Pod A and Pod B on same node cannot see each other | Policy block, wrong bind, CNI/route, or server failure | Pod IPs, ports, NetworkPolicy, CNI events |
| Cross-node Pods cannot reach each other | CNI cross-node routing/overlay, node firewall/MTU, or policy | Compare same-node/cross-node, node routes, authorized plugin logs |
| Service DNS resolves yet HTTP fails | Empty EndpointSlice, wrong `targetPort`, readiness, or backend error | `get svc`, EndpointSlice, `describe pod` |
| Direct Pod IP succeeds, Service fails | Service/DNS/dataplane/selector/endpoint | ClusterIP, EndpointSlice, `kube-proxy`/eBPF/CNI |
| `kubectl port-forward` succeeds yet another Pod cannot call | Debug tunnel differs from real traffic path; server binds loopback | Test Pod IP/Service from a client Pod |
| Pod IP equals Node IP | Possibly `hostNetwork: true` or special architecture | `spec.hostNetwork`, Node/Pod IPs, and runtime |
| `hostNetwork` Pod occupies a host port | Shared network/port namespace with node | `hostNetwork` config, port/protocol, and listening process |
| Pod works via `hostPort` yet Service fails | `hostPort` maps independently, does not prove Service endpoints | Service selector/EndpointSlice and `hostPort` |
| Pod reaches Internet yet Internet cannot call Pod IP | No inbound route/public exposure, NAT/firewall | Ingress/egress architecture, NodePort/LoadBalancer |
| `Forbidden` on `kubectl exec` or `logs` | RBAC denies debug permission, not a network fault | `kubectl auth can-i` and RoleBindings |

### 9.4. Steps in Least-Risky Order

1. **Verify kubeconfig context, namespace, Pod/Service names, and environment**. Never try changing routes or network plugins before making sure you are investigating the right cluster.
2. **Verify the target:** which URL, address, protocol, port, and from **which network namespace** the request originates.
3. **Inspect Pod/Node IPs and server bind address**; check logs to see where the process is listening.
4. **Test locally inside the same Pod**, then **Pod IP from another Pod**, then **Service DNS/ClusterIP**; each step crosses one more network layer.
5. **Check EndpointSlice, readiness, NetworkPolicy, node placement, and CNI status** when traffic crossing a Pod boundary fails.
6. **Only with infrastructure evidence**, escalate to personnel authorized for node/CNI operations to inspect dataplane, `kube-proxy`/eBPF, firewalls, routes, MTU, and conntrack.
7. **Fix the desired-state source** (manifests/Helm/GitOps) and roll out cleanly; do not enable `hostNetwork`/`privileged` or alter Node sysctls to mask symptoms.
8. **Verify from the client's perspective** with real requests, health checks, error rates, and latency, not just Pod `Running` status.

## 10. Common Misconceptions

### 10.1. "Two Pods on one node share `localhost`"

False. Two regular Pods have **two separate netns**, even while sharing the physical host/kernel. Only containers in the same Pod share the Pod network namespace; `hostNetwork` Pods are a special configuration case.

### 10.2. "If a container specifies `containerPort`, the app definitely opens that port"

False. `containerPort` neither starts a server nor creates a node mapping. The app must bind the right port/address, and CNI/Service must provide an appropriate path.

### 10.3. "`0.0.0.0` means the server listens on every node"

False. `0.0.0.0` means **every IPv4 interface in the process's own netns**; for a Pod with a dedicated netns, that is not every node.

### 10.4. "Node IP is the Pod IP"

Generally false. Pod IPs are assigned for Pod networking; Node IPs belong to node interfaces. They can coincide in `hostNetwork` cases, but regular application design should not rely on that.

### 10.5. "A Service fixes an app that only binds localhost"

False. A Service forwards requests to `Pod IP/targetPort`; if the server listens only on loopback, requests sent to the Pod IP typically are not received. Fix the bind address or use an appropriate proxy architecture.

### 10.6. "CNI has only one bridge/veth type"

False. CNI/dataplanes have many implementations. The lab relies on Pod networking behavior, not specific interface/route/overlay names from a particular plugin.

### 10.7. "Using `hostNetwork` is the fastest way to fix connection failures"

Unsafe. It alters the host network boundary, risks port collisions, and increases security exposure. Investigate bind addresses, DNS, Services, Policies, or CNI first.

### 10.8. "Network namespaces guarantee one Pod cannot reach another"

False. A netns isolates the network stack; **connectivity policies** require NetworkPolicy/firewalls and actual CNI enforcement. Do not substitute netns for authentication/encryption.

### 10.9. "Successful `port-forward` proves CNI/Service works"

False. `port-forward` uses a debug tunnel distinct from normal traffic paths. Test Pod IP and Service from a separate client Pod to verify.

### 10.10. "Every node must have bridge `cni0` and Pod interface `eth0`"

Not guaranteed. `eth0` is common inside Pod netns, yet CNI implementations and host interfaces vary by environment. Read actual state instead of assuming default names.

## 11. Self-Check Questions

1. **Do two containers in the same Pod share `127.0.0.1`?** Yes, because they share the Pod's network namespace.
2. **Can two Pods on the same node both bind `0.0.0.0:8080`?** Usually yes, due to separate netns, unless `hostNetwork`/`hostPort` or other conflicting bindings are present.
3. **When a Pod without `hostNetwork` calls `127.0.0.1`, which address is it calling?** The loopback of its own Pod netns, not the host and not another Pod.
4. **Why does `wget localhost` succeed in a sidecar while Service HTTP fails?** The server may bind only `127.0.0.1`; the Service sends traffic to the Pod IP, not Pod loopback.
5. **Where do `Pod IP` and `Node IP` differ?** Pod IP belongs to the Pod interface and Node IP belongs to the node interface; routing roles and lifecycles differ.
6. **What is CNI's role?** Setting up Pod network connectivity and IPs/routes/interfaces per plugin so Pods participate in cluster networking.
7. **Must every CNI use veth + Linux bridge?** No; there are many other dataplanes/architectures.
8. **What does `hostNetwork: true` do to `localhost`?** The Pod uses the node's netns, tying loopback/ports to the host namespace; security/port conflicts must be reviewed.
9. **Does `hostPort` put a Pod in the node's netns?** No. It maps a port on the node to the Pod without enabling `hostNetwork`.
10. **Does `NodePort` belong to the Pod or the Service?** It belongs to the Service, and does not change the backend Pod's netns.
11. **Pod IP works yet calling the Service fails; what should you inspect?** DNS, Service selector, `port/targetPort`, EndpointSlice, readiness, and Service dataplane.
12. **Why is `port-forward` insufficient to confirm Pod–Pod networking?** Because it is a debug tunnel that bypasses normal routing/policy and the Service dataplane.
13. **Through which layer do Pods on two different nodes reach each other?** Inter-node CNI/dataplane infrastructure; depending on the plugin, this may use overlays, direct routing, or another mechanism.
14. **Do network namespaces automatically block all connections from other Pods?** No; NetworkPolicy/firewalls with enforcement, plus application-layer authentication, are required.
15. **What must you do before using `nsenter` or editing iptables on a production node?** Verify risks, permissions, and runbooks; prefer non-invasive checks via the Kubernetes API/Pods first.

### Key Takeaways

- **Regular Pods have their own network namespaces; all containers in the same Pod share that namespace.**
- **Nodes have their own host network namespace** with node interfaces/IPs/ports/routes. The same string `127.0.0.1` does not mean the same target across different netns.
- **Binding `127.0.0.1` serves only loopback within the netns; binding `0.0.0.0` opens on all IPv4 interfaces in that netns.**
- **Pod IP, Node IP, and Service ClusterIP serve different roles**; Services forward requests to backend Pods rather than creating a shared loopback.
- **CNI provides Pod network paths**, while NetworkPolicy and security permissions are additional layers.
- **`hostNetwork` differs from `hostPort`, `NodePort`, and `port-forward`**; enabling `hostNetwork` alters the node's attack surface and is not a default debugging method.
- **When connection errors occur, identify the exact originating namespace and failing network layer** before editing manifests or touching the host.

Mastering the boundary between a Pod's network namespace and node networking helps you avoid common design mistakes such as misbinding localhost, mistaking a Pod IP for a Node IP, or turning on `hostNetwork` to bypass CNI issues. On Kubernetes, inspect the exact **addresses, namespaces, ports, routes, and readiness conditions** of your workloads, then remediate safely from the desired-state source.
