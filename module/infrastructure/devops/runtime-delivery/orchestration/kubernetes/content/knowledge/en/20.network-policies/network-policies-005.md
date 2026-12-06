# Setting Up Default Deny Then Opening Exact Required Flows

> **Chapter: NetworkPolicy.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing workload deployment, updates, monitoring, and troubleshooting based on **desired state** and safe operational principles. The topic is designing a **default-deny then allow only business-justified flows** model, testing step by step so you do not accidentally cut off DNS, databases, monitoring, or essential traffic.

## Learning objectives

After this lesson, you can:

1. Explain why a namespace **is not automatically network-isolated** and how `NetworkPolicy` makes Pods isolated for **Ingress**, **Egress**, or both.
2. Correctly write the two default policies blocking inbound/outbound directions, understanding `podSelector: {}`, `policyTypes`, and empty `ingress`/`egress` lists.
3. Build a **required flow matrix** before blocking, with source, destination, namespace, port, protocol, reason, and verification method.
4. Configure minimal allows for **DNS (UDP/TCP 53)** and **client → web (TCP/80 on Pod)**; understand that the Service port can differ from the Pod port.
5. Distinguish **AND** between `namespaceSelector` and `podSelector` in the same peer from **OR** across separate peers; avoid unintended permission expansion.
6. State standard NetworkPolicy limitations: requires CNI enforcement support, additive policy semantics, no high-priority deny rules, no default L7/FQDN control, node/hostNetwork/NAT exceptions.
7. Run a controlled default-deny lab, opening only inventoried paths, comparing valid and disallowed clients, then restoring resources.
8. Diagnose cases where DNS works yet HTTP fails, applying a policy shows no effect, or old connections remain active after policy changes.

## 1. Zero-trust mindset at the Pod network path level

Under the standard Kubernetes model, Pods can communicate over the network if the dataplane permits. **Namespaces only organize names and API permissions; they do not by default create a firewall between Pods.** NetworkPolicy is used to describe allowed L3/L4 connections based on Pod labels, namespace labels, CIDRs, protocols, and ports.

The goal of **default-deny then exact allow** is not to stop all Pods from communicating, but to shift from asking “is there anything we need to block?” to:

> **Which Pod needs to communicate with which Pod/service, on which port and protocol, for what operational or business requirement?**

Example application consisting of frontend, API, and database:

| Flow | Source | Destination | Target protocol/port | Needed? |
|---|---|---|---|---|
| Client frontend → API | Pod `app=frontend` | Pod `app=api` | TCP/8080 | Yes; app calls API. |
| API → database | Pod `app=api` | Pod `app=db` | TCP/5432 | Yes; data queries. |
| Frontend → database | Pod `app=frontend` | Pod `app=db` | TCP/5432 | No per normal design. |
| App → DNS | Pod needing name resolution | Cluster-configured resolver | UDP/TCP 53 or published DNS path | Yes when using DNS. |
| Any Pod → any Pod | Any source | Any destination | Any port | No; too broad to maintain. |
| Monitoring → app | Authorized collector Pod | Pod with metrics endpoint | Specific TCP/metrics port | Yes if used by organization. |

**Do not apply an example matrix verbatim to production.** Collect the real connection list, confirm with workload owners, and verify background flows such as DNS, admission/sidecars, identity providers, external APIs, metrics, and control-plane traffic.

### 1.1 Flow diagram and both directions must be allowed

```mermaid
flowchart LR
    C["Frontend Pod<br/>app=frontend"] -->|"TCP/8080"| A["API Pod<br/>app=api"]
    A -->|"TCP/5432"| D["DB Pod<br/>app=db"]
    C -->|"UDP/TCP 53"| N["DNS resolver"]
    A -->|"UDP/TCP 53"| N
    C -. "No allow" .-> D
```

For a connection from Pod A to Pod B, when policies apply:

- **Pod A's Egress** must allow reaching that destination and port if A is Egress-isolated.
- **Pod B's Ingress** must allow receiving from that source and port if B is Ingress-isolated.
- If a direction **is non-isolated**, that direction needs no extra allow rule under standard NetworkPolicy.
- Return traffic for an **already allowed connection** is usually handled by stateful/connection tracking; you do not need a reverse rule pair just to reply to a normal TCP connection. Specific details still depend on the plugin.

A policy allowing ingress into the API **cannot bypass** frontend being under default-deny egress without a matching allow. Conversely, opening frontend egress alone does not ensure the API receives traffic if the API is under default-deny ingress.

## 2. How is NetworkPolicy enforced?

### 2.1 API stores policy; network plugin must enforce

NetworkPolicy belongs to `networking.k8s.io/v1`. The API server accepts the object, and a NetworkPolicy-capable CNI/network dataplane uses it to set up actual rules.

| Layer | Responsibility | Does NOT guarantee |
|---|---|---|
| Kubernetes API | Basic validation, stores `NetworkPolicy`, enforces RBAC/admission. | Packets are actually blocked or allowed properly. |
| CNI/NetworkPolicy engine | Selects endpoints by selector and programs packet filtering. | App is listening on port, DNS works, or backend is Ready. |
| Service/dataplane | Forwards Service IP/port to appropriate backend Pods. | Automatically bypassing policy just because Service has endpoints. |
| Cluster DNS | Resolves Service names or external names. | TCP/UDP flows to Service/backend are allowed. |
| Application | Listens and serves data per protocol. | Network policy substituting for authentication/TLS. |

**Important:** a CNI assigning Pod IPs **does not mean** the CNI supports Kubernetes NetworkPolicy. Some plugins specialize in Pod connectivity but do not enforce standard NetworkPolicy if a suitable policy component is missing. Therefore:

