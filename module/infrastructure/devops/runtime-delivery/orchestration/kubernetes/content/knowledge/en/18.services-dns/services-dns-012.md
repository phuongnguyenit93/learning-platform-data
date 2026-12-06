# ExternalTrafficPolicy, internalTrafficPolicy, and Their Impact on Traffic Paths

> **Chapter: Services and DNS.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—practicing safe deployment, updating, monitoring, and troubleshooting under **desired state** and **safe operations**. The focus is two Service fields: `spec.externalTrafficPolicy` and `spec.internalTrafficPolicy`, how they pick **backends relative to the traffic-receiving node**, and their effects on **packet paths, source IPs, reachability, and load distribution**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish traffic entering via **NodePort/LoadBalancer** from traffic calling **ClusterIP from inside the cluster**, knowing which field governs which path.
2. Accurately explain the `Cluster` and `Local` values of `externalTrafficPolicy` and `internalTrafficPolicy`.
3. Describe when packets can **cross nodes**, when selection is restricted to **same-node endpoints**, and why a Service with EndpointSlices can still fail to answer on a given node.
4. Analyze **client source IP preservation**, SNAT/DNAT, load balancer health checks, NodePort behavior, and terminating Pods.
5. Predict outcomes for all four policy combinations without confusing them with DNS, `sessionAffinity`, `trafficDistribution`, NetworkPolicy, or topology spread.
6. Deploy a two-node lab placing a web Pod on Node A, test ClusterIP access from Nodes A and B, and optionally test NodePort externally if permitted.
7. Diagnose scenarios where a Service still has a ClusterIP and resolving DNS yet certain nodes/clients fail to connect, recommending safe production choices.

## 1. First: Services Have Logical Addresses, While Backends Live on Real Nodes

A standard Service has:

- **ClusterIP:** virtual IP allocated to the Service and published in cluster DNS under standard configs.
- **Service port:** client-facing port, e.g., `8080`.
- **Target port:** actual port on backend Pods, e.g., `80`.
- **EndpointSlice:** backend Pod addresses, ports, and readiness/terminating conditions, potentially spanning multiple nodes.
- **Dataplane:** kube-proxy or another implementation (e.g., eBPF) syncing Service/endpoint state and forwarding packets to backends.

**EndpointSlice is not a proxy sitting in the data path.** It is an API object describing endpoints. When a client calls ClusterIP or NodePort, the programmed dataplane picks an eligible backend.

Consider an example cluster:

| Component | Node | Example Address |
|---|---|---|
| `node-a` | Node A | `192.168.50.11` |
| `node-b` | Node B | `192.168.50.12` |
| `web-1`, Ready | A | `10.244.1.21:80` |
| `web-2`, Ready | A | `10.244.1.22:80` |
| Client Pod A | A | `10.244.1.10` |
| Client Pod B | B | `10.244.2.10` |
| Service `web` | Virtual IP | `10.96.20.50:8080` |

**These addresses are for learning only**, not real cluster IPs. Here, both `web` backends run on **Node A**; Node B **has no local backends**, even though both nodes can reach the Service under `Cluster` mode.

```mermaid
flowchart TB
    EXT["External client outside cluster"] -->|"NodeIP:NodePort / LoadBalancer"| NA["Node A"]
    EXT -.->|"NodeIP:NodePort"| NB["Node B"]
    PA["Client Pod A"] -->|"ClusterIP:8080"| NA
    PB["Client Pod B"] -->|"ClusterIP:8080"| NB
    subgraph A["Node A — has local endpoints"]
        NA --> W1["web-1:80 (Ready)"]
        NA --> W2["web-2:80 (Ready)"]
    end
    subgraph B["Node B — no local endpoints"]
        NB
    end
    NB -.->|"Available only in Cluster mode"| W1
```

This diagram illustrates **backend selection eligibility**, not every physical hop across every CNI or cloud load balancer.

## 2. Two Policies Answer Two Different Questions

| Field | Traffic Path Controlled | `Cluster` | `Local` |
|---|---|---|---|
| **`externalTrafficPolicy`** | Traffic entering the Service via **external entry points** such as NodePort or LoadBalancer. | Receiving node can forward to Ready endpoints **on any node**. | Receiving node uses only eligible **local endpoints** for the Service, with terminating-Pod exceptions in some implementations. |
| **`internalTrafficPolicy`** | **Internal** traffic calling the Service's **ClusterIP**. | Dataplane can select Ready endpoints **on any node**. | Uses only eligible endpoints **on the same node where internal traffic is handled**. |

Both normally default to **`Cluster`** when omitted on Kubernetes versions supporting both fields.

**How to remember:**

> `externalTrafficPolicy` asks: *When traffic hits a node via NodePort/LoadBalancer, can it be forwarded to a backend on another node?*  
> `internalTrafficPolicy` asks: *When an in-cluster client calls ClusterIP, can a backend on another node be chosen?*

There are no `Nearest`, `PreferLocal`, or `SameZone` values on these two standard Service fields. `Local` is a **strict backend scope rule**, not "prefer local and auto-fall back to remote" like a topology hint.

### 2.1. They Operate Independently

A `type: NodePort` or `type: LoadBalancer` Service normally still has a **ClusterIP** (except special configurations). Thus the same Service can handle two distinct flows:

```text
Client Pod → Service ClusterIP:8080
    Uses internalTrafficPolicy.

External client → NodeIP:NodePort or LoadBalancer IP/hostname
    Uses externalTrafficPolicy on the external Service path.
```

Setting `externalTrafficPolicy: Local` **does not** make in-cluster Pods calling ClusterIP restrict to local backends. Conversely, setting `internalTrafficPolicy: Local` **does not** restrict LoadBalancer traffic to local backends if `externalTrafficPolicy` remains `Cluster`.

