# NetworkPolicy and Workload Communication Control on Alibaba Cloud ACK

> **Chapter:** Kubernetes Deployment and Operations  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Spring Boot applications on Alibaba Cloud Container Service for Kubernetes (ACK), integrating VPC, ECS node pools, ALB, RDS, OSS, RAM, monitoring, and cost control. This lesson addresses **restricting network connections between Pods/namespaces under the least-privilege principle**, while avoiding accidentally breaking DNS, health checks, business traffic, or cloud service access.

## 1. The Problem: Why Shouldn't Pods in the Same Cluster Connect Freely?

Consider an e-commerce platform on ACK with these workloads:

- `web`: frontend/BFF in namespace `shop-frontend`.
- `order-api`: Java/Spring Boot app in namespace `shop-backend`.
- `order-worker`: processes invoice messages, accessing RDS and OSS.
- `admin-tool`: operational utility restricted to authorized staff.
- A Pod compromised via a library vulnerability or misconfiguration in a low-tier service.

In many Kubernetes setups without explicit restrictions, **Pods can open network connections to many other Pods across the cluster**. If one container is exploited, an attacker can probe internal HTTP APIs, admin ports, or unintended endpoints.

Desired rules:

1. Only `web` Pods may call `order-api` over TCP 8080.
2. `order-api` cannot arbitrarily call Pods in unrelated namespaces.
3. `order-api` still resolves internal DNS and reaches RDS over approved paths.
4. Workers reach OSS/MQ per approved architecture without turning into "unrestricted Internet access."
5. Rollouts, scale-outs, and node replacements do not accidentally let a new rule break the entire service.
6. Every rule change is verified with both **allowed** and **denied** connection tests.

**NetworkPolicy** is a Kubernetes resource defining permitted IP/port network flows for selected Pods. It is a key **microsegmentation** layer, though it does not replace application authorization, TLS, RAM, Security Groups, or database access controls.

**Learning outcomes:**

- Understand ingress/egress rules, Pod *isolation*, allow-list semantics, and how multiple NetworkPolicies combine.
- Use `podSelector`, `namespaceSelector`, `ipBlock`, and protocol/port correctly without mixing up **AND/OR** logic.
- Verify **NetworkPolicy enforcement** on your ACK CNI before trusting manifests.
- Deploy `default-deny` and targeted policies for `web → order-api`, DNS, RDS, and essential dependencies.
- Coordinate Alibaba Cloud layers: VPC, ECS/Pod Security Groups (where supported), ALB, RAM, RDS/OSS, and observability.
- Diagnose policy timeouts, DNS failures, overly broad rules, and traffic bypassing expected controls.
- Build tests, rollout/rollback workflows, dashboards, and cost estimates.

**Applicability limits:** ACK spans multiple Kubernetes versions, cluster editions, and CNI plugins. Terway and other CNI plugins' NetworkPolicy enforcement, extended policy features, NAT behavior, and capabilities **depend on your specific deployment**. Manifests here use the standard Kubernetes NetworkPolicy API; verify compatibility in your target ACK cluster before production rollout.

## 2. Where NetworkPolicy Sits in the Network Architecture

```mermaid
flowchart LR
    Browser["Internet Client"] --> ALB["ALB / Ingress"]
    ALB --> Web["Pod web\nshop-frontend"]
    Web -->|Permitted TCP 8080| API["Pod order-api\nshop-backend"]
    Other["Untrusted Pod\nother namespace"] -. "Should be blocked" .-> API
    API -->|Permitted TCP 3306| RDS[("Alibaba Cloud RDS")]
    API -->|Managed HTTPS path| OSS["OSS"]
    API --> DNS["CoreDNS"]
    Policy["NetworkPolicy + CNI enforcement"] -. "Filters Pod traffic" .-> Web
    Policy -. "Filters Pod traffic" .-> API
    VPC["VPC / Security Groups / Routes"] -. "Cloud network layer" .-> ALB
    VPC -. "Cloud network layer" .-> RDS
    VPC -. "Cloud network layer" .-> OSS
```

A request from client to Java API traverses multiple layers:

| Layer | Question Resolved | Component |
|---|---|---|
| Internet/edge | Can client reach the public hostname/path? | ALB, HTTPS, WAF if enabled |
| VPC | Do routes, subnets/vSwitches, IPs, and Security Groups allow it? | VPC, SGs, ACLs, NAT, endpoints |
| Kubernetes L3/L4 | Can Pod A connect to Pod B on that port? | NetworkPolicy + enforcing CNI |
| Kubernetes service discovery | Which endpoints back the Service name? | Service, EndpointSlice, CoreDNS |
| Application L7 | Is the token/role/tenant authorized for the action? | Spring Security, authorization |
| Data | Can the workload access that object/table? | RDS privileges, RAM/STS, OSS policies |
| Observability | Can we prove traffic was allowed or denied? | Packet tests, app logs, CNI flow logs if supported |

**NetworkPolicy does not encrypt traffic**; permitted connections remain plaintext HTTP unless the app uses TLS or mTLS. Nor does NetworkPolicy verify users, JWTs, or cryptographic service identities like a service mesh.

## 3. Three Traffic Directions to Distinguish

**Ingress** in NetworkPolicy: connections **entering a selected Pod** from an external or cluster source.

**Egress:** connections **leaving a selected Pod** toward a destination.

**Return traffic:** response packets for an already-allowed connection. With standard stateful connection tracking, replies do not require a separate reverse rule. However, **if the remote side initiates a brand-new connection back**, ingress/egress rules for that new connection apply.

Example:

```text
[shop-frontend/web]  -- TCP 8080 -->  [shop-backend/order-api]

Source web:
  web's egress must allow reaching order-api:8080
Destination order-api:
  order-api's ingress must allow traffic from web:8080

If either side blocks it, the connection fails.
```

If the source is not egress-isolated, its outbound packets won't be blocked at the source, yet an ingress-isolated destination still filters incoming connections. Conversely, if the source is egress-isolated, allowing ingress at the destination alone is **insufficient**.

### 3.1. Namespaces Are Management Scopes, Not Firewalls

`shop-frontend` and `shop-backend` separate names, RBAC, quotas, and policy scope. **Merely creating two namespaces does not stop Pods from talking across them.**

Similarly, a `ClusterIP` Service only provides internal routing; it does not authenticate callers. Combine NetworkPolicy, application authorization, and network controls.

### 3.2. NetworkPolicy Is an Allow-List—Standard API Has No DENY Rule

Standard Kubernetes NetworkPolicy **has no `deny: ...` rule or ordered firewall priority list**. Policies declare what connections are **permitted** for matched Pods.

To block most traffic, make Pods **isolated** with a policy granting no allow rules in the target direction, then explicitly allow only legitimate flows.

Features like explicit `deny`, policy tiers, priorities, or FQDN rules exist in some **CNI custom policy extensions**, yet they are **not portable properties** of `networking.k8s.io/v1 NetworkPolicy`. Never copy another CNI's custom manifest assuming ACK interprets it identically.

## 4. Isolation Semantics: Policies Combine via Union

A Pod becomes **ingress-isolated** as soon as at least one NetworkPolicy selects it with `Ingress` in `policyTypes`. Likewise, it becomes **egress-isolated** when selected by a policy listing `Egress`.

When multiple policies select the same Pod, permitted traffic is the **union** of all matching allow rules. There is no "later policy overrides and blocks an earlier policy" in standard NetworkPolicy.

Example:

- `default-deny` selects all Pods and defines no ingress rules.
- `allow-web` selects `order-api` and permits TCP 8080 ingress from frontend.
- Result: `order-api` accepts traffic matching `allow-web`. `default-deny` **does not veto** the allow rule.
- Adding a third policy allowing ingress from all namespaces widens access and weakens `allow-web`'s restriction.

### 4.1. Default-Deny Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

`podSelector: {}` matches **every Pod inside namespace `shop-backend`**. Because `policyTypes` lists `Ingress` with no `ingress:` rules, selected Pods reject all inbound traffic unless another policy opens specific flows.

Do not add `Egress` blindly before preparing rules for DNS, RDS, OSS, MQ, and observability; listing only `Ingress` leaves egress unrestricted by this policy.

### 4.2. Default-Deny Both Directions

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This is stricter and risks severing essential dependencies. In an isolated lab, starting here is fine. In production, **map every required flow first**, roll out incrementally, and prepare tested rollbacks.

### 4.3. Difference Between "Omitted" and "Empty"

- No NetworkPolicy selects a Pod for `Ingress` → Pod is **not ingress-isolated by NetworkPolicy**.
- A NetworkPolicy selects a Pod with `policyTypes: [Ingress]` and no ingress rules → ingress is isolated (blocked).
- A policy declaring only `Egress` does not isolate ingress on that Pod.

Never judge a policy by its name `deny-all`; **always inspect `podSelector`, `policyTypes`, `ingress`, and `egress`**.

## 5. Selectors Are the Security Contract

NetworkPolicies match Pods by **labels**, never by Deployment name, Service name, or hostname.

Common selector fields:

| Field | Selects | Scope |
|---|---|---|
| `spec.podSelector` | Protected target Pods | Always within the policy's own namespace |
| `from/to[].podSelector` | Source or destination Pods | Within the policy's namespace unless paired with `namespaceSelector` |
| `from/to[].namespaceSelector` | Namespaces by label | Pods inside matched namespaces (with conditions) |
| `from/to[].ipBlock` | An IP CIDR range | Label-independent; subject to NAT/CNI behavior |

### 5.1. Single Peer with Both `namespaceSelector` and `podSelector` Is AND

```yaml
from:
  - namespaceSelector:
      matchLabels:
        net-zone: web
    podSelector:
      matchLabels:
        app: web
```

Meaning: only Pods labeled `app=web` **inside namespaces** labeled `net-zone=web`. Putting both inside one `from` list element forms a logical **AND**.

### 5.2. Two Separate Peer Items Is OR

```yaml
from:
  - namespaceSelector:
      matchLabels:
        net-zone: web
  - podSelector:
      matchLabels:
        app: web
```

Meaning: **either** any Pod from a namespace labeled `net-zone=web`, **or** a Pod labeled `app=web` in the policy's own namespace. Notice the extra `-` creating two list items—far broader and potentially dangerous.

**A single YAML indentation mistake flips AND into OR.** When reviewing policies, check the `-` list items carefully rather than scanning keywords superficially.

### 5.3. Label Modification Rights Matter as Much as Policies

If someone can freely launch a Pod labeled `app=web` inside an allowed namespace, they can impersonate a trusted caller to reach `order-api`. Therefore:

- Restrict RBAC permissions to create/edit Pods, Deployments, and namespace labels.
- Separate policy management roles from app deployment roles in high-risk environments.
- Enforce admission policies or approved policy engines.
- Never treat mutable Pod labels as **cryptographic workload identity** in place of mTLS, workload identity, or authentication.
- Audit changes to labels, namespace membership, and policies.

NetworkPolicy filters at L3/L4 using topology/labels; it **does not cryptographically authenticate services**.

## 6. Alibaba Cloud ACK-Specific Preflight

**The most critical step before applying policies:** verify your ACK cluster's CNI actually **enforces Kubernetes NetworkPolicy** for ingress and egress.

### 6.1. Why Check the CNI?

The Kubernetes API server accepts `NetworkPolicy` YAML even when the active CNI/dataplane **does not support or has not enabled enforcement**. In that case, `kubectl apply` succeeds while traffic continues flowing unrestricted.

On ACK, **Terway** modes, **Flannel** setups, and other networking components have differing capabilities. Never assume "all ACK clusters enforce NetworkPolicy" or "all Terway versions behave identically."

Verify:

1. ACK cluster edition and Kubernetes version.
2. Active CNI plugin and networking mode.
3. Whether ingress and egress NetworkPolicy enforcement is supported and enabled.
4. CNI/add-on version and upgrade rules.
5. Behavior with Pod IPs, ClusterIP Services, SNAT/DNAT, `hostNetwork`, and ALB/ENI paths.
6. Availability of flow logs, policy diagnostics, or drop counters.
7. Whether Pods use extra network attachments, sidecars, or proxies altering the datapath.

### 6.2. Safely Gathering Cluster Info

```bash
# Confirm target context and cluster before testing
kubectl config current-context
kubectl version
kubectl get nodes -o wide

# Inspect existing namespaces and policies
kubectl get namespaces --show-labels
kubectl get networkpolicy -A

# Read-only view of installed networking workloads
kubectl get daemonsets -n kube-system
kubectl get pods -n kube-system -o wide
```

These commands only gather clues; **they do not prove enforcement works**. Confirm exact plugin modes via ACK Console, add-on metadata, and version-specific docs rather than guessing from a DaemonSet name alone.

### 6.3. Test Enforcement, Not Just Syntax

A reliable preflight:

1. Use an **authorized lab namespace and Pods**.
2. Create two Pods and verify they connect before applying any policy.
3. Apply a `default-deny` selecting the target Pod.
4. Confirm new connections **are actually blocked**.
5. Add an allow policy and confirm legitimate traffic works again.
6. Test same-node and cross-node traffic where applicable.
7. Record CNI version, Pod IPs, source/dest labels, outcome, and timestamps.
8. If the policy has no effect, **halt rollout** and fix CNI support instead of trusting YAML objects in etcd.

Switching CNIs or enabling major networking features is a **high-risk infrastructure change** requiring a dedicated plan, never an ad-hoc lab tweak.

## 7. Designing Network Flows for the Spring Boot Example

For the main hands-on lab, use two namespaces:

| Namespace | Managed Label | Workload | Requirements |
|---|---|---|---|
| `shop-frontend` | `net-zone=web` | Pod `app=web` | Calls API on TCP 8080 and resolves DNS |
| `shop-backend` | `net-zone=backend` | Pod `app=order-api` | Accepts `web`, resolves DNS, calls RDS per policy |
| `kube-system` | Kubernetes-provided namespace label | CoreDNS with actual labels | Resolves Services and endpoints |
| Other namespaces | Outside allow-set | Arbitrary Pods | Blocked from calling `order-api` |

Verify `Service/order-api` selects Pods with `app=order-api` and maps the right `port`/`targetPort`. NetworkPolicy does not select Services directly; **it selects Pod endpoints**.

### 7.1. Dependency Graph to Preserve

```mermaid
flowchart TB
    WEB["shop-frontend / web"] -->|TCP 8080| API["shop-backend / order-api"]
    WEB -->|UDP/TCP 53| DNS["kube-system / CoreDNS"]
    API -->|UDP/TCP 53| DNS
    API -->|Approved TCP 3306| RDS[("RDS private")]
    API -. "HTTPS via egress design" .-> OSS["OSS"]
    API -. "Telemetry if needed" .-> Obs["Metrics / logging"]
    UNSAFE["Untrusted namespace Pod"] -. "Disallowed" .-> API
```