- `kubectl apply -f policy.yaml` succeeding **is not proof of blocking**.
- `kubectl get networkpolicy` only proves the object exists in the API.
- You must confirm the plugin/config/version **enforces** and test real traffic from Pods with exact labels, namespaces, and nodes.
- Do not install a second CNI or modify production network daemons just because a lab lacks enforcement; that is a platform team decision.

### 2.2 Policies are namespaced; Pod selector applies to selected targets

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-web-ingress
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress: []
```

The policy in namespace `np-lab` **selects Pods with `app=web` in `np-lab`**, making them ingress-isolated and declaring no allowed inbound sources from this policy itself.

However, if **another NetworkPolicy** also selects the web Pods and has an allow rule, connections matching that rule **are still allowed**. This is not a “deny always beats allow” mechanism.

### 2.3 Union allow, no priority deny rule ordering

Suppose the same `app=web` Pod is selected by three policies:

- Policy A: default deny ingress (no allow rules).
- Policy B: allow ingress from `role=frontend` on TCP/80.
- Policy C: allow ingress from `role=monitor` on TCP/9090.

The result is the **union of allowed rules** from B and C. Policy A only establishes isolation; it **does not negate** permissions from B or C.

**Therefore:**

1. You cannot use a “deny all” policy to revoke a broad allow still granted by another policy.
2. When a client unexpectedly connects, list **every policy selecting that Pod**, not just the most recently applied policy.
3. Standard NetworkPolicy has no `action: Deny` field with precedence/priority like a traditional firewall. CNI-specific policies may have their own deny/priority, but those are **not** the standard NetworkPolicy resource.

## 3. Two minimal default-deny manifests

### 3.1 Default deny all ingress to Pods in a namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: np-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

- `podSelector: {}` selects **all Pods in namespace `np-lab`**, not cluster-wide.
- `policyTypes: [Ingress]` isolates the **inbound direction** of selected Pods.
- `ingress: []` opens no sources under this policy.
- Egress of these Pods remains **non-isolated as far as this policy is concerned**.

You can omit `ingress` completely in an ingress-deny manifest, but writing `[]` helps learners see there are no allow rules.

### 3.2 Default deny all egress from Pods in a namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: np-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

- `policyTypes: [Egress]` isolates the **outbound direction**.
- `egress: []` opens no paths to Pods, DNS, external IPs, or Services under this policy.
- Ingress still needs separate consideration; this does not mean both directions are default-denied.

Both directions can be combined in **one** policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: np-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

The lab later uses **two separate policies** so learners can observe each direction's impact. **Do not apply both the combined version and the two separate ones simultaneously thinking all three are needed**: they overlap in isolation scope and make manifests harder to manage, even though allow-union semantics remain the same.

### 3.3 Immediate impact when blocking without allows

A default-deny policy applied to a namespace can break:

- Services calling APIs/databases; apps may lose new connections.
- DNS if egress to the resolver is isolated without an allow.
- Calls from Pods to OAuth/OIDC, cloud APIs, payment gateways, storage gateways, or webhooks.
- Scraping from Prometheus/collectors or sidecar/service mesh connections.
- Bootstrap/init processes needing network access to finish starting up.
- Out-of-band metrics/health paths or traffic handled per CNI specifics.

**Special warning:** in Kubernetes, some traffic from node/kubelet to Pods, `hostNetwork`, loopback, and NAT processing have special characteristics/exceptions. Never promise that standard NetworkPolicy will block *every* connection from the host/node or every path to the control plane. Read your cluster's CNI docs and verify empirically.

## 4. Before blocking: build a minimal flow matrix

A testable design needs a **dependency list**, not just a few YAML files. Every row must have source, destination, protocol, port, timing, and reason.

| Field to record | Good example | Why it matters |
|---|---|---|
| Source namespace | `frontend-prod` | Avoids matching the same `app=frontend` label in an unintended namespace. |
| Source Pod labels | `app=frontend, role=caller` | Allows IPs to change without editing the allowlist. |
| Destination namespace | `api-prod` | Identifies backend scope. |
| Destination Pod labels | `app=api` | Policy relies on label identity rather than hardcoding Pod IPs. |
| Destination port/protocol | `TCP/8080` | Backend app port; avoid copying the public Service port by mistake. |
| Directions to open | Source egress and destination ingress | New connections must satisfy both isolated directions. |
| DNS dependency | Node-local resolver or CoreDNS | Cannot hardcode DNS IPs from another cluster. |
| Verification signal | HTTP status, TCP connect, app metric | `kubectl apply` does not prove the packet path. |
| Owner/rollback | App team + previous policy revision | Someone is accountable if traffic drops. |

### 4.1 How to discover existing dependencies

Collaborate with platform and application teams to observe:

1. Actual traffic from CNI flow logs/metrics if available.
2. Application OpenTelemetry/tracing and connection pool configs.
3. Service/Ingress/Gateway/EndpointSlice, app configs, DNS names used.
4. External dependencies: OIDC, KMS, artifact servers, message brokers, telemetry.
5. Startup/rarely run CronJob traffic; observing for just one hour does not guarantee completeness.
6. Ingress traffic into Pods from monitoring namespaces, autoscalers, or controllers.
7. Node/zone/dual-stack impacts and current plugin NetworkPolicy behavior.

**Do not print tokens, Authorization headers, or sensitive data** from flow logs/packet captures into docs or tickets. Flows can be described by namespace/labels/IP/port/timestamp and allow/deny verdict.

### 4.2 Why dry-run is not enough

`kubectl apply --dry-run=server` checks schema/RBAC/admission, yet **does not simulate blocked packets**. Standard Kubernetes NetworkPolicy has no universal “audit-only mode” across all plugins. Some CNIs provide plugin-specific policy tracing or simulation; if available, use **the exact tool/version** approved by the platform team.

A safe strategy is typically: **inventory → prepare allows → test in lab/canary → isolate gradually → test new connections → monitor → expand scope**. In production, applying default-deny across an entire namespace first and figuring out dependencies afterward is an easy way to cause an outage.

## 5. Opening the exact path to web: Ingress for one client group

Suppose in namespace `np-lab`:

- Web Pod has label `app: web`, real app listens on TCP/80.
- Allowed client has label `role: allowed`.
- Disallowed client has label `role: denied`.
- Clients access via Service `web:8080`, which maps to Pod TCP/80.

Allow only from same-namespace `role=allowed` Pods to web TCP/80:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-allowed-client-to-web
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: allowed
      ports:
        - protocol: TCP
          port: 80
```