**Scope limitation:** exact details of how a cloud load balancer hits NodePorts, host networking, or Pod IPs directly depend on the provider and dataplane. Always distinguish the actual entry and forwarding path from the API desire; never assume from one simple diagram that every LB passes through NodePort.

## 3. `externalTrafficPolicy: Cluster`: Prioritizing Endpoint Coverage

Illustrative configuration:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: traffic-policy-lab
spec:
  type: NodePort
  externalTrafficPolicy: Cluster
  selector:
    app: lab-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

When an external client calls `node-b:NodePort`, Node B receives the packet and forwards it to the `web` backend on Node A. Abstract path:

```text
External client
  → Node B IP : nodePort
  → Service dataplane on Node B
  → selects Ready endpoint web-1 on Node A
  → inter-node Pod/CNI network
  → web-1 PodIP:80
```

### 3.1. Advantages of `Cluster` Mode

- **Nodes with no local backend can still accept external traffic**, as long as their dataplane can reach a Ready endpoint on another node.
- Works easily when replicas are unevenly distributed or few in number.
- When Pods/nodes are replaced, remaining nodes continue forwarding traffic to healthy backends elsewhere.
- The load balancer does not strictly need to know which exact nodes run app Pods, depending on provider health checks and backend mode.

### 3.2. Trade-Offs: Cross-Node Paths and Source IP

Under typical Service implementations, external packets arriving at Node B destined for a Pod on Node A traverse **an extra internal hop**, increasing inter-node traffic, latency, and cross-zone charges where applicable.

To ensure return packets flow back through the NAT/connection-tracking node, many Service implementations **SNAT/masquerade** external traffic in `Cluster` mode. Consequently, backend apps often see a **Node IP** (or intermediate address) instead of the true client IP.

However, **you cannot claim every cluster in `Cluster` mode always SNATs and hides source IPs**: details depend on kube-proxy/CNI, cloud LB, upstream proxies, and ingress path. Always **check request logs on the Pod** or real flows in your environment.

If the app needs user IPs for auditing or rate limiting, design an explicit source-IP preservation path or trusted proxy header pipeline rather than guessing from Service YAML alone.

## 4. `externalTrafficPolicy: Local`: Same-Node Endpoints and Source IP

Configuration:

```yaml
spec:
  type: NodePort
  externalTrafficPolicy: Local
```

For external traffic delivered to a node, the Service dataplane picks only eligible backends **on that node**. With `web` Pods only on Node A:

| External Packet Arrives At | Local `web` Backend on Receiving Node | Typical Result |
|---|---|---|
| `Node A:NodePort` | `web-1`/`web-2` Ready present. | Forwarded to a `web` Pod on Node A. |
| `Node B:NodePort` | No local `web` Pod. | Normally **not forwarded to Node A**; request is dropped or refused. |

**Zero local endpoints does not mean the entire Service is dead.** It merely means that specific node is not an eligible external entry point under `Local` mode.

### 4.1. Why `Local` Usually Preserves Source IP

In standard node-proxy Service forwarding, avoiding cross-node jumps lets the dataplane skip SNAT so Pods see the **source IP of the client packet entering the node**. This is why `externalTrafficPolicy: Local` is chosen when source IP preservation and avoiding extra node hops matter.

Yet if an **L7 reverse proxy**, NAT gateway, or SNATing cloud LB sits in front of the node, the socket address seen by the Pod remains the **LB/proxy IP**, not the Internet user's IP. True audit source IPs may require:

- LB source-IP preservation mode if supported by the provider;
- Proxy Protocol when every hop supports and enables it consistently;
- Headers like `X-Forwarded-For` written by trusted proxies, paired with **trusted proxy lists** that ignore untrusted client-supplied headers;
- mTLS or application identity when security controls shouldn't rely solely on IP addresses.

**`Local` does not automatically provide L7 authentication or prevent IP spoofing.**

### 4.2. NodePort Still Exists on the Service, Yet Which Nodes Actually Serve It?

A NodePort Service assigns `spec.ports[].nodePort` from the cluster's configured range. Traffic to `NodeIP:NodePort` must still satisfy:

1. Node IP is reachable from the client's network.
2. Firewalls, security groups, and routing permit it.
3. Service dataplane supports and programs rules for that node/port.
4. With `externalTrafficPolicy: Local`, the node has an eligible local endpoint (noting drain exceptions below).
5. The app inside the Pod listens on `targetPort` and is Ready.

Never open NodePort to the Internet just to test. `NodePort` creates a **real network entry surface**, not an abstract setting confined to YAML.

### 4.3. LoadBalancer and Health Checks Under `Local`

For `type: LoadBalancer` Services with `externalTrafficPolicy: Local`, having backends **on the right nodes** is critical. Load balancers/providers typically use **health checks** to send traffic only to nodes with active local endpoints.

Kubernetes supports `spec.healthCheckNodePort` for **LoadBalancer Services with `externalTrafficPolicy: Local`**, normally auto-allocated by the API when needed. This port serves the load balancer's node health probe—**it is not an HTTP app port** and should never be called by clients.

```yaml
# Illustrative excerpt, not a complete Service manifest:
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
  ports:
    - port: 443
      targetPort: 8443
      protocol: TCP
```

When a node loses its last local endpoint, health checks must mark the node unhealthy so the LB stops routing to it. **Convergence lags** can happen between Pod drain start, endpoint updates, kube-proxy/dataplane sync, and LB target updates. Thus `Local` does not guarantee zero dropped requests.

For LBs routing **directly to Pod IPs** or architectures skipping node forwarding, consult provider documentation and metrics; never assume all cloud LBs use `healthCheckNodePort` identically.