Production graphs also include MQ, SLS, ACR, KMS/Secrets, service discovery, identity providers, NTP, and webhooks. **Never apply deny-all egress in production until operations teams have mapped and opened all mandatory dependencies.**

### 7.2. Preparing Namespaces and Labels

This namespace manifest is **strictly for a fresh lab**; never overwrite existing organizational namespaces:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-frontend
  labels:
    net-zone: web
    environment: lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: shop-backend
  labels:
    net-zone: backend
    environment: lab
```

Manage labels via GitOps/IaC or reviewed workflows. Never allow arbitrary developers to label namespaces `net-zone=web`, which could grant unintended access via `namespaceSelector`.

## 8. Step 1: Default-Deny for Backend

Apply in `shop-backend` after preparing test Pods, baselines, and rollback steps:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-default-deny
  namespace: shop-backend
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

On an enforcing datapath, all Pods in `shop-backend` become both ingress- and egress-isolated; only explicit allow policies permit traffic. Never apply this directly in production without allow rules, or it can break:

- DNS resolution to CoreDNS.
- Spring Boot connections to RDS.
- Calls to OSS, KMS, or MQ.
- Telemetry and sidecar communication.
- Required intra-backend Pod communication.
- ALB/health-check traffic depending on datapath.

**Workers, CronJobs, or admin Pods in the same namespace are also affected.** Keep labs cleanly scoped; in production, consider isolating workload-by-workload before applying namespace-wide deny.

## 9. Step 2: Allow Only `web` to Call `order-api` on TCP 8080

Place the policy in the **destination Pod's namespace**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-allow-web-to-order-api
  namespace: shop-backend
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              net-zone: web
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
```

**Reading the rule accurately:**

- Destination Pods: only `app=order-api` in `shop-backend`.
- Source: Pods with `app=web` inside namespaces labeled `net-zone=web`.
- Port: TCP 8080.
- This grants **inbound** access to backend; if frontend is egress-isolated, frontend still needs a matching egress rule.

If `order-api` has a Service mapping port 80 to `targetPort: 8080`, allowing TCP 8080 fits. If the Pod actually listens on 8081, open the **Pod endpoint port** per Service translation and CNI semantics—never blindly use the Service port 80.

### 9.1. Avoid Overly Broad Labels

```yaml
from:
  - namespaceSelector:
      matchLabels:
        environment: lab
```

This lets **every Pod in every namespace labeled `environment=lab`** reach the open port—far too broad if multiple untrusted teams share the cluster. When the caller is known, combine `namespaceSelector` and `podSelector` in a single peer item.

### 9.2. Adding Another Approved Caller

If `billing-service` also needs `order-api`, add a dedicated allow policy with clear ownership/justification or add its peer to the managed policy. Because NetworkPolicies are **additive**, any extra allow rule widens access; there is no lower-ranked "deny rule" to cancel it out.

## 10. Step 3: Isolate `web` Egress and Allow Only the API

To prove **bidirectional enforcement works**, isolate outbound traffic on `app=web` in `shop-frontend`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-web-default-deny-egress
  namespace: shop-frontend
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
```

Then permit egress from `web` to `order-api`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-web-allow-order-api
  namespace: shop-frontend
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              net-zone: backend
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 8080
```

Now `web → order-api:8080` is permitted on both ends: `web` egress and API ingress.

**Why not test by hostname immediately?** Because `web` is egress-isolated, DNS lookups are still blocked until DNS egress is allowed in the next step (or test temporarily by Pod IP to separate connectivity from DNS).

### 10.1. Communicating via ClusterIP Service

Frontend calls:

```text
http://order-api.shop-backend.svc.cluster.local:8080
```

Standard NetworkPolicy matches **Pod endpoints**, not Service names. Requests to a ClusterIP translate to a Pod IP; **whether policy checks run before or after NAT depends on the CNI/datapath**. Never rely on putting a Service ClusterIP inside an `ipBlock`; test directly via Service DNS and, when debugging, Pod IP.

### 10.2. Multiple Pod Types in Frontend

A debug Pod labeled `app=web` inherits frontend's egress rights. A Pod lacking that label is untouched by the `app=web` egress policy and may retain unrestricted egress unless a namespace-wide default-deny exists. Production setups should establish **namespace-level baseline isolation** rather than guarding only a few labels and missing new Pods.

In this lab, targeting `app=web` makes testing simpler without breaking unrelated Pods.

## 11. Step 4: Opening DNS to the Right Target

Under default-deny egress, `curl order-api.shop-backend.svc.cluster.local` fails during **DNS lookup**. That does not mean the TCP 8080 rule is wrong.

A common pattern allows Pods to reach CoreDNS on UDP and TCP port 53. This sample is **valid only when CoreDNS Pods carry these labels and the CNI enforces it properly**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-allow-dns
  namespace: shop-backend
spec:
  podSelector: {}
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
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-web-allow-dns
  namespace: shop-frontend
spec:
  podSelector:
    matchLabels:
      app: web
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

**Verify live labels in your cluster:**

```bash
kubectl get ns kube-system --show-labels
kubectl get pods -n kube-system --show-labels
kubectl get svc -n kube-system
```

Some clusters run NodeLocal DNSCache or alternate DNS architectures, meaning DNS packets target a node-local IP rather than CoreDNS Pods directly; the selector above might not suffice. Check `/etc/resolv.conf` inside a lab Pod, Service DNAT behavior, and your ACK datapath.

Never open `egress: - {}` namespace-wide just to "fix DNS": that permits all egress and defeats least privilege.

### 11.1. Allowed DNS Does Not Imply Allowed Destination Traffic

If `web` resolves `order-api.shop-backend.svc.cluster.local` yet `curl` times out, inspect TCP 8080 egress and backend ingress. Successful DNS proves name resolution works, **not that NetworkPolicy permits connections to the resolved IP**.

### 11.2. External DNS

If an app accesses OSS or public endpoints, Pods must resolve hostnames, yet standard NetworkPolicy **has no domain-name selector**. Allowing DNS does not automatically open TCP 443 to resolved IPs.

## 12. Step 5: Egress from Spring Boot to RDS

Suppose `order-api` connects to Alibaba Cloud RDS MySQL inside the VPC on TCP 3306. Three layers must align:

1. Spring Boot has valid endpoint, database principal, and credentials.
2. VPC routes and RDS Security Groups/allowlists permit the source.
3. `order-api` NetworkPolicy egress allows the destination IP/CIDR and port per datapath.

### 12.1. `ipBlock`: Lab Example with Known Target IP

The snippet below is **strictly for a static/approved lab IP**. `10.80.12.25/32` is hypothetical, not a real RDS IP:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-allow-lab-rds
  namespace: shop-backend
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.80.12.25/32
      ports:
        - protocol: TCP
          port: 3306