**Reading the manifest accurately:**

- Outer `spec.podSelector` selects **the target web Pods**.
- `ingress[].from[].podSelector` selects **allowed source Pods**.
- With no `namespaceSelector`, sources reside **in the same namespace `np-lab`**.
- `ports[].port: 80` is **the destination port on the web Pod**, not `Service.spec.ports[].port: 8080`.
- This policy does not need to repeat every default-deny; it creates an **allow exception** for web Pods already under ingress isolation.
- It does not open client egress if the client is already egress-isolated; a separate allow is needed in the next step.

**Why not use `from: []`?** A rule missing peers or an empty `from` structure can carry very different semantics depending on position and schema. In NetworkPolicy, **omitting `from` completely in an ingress rule** means no source restriction for that rule, which can open port 80 to all sources. Avoid empty rules when the intent is “block all”; use `ingress: []` at the policy level and explicit `from` selectors for exceptions.

## 6. Opening the exact egress path: from client to web Pod

After namespace default-deny egress, the `role=allowed` Pod also cannot initiate new connections without a rule. Allow it to call web Pod TCP/80:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-allowed-client-egress-to-web
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      role: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 80
```

**Bidirectional coordination:**

```mermaid
flowchart LR
    A["client-allowed<br/>role=allowed"] -->|"TCP/80 Egress opened"| P["Egress policy"]
    P -->|"Connects to web"| I["Ingress policy<br/>accepts role=allowed only"]
    I --> W["Pod web<br/>app=web, TCP/80"]
    B["client-denied<br/>role=denied"] -. "No egress/ingress allow" .-> W
```

In an environment using Service `web:8080`, the dataplane forwards to endpoint `PodIP:80`. **Destination NetworkPolicy must be tested against how the CNI handles Service NAT**: many CNIs apply selectors on the target Pod, yet translation/policy order is not identical across every implementation. Therefore test both direct `PodIP:80` and `web:8080`; do not assume allowing `TCP/8080` is right just because clients call Service port 8080.

### 6.1 Does return traffic need a separate Egress from web?

For TCP connections initiated by an allowed client, responses from web back to the client are normally seen by the dataplane as **return traffic of an allowed connection**. Kubernetes NetworkPolicy is designed to allow return traffic of permitted connections; typically you **do not need** to add an allow egress from web → client just to send HTTP responses. However:

- If web **actively opens a new connection** to a database, external API, or metrics collector, that is a new egress flow requiring its own allow.
- CNI/`hostNetwork`/service mesh or special conntrack setups may require verification in practice.
- Do not abuse an “allow all” egress policy on web just because the app fails to reply; diagnose first.

## 7. DNS: the commonly forgotten path when enabling default-deny Egress

When a Pod calls `http://web.np-lab.svc.cluster.local:8080/`, it needs **DNS resolution** before opening a TCP connection. Default-deny egress applied to the client Pod can block DNS requests.

DNS may use:

- **CoreDNS Pods** behind a Service usually named `kube-dns` in `kube-system`;
- **NodeLocal DNSCache**: a node-level resolver address, which may be a link-local address or special host path;
- Custom DNS servers, DNS proxies, or managed cluster configurations.

Do not hardcode `10.96.0.10` or `169.254.20.10`: those may be IPs used on one cluster, not every cluster.

### 7.1 Observing the client's actual resolver

```bash
# Use the lab Pod; see which nameserver/search domains the real Pod uses.
kubectl exec -n np-lab client-allowed -- cat /etc/resolv.conf

# If permitted to view system DNS resources:
kubectl get svc -n kube-system
kubectl get pods -n kube-system --show-labels
kubectl get namespace kube-system --show-labels
```

If DNS Pods have different labels, or the cluster uses NodeLocal DNSCache, the YAML below **must be adjusted**. Do not guess from the `kube-dns` service name that backend Pods must carry a specific label.

### 7.2 Pattern to allow DNS to CoreDNS Pods (conditional)

Example **suitable only** when you have verified:

- DNS is genuinely served by Pods in namespace `kube-system`;
- The namespace has label `kubernetes.io/metadata.name: kube-system`;
- DNS Pods have label `k8s-app: kube-dns`;
- The CNI supports policy paths selecting DNS Pods via Service in the running configuration.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-allowed-client-dns
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      role: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Why both UDP and TCP?** DNS queries usually use UDP/53, yet TCP/53 may be needed for large responses, retries/truncation, or resolver mechanisms. Opening UDP/53 alone is not always enough.

**Why both namespace and Pod selector in the same peer?** We open access only to DNS Pods with the right label **inside `kube-system`**, not every Pod in `kube-system` or every Pod with that label in other namespaces.

**When using NodeLocal DNSCache:** the resolver may be a node address not matching the Pod selector above. Standard NetworkPolicy has limitations regarding traffic to the node/host and NAT handling; consult CNI/node DNS deployment docs rather than simply swapping namespace selectors or opening an entire Internet CIDR. Some platforms require an `ipBlock` rule for the specific resolver address; verify NAT/policy ordering and enforcement capability before treating that rule as effective.

### 7.3 Resolving DNS does not mean HTTP is allowed

When DNS is opened without opening HTTP, the client can run:

```bash
kubectl exec -n np-lab client-allowed -- nslookup web

# Yet HTTP connection can still time out because web egress/ingress is not allowed:
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
```

Compare three distinct layers:

1. `nslookup web`: does DNS return the Service IP?
2. `wget http://<web-pod-ip>:80/`: is the path to the backend Pod allowed?
3. `wget http://web:8080/`: do Service mapping + policies + backend all work?

If DNS already returns the right address while HTTP times out, **do not start by restarting CoreDNS**.

## 8. Namespace selector and error-prone AND/OR rules

### 8.1 Allowing a client group in another namespace to call an API

Suppose:

- The policy is in the target Pod's namespace `api-prod`;
- Sources are in a namespace labeled `team: checkout`;
- Only Pods labeled `role: api-caller` may call.

The right rule requiring **both conditions simultaneously**:

```yaml
# NetworkPolicy snippet in namespace api-prod:
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: checkout
        podSelector:
          matchLabels:
            role: api-caller
    ports:
      - protocol: TCP
        port: 8080
```

**AND in the same peer:** `role=api-caller` Pods **in namespaces with `team=checkout`**.

Completely different from writing:

```yaml
# Two items in from => OR, much broader permission scope!
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: checkout
      - podSelector:
          matchLabels:
            role: api-caller
    ports:
      - protocol: TCP
        port: 8080
```

Here **OR across elements**:

- **All Pods** from namespaces with `team=checkout`; **or**
- `role=api-caller` Pods in the namespace containing the policy (here `api-prod`).

**Wrong indentation can create a permission hole.** Before applying, read the YAML **by each leading dash** under `from`/`to`, verifying which selectors share one element.

### 8.2 Namespace labels are authorization data

If `namespaceSelector` relies on `team=checkout`, **anyone permitted to change namespace labels can affect allowed traffic scope**. Govern permissions to update namespace labels via RBAC/admission and reviews; do not treat labels as unforgeable identity certificates.

Similarly, if any team has permission to create Pods with `role: api-caller` in an allowed namespace, they can gain the corresponding network access. NetworkPolicy does not replace app authentication, JWTs, mTLS, or RBAC.

### 8.3 Difference between `namespaceSelector: {}` and `podSelector: {}`

- `spec.podSelector: {}` at the **policy level** selects **all Pods in the policy's namespace**.
- `from: [{podSelector: {}}]` selects all Pods **in the policy's namespace** as sources.
- `from: [{namespaceSelector: {}}]` can select Pods from **all namespaces**, not just the current namespace.
- `from: [{namespaceSelector: {}, podSelector: {matchLabels: {role: api-caller}}}]` selects Pods with that label in **all namespaces**.

Do not use empty selectors as a “safe” default; meaning depends on position and selector type.

## 9. Opening other egress: database, monitoring, and external targets

The **default-deny** model does not stop at HTTP + DNS. A production application needs other dependencies too, though not every dependency should be opened blindly.

### 9.1 Example API → database in the same namespace

Suppose API Pod `app=api` needs to open connections to database Pod `app=db`, TCP/5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-db-egress
  namespace: app-prod
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
```

If the database Pod is also ingress-isolated, a rule **allowing ingress from `app=api` to TCP/5432** is needed in the database's namespace. The example above is a **design pattern**, not part of the `np-lab` lab; do not apply it to a real `app-prod`.

### 9.2 External targets outside the cluster and IPBlock

An API may need to call external services. Standard NetworkPolicy uses `ipBlock` for CIDRs:

```yaml
# Egress policy snippet; RFC 5737 example address, does not route to real Internet.
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
    ports:
      - protocol: TCP
        port: 443
```

**Do not** use the documentation range `203.0.113.0/24` in real operations. In production, CIDRs must be confirmed by the system owner, reviewed, and have a plan for updates when IPs change.

Limitations:

- Standard NetworkPolicy **does not support allowing by FQDN/URL path** by putting domain names in `ipBlock`.
- External service IPs can change, use multiple CDNs, or IPv6; opening one static IP is not necessarily enough.
- NAT/egress gateways/proxies can alter the destination IP seen by the policy dataplane.
- Some CNIs have custom FQDN policies; clearly note that these are **plugin extensions**, not standard Kubernetes NetworkPolicy schema.
- Opening TCP/443 to a large range alone does not mean hostname, TLS identity, or exfiltrated data are controlled.

### 9.3 Ingress from monitoring systems

Prometheus/collectors scraping app Pod metrics on TCP/9090 need an ingress policy to that port with **specific** sources. If the collector is in another namespace, use `namespaceSelector` + `podSelector` in **the same peer**, and govern namespace/Pod labels. Some node-level agents, `hostNetwork`, and kubelet probe paths have separate semantics; do not copy a cluster-wide “allow monitoring” across all ports.

### 9.4 Dual-stack and protocols

If the cluster uses IPv4/IPv6, verify corresponding `ipBlock`/CIDRs and how the CNI enforces both IP families. A TCP rule does not automatically open UDP or SCTP. Port range `endPort` support depends on Kubernetes/CNI; do not use it without verifying schema/plugin support. Standard NetworkPolicy does not replace L7 controls like TLS/auth/rate limiting.

## 10. Lab: step-by-step default-deny, then allow exact flows

> **Safety scope:** practice only in a dedicated/newly created lab namespace **`np-lab`**, containing no other teams' workloads. This lesson includes write commands `apply`, `create`, `delete` that affect networking. If the CNI does not enforce NetworkPolicy, applying YAML **is insufficient** to conclude flows are blocked; stop the network-policy test portion and consult the platform team.

### 10.1 Prerequisites

- A lab cluster with a CNI/network policy engine **that actually supports** Kubernetes NetworkPolicy.
- Permission to create Deployment/Service/Pod/NetworkPolicy in `np-lab`.
- Ability to run demo images `nginx:1.27` and `busybox:1.36` or approved lab substitutes.
- Knowledge of cluster DNS (CoreDNS Pods or NodeLocal DNSCache) so you **do not apply the wrong DNS rule**.
- No other policies accidentally allowing `role=denied` or blocking `role=allowed` in the lab, or a full inventory of existing policies.

**Do not alter the CNI, node firewalls, CoreDNS, production namespace configs, or other teams' policies** to make the lab run.

### 10.2 Step 1 — Check context and namespace

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace np-lab
kubectl get networkpolicy -A
```