### 4.4. `Local`, Readiness, and Terminating Pods

The baseline rule picks only **eligible local endpoints**. However, some Kubernetes versions/dataplanes implement **`ProxyTerminatingEndpoints`**: when **all remaining local endpoints are terminating**, the dataplane may continue forwarding external traffic to local terminating endpoints during drain instead of dropping immediately, reducing dropped requests before the LB pulls the node.

Therefore, never write runbooks stating absolutely "the instant a Pod enters Terminating, all packets drop." Check:

- Kubernetes version and dataplane capabilities;
- EndpointSlice `ready`, `serving`, `terminating` fields;
- `terminationGracePeriodSeconds`, `preStop`, readiness, and app graceful shutdown;
- LB health check intervals and target update speed.

Also **never** rely on terminating endpoints as indefinite backends for long-lived new connections.

## 5. `internalTrafficPolicy: Cluster`: Default ClusterIP Path

The standard internal path:

```text
Client Pod
  → Service DNS web.traffic-policy-lab.svc
  → ClusterIP:8080
  → Service dataplane
  → an eligible Ready endpoint PodIP:80
```

With:

```yaml
spec:
  internalTrafficPolicy: Cluster
```

a client Pod on Node B **can** receive responses from a `web` Pod on Node A if Ready endpoints and network policies permit. A client Pod on Node A may also hit a backend on another node if one exists; `Cluster` does not mean "force cross-node," only that **endpoints anywhere in the cluster are eligible**.

Choose this when **service availability across nodes** is the goal: client Pods keep reaching the Service even on nodes without local backends, trading off possible cross-node/zone hops and latency.

### 5.1. What Does `internalTrafficPolicy` Not Control?

- Does not change the Service DNS name or ClusterIP.
- Does not modify the selector or create additional backend Pods.
- Does not alter `targetPort`, listeners, or app readiness settings.
- Does not govern NodePort/LB external backends; `externalTrafficPolicy` controls those.
- Does not restrict access by client identity; **NetworkPolicy/RBAC/TLS** serve that role.

An in-cluster client **calling `NodeIP:NodePort`** instead of ClusterIP takes the external path; never use that to test `internalTrafficPolicy`.

## 6. `internalTrafficPolicy: Local`: Same-Node Backends Only for Clients

Declaration:

```yaml
spec:
  internalTrafficPolicy: Local
```

Meaning: for **internal traffic hitting ClusterIP**, the dataplane picks only endpoints **local to the node handling the traffic**. With backends only on Node A:

| Client | Node Hosting Client | Local `web` Endpoint | Expected Outcome |
|---|---|---|---|
| Client Pod A | A | Yes. | ClusterIP serves via local `web` Pod. |
| Client Pod B | B | No. | ClusterIP **has no valid backend on Node B**; normally times out or drops even though cluster EndpointSlices have Ready Pods. |

A client on Node B still resolves `web` to the right ClusterIP via DNS yet fails to connect. This is **expected `Local` policy behavior**, not a DNS or cross-node CNI failure.

### 6.1. When Should You Choose Internal `Local`?

- Node-local agents or daemons deployed **one backend per node**, such as local caches, telemetry collectors, or proxies.
- Services designed strictly to **avoid cross-node traffic**, accepting local unavailability when a node lacks a local backend.
- Specialized designs with **application-level fallback** or a separate backup Service.

**Never enable by default** for typical web APIs running fewer replicas than nodes. If clients span 20 nodes while `web` runs on three nodes, `internalTrafficPolicy: Local` breaks clients on 17 nodes.

### 6.2. `Local` Does Not Replicate Pods onto Every Node

Setting `Local` changes only **how the Service selects endpoints**, not replica counts or scheduler placement.

If you truly need one agent per node, consider a **DaemonSet** (after evaluating selectors, taints, and readiness). With a Deployment, manage topology spread, affinity, replica counts, or controllers carefully; `replicas=3` **never** guarantees one Pod per node.

Also, a node hosting a `web` Pod that is **NotReady** has no eligible local endpoint. `Local` does not bypass readiness to rescue requests.

### 6.3. When Do You Want Nearby Preference Instead of Strict Same-Node Enforcement?

If the goal is **normally preferring nearby endpoints while keeping fallback** when local backends are absent, evaluate **`trafficDistribution`**, topology-aware routing/hints, or dataplane-specific features if supported by your version.

Crucial distinction:

- `internalTrafficPolicy: Local`: **strict** constraint requiring local endpoints.
- Topology preference hints: favor nearby endpoints while allowing fallback per feature/dataplane rules.

Never confuse `trafficDistribution` with `internalTrafficPolicy` or try inserting values other than `Cluster`/`Local` into traffic policies. When both are set, check version precedence; strict traffic policy rules govern the eligible endpoint pool first.

## 7. Four Policy Combinations and Their Effects

For a NodePort Service (which also has a ClusterIP), the two fields combine independently:

| `externalTrafficPolicy` | `internalTrafficPolicy` | Packet to `Node B:NodePort`, backend only on A | Client Pod on B calling ClusterIP |
|---|---|---|---|
| **Cluster** | **Cluster** | **Can** forward to A. | **Can** forward to A. |
| **Local** | **Cluster** | Normally **not** forwarded to A. | **Can** forward to A. |
| **Cluster** | **Local** | **Can** forward to A. | **No local endpoint on B**. |
| **Local** | **Local** | No remote backends for external traffic. | No remote backends for ClusterIP traffic. |

"Can" still requires Ready backends, routing, listeners, policies, and resources—never a blanket HTTP 200 guarantee. External `Local` also carries the drain exception/delay noted in Section 4.