```

**Watch out:** RDS endpoint IPs can change during failovers or maintenance, and some setups route through VPC endpoints or proxies. Hardcoding `/32` IPs into production policies without automated updates and failover testing can break DB connectivity while RDS is healthy.

### 12.2. Safer Production Patterns

Options depending on platform capabilities:

- Use a **managed egress path** to RDS governed by security/firewall policies capable of tracking endpoints.
- Route through an egress proxy/gateway enforcing destination policies; NetworkPolicy only allows Pods to reach the proxy port while the proxy validates destinations.
- Use FQDN/identity-aware policies **only if actually supported by your CNI or security product**, never assuming standard Kubernetes NetworkPolicy supports them.
- If IP-based allow-lists are unavoidable, automate IP-change detection, policy sync, failover tests, and alerting.
- Maintain separate DB users, TLS, and credential hygiene; NetworkPolicy never replaces SQL permissions.

### 12.3. RDS Security Boundary

Never open RDS to the entire VPC or Internet just to bypass a connection error. A NetworkPolicy allow cannot bypass an RDS Security Group/allowlist; conversely, a wide-open RDS allowlist does not make Kubernetes policies secure. **Both layers must be tightened together.**

## 13. Egress to OSS, MQ, KMS, and Alibaba Cloud APIs

Spring Boot apps on ACK rarely call only internal Pods:

- OSS for uploading/downloading images and documents.
- RDS for transactional data.
- RocketMQ/Kafka or other message brokers.
- KMS/secret managers for keys and secrets.
- SLS/monitoring/exporters for logs, traces, and metrics.
- Identity/metadata endpoints for temporary role credentials.
- DNS and core infrastructure services.

A blanket `default-deny egress` can leave **apps booting cleanly yet unable to reach cloud dependencies** or fetch temporary credentials, surfacing errors that look like IAM failures.

### 13.1. Why Opening TCP 443 to the Entire Internet Is Suboptimal

```yaml
# Illustrates an OVERLY BROAD policy, NOT recommended as a default:
egress:
  - to:
      - ipBlock:
          cidr: 0.0.0.0/0
    ports:
      - protocol: TCP
        port: 443
```

This restricts port 443 yet lets Pods reach any HTTPS IP on the Internet. It **does not prove workloads only talk to OSS**. Use only as a temporary, approved transition measure while monitoring and working toward tighter egress controls.

### 13.2. Controlled Egress Gateway/Proxy

Pattern to keep Pod policies simple:

```mermaid
flowchart LR
    APP["Pod order-api\nshop-backend"] -->|TCP 8443| GATE["Egress proxy\nnamespace platform-egress"]
    GATE -->|Check hostname/ACL/TLS| OSS["OSS endpoint"]
    GATE -->|Approved| KMS["KMS endpoint"]
    GATE -. "Deny outside allow-list" .-> Internet["Arbitrary Internet"]
    APP -. "NetworkPolicy blocks direct egress" .-> Internet
```

In this design:

- App NetworkPolicy permits egress only to the **specific proxy Pod** and proxy port.
- The proxy enforces hostname/SNI/request/identity rules and logs access.
- The app's OSS SDK must be **explicitly configured to use the proxy/gateway**; merely deploying a proxy Service does not hijack direct OSS requests.
- Ensure the proxy cannot act as an open relay, has HA/capacity, and never leaks credentials.
- The proxy itself needs outbound VPC/NAT/Security Group paths.

This is an **architectural pattern**, not a built-in egress gateway present in every ACK cluster by default.

### 13.3. Metadata Endpoints and Runtime Privileges

Standard NetworkPolicy alone does not fully guard instance metadata or RAM role tokens. Depending on datapath, host/node traffic may bypass Pod-to-Pod filtering; handle `hostNetwork`, link-local, and metadata endpoints via host hardening, IAM/RAM scoping, metadata protections, and supported network security features.

Never grant Pods broad cloud permissions assuming NetworkPolicy protects them. A leaked token with `oss:*` remains a severe data risk if any path reaches OSS.

## 14. Traffic from ALB, Ingress, and Health Checks

Public apps typically follow:

```text
Client -> ALB -> Service / backend target -> Pod
```

The source IP observed by NetworkPolicy varies depending on whether ALB targets node ports or Pod ENIs, Ingress/Service type, CNI, and NAT. **Never assume the source is the ingress-controller Pod.** Often the controller only programs ALB rules while live traffic originates from ALB nodes outside the Pod network.

Applying default-deny ingress to `web` or `order-api` without allowing actual ALB sources can break public traffic and health checks.

### 14.1. Mandatory Questions Before Opening Ingress

1. Does ALB forward to a NodePort or directly to Pod endpoints?
2. What source IP reaches the NetworkPolicy enforcement point?
3. What is the actual destination port post-NAT/Service translation?
4. Do health-check probes and user traffic share the same path?
5. Does CNI treat ALB traffic as external IPs, VPC ENIs, or node-local traffic?
6. Which Security Groups or access controls must also align?
7. If blocked, does ALB return 502/503/504 or mark targets unhealthy?
8. Can you canary the policy before applying cluster-wide?

Use **ACK ALB Ingress Controller/ALB** docs and live cluster tests to craft exact allow rules. Never open `0.0.0.0/0` ingress simply because ALB targets turn unhealthy, unless that is an explicit design choice backed by other controls.

### 14.2. Kubelet Probes

Kubelet startup/liveness/readiness probes originate from the worker node/host and receive special CNI handling on some systems. Do not assume CoreDNS or ingress-controller Pod selectors explain kubelet probes. Test actual probe paths/ports, node sources, CNI enforcement, and Pod events.

### 14.3. NetworkPolicy Does Not Control HTTP Paths

Allowing TCP 8080 for `web → order-api` opens the socket; it cannot allow `GET /products` while blocking `GET /admin`. Spring Security/RBAC, API gateways, or L7 proxies govern paths, methods, tenants, and JWTs.

## 15. Why `ipBlock`, NAT, and Service CIDRs Require Caution

`ipBlock` is useful for CIDRs **outside selector-managed Pods**, such as verified external IPs. Watch out for subtleties:

- Service ClusterIPs are virtual IPs translated to endpoints; whether policy applies **before or after** translation varies.
- SNAT/DNAT can rewrite source/destination IPs unexpectedly.
- Pod IPs change on reschedule, scale-out, or node replacement.
- RDS, OSS, and managed service IPs can change over time.
- Pod/Service/VPC CIDRs may overlap or follow custom routes.
- Dual-stack/IPv6 requires handling both address families if active.

### 15.1. `except` Is Not a Global Deny Rule

```yaml
to:
  - ipBlock:
      cidr: 10.0.0.0/8
      except:
        - 10.20.0.0/16