If the namespace does not exist yet and you have permission to create **on the lab cluster**:

```bash
# WRITE COMMAND: execute only on a lab cluster.
kubectl create namespace np-lab
```

If you lack `list -A` permissions, use `kubectl get networkpolicy -n np-lab` instead and consult platform docs. Policy resources are namespaced; you cannot use namespace `np-lab` to default-block `kube-system`.

### 10.3 Step 2 — Deploy web, Service, and two clients

Save `np-lab-workloads.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: np-lab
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
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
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
  name: web
  namespace: np-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: client-allowed
  namespace: np-lab
  labels:
    role: allowed
spec:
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
  name: client-denied
  namespace: np-lab
  labels:
    role: denied
spec:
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

These are **illustrative** workloads, not production security configs: Nginx/BusyBox images and run permissions may need adjustments to satisfy Pod Security `restricted`, image policies, or registry mirrors. Substitute approved images and update ports/listeners if needed; **do not relax production security policies** for practice convenience.

Verify before writing:

```bash
kubectl apply --dry-run=server -f np-lab-workloads.yaml
kubectl diff -f np-lab-workloads.yaml

# WRITE COMMAND in lab:
kubectl apply -f np-lab-workloads.yaml

kubectl rollout status deployment/web -n np-lab --timeout=180s
kubectl get pod -n np-lab -o wide --show-labels
kubectl get svc web -n np-lab -o wide
kubectl get endpointslices -n np-lab \
  -l kubernetes.io/service-name=web
```

Wait for **two web Pods Ready** and both client Pods Running. `kubectl diff` may return exit code 1 because of expected changes; `--dry-run=server` does not prove network packet paths will work.

### 10.4 Step 3 — Non-isolated baseline

```bash
kubectl exec -n np-lab client-allowed -- nslookup web
kubectl exec -n np-lab client-denied -- nslookup web

kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

**Expected** in a lab namespace with no other policies: both clients can resolve the Service and receive HTTP from web. Note DNS search suffixes and DNS servers depend on the cluster; the short name `web` only works when client Pods are in `np-lab` and the resolver is configured appropriately.

If the baseline fails, **do not apply default-deny yet**. Fix web Pod Ready status, Service port 8080 → targetPort 80, EndpointSlice, client DNS, existing policies, or CNI routing first.

### 10.5 Step 4 — Apply default-deny Ingress first

Save policy `default-deny-ingress.yaml` from section 3.1. After confirming the exact namespace:

```bash
kubectl apply --dry-run=server -f default-deny-ingress.yaml

# WRITE COMMAND in lab:
kubectl apply -f default-deny-ingress.yaml
kubectl get networkpolicy -n np-lab
```

Retry **new** HTTP connections from both clients:

```bash
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

**Expected:** both are blocked from reaching web if the CNI enforces policy and no other ingress allows exist; **DNS usually still works** because we only isolated ingress of Pods in `np-lab`, not client egress, and the DNS backend resides outside `np-lab`.

If requests still work, check for other allow policies, Pod labels, policy enforcement, or cache/connection reuse; do not automatically conclude policy syntax is wrong.

### 10.6 Step 5 — Open Ingress strictly for the allowed client

Save `allow-allowed-client-to-web.yaml` per section 5, then:

```bash
kubectl apply --dry-run=server -f allow-allowed-client-to-web.yaml

# WRITE COMMAND in lab:
kubectl apply -f allow-allowed-client-to-web.yaml

kubectl get networkpolicy -n np-lab
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

**Expected:**

| Client | Egress state | Web Pod ingress state | HTTP |
|---|---|---|---|
| `client-allowed` | Non-isolated egress. | Web allows `role=allowed` sources to TCP/80. | **Succeeds** if app/dataplane healthy. |
| `client-denied` | Non-isolated egress. | Web has no ingress allow for this source. | **Blocked** by policy. |

Note the client Service uses port `8080`, while the ingress rule on the web Pod uses TCP/`80`.

### 10.7 Step 6 — Apply default-deny Egress

Save `default-deny-egress.yaml` per section 3.2. Apply to the lab namespace:

```bash
kubectl apply --dry-run=server -f default-deny-egress.yaml

# WRITE COMMAND in lab:
kubectl apply -f default-deny-egress.yaml

kubectl exec -n np-lab client-allowed -- nslookup web
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
```

**Common expectation:** `client-allowed` cannot initiate new connections to web and may **fail to resolve DNS** because egress is isolated. However, node-local/host DNS paths may be exceptions depending on the CNI; therefore **do not judge enforcement solely from `nslookup` output**.

After this step, the web Pod is also egress-isolated, though for Nginx serving static files in the lab, HTTP responses for an allowed connection are usually still returned via conntrack. Production apps with their own outbound dependencies will need separate allows.

### 10.8 Step 7 — Open minimal egress to web and DNS

Save both policies:

- `allow-allowed-client-egress-to-web.yaml` from section 6.
- `allow-allowed-client-dns.yaml` from section 7.2 **only if** DNS Pods/labels and CNI enforcement match those conditions. If the cluster uses NodeLocal or another resolver, you must **design a DNS rule matching reality** before continuing.

Verify then apply:

```bash
kubectl apply --dry-run=server -f allow-allowed-client-egress-to-web.yaml
kubectl apply --dry-run=server -f allow-allowed-client-dns.yaml

# WRITE COMMANDS in lab:
kubectl apply -f allow-allowed-client-egress-to-web.yaml
kubectl apply -f allow-allowed-client-dns.yaml

kubectl get networkpolicy -n np-lab
```

**If the cluster uses NodeLocal DNSCache, do not blindly run `allow-allowed-client-dns.yaml` as written above.** Create a platform-approved version first, dry-run, and then apply. Practice does not require modifying infrastructure DNS.

Test both clients:

```bash
# Allowed client: DNS and HTTP.
kubectl exec -n np-lab client-allowed -- nslookup web
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/

# Disallowed client: no egress/ingress allow.
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

Expect `client-allowed` to succeed and `client-denied` to fail. If the allowed client cannot resolve names, check resolver/DNS NetworkPolicy; if DNS works yet HTTP fails, inspect TCP/80 egress, web TCP/80 ingress, and Service→EndpointSlice.

### 10.9 Step 8 — Test direct PodIP path

Get the real Pod IP from the cluster:

```bash
kubectl get pod -n np-lab -l app=web -o wide
kubectl get endpointslices -n np-lab \
  -l kubernetes.io/service-name=web -o yaml
```

Replace `<web-pod-ip>` with the actual IP:

```bash
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://<web-pod-ip>:80/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://<web-pod-ip>:80/
```

When the CNI enforces properly:

- Calling **PodIP:80** from `client-allowed` typically succeeds.
- Calling **PodIP:80** from `client-denied` is typically blocked.
- Calling **Service web:8080** from `client-allowed` also succeeds if Service dataplane/EndpointSlice are healthy.

If direct PodIP works while Service fails, distinguish **NAT/Service dataplane**, CNI policy ordering differences, endpoint sync, and network path rather than blindly changing the ingress rule to TCP/8080 without checking.

### 10.10 Step 9 — Read final policy list and clean up lab

Final policies in namespace `np-lab`:

| Policy | Selected Pods | Effect |
|---|---|---|
| `default-deny-ingress` | All Pods in `np-lab`. | Isolates ingress. |
| `default-deny-egress` | All Pods in `np-lab`. | Isolates egress. |
| `allow-allowed-client-to-web` | `app=web`. | Opens only TCP/80 ingress from `role=allowed`. |
| `allow-allowed-client-egress-to-web` | `role=allowed`. | Opens only TCP/80 egress to `app=web`. |
| `allow-allowed-client-dns` | `role=allowed`. | Opens only UDP/TCP 53 DNS to the right resolver if configured. |

**Final check:** no generic `from: [{}]`, `egress: [{}]`, or `ipBlock: 0.0.0.0/0` rules were accidentally added; every allow has an owner and justification.

Clean up only when you **own the lab resources**:

```bash
# WRITE COMMAND: remove exact policies created in the lab.
kubectl delete networkpolicy \
  allow-allowed-client-dns \
  allow-allowed-client-egress-to-web \
  allow-allowed-client-to-web \
  default-deny-egress \
  default-deny-ingress \
  -n np-lab --ignore-not-found

# Delete exact lab workloads created.
kubectl delete pod client-allowed client-denied \
  -n np-lab --ignore-not-found
kubectl delete deployment web -n np-lab --ignore-not-found
kubectl delete service web -n np-lab --ignore-not-found
```

**Cleaning up policies is a security-altering operation.** After deleting default-deny, remaining Pods in the namespace may **have wider traffic opened**. Do not run generic cleanup commands in production; production must use controlled GitOps rollouts/rollbacks.

## 11. Troubleshooting: why do default-deny or allow have no effect?

| Symptom | Possible cause | Safe check |
|---|---|---|
| Apply succeeds, traffic still flows | CNI does not enforce, another allow policy exists, selector misses Pod, or `hostNetwork` exception path. | Plugin/version, all policies, labels, new connection test. |
| All Pods lose connectivity after default-deny | Applied to namespace with real workloads, missing DNS/dependency allows. | Check context, policy selectors, flow logs; roll back per runbook. |
| DNS times out after egress deny | Missing allow to actual resolver, UDP/TCP 53, or NodeLocal setup differs from assumption. | `/etc/resolv.conf`, DNS Service/Pod labels, CNI policy trace. |
| DNS resolves yet HTTP times out | Client egress/backend ingress missing right port or endpoint NotReady. | Direct PodIP, Service/EndpointSlice, bidirectional policies. |
| Denied client still gets through | Another policy allows it, unexpected label match, or Pod not isolated in right direction. | `kubectl get networkpolicies -o yaml` and `kubectl get pods --show-labels`. |
| `namespaceSelector` policy opens wider than expected | Two selectors in two `from` entries (OR) instead of same entry (AND). | Check YAML indentation and `-` dashes. |
| Traffic blocked after Pod/namespace label change | Selector no longer matches, or team changed namespace labels. | Before/after labels, owner, and metadata edit permissions. |
| Service port 8080, TCP/8080 ingress allowed yet fails | Backend Pod actually listens on TCP/80, Service maps `targetPort` 80. | Service port/targetPort, container listener, policy port. |
| Direct PodIP works yet ClusterIP fails | Service dataplane/NAT/endpoints or policy enforcement order. | Test from same client, EndpointSlice, CNI-specific metrics. |
| Only cross-node traffic fails | CNI routing/overlay/underlay, MTU, node firewall, or identity policy. | PodIP/node mapping, flow drops per node. |
| `kubectl port-forward` works | Uses a separate API/kubelet path, potentially bypassing Service dataplane. | Test directly from a client Pod via ClusterIP/PodIP. |
| An old connection stays alive after deny | Existing connections/conntrack handled differently per plugin. | Open a **new connection**, check conntrack/flow per procedure. |
| No deny logs in `kubectl get networkpolicy` | NetworkPolicy object does not hold flow logs. | Use actual CNI tools/metrics if installed. |
| Pod `Running` yet Service returns 503 | Pod NotReady, wrong app listener/probe, or empty Service selector/endpoint. | `describe pod`, logs, EndpointSlice conditions. |
| Allowed client works by IP only, fails by name | Wrong DNS rule, different resolver, cache/search domain. | `nslookup`, `/etc/resolv.conf`, cluster domain. |
| Egress to cloud API fails | IP changed, NAT/egress gateway or wrong policy CIDR, TLS/DNS. | Approved dependency IP ranges, egress path, and redacted TLS logs. |

### 11.1 Read-only runbook when an incident appears

```bash
kubectl config current-context
kubectl get pods -n np-lab -o wide --show-labels
kubectl get networkpolicies -n np-lab
kubectl get networkpolicies -n np-lab -o yaml
kubectl get svc web -n np-lab -o yaml
kubectl get endpointslices -n np-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get events -n np-lab \
  --sort-by=.metadata.creationTimestamp