```mermaid
flowchart TD
    C["Request arrives at Service"] --> D{"Which address was called?"}
    D -->|"ClusterIP"| I{"internalTrafficPolicy"}
    D -->|"NodePort / external LB path"| E{"externalTrafficPolicy"}
    I -->|"Cluster"| G["Pick eligible endpoint cluster-wide"]
    I -->|"Local"| L["Only local endpoints on node handling internal traffic"]
    E -->|"Cluster"| G
    E -->|"Local"| EL["Only local endpoints on node receiving external traffic"]
    L --> Q{"Serving local endpoint exists?"}
    EL --> Q
    Q -->|"Yes"| P["Forward to local backend"]
    Q -->|"No"| X["No remote fallback; normally drop/unserved<br/>note terminating exception on external path"]
    G --> A["Can pick local or remote endpoint"]
```

### 7.1. Mechanisms That Do Not Replace Traffic Policies

| Mechanism | Purpose | How It Differs from Traffic Policies |
|---|---|---|
| **`sessionAffinity: ClientIP`** | Keeps a client IP tending toward one backend over a window. | Does not require same-node backends; eligible pool still governed by traffic policies. |
| **Topology spread constraints** | Spreads Pods across nodes/zones during scheduling. | Controls **Pod placement**, not per-connection Service backend choice. |
| **Pod affinity / anti-affinity** | Constrains Pod node placement. | Does not alter Service external/internal traffic rules. |
| **NetworkPolicy** | Allows/denies traffic by selector/IP/port if CNI enforces it. | Can block even valid endpoints under traffic policy, yet creates no local endpoints. |
| **DNS / CoreDNS** | Resolves Service name → IP/record. | Does not choose local vs. remote backends for standard Services. |
| **Ingress / Gateway / mesh** | L7 routing, TLS, auth, and advanced policies if installed. | Can alter entry paths and source IPs; inspect full topology. |
| **`trafficDistribution`** | Suggests topology-based distribution on supported versions. | Soft **preference**, not strict enforcement like `Local`. |

### 7.2. Source IP, Health Checks, and Skewed Load Distribution

With `externalTrafficPolicy: Local` on an LB, **node-level** balancing can create load skew:

- Node A has **one** Ready Pod; Node C has **five** Ready Pods.
- The LB splits traffic roughly evenly across healthy nodes.
- The single Pod on Node A receives far more traffic per Pod than each Pod on Node C.

This is not a Kubernetes bug; it is the natural result of **picking the node first and local backends second**. Review LB balancing, per-node endpoint counts, HPA, topology spread, and per-Pod metrics to avoid local hotspots.

## 8. Two-Node Hands-On Lab: Observing Local and Cluster

> **Warning:** `NodePort` opens a port across node networks subject to existing reachability/firewalls. Run this only on an **authorized lab cluster** with restricted NodePort access—never open firewalls/security groups or create public LoadBalancers. If your cluster forbids NodePort or has only one node, run the **ClusterIP/`internalTrafficPolicy`** branch or work through the prediction table rather than forcing production changes.

### 8.1. Prepare Two Distinct Nodes

You need at least **two worker nodes eligible to schedule Pods**:

- **Node A:** hosts one web backend Pod and `client-a`.
- **Node B:** hosts `client-b`, **with no web backend**.

Use the standard `kubernetes.io/hostname` node label to pin Pod placement in the lab. Inspect labels to pick **two distinct values**:

```bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/hostname -o wide
kubectl get namespaces
kubectl get namespace traffic-policy-lab
```

Record the actual `kubernetes.io/hostname` label values on both nodes. **Never assume the label value always equals `Node.metadata.name`.** In the manifests below, replace:

- `NODE_A_HOSTNAME_LABEL_VALUE` with Node A's **label value**.
- `NODE_B_HOSTNAME_LABEL_VALUE` with Node B's **label value**.

If Node A or B has taints that reject normal Pods or lacks capacity, pick **authorized lab nodes** instead of adding broad tolerations or removing system taints.

If the lab namespace does not exist and you are authorized to create it:

```bash
# WRITE COMMAND: lab cluster only.
kubectl create namespace traffic-policy-lab
```

### 8.2. Complete Manifest: Web on Node A, Clients on A and B

Save as `traffic-policy-lab.yaml` **after substituting both node label values**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-web
  namespace: traffic-policy-lab
  labels:
    app.kubernetes.io/name: lab-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      nodeSelector:
        kubernetes.io/hostname: NODE_A_HOSTNAME_LABEL_VALUE
      containers:
        - name: nginx
          image: nginx:1.27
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
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: lab-web
  namespace: traffic-policy-lab
spec:
  type: NodePort
  selector:
    app: lab-web
  externalTrafficPolicy: Cluster
  internalTrafficPolicy: Cluster
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
      # Do not pin nodePort: API allocates an available port per cluster config.
---
apiVersion: v1
kind: Pod
metadata:
  name: client-a
  namespace: traffic-policy-lab
  labels:
    role: lab-client
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_A_HOSTNAME_LABEL_VALUE
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: client-b
  namespace: traffic-policy-lab
  labels:
    role: lab-client
spec:
  nodeSelector:
    kubernetes.io/hostname: NODE_B_HOSTNAME_LABEL_VALUE
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

**Image note:** Nginx and BusyBox are educational examples. Pod Security Admission or private registries may require approved non-root/signed/mirrored images; adjust images, listeners, and probes accordingly—**never weaken production security policies** to run examples.

Do not add `hostNetwork: true` or alter CNI/Service CIDRs. For locality testing to be valid, **`web` must actually run on Node A and `client-b` on Node B**.

### 8.3. Validate Before Writing, Deploy, and Confirm Node Placement