```

`except` only carves out a range from **that peer's CIDR allow entry**. If another policy allows `10.20.0.0/16`, traffic still succeeds under NetworkPolicy **union** semantics. Never treat `except` as a high-priority global deny.

### 15.2. Never Hardcode Service IPs

When backend calls `order-api.shop-backend.svc.cluster.local`, DNS resolves to a ClusterIP before routing to Pods. Never write an `ipBlock` containing a Service ClusterIP expecting it to work portably across all CNIs. **Pod/namespace selectors** express internal intent more accurately and survive IP changes.

## 16. Egress and Ingress Must Coordinate with VPC Security Groups

Alibaba Cloud layers multiple network filters:

| Layer | Control Point | Example |
|---|---|---|
| Kubernetes NetworkPolicy | Pod ingress/egress by selector/IP/port | Only `web` calls `order-api` |
| ECS Security Group | Instance/ENI traffic at the cloud layer | Nodes reach RDS on 3306 |
| Pod-level SG (where supported) | ENI/Pod traffic under Terway/ACK | Isolates sensitive Pod groups |
| VPC routes / NAT / endpoints | Subnet/vSwitch routing to destinations | Pods have path to OSS/RDS |
| ALB listeners / security | Client ingress and backend routing | Public HTTPS → Service |
| RDS allowlists / security | Permitted DB callers | Approved sources only |
| RAM / STS / OSS bucket policies | Cloud API/data plane access | Read objects only under assigned prefix |
| Spring Security | HTTP / tenant / user authorization | Which roles read orders |

A flow allowed by NetworkPolicy still times out if a Security Group drops it. Conversely, permissive Security Groups leave Pod-to-Pod traffic exposed if NetworkPolicy is absent or unenforced.

**Never blindly replace one control layer with another.** In multi-tenant SaaS, Java authorization and OSS/RDS data isolation remain mandatory.

### 16.1. Do Not Treat Namespaces as Absolute Security Boundaries

Namespaces are Kubernetes administrative scopes. Anyone authorized to launch privileged Pods, `hostNetwork` Pods, edit namespace labels, or modify NetworkPolicies can bypass isolation assumptions. Strong multi-tenancy requires RBAC, admission policies, Pod Security, dedicated node pools/SGs, account/cluster separation, and contractual/compliance verification.

## 17. Lab Deployment: Testing Both Allowed and Blocked Connections

### 17.1. Prerequisites

- An ACK cluster **enforcing** NetworkPolicy in a verified CNI mode.
- Lab-only namespaces `shop-frontend` and `shop-backend` with zero production workloads.
- `app=web` Pod in frontend and `app=order-api` Pod in backend.
- Service `order-api` targeting the Pod on TCP 8080.
- An `app=untrusted` Pod in another namespace or frontend to verify denied connections.
- Lab images containing `curl`, `nslookup`, or `nc` (do not assume production images include shells).
- Approved rollback plan; avoid triggering extra nodes or excess traffic.

**Never run port scans or CIDR sweeps.** Test only authorized lab endpoints and namespaces.

### 17.2. Ordered Policy Rollout

1. Snapshot existing policies, labels, Services, and lab sources/targets.
2. Before applying policies, test `web → order-api:8080` and `untrusted → order-api:8080` as a baseline.
3. Apply `backend-default-deny`: verify new unpermitted connections are blocked.
4. Apply `backend-allow-web-to-order-api`: backend ingress open only to `web`.
5. Apply `frontend-web-default-deny-egress` and `frontend-web-allow-order-api`.
6. Apply the two DNS policies after confirming CoreDNS labels (or adjust for your DNS mode).
7. Re-test via Service DNS and Pod IP to isolate DNS, NAT, and policy behavior.
8. Add RDS/OSS egress **only after** verifying IPs, egress paths, and target policies.
9. Collect the PASS/FAIL test matrix and flow/drop logs if supported by CNI.
10. Verify app health and latency impact rather than trusting `kubectl apply` alone.

### 17.3. Read-Only Verification Commands

```bash
kubectl config current-context
kubectl get ns --show-labels
kubectl get netpol -n shop-frontend -o yaml
kubectl get netpol -n shop-backend -o yaml
kubectl get pods -n shop-frontend --show-labels -o wide
kubectl get pods -n shop-backend --show-labels -o wide
kubectl get svc,endpointslices -n shop-backend
kubectl describe pod <order-api-pod> -n shop-backend
```

Replace `<order-api-pod>` with a real name. `EndpointSlice` confirms the Service targets the expected Pods; adapt resource names/permissions if your cluster version differs.

### 17.4. Testing from an Authorized Pod with Network Tools

Assuming a `web-test` Pod exists in `shop-frontend` **labeled `app=web`** with `curl` and `nslookup`:

```bash
# Test DNS + TCP + HTTP; health endpoint requires Actuator enabled.
kubectl exec -n shop-frontend web-test -- \
  curl -v --connect-timeout 3 --max-time 6 \
  http://order-api.shop-backend.svc.cluster.local:8080/actuator/health

# Resolve DNS separately from TCP/NetworkPolicy checks.
kubectl exec -n shop-frontend web-test -- \
  nslookup order-api.shop-backend.svc.cluster.local
```

These commands assume the debug Pod exists with the required tools and labels. Never slap `app=web` onto an untrusted production Pod to "borrow" access.

### 17.5. Testing from an Unauthorized Pod

An `untrusted-test` Pod in `shop-frontend` **without `app=web`** fails backend ingress matching:

```bash
kubectl exec -n shop-frontend untrusted-test -- \
  curl -v --connect-timeout 3 --max-time 6 \
  http://order-api.shop-backend.svc.cluster.local:8080/actuator/health