```

Then ask sequentially:

1. **Right context/namespace?** Does the policy reside in the selected Pod's namespace?
2. **Which Pods are selected by the policy?** Does `podSelector` match live labels?
3. **Which direction is isolated?** Is `policyTypes` Ingress, Egress, or both?
4. **Are there other allow policies?** Take the union of all allows across policies selecting the same Pod.
5. **Which resolver is the DNS path querying**, on which port/protocol?
6. **What are the real source and destination?** Is the client calling Service ClusterIP or PodIP? Is the port 8080 or 80?
7. **Is the endpoint Ready?** If not, an allow policy does not make the app ready by itself.
8. **Does the CNI enforce?** If so, do flow verdicts/drops align with the new test?
9. **Are there intra-node/hostNetwork/NodeLocal traffic exceptions?**
10. **Will rollback** expand traffic unexpectedly for other Pods?

### 11.2 Commands to check permissions and state (without modifying firewall)

```bash
kubectl auth can-i create networkpolicies.networking.k8s.io -n np-lab
kubectl auth can-i patch networkpolicies.networking.k8s.io -n np-lab
kubectl get networkpolicy -n np-lab
kubectl describe networkpolicy default-deny-egress -n np-lab
```

These commands only reflect RBAC/API metadata. Lacking permission to edit NetworkPolicy is a **governance guardrail**, not an error to bypass with `cluster-admin`. When using flow tracing, follow platform team permissions/retention/policies.

### 11.3 Do not use `ping` as the sole proof

Standard NetworkPolicy clearly defines behavior for TCP/UDP/SCTP (when supported). ICMP and protocols outside that set have plugin-dependent semantics. Thus, failing `ping` does not prove TCP/80 is blocked, and succeeding `ping` does not prove HTTP policy is broken. Test **the exact protocol, port, and destination address**.

## 12. Deploying default-deny safely in production

### 12.1 Phased process

1. **Inventory workloads and owners:** namespaces, labels, replicas, Services, EndpointSlices, ingress/gateway, and external dependencies.
2. **Build flow matrix:** egress+ingress, DNS, databases, OIDC, metrics, log collectors, webhooks, short-lived jobs, startup traffic.
3. **Verify CNI enforcement:** plugin version, policy support, NAT/Service ordering, `hostNetwork`/NodeLocal, dual-stack, and flow telemetry tools.
4. **Standardize labels:** ensure label identities cannot be edited arbitrarily, avoiding broad selectors or unintended ORs.
5. **Draft specific allows first:** split policies by functional group with owners, describing purpose, ports/protocols, and test conditions.
6. **Test in staging/canary:** apply default-deny to a suitable small group, measure allow and deny paths, logs/metrics, readiness, and latency.
7. **Roll out incrementally:** do not enable namespace-wide deny on uninventoried production; plan maintenance/canary windows and rollback.
8. **Monitor post-apply:** TCP timeout rates, HTTP 5xx, DNS errors, CNI denies, startup failures, HPA/metrics, and cron jobs.
9. **Review periodically:** remove unused allows, open new ones via change review, check drift against GitOps.
10. **Rehearse rollback:** restore the exact verified manifest; know that removing deny opens traffic and can pose a security risk.

### 12.2 Controlling the source of truth under GitOps

If NetworkPolicy is managed by Helm/Argo CD/Flux, temporary fixes with `kubectl edit` may be reverted by the controller or create drift. Emergency actions must follow a runbook with authorization, time limit, evidence, and steps to bring the change back into Git. Avoid one team applying policies manually while another reverts in Git without coordination.

Distinguish **desired state in Git**, **the NetworkPolicy object in the API**, and **policies programmed in the CNI dataplane**; these three layers may not synchronize instantaneously.

### 12.3 Do not let default-deny replace all security layers

- **NetworkPolicy** restricts L3/L4 connections, not authenticating users or authorizing business actions.
- **RBAC** restricts Kubernetes API operations, not replacing Pod-to-Pod networking.
- **TLS/mTLS** protects connection confidentiality/identity, not replacing allowed sources.
- **Pod Security/admission** restricts container/`hostNetwork` privileges, not automatically opening DNS.
- **Firewalls/cloud security groups** act on nodes, subnets, and external traffic.
- **Service mesh/WAF/API gateway** can provide auth/L7 policies but require separate configuration.

**Right layer for the right risk.** Do not enable default-deny egress and assume secrets in env vars or files are safe from a compromised process; you still need Secret management, least privilege, egress proxies, and monitoring per threat model.

## 13. Real-world scenarios

### Scenario A — Enabled deny and app fails to start

An API needs to call an OIDC provider to fetch signing keys on startup; after default-deny egress, init/app containers can no longer reach the endpoint. Resolution is **adding DNS and outbound flows to OIDC via a manageable solution** (CIDR/proxy/FQDN policy plugin if supported), testing startup flows, and then rolling out to production. Do not disable network security indefinitely.

### Scenario B — Web receives requests yet cannot connect to DB

Web ingress is open, yet web egress to the database is not allowed; or the DB has deny ingress. Both allows are required for new connections, with exact **database Pod port** and target labels/namespace. Service DNS resolving does not prove TCP/5432 is open.

### Scenario C — Policy specifies the right app yet accidentally allows another entire namespace

The `from` rule contains `namespaceSelector` and `podSelector` in **two entries** instead of one. Due to OR, every Pod in the namespace matched by `namespaceSelector` can enter. Fix the YAML to combine **AND in the same peer**, and inspect all remaining effective allow policies.

### Scenario D — Policy applied yet blocked client still gets through

Possibilities include missing CNI enforcement, another allow policy selecting the destination, wrong source labels, traffic over `hostNetwork`, or existing connections still open. Read all policies/labels and test a **new** connection before concluding.

### Scenario E — DNS fails on only one node

One node uses NodeLocal DNSCache/a different route, while the policy only opens to the CoreDNS Pod selector. Read `/etc/resolv.conf` from **a Pod on the failing node**, the actual DNS path, and CNI flows; do not hardcode a DNS ClusterIP and copy it across every node.

### Scenario F — Switching to a broad policy to fix an outage

Someone suggests `egress: [{}]` so the app “recovers quickly.” This can **open all destinations/ports** in the egress direction for the selected Pods. Use break-glass only under approved policy with defined scope/time limit/audit/rollback; prioritize identifying the blocked dependency and opening only that flow instead of rendering default-deny meaningless.

## 14. Self-check questions

1. Does a Kubernetes Namespace automatically block traffic to another namespace?
2. Which condition causes a Pod to become isolated in the ingress direction?
3. Which Pods does `podSelector: {}` at the `NetworkPolicy.spec` level select?
4. What does `ingress: []` combined with `policyTypes: [Ingress]` mean?
5. Why does a default-deny policy not negate another allow policy?
6. How do two NetworkPolicies allowing two different client groups interact?
7. For a client → web connection, which directions must allow when both Pods are isolated?
8. Why can Service port 8080 go with a TCP/80 allow policy?
9. Why can DNS work while HTTP still times out?
10. Why is opening both UDP and TCP 53 needed for DNS in some cases?
11. How does NodeLocal DNSCache alter the design of DNS allow rules?
12. Are `namespaceSelector` and `podSelector` in the same peer AND or OR?
13. How are two separate elements under `from` combined?
14. Why are namespace labels part of the authorization model?
15. Is `ipBlock: 203.0.113.0/24` an allow by domain name?
16. Can standard NetworkPolicy filter URL paths or JWTs?
17. Why might a CNI provide Pod routing yet NetworkPolicy still fail to work?
18. Does `kubectl apply --dry-run=server` check whether packets are blocked?
19. Why should you test both `PodIP:80` and `Service:8080`?
20. Why does a `kubectl port-forward` test not substitute for connecting from a client Pod?
21. Why might an existing TCP connection continue after a policy change on some dataplanes?
22. When a Pod is `Running` yet HTTP returns 503, which resources besides NetworkPolicy should be inspected?
23. How do you control egress to an external API whose IPs change continuously?
24. Why can default-deny egress affect OIDC or exporters?
25. What must be included in a production NetworkPolicy rollback plan?

**Summary answers:** (1) No. (2) Having an `Ingress`-type policy selecting the Pod. (3) All Pods in the same namespace as the policy. (4) Isolates ingress with no allow rules of its own. (5) Allows are unioned; no deny priority. (6) Both groups are allowed when matching their respective rules. (7) Source egress and destination ingress when both directions are isolated. (8) Service forwards to Pod `targetPort` 80. (9) DNS only resolves; policy/TCP/backend may fail. (10) DNS uses UDP and can fall back to or use TCP. (11) Resolver may be on the node/host; Pod selector rules are not always suitable. (12) AND. (13) OR. (14) Anyone editing labels can affect traffic. (15) No; it is an illustrative IP range. (16) Not under the standard API. (17) Missing policy engine/enforcement. (18) No. (19) Separates the Pod network path and Service dataplane. (20) Takes a different API/kubelet path. (21) Existing connections/conntrack depending on plugin. (22) Service/EndpointSlice, Pod readiness, app logs, dataplane. (23) Egress proxy/gateway or verified FQDN extension, not arbitrary broad CIDRs. (24) Blocks outbound connections to dependencies/telemetry. (25) Owner, scope, Git source, approved restore commands, verification signals, and risk of widening traffic.

## Official references

- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress semantics, isolation, selectors, and standard limitations.
- [Kubernetes: Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/) — examples declaring NetworkPolicy, selectors/ports, and testing methods.
- [Kubernetes: Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service port, targetPort, and backends.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS names and resolvers in the cluster.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — procedure to isolate DNS, Service, Endpoint, and Pod errors.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend sets and readiness conditions.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API operation permissions, independent of NetworkPolicy.
- [Kubernetes: Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — Pod networking, Services, and plugin requirements.

## Conclusion

**Default-deny is the starting point for policies, not the final outcome.** Isolate **Ingress/Egress** on the right Pods/namespaces, build a dependency matrix, and **open required flows with specific selectors, ports, and protocols**; for a Pod A → Pod B path, evaluate **both source egress and destination ingress**. Open DNS to the **real resolver**, do not confuse Service port with backend port, control AND/OR selectors, and remember that **all allow policies are unioned**, with no deny priority in standard NetworkPolicy. Finally, the API accepting YAML **does not prove CNI enforcement**: only testing valid and invalid flows from real Pods, inspecting EndpointSlices/DNS/dataplane, and maintaining a GitOps rollback ensure safe network changes aligned with desired state.