```bash
kubectl apply --dry-run=server -f traffic-policy-lab.yaml
kubectl diff -f traffic-policy-lab.yaml

# WRITE COMMAND: only after verifying context and lab namespace:
kubectl apply -f traffic-policy-lab.yaml

# Observe:
kubectl rollout status deployment/lab-web -n traffic-policy-lab --timeout=180s
kubectl get pods -n traffic-policy-lab -o wide
kubectl get svc lab-web -n traffic-policy-lab -o wide
kubectl get endpointslices -n traffic-policy-lab -l kubernetes.io/service-name=lab-web -o yaml
```

**Lab PASS prerequisite before continuing:** `lab-web` has one Ready Pod on Node A; `client-a` is Running on Node A; `client-b` is Running on Node B; Service has a Ready EndpointSlice backend. If the scheduler fails to place Pods on the intended nodes or Pods stay Pending, **stop here and resolve placement** rather than mistaking scheduling failure for traffic policy behavior.

`kubectl diff` may exit `1` for expected diffs. Server-side dry-run validates schema/admission only and cannot guarantee scheduling or image pulls succeed.

### 8.4. Inspect ClusterIP, NodePort, and EndpointSlice

```bash
kubectl get svc lab-web -n traffic-policy-lab -o yaml
kubectl get svc lab-web -n traffic-policy-lab \
  -o jsonpath='{.spec.clusterIP}{"\n"}{.spec.ports[0].nodePort}{"\n"}'
kubectl get pods -n traffic-policy-lab -o wide
kubectl get endpointslices -n traffic-policy-lab \
  -l kubernetes.io/service-name=lab-web -o yaml
```

Record:

- **ClusterIP:** address client Pods call on port 8080.
- **NodePort:** API-allocated port—never hardcode `30080` or guess a number.
- **PodIP of web:** final endpoint listening on TCP/80.
- **Node hosting web:** confirm only Node A holds a Ready endpoint.
- **Node IPs:** from `kubectl get nodes -o wide`; Node IPs may be private/routable only inside the lab network.

### 8.5. Baseline: Both Policies Set to `Cluster`

From both client Pods:

```bash
# DNS does not depend on either traffic policy in normal Services.
kubectl exec -n traffic-policy-lab client-a -- nslookup lab-web
kubectl exec -n traffic-policy-lab client-b -- nslookup lab-web

# Call ClusterIP via Service name, port 8080.
kubectl exec -n traffic-policy-lab client-a -- wget -qO- http://lab-web:8080/
kubectl exec -n traffic-policy-lab client-b -- wget -qO- http://lab-web:8080/
```

**Expected:** both clients succeed, because `internalTrafficPolicy: Cluster` allows selecting the `web` endpoint on Node A even when the client runs on Node B. If baseline fails, fix DNS, EndpointSlice, listeners, CNI, or NetworkPolicies before switching policies.

If your environment's BusyBox lacks `wget` or `nslookup`, use an approved debug image; never install packages into production Pods.

### 8.6. Switch Only Internal Policy to `Local`

In the lab, patch the Service directly **without touching the Deployment or Pods**:

```bash
# WRITE COMMAND in lab:
kubectl patch svc lab-web -n traffic-policy-lab \
  --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Local"}}'

# Verify current spec:
kubectl get svc lab-web -n traffic-policy-lab \
  -o jsonpath='{.spec.internalTrafficPolicy}{"\n"}{.spec.externalTrafficPolicy}{"\n"}'

# Re-test the exact same path:
kubectl exec -n traffic-policy-lab client-a -- wget -qO- http://lab-web:8080/
kubectl exec -n traffic-policy-lab client-b -- wget -T 5 -qO- http://lab-web:8080/
```

**Expected once the dataplane syncs the policy:**

| Client | Result | Why |
|---|---|---|
| `client-a` on Node A | Succeeds. | Node A has a local `web` endpoint. |
| `client-b` on Node B | Fails / times out. | Node B lacks local `web` endpoints; `Local` does not fall back remotely. |

Even though `client-b` still resolves `lab-web` to the **same ClusterIP**, the `Local` Service path rejects routing to Node A's `web` Pod. That proves **working DNS does not imply Service connectivity succeeds**.

If `client-b` still succeeds, check Service spec, exact node placement, dataplane sync delay, CNI/Service implementation, and whether the client actually called ClusterIP directly instead of a proxy. Do not blame Kubernetes from a single run.

### 8.7. Restore Internal to `Cluster`, Switch External to `Local`

To isolate the external path without mixing internal restrictions, restore internal to `Cluster` and switch external to `Local`:

```bash
# WRITE COMMAND in lab:
kubectl patch svc lab-web -n traffic-policy-lab \
  --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Cluster","externalTrafficPolicy":"Local"}}'

kubectl get svc lab-web -n traffic-policy-lab -o yaml
```

If you have an **external client machine able to reach the lab node network** and existing firewalls/ACLs **permit that exact NodePort**, substitute Node A and Node B's reachable IPs and the allocated NodePort:

```bash
# Run on an authorized external client machine able to reach lab nodes.
# Replace all three placeholders with actual addresses/port, never assumed IPs.
curl -v --connect-timeout 5 http://<node-a-reachable-ip>:<allocated-node-port>/
curl -v --connect-timeout 5 http://<node-b-reachable-ip>:<allocated-node-port>/
```

**Expected on supporting NodePort dataplanes:**

- **Node A:** has a local endpoint, normally succeeds.
- **Node B:** lacks a local endpoint, normally fails to serve even while Node A has a healthy backend.

If the external host **cannot route to private node IPs**, firewalls block NodePort, the cluster uses direct-to-Pod LBs, or uses a managed dataplane, **this test cannot verify `externalTrafficPolicy`**. Stop at the theoretical/Service-spec check—**never open public ports or alter security groups** to force the lab test.