```

Try by Pod IP if DNS isn't permitted for the test Pod—do not confuse DNS failures with ingress denials. A Pod in another namespace without allow rules behaves similarly. NetworkPolicy drops commonly manifest as client **timeouts**, though exact errors depend on the CNI; do not treat timeout as the sole proof.

### 17.6. Test Matrix

| Source | Destination | Expected | Condition |
|---|---|---|---|
| `shop-frontend/app=web` | `order-api:8080` | ALLOW | Both `web` egress and backend ingress allow |
| `shop-frontend/app=web` | `order-api:9090` | DENY | Other port not opened |
| `shop-frontend/app=untrusted` | `order-api:8080` | DENY | Fails ingress Pod selector |
| Pod from other namespace | `order-api:8080` | DENY | No broader allow policy exists |
| `order-api` | CoreDNS UDP/TCP 53 | ALLOW | DNS policy matches datapath/labels |
| `web` | CoreDNS UDP/TCP 53 | ALLOW | DNS policy matches datapath/labels |
| `order-api` | Private RDS TCP 3306 | ALLOW if configured | Valid IP/egress rule and SG/allowlist |
| `order-api` | Unrelated Pod | DENY | Blocked by backend default-deny egress |
| `order-api` | OSS HTTPS | DENY until egress designed | Do not blindly open Internet 443 |
| Non-lab production Pods | Production flows | UNCHANGED | Scope restricted to lab namespaces |

**Note:** If another existing policy selects the same Pod with broader permissions, union semantics alter actual behavior. Run `kubectl get networkpolicy -A` to verify no unintended allows leak into the lab.

## 18. Diagnosing Connectivity After NetworkPolicy Changes

Troubleshoot from easily verifiable symptoms down to deeper layers:

### 18.1. Pod Fails Name Resolution

Symptom:

```text
curl: Could not resolve host: order-api.shop-backend.svc.cluster.local
```

Check:

1. `/etc/resolv.conf` inside the Pod and the configured DNS IP.
2. CoreDNS / NodeLocal DNSCache Services and health.
3. Whether the DNS egress policy targets the **right source Pod**.
4. Whether selectors match `kube-system` and CoreDNS Pods.
5. Whether UDP/TCP 53 is permitted along the datapath.
6. Whether a Security Group or CNI blocks DNS traffic.

Never tweak TCP 8080 policies before fixing DNS resolution.

### 18.2. DNS Works, Yet TCP Times Out

If `nslookup` returns an IP while `curl` hangs:

- Check **egress NetworkPolicy at the source**.
- Check **ingress NetworkPolicy at the destination**.
- Verify Pod and namespace labels match.
- Check Service `targetPort`, endpoints, and Pod Ready state.
- Check Security Groups/NAT, routing, and kube-proxy/eBPF datapath.
- Test direct Pod IP in the lab to isolate Service routing.
- Confirm CNI enforcement is genuinely active.

### 18.3. TCP Connects, Yet HTTP Returns 401/403

NetworkPolicy operates at L3/L4 and does not generate application-level HTTP 401/403 responses. If TCP succeeds and Spring Boot returns `401 Unauthorized` or `403 Forbidden`, check Spring Security, JWTs/roles, tenant authorization, and API gateways. **Never loosen NetworkPolicies to fix HTTP auth errors.**

A `403` from OSS or RDS access denied points to RAM/bucket policies or SQL grants; diagnose network reachability and data authorization separately.

### 18.4. App Fails Startup After Default-Deny Egress

Spring Boot may fail to:

- Connect to RDS when initializing HikariCP.
- Fetch temporary RAM role/STS credentials.
- Ship logs/traces to SLS.
- Reach Redis, MQ, or Config Services.
- Download OSS objects on startup.
- Resolve internal DNS.

Pinpoint the failing dependency and add the **narrowest** allow rule at the right layer; never leave `allow all egress` in production unreviewed.

### 18.5. NetworkPolicy Exists Yet Blocks Nothing

Critical checklist:

1. Confirm `kubectl get netpol` targets the right namespace.
2. Verify Pod labels match `podSelector`.
3. Confirm test traffic does **not** use `hostNetwork` or special node sources.
4. Check for broader sibling policies allowing the traffic.
5. Verify CNI mode/version actually enforces both ingress and egress.
6. Check for unexpected NAT/Service IP rewrites or multi-interface Pods.
7. Test normal Pods across two distinct nodes in the lab.
8. If unenforced, **treat isolation as inactive** and fix CNI/architecture first.

Having a `NetworkPolicy` stored in etcd **proves nothing about live security enforcement**.

### 18.6. Quick Cause Lookup Table

| Symptom | Typical Cause | Check First |
|---|---|---|
| Request times out after default-deny | Egress or ingress missing allow rule | Both-side policies + labels + ports |
| DNS resolution errors | CoreDNS/NodeLocal DNS not allowed | DNS endpoint, port 53, CNI |
| Stranger Pod still reaches API | Broad/OR peer, CNI not enforcing | YAML structure and NetworkPolicy support |
| `web` cannot reach backend 8080 | Rule only opened one direction | `web` egress and API ingress |
| ALB returns 503 after policy | Health/target ingress blocked, target unready | ALB traffic source + health checks |
| RDS times out after policy | Wrong egress CIDR or SG block | Endpoint/IP, network rules, RDS allowlist |
| OSS 403 | Permissions/URL/KMS or auth | RAM/STS/bucket policy and request ID |
| OSS timeout | Bad DNS/egress/NAT/endpoint | Routes, policies, CNI, proxy |
| Policy misses new Pods | Label mismatch or wrong namespace | Selectors and admission rules |
| Debug Pod unexpectedly allowed | Spoofed label or broad allow policy | RBAC, labels, union rules |
| Service connection behaves differently from Pod IP | NAT/datapath or Service endpoints | CNI support, ClusterIP, EndpointSlice |
| Missing flow logs | Observability disabled or unsupported | CNI flow logs, audits, monitoring |

## 19. Spring Boot's Role in Defense in Depth

NetworkPolicy narrows the network surface, yet cannot protect business data against an authorized caller Pod.

### 19.1. Never Trust Internal Requests Blindly

`order-api` must still authenticate and authorize business actions:

- Validate tokens or workload identities.
- Enforce per-tenant/per-user order read/write permissions.
- Lock down admin endpoints.
- Apply rate limits, timeouts, input validation, and auditing.
- Never trust a raw `X-Tenant-ID` HTTP header as proof of ownership.
- With mTLS/service mesh, verify certificate identities independently of labels.
- Scrub sensitive fields from logs and error payloads.

Permitting `web` to reach TCP 8080 via NetworkPolicy **does not mean every HTTP call from `web` is authorized**.

### 19.2. Actuator Endpoints

Spring Boot Actuator may expose:

```text
/actuator/health
/actuator/health/liveness
/actuator/health/readiness
/actuator/metrics
/actuator/prometheus
```

Never expose `/actuator/**` publicly on API ports. Consider a dedicated management port, authentication, and NetworkPolicies restricting scraping to the monitoring namespace/Pods on that port. For health probes needed by kubelet/ALB, scope ingress accurately. **Do not put admin auth on kubelet health endpoints**, yet keep sensitive details/metrics private.

### 19.3. Accessing RDS/OSS from Spring Boot

- RDS: network allow + DB principal/SQL grants + TLS.
- OSS: network allow + RAM role/temporary credentials + bucket/object policies.
- MQ: network allow + broker auth + consumer permissions.
- SLS: network allow + scoped credentials and pipeline access.
- Workload identity: proper runtime ServiceAccount/RAM config, never hardcoded AccessKeys.

If the failure is IAM/authorization, widening NetworkPolicy egress won't fix it. If the network blocks packets, rotating DB passwords won't fix it.

## 20. From Default-Deny to Practical Zero-Trust Policies

Production architectures need not start with hundreds of policies overnight. Roll out in incremental phases:

### 20.1. Step A — Inventory Current Flows

Map **who calls whom** from app traces, service metadata, and flow logs if available:

| Workload | Source Namespace | Destination | Port/Protocol | Purpose | Owner |
|---|---|---|---|---|---|
| `web` | `shop-frontend` | `order-api` Pod | TCP 8080 | Business API | Web team |
| `order-api` | `shop-backend` | CoreDNS | UDP/TCP 53 | DNS | Platform |
| `order-api` | `shop-backend` | RDS | TCP 3306 | Database | Order team |
| `order-worker` | `shop-backend` | MQ broker | Service port | Consume messages | Order team |
| `order-worker` | `shop-backend` | OSS | HTTPS/approved path | Invoices | Order team |
| `monitor-agent` | `observability` | Prometheus endpoint | Approved port | Scraping | Platform |

Without knowing sources and destinations, you lack data for strict allow-lists. Never default to "all Pods in namespace" as a lazy shortcut.

### 20.2. Step B — Enforce on Small Workloads/Namespaces First

Start with a service having few dependencies, separating ingress and egress. Canary and test before expanding across the namespace once DNS, monitoring, APIs, and external services are covered.

### 20.3. Step C — Standardize Policy Ownership

Every policy should document:

- Owner, purpose, and ticket/change ID.
- Pod/namespace selectors and rationale for label choices.
- Source/destination dependencies and protocols/ports.
- Matching allow/deny tests.
- CNI dependencies and ALB/DNS specifics.
- Rollback plan and post-rollout metrics.
- Review/sunset date for stale rules.

### 20.4. Step D — Audit Drift

Monitor for:

- Someone adding a policy allowing all namespaces.
- Namespace label edits widening policy scope.
- Workloads changing `app` labels and falling out of protection.
- CNI upgrades altering enforcement semantics.
- New node pools running a different networking mode.
- Pods using `hostNetwork` or extra privileges outside baseline.
- VPC/Security Group rules looser than reviewed Kubernetes policies.

Combine Kubernetes audit logs, Alibaba Cloud ActionTrail (for covered cloud resources), and policy engines. Do not assume ActionTrail logs every Kubernetes object change unless audit integration is enabled.

## 21. Observability, Testing, and Troubleshooting

### 21.1. Key Metrics to Track

- Inter-service timeout and connection-refused counts.
- Spring Boot HTTP 5xx and p95/p99 latency after policy changes.
- DNS lookup errors and resolution latency.
- Connection failures to RDS/OSS/MQ.
- Ready Pod counts and ALB healthy target counts.
- Retry storms or queue backlogs triggered by network drops.
- CNI policy enforcement/drop counters or flow logs **if supported by plugin**.
- Out-of-band policy or label edits.
- Node CPU/memory and network throughput impact from logging/inspection.
- Log ingest, NAT, traffic, node/ENI capacity, and monitoring spend.

**Never assume every ACK cluster includes drop counters or Hubble/flow logs out of the box.** Availability varies by CNI plugin/version; where absent, rely on authorized synthetic probes and app metrics.

### 21.2. Synthetic Allow/Deny Probes

Periodic verification:

```text
ALLOW: web -> order-api TCP 8080
ALLOW: order-api -> DNS
ALLOW: order-api -> RDS via approved network path

DENY:  untrusted -> order-api TCP 8080
DENY:  web -> order-api TCP 9090
DENY:  order-api -> unrelated Pod/network
```

**A test suite containing only "allowed" cases never proves isolation.** Include deterministic denied cases running from non-exempt Pods.

### 21.3. CI/CD and Staging Checks

- Validate Kubernetes YAML against target version schemas/admission.
- Lint selectors, namespace labels, and overly broad CIDRs.
- Reject new policies allowing `0.0.0.0/0` or wildcard namespaces without formal exceptions.
- Run network integration tests in staging using the same CNI mode as production.
- Test scale-outs and label changes.
- Verify policies do not break DNS, ALB readiness, or telemetry.
- Diff policies in Git with owner code-review gates.
- Never rely on `dry-run` alone to certify datapath enforcement.

## 22. Rollout, Rollback, and Emergency Access

Although the API server accepts a NetworkPolicy immediately, nodes/CNIs can converge at slightly different speeds. Roll out to production in verifiable stages.

### 22.1. Recommended Rollout Plan

1. Snapshot current manifests and policy ownership.
2. Verify context, namespaces, and live selectors.
3. Deploy **allow rules first** for known dependencies.
4. Test in staging with matching CNI mode.
5. Canary one namespace or workload rather than flipping the whole cluster.
6. Enable isolation one direction at a time while watching DNS, DB, MQ, ALB, and telemetry.
7. Run both allow and deny checks from authorized and unauthorized Pods.
8. Expand scope gradually; log timestamps and baseline metrics.
9. Set tight alerts during change windows.
10. Keep rollback manifests and authorized responders ready.

If default-deny breaks an API, **restore the prior policy** or add the reviewed minimal allow rule. Avoid wiping every policy in a namespace and leaving services wide open without review.

### 22.2. Lab Inspection and Rollback Commands

```bash
# Inspect existing policies before applying reviewed files
kubectl get networkpolicy -n shop-backend
kubectl get networkpolicy -n shop-frontend

# Validate manifest/admission if permissions and API support it
kubectl apply --dry-run=server -f ./network-policies.yaml

# Apply only in an approved lab
kubectl apply -f ./network-policies.yaml

# To roll back an experimental lab policy, delete only the specific test policy:
kubectl delete networkpolicy backend-default-deny -n shop-backend
```

**Note:** That final delete targets **one** specific lab policy. Never run it reflexively in production. Deleting `default-deny` can expose workloads if no fallback baseline policy remains. Manage production rollbacks via GitOps/IaC and controlled emergency runbooks.

### 22.3. When Orchestration Cannot Reach Pods

Keep management channels independent of blocked app-to-app paths: managed Kubernetes API/CLI, valid RAM/RBAC/SSO, centralized logs, and control-plane policy updates. Never build a public `/internal/disable-firewall` endpoint to avoid lockouts—that creates a severe backdoor.

If a policy blocks Pods from fetching credentials or DNS, operators must be able to fix the policy from the control plane without needing `exec` into broken Pods.

## 23. What NetworkPolicy Cannot Do

| Requirement | Why Standard NetworkPolicy Falls Short | Complementary Layer |
|---|---|---|
| "Only `ADMIN` role calls `/orders/refund`" | L3/L4 lacks HTTP path/JWT inspection | Spring Security / API gateway |
| "Only reach `oss-region.example`, whose IPs rotate" | Standard API has no FQDN peers | Egress proxy or supported CNI extension |
| "Encrypt microservice traffic" | Allow/deny does not provide TLS | TLS/mTLS, service mesh if warranted |
| "Rate-limit requests/second" | No HTTP rate limiting | API gateway / ingress / app |
| "Block all `hostNetwork` process traffic" | NetworkPolicy primarily targets Pod networks, with plugin caveats | Node/VPC SGs, host hardening |
| "Enforce OSS object permissions" | Unaware of buckets/prefixes | RAM/STS/bucket policies |
| "Block dangerous SQL queries" | Unaware of SQL and DB grants | RDS user privileges, app validation |
| "Isolate tenant A data from tenant B" | Same API port serves multiple tenants | App authorization, IAM/data isolation |
| "Block all cloud metadata egress" | Metadata/node/link-local have special semantics | Metadata protection and cloud identity controls |
| "Restrict by Kubernetes Service name" | Matches Pods/IPs, not DNS names | Endpoint selectors, egress gateway |

**Summary:** NetworkPolicy is one building block of zero-trust networking—not "complete zero trust" out of a handful of YAML files.

## 24. Performance, Operations, and Cost on ACK

Creating many NetworkPolicies does not incur a per-policy surcharge on ACK clusters, yet enforcement and observability can introduce:

- CPU/memory overhead in the CNI, eBPF, or iptables datapath.
- Connection setup or throughput/latency shifts in certain setups.
- Flow logging ingest, indexing, and query costs in SLS/Prometheus.
- HA and autoscaling compute for egress gateways, NAT Gateways, firewalls, or proxies.
- ECS node pools, Pod ENIs/IP capacity, and subnet/vSwitch IPs if required by the plugin.
- Cross-Zone, cross-Region, or Internet traffic fees if proxies detour routes.
- Operational effort for rule reviews, drift audits, and incident response.

**Never guess pricing for Terway, ALB, NAT, Managed Service for Prometheus, or SLS** without checking current regional product terms.

### 24.1. Estimating Headroom

Tight network policies reduce risk without needing to overload the cluster with proxies, sidecars, or log shippers. Measure:

```text
Compare before and after:
  request latency p95/p99
  DNS lookup latency/error rate
  RDS/OSS/MQ connection success rate
  CNI datapath CPU/memory (if measurable)
  log ingest volume and cost
  Ready Pod count / error rate
```

Run bounded load tests in staging holding workloads constant before/after. Changing CNI mode, NetworkPolicies, proxies, and instance types simultaneously makes attributing performance shifts impossible.

### 24.2. Controlling Rule Sprawl

- Organize rules by owner/service rather than one giant manifest.
- Use stable labels; avoid static Pod IPs.
- Avoid thousands of redundant peers when clean namespace/workload boundaries work.
- Remove duplicate allows and orphaned policies after retiring apps.
- Set review expiration dates on `0.0.0.0/0` exceptions.
- Check CNI version support and scale/quota limits as policies and endpoints grow.

## 25. Mini-Project: Network Segmentation for `order-service`

**Prompt:** A SaaS platform on Alibaba Cloud comprises:

- `web` in `shop-frontend`, exposed via ALB.
- Spring Boot `order-api` in `shop-backend`.
- `order-worker` in `shop-workers`, consuming broker messages.
- RDS in VPC storing order metadata.
- OSS storing invoices and images.
- Metrics/tracing in `observability`.
- Multiple tenants sharing the API, with data access controlled by the application.

Design NetworkPolicies following **default-deny, open only required flows**.

### 25.1. Required Deliverables

1. **Threat model:** Which services could a compromised Pod reach before vs. after isolation?
2. **Dependency matrix:** Source namespace/Pod, destination, port/protocol, owner, business justification.
3. **CNI preflight:** Evidence of ACK NetworkPolicy support, version, and datapath.
4. **Policies:** Namespace or workload default-deny, frontend→API ingress, and realistic egress for DNS, DB, MQ, and OSS.
5. **ALB plan:** Identify real request sources, target health checks, and frontend flow without over-broad guessing.
6. **Java security:** Explain why NetworkPolicy does not replace JWT/role/tenant authorization.
7. **Observability:** Metrics, connection checks, logs, alerts, and incident runbook.
8. **Rollout/rollback:** Approvers, canary scope, automatic stop conditions.
9. **Cost/operations:** CNI/egress proxy/flow-logging impact, review cadence, cleanup.
10. **Acceptance tests:** At least 3 ALLOW tests, 3 DENY tests, 1 DNS test, 1 RDS/OSS test, and 1 policy-drift test.

### 25.2. Troubleshooting Scenarios in the Project

**Scenario A:** Frontend reaches the API by Pod IP yet fails via Service DNS. Separate name resolution, Service endpoints, ClusterIP/NAT, and policy enforcement.

**Scenario B:** `order-api` reached RDS before default-deny, then timed out afterward. Fix the narrow egress path, RDS endpoint/SG, and IP-change handling without opening the Internet.

**Scenario C:** `untrusted` Pod still reaches `order-api` after `backend-default-deny` is created. Investigate selectors, policy unions, CNI enforcement, and `hostNetwork` exceptions.

**Scenario D:** ALB targets go unhealthy post-policy. Inspect actual ingress packet sources, `targetPort`, health probes, and Security Groups rather than assuming the controller Pod sends traffic.

**Scenario E:** Worker uploads to OSS over HTTPS whose IPs rotate. Explain why standard NetworkPolicy struggles with "allow FQDN," propose an egress gateway or supported alternative, and design failover tests.

**Pass criteria:** Learners prove via live results that policies use **accurate selectors**, are **genuinely enforced by CNI**, **block unintended traffic**, **preserve DNS/ALB/RDS/OSS**, and include tested rollback and monitoring.

## 26. Production Deployment Checklist

- [ ] Verified ACK cluster edition, Kubernetes version, CNI mode, and NetworkPolicy enforcement.
- [ ] Datapath tests prove policies actually block/allow traffic rather than just sitting in YAML.
- [ ] Dependency graph includes DNS, ALB/ingress, RDS, OSS, MQ, logging, and credential endpoints.
- [ ] Namespaces, workload labels, and ownership standardized and protected by RBAC/admission.
- [ ] Appropriate ingress and egress default-deny policies staged for rollout.
- [ ] Every allow rule documents source, destination, protocol, port, and business reason.
- [ ] Reviewed AND/OR nesting of `namespaceSelector` and `podSelector`.
- [ ] Verified no sibling policies unintentionally widen permissions.
- [ ] DNS rules tested against CoreDNS or NodeLocal DNS per live cluster setup.
- [ ] Service/ClusterIP/NAT behavior validated on the ACK datapath.
- [ ] ALB traffic and health probes verified from real source paths.
- [ ] RDS/OSS egress avoids fragile hardcoded IPs or unreviewed wildcards.
- [ ] VPC Security Groups, routes, NAT, and RDS allowlists align with NetworkPolicy.
- [ ] Spring Security, RAM/STS, and database grants enforced independently.
- [ ] `hostNetwork`, privileged Pods, node metadata, and CNI exceptions audited.
- [ ] Tested same-node, cross-node, unauthorized-namespace, and mismatched-label flows.
- [ ] Synthetic ALLOW/DENY probes and post-rollout alerts active.
- [ ] Every policy records owner, version, purpose, test evidence, and rollback plan.
- [ ] Manifests managed via GitOps/IaC with restricted edit rights.
- [ ] Rolled out per namespace/canary rather than flipping cluster-wide deny-all at once.
- [ ] Evaluated CPU/latency, flow logs, and egress/monitoring costs.
- [ ] Emergency runbook ready without creating public backdoors.
- [ ] Re-run NetworkPolicy verification tests after any ACK/CNI/node-pool upgrade.

## 27. Review Questions

1. Why does separating workloads into two namespaces not provide network isolation?
2. How does NetworkPolicy differ from VPC Security Groups and Spring Security?
3. When does a Pod become ingress-isolated or egress-isolated?
4. Why cannot `default-deny` override an allow rule from another policy?
5. Inside `from`, does a single peer containing both `namespaceSelector` and `podSelector` act as AND or OR?
6. Why does splitting them into two separate `from` items grant broader access?
7. What effect does a policy with `policyTypes: [Ingress, Egress]` and zero ingress/egress rules have?
8. To let `web` call `order-api` when both sides enforce default-deny, which directions need allow rules?
9. Why is `kubectl apply` succeeding insufficient to prove ACK enforces policies?
10. When can a Pod fail to resolve Service DNS even though TCP 8080 is allowed?
11. Which assumptions about DNS peers change when NodeLocal DNSCache is active?
12. Can NetworkPolicy select a Kubernetes Service directly by name?
13. Why can an `ipBlock` targeting a single RDS IP break during failover?
14. Can standard NetworkPolicy directly allow an `oss-cn-...` hostname?
15. Why does opening TCP 443 to `0.0.0.0/0` fail to restrict traffic solely to OSS?
16. If TCP 8080 connects yet HTTP returns 403, is NetworkPolicy to blame?
17. Why might the ALB controller Pod not be the actual source of ALB traffic reaching app Pods?
18. What risks come from treating labels like `app=web` as security identities?
19. What limitations do `hostNetwork` and metadata services pose to policy assumptions?
20. Why must you run DENY tests from untrusted Pods rather than only ALLOW tests?
21. How do Kubernetes NetworkPolicy, RDS allowlists, and RAM OSS policies work together?
22. If default-deny egress disconnects the SLS agent, which layers should you inspect?
23. Which metrics detect policy-induced latency without disabling security?
24. When a new policy triggers ALB 503 errors, what is the safe rollback procedure?
25. Should NetworkPolicy replace service-to-service mTLS and tenant authorization? Why or why not?

## 28. Official Documentation to Cross-Check

Consult documentation matching your exact Kubernetes and Alibaba Cloud ACK versions:

- **Kubernetes — Network Policies:** standard API, ingress/egress, isolation, additive semantics, selectors, `ipBlock`, and NAT caveats.
- **Kubernetes — Namespaces, Services, and EndpointSlices:** labels, Service discovery, ClusterIP routing, endpoints.
- **Kubernetes — RBAC, Admission Controllers, and Pod Security:** protecting Pod creation, label edits, policies, and privileged workloads.
- **Kubernetes — DNS for Services and Pods:** CoreDNS/NodeLocal DNSCache, search domains, service naming.
- **Alibaba Cloud ACK — Networking / Terway / NetworkPolicy:** supported modes, CNI plugin versions, enforcement limits, enablement and testing guides.
- **Alibaba Cloud ACK — ALB Ingress Controller / Service Load Balancing:** backend traffic paths, target health, Security Groups, load balancer integration.
- **Alibaba Cloud VPC / ECS Security Groups / NAT Gateway / Pod ENI:** routing, subnets/vSwitches, public/private endpoints, network segmentation.
- **Alibaba Cloud RDS / OSS / RAM/STS / KMS:** egress endpoints, DB allowlists, object permissions, temporary credentials.
- **Alibaba Cloud monitoring / SLS / Prometheus:** network flow observability where supported, app logs, alerts, costs.
- **Spring Boot / Spring Security / Actuator:** health probes, authorization, timeouts, Java client connections, internal endpoint protection.

**Key principle:** NetworkPolicy declares **which Pods may connect where at the network layer**; the CNI determines **whether those rules are actually enforced on the datapath**; and Spring Boot, RAM, RDS/OSS, and cloud layers decide **who is allowed to do what with the data**. Solid design blocks unwanted traffic while keeping DNS, health checks, legitimate dependencies, monitoring, and rollbacks intact.