To inspect observed source IPs on reachable paths, read web access logs or approved observability tools; default Nginx logs client addresses, subject to LB/proxy/NAT hops. Never trust arbitrary client-sent `X-Forwarded-For` headers as proof.

### 8.8. Combine Both Policies and Restore the Source Manifest

After testing both directions independently, you can set both to `Local` and verify against Section 7's table, **without** creating a public LoadBalancer. Afterward, reset both back to `Cluster`:

```bash
# WRITE COMMAND in lab:
kubectl patch svc lab-web -n traffic-policy-lab \
  --type=merge \
  -p '{"spec":{"internalTrafficPolicy":"Cluster","externalTrafficPolicy":"Cluster"}}'

kubectl get svc lab-web -n traffic-policy-lab \
  -o jsonpath='{.spec.internalTrafficPolicy}{" / "}{.spec.externalTrafficPolicy}{"\n"}'
```

For workloads managed by **GitOps/Helm**, reflect changes in **source manifests/charts** rather than live-patching production. If the source says `Cluster` and you patch `Local`, GitOps reverts it; if the source says `Local` and you patch `Cluster`, the bug returns on the next sync.

### 8.9. Clean Up Within Scope

Only if the lab belongs exclusively to you:

```bash
# WRITE COMMAND; never run on shared or production namespaces.
kubectl delete pod client-a client-b -n traffic-policy-lab --ignore-not-found
kubectl delete deployment lab-web -n traffic-policy-lab --ignore-not-found
kubectl delete service lab-web -n traffic-policy-lab --ignore-not-found
```

Do not blindly delete the namespace if others might share it. Deleting a NodePort Service closes its Kubernetes NodePort path, yet does not tear down external routes, firewalls, or LBs managed elsewhere—none of which this lab created.

## 9. Layer-by-Layer Troubleshooting: Policy or Broken Network?

| Symptom | Priority Hypothesis | Check |
|---|---|---|
| DNS returns right ClusterIP, clients on certain nodes time out | `internalTrafficPolicy: Local` and those nodes lack local endpoints. | Compare client node, backend node, Service spec, Ready EndpointSlices. |
| `Node A:NodePort` works, `Node B:NodePort` fails | `externalTrafficPolicy: Local`; Node B lacks local endpoints; or firewall/NodePort. | Service policy, endpoint/node mapping, routes, and firewalls per permissions. |
| External clients show Node IP instead of real IP | `Cluster` path SNAT or LB/proxy NAT. | App logs, LB topology, dataplane/NAT; test `Local` safely. |
| Set `externalTrafficPolicy: Local` yet Pod still sees LB IP | Upstream LB/proxy performs SNAT. | LB source preservation / Proxy Protocol / trusted headers. |
| Internal `Local` with Ready replicas still fails | Replicas run on a **different** node from the client. | `kubectl get pods -o wide`, EndpointSlice/`targetRef`. |
| Switching to `Local` skews traffic unevenly | Uneven local Pod count per node; LB balances by node. | Per-node endpoint count, request metrics, LB algorithm. |
| LoadBalancer `Local` drops 503s during drains | Health check lag, terminating local endpoints, short grace period. | LB targets/`healthCheckNodePort`, EndpointSlice conditions, Events. |
| Internal `Cluster` works, internal `Local` fails | No local endpoint; expected `Local` semantics. | Client/node/backend placement, readiness. |
| Both `Cluster` and `Local` fail | Wrong Service selector/`targetPort`, zero Ready endpoints, CNI/policy, or app listener. | Service/EndpointSlice, direct `PodIP:targetPort`, Events. |
| `kubectl port-forward` works while NodePort fails | Port-forward tunnels via API/kubelet, not testing NodePort/firewalls/LB. | Test from authorized external client, node routes, Service policy. |
| NodePort unreachable from laptop | Private Node IP unroutable, SG/firewall, NodePort closed. | Check reachability before blaming traffic policy. |
| Internal client using `NodeIP:NodePort` gives "opposite" result | It took the NodePort path, not testing pure internal ClusterIP. | Check actual destination: DNS/ClusterIP vs. `NodeIP:NodePort`. |
| Only large requests or long connections fail | MTU, conntrack, LB idle timeout, draining, or app bug. | Network metrics, request traces, LB/cgroup and app logs. |
| Some Pods NotReady after rollout | Local endpoint removed from eligible set; `Local` breaks that node. | Readiness/startup, Pod/EndpointSlices, rollout history. |

### 9.1. Read-Only Diagnostic Runbook

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -n traffic-policy-lab -o wide
kubectl get svc lab-web -n traffic-policy-lab -o yaml
kubectl describe svc lab-web -n traffic-policy-lab
kubectl get endpointslices -n traffic-policy-lab \
  -l kubernetes.io/service-name=lab-web -o yaml
kubectl get events -n traffic-policy-lab \
  --sort-by=.metadata.creationTimestamp
```

Next, build a table listing: **external traffic-receiving nodes**, **client Pod node**, **each Ready endpoint's node**, and **both traffic policy values**. Ask specifically:

1. Did the request call **ClusterIP** or **NodePort/LoadBalancer**?
2. Is the corresponding policy `Cluster` or `Local`?
3. Does the receiving node have a Ready local endpoint?
4. If `Cluster`, is cross-node Pod-to-Pod connectivity healthy?
5. If `Local`, is an LB/NodePort sending traffic to a node **with zero endpoints**?
6. Are NetworkPolicies, firewalls, service meshes, or L7 proxies blocking the path?
7. Is the app listening on `targetPort`, passing readiness, or holding stale connections?
8. Is a rollout/drain/termination currently shifting EndpointSlice conditions?

### 9.2. Distinguishing Three Address Types in Findings

- **Service ClusterIP:** unchanged by picking `Local`; standard DNS still returns the same ServiceIP.
- **Pod IP:** real backend endpoint, subject to change when Pods are recreated.
- **Node IP / LoadBalancer IP:** external entry point, governed by routing, firewalls, NAT, and providers.

When filing findings, record **source/destination IP:port, timestamp, and involved nodes**—not just a screenshot of `kubectl get svc`. DNS returning the right ClusterIP does not prove a local endpoint exists for `internalTrafficPolicy: Local`.

### 9.3. Do Not Confuse Traffic Policies with NetworkPolicy

`externalTrafficPolicy`/`internalTrafficPolicy` **define endpoint selection scope**; NetworkPolicy (when CNI-enforced) **permits or blocks connections** by selector/IP/port. A valid local endpoint can still be unreachable due to ingress/egress NetworkPolicies, firewalls, or application failures.

Conversely, opening all NetworkPolicies will not make a `Local` Service forward to a backend on another node. **Never disable production default-deny policies to "rescue" a `Local` Service lacking local endpoints**: fix Pod placement or traffic policies via an approved design.

## 10. Choosing Policies by Operational Scenario

### 10.1. General Multi-Replica Web/API

**Prefer:** `internalTrafficPolicy: Cluster`, `externalTrafficPolicy: Cluster` when broad reachability and simplicity matter, accepting possible cross-node hops and NAT behavior.

If **real source IP** is required for external requests, evaluate `externalTrafficPolicy: Local` alongside supporting LB health checks, sufficient Pod spread, draining, and load balancing. Never flip `Local` on a single-Pod Deployment expecting the LB to keep distributing across all nodes.

### 10.2. Node-Local Collector or Cache

**Prefer:** `internalTrafficPolicy: Local` when backends are distributed per node (usually via DaemonSet) and clients **must** hit their local agent. Verify taints/tolerations, node labels, scheduling, and readiness.

If some nodes cannot run the agent yet clients on those nodes still need the service, **`Local` may not fit**; use `Cluster` or an explicit fallback path.

### 10.3. Production LoadBalancer Requiring Auditable Source IP

Before enabling `Local`:

1. Confirm whether the LB is L4 or L7, whether it SNATs, and whether backends are NodeIPs or PodIPs.
2. Verify Service type, `externalTrafficPolicy`, and provider health check mechanics.
3. Verify Pod spread across nodes/zones, EndpointSlice readiness, and draining.
4. Calculate load **per node** relative to local Pod counts.
5. Verify actual source IP preservation or trusted proxy header chains.
6. Test from authorized external client networks with rollout/canary and rollback plans.
7. Monitor latency, 5xx errors, dropped connections, source IPs, LB target health, and availability.

Never treat `externalTrafficPolicy: Local` as a substitute for WAF, auth, or TLS. Without strict source IP or local-path needs, `Cluster` is far less fragile to Pod placement.

### 10.4. Need Low Latency Without Failing When Local Pods Are Missing

Instead of hard-locking `internalTrafficPolicy: Local`, evaluate topology hints/`trafficDistribution` where supported and test on a real cluster. Pair with scheduler topology spread to reduce cross-zone traffic and increase nearby endpoints, while distinguishing **placement** from **endpoint selection**.

Never tweak DNS or `sessionAffinity` expecting "remote fallback when local Pods are absent"—those solve completely different problems.

## 11. Scenario Exercises

### Scenario A — Only One Node Serves NodePort

A Service uses `externalTrafficPolicy: Local` across three worker nodes, while the Deployment has only one Ready Pod on Node A. External clients succeed against `Node A:NodePort` and time out against Node B and Node C.

**Question:** Are ClusterIP or CoreDNS broken? Suggest two ways to improve availability while considering source IP requirements.

**Hint:** This is expected `Local` behavior. Use LB health checks to pull nodes lacking endpoints and scale/spread backends across target nodes—or switch to `Cluster` (accepting remote forwarding/SNAT) after reviewing source IP requirements.

### Scenario B — Client Pods Fail Only on Certain Nodes

Clients on Node A call `web.svc:8080` cleanly, while clients on Node B time out on the exact same name. DNS returns the right ClusterIP on both, `web` runs only on Node A, and the Service sets `internalTrafficPolicy: Local`.

**Question:** Which layer explains the discrepancy, and how do you verify without altering production?

**Hint:** Local endpoint selection. Read the Service spec, Pod-to-node mapping, Ready EndpointSlices, and reproduce ClusterIP calls from two nodes in a lab.

### Scenario C — Internal `Local` Yet External `Cluster`

Apps on Node B fail calling ClusterIP, while external callers hitting `Node B:NodePort` succeed even though backends run only on Node A.

**Explanation:** `internalTrafficPolicy: Local` blocks remote fallback for ClusterIP from Node B, whereas `externalTrafficPolicy: Cluster` lets external NodePort traffic arriving at B forward to A. There is no conflict between the two policies.

### Scenario D — LB Still Marks a Node Healthy After Pod Leaves

During a rollout on a `Local` LoadBalancer Service, Node B loses its local backend yet the LB keeps sending part of the traffic to B.

**Question:** Which race conditions can exist, and what signals should you watch?

**Hint:** Asynchronous EndpointSlice/readiness/termination updates, dataplane sync, `healthCheckNodePort` or provider health checks, LB target draining, grace periods/`ProxyTerminatingEndpoints`, and access logs. `Local` does not make LB updates instantaneous.

### Scenario E — Source IP Still Shows the LB IP

You enable external `Local` and observe the app logging the reverse proxy's IP instead of Internet client IPs.

**Question:** Is this necessarily a Kubernetes bug?

**Hint:** No; an upstream reverse proxy/LB may perform NAT before traffic reaches the node. Configure trusted proxy chains, Proxy Protocol, or `X-Forwarded-For` cleanly without trusting client-spoofed headers.

### Scenario F — Converting Every Deployment to a DaemonSet to Fix Internal `Local`

Someone proposes turning every web backend into a DaemonSet so every node always has a local endpoint.

**Question:** Why shouldn't you do this mechanically?

**Hint:** DaemonSets suit per-node infrastructure agents and carry capacity, privilege, and scaling constraints; web workloads normally autoscale with demand rather than matching node counts. Prefer `Cluster` or topology-aware preferences instead of distorting workload architecture.

## 12. Self-Check Questions

1. Which traffic path does `externalTrafficPolicy` control, and which does `internalTrafficPolicy` control?
2. What are the two common valid values for both fields?
3. In a NodePort setup, can external `Cluster` forward traffic from Node B to a `web` Pod on Node A?
4. With external `Local` and no local endpoint on Node B, how are requests to `Node B:NodePort` normally handled?
5. Why does external `Local` normally preserve source IP better than `Cluster`?
6. Why might a Pod still see an LB IP even with external `Local`?
7. What is `healthCheckNodePort` used for on a `Local` LoadBalancer, and does the application listen on that port?
8. What delays can occur while an LB updates healthy nodes during a Pod rollout?
9. Which drain scenario does `ProxyTerminatingEndpoints` address?
10. Why can internal `Cluster` answer clients on nodes without `web` Pods?
11. With internal `Local`, why does a client Pod on Node B with valid DNS time out when backends exist only on Node A?
12. Does setting external `Local` automatically switch internal policy to `Local`?
13. Does setting internal `Local` restrict external NodePort traffic to local endpoints?
14. Can a NodePort Service with ClusterIP and both policies set to `Local` pick remote endpoints when no local endpoint exists?
15. How does `sessionAffinity: ClientIP` differ from internal `Local`?
16. How do `trafficDistribution`/topology hints differ from strict `Local`?
17. Can a node run a `web` Pod yet still lack a local **Ready** endpoint?
18. Which resources must you inspect to correlate PodIP/Ready/Node with Service backends?
19. Does a passing `kubectl port-forward` prove `externalTrafficPolicy: Local` works?
20. When external `Cluster` adds a hop, what can increase latency?
21. Why can node-level LB balancing skew per-Pod load when replica counts differ across nodes?
22. Why does NetworkPolicy not replace external/internal traffic policies?
23. Why doesn't changing traffic policy on a Service create Pods or adjust scheduler placement?
24. When should you pick `Cluster` instead of `Local` for a web API?
25. What must be verified before changing traffic policies in production?

**Summary Answers:** (1) External path via NodePort/LB vs. internal path via ClusterIP. (2) `Cluster`, `Local`. (3) Yes, if Ready and routing permit. (4) No remote fallback; normally dropped/unserved. (5) Avoids cross-node jumps and typical node-proxy SNAT. (6) Upstream LB/proxy performed NAT. (7) LB node health-check port, not the app port. (8) Asynchronous controller/dataplane/LB health sync. (9) Allows serving some local external traffic via terminating endpoints during drain on supporting setups. (10) Selects endpoints cluster-wide. (11) No permitted local backend on Node B. (12–13) No; the two fields are independent. (14) Under `Local` rules, remote endpoints are excluded (noting terminating exception on external path). (15) Affinity prefers the same backend without enforcing same-node placement. (16) Soft locality preference vs. hard filter. (17) Yes, if the Pod is NotReady or terminating. (18) Service, `Pod -o wide`, EndpointSlice, and Node. (19) No, port-forward uses the API/kubelet path. (20) Cross-node/zone traffic, conntrack/NAT, and load. (21) A node with 1 Pod receives node-level traffic comparable to a node with many Pods. (22) NetworkPolicy permits/denies traffic; traffic policy scopes endpoint selection. (23) They are not schedulers. (24) When nodes without local Pods must still serve and remote paths are acceptable. (25) Context, backend readiness/placement, source IP, LB provider, health checks, capacity, canary, metrics, and rollback.

## Official References

- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Service types, NodePort, LoadBalancer, `externalTrafficPolicy`, and `internalTrafficPolicy`.
- [Kubernetes: Traffic Distribution](https://kubernetes.io/docs/reference/networking/virtual-ips/#traffic-distribution) — topology-based distribution and hints vs. strict `Local`.
- [Kubernetes: Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service dataplane, endpoint selection, and traffic policies.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — addresses/ports, readiness, `serving`, and `terminating`.
- [Kubernetes: Terminating Endpoints](https://kubernetes.io/docs/reference/networking/virtual-ips/#traffic-to-terminating-endpoints) — serving traffic while Pods terminate.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Service/Pod DNS and why resolution does not imply connectivity.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — isolating DNS, Service, Endpoint, and application listeners.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — allowing/denying traffic, independent of locality.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod placement, readiness, and rolling updates.

## Conclusion

**Both `externalTrafficPolicy` and `internalTrafficPolicy` accept `Cluster` or `Local`, yet control two different paths.** External policy governs NodePort/LoadBalancer entry traffic; internal policy governs ClusterIP traffic. **`Cluster`** enables cluster-wide endpoint selection, keeping nodes without local Pods functional at the cost of potential cross-node hops and SNAT. **`Local`** restricts to endpoints on the receiving node, avoiding hops and commonly preserving source IP externally, while leaving backend-less nodes unable to serve even when Ready backends exist elsewhere. Neither DNS nor EndpointSlices automatically rewrite themselves to "solve" missing local endpoints. Safe operations require checking **receiving node, Pod placement, Ready endpoints, Service policies, LB health/draining, CNI/dataplane, and live requests** together, testing in a lab first and maintaining a clear rollback plan.
