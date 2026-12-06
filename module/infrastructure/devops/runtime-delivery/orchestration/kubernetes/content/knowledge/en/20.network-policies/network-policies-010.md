# Limitations Regarding Encryption, Application Authentication, and Plugin-Dependent Behavior

A team deploys an API processing customer data on Kubernetes and creates a `NetworkPolicy` allowing only frontend Pods to access the backend on TCP/8080. Tests show Pods from other groups time out; operations concludes: “The backend is secured, traffic is definitely encrypted, and only authorized users can call it.” That conclusion is **wrong on two critical counts**: NetworkPolicy does not automatically enable TLS/mTLS, nor does it inspect user identity or permissions inside HTTP requests. It can also be wrong on a third count if **the CNI/network plugin does not enforce NetworkPolicy**: the API server can still accept YAML while packets remain unblocked.

In Kubernetes, **NetworkPolicy is an API describing network flow policies, primarily at the IP/transport (L3/L4) layer**. It selects Pods and specifies which ingress/egress connections are **allowed** by peer sets, protocols, and ports. This mechanism is valuable for reducing lateral movement and limiting unnecessary exposure between workloads, yet it does not replace encryption, authentication, authorization, application validation, certificate management, or Kubernetes permission governance.

This lesson belongs to the **NetworkPolicy** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, tied to mastering Kubernetes orchestration from Pods/Deployments/Services to networking, scheduling, RBAC, and autoscaling, while deploying, updating, monitoring, and troubleshooting workloads according to **desired state and safe operational principles**.

**After this lesson, you will:**

- Accurately state the protection scope and limitations of standard Kubernetes NetworkPolicy.
- Distinguish **network reachability**, **encryption**, **server/client identity**, **application authentication**, and **authorization**.
- Understand why “having a NetworkPolicy object” does not mean the CNI has **enforced** the rules.
- Analyze differences across Pod/Namespace/IP selectors, unions of allow policies, and bidirectional ingress/egress.
- Know where behavior depends on the CNI: Service IP/NAT, `ipBlock`, node/`hostNetwork`, DNS, IPv4/IPv6, named ports, `endPort`, and special packet handling.
- Recognize differences between standard NetworkPolicy and **FQDN, L7 HTTP, eBPF, service mesh**, or cloud firewall policies.
- Apply a defense-in-depth model across Pods, Services, Ingress/Gateway, TLS/mTLS, Secrets, RBAC, and applications.
- Practice safely with a web backend and two clients in a dedicated namespace: observe allow/deny, inspect additive policies, DNS/egress, and verify plugin enforcement.
- Investigate incidents like “applied policy yet traffic still passes” or “applied default-deny and app lost DNS.”

> **Foundational principle:** NetworkPolicy answers “**which network flows are allowed to/from a Pod?**”—it does not answer “**is the data encrypted?**”, “**is this the exact trusted user/service identity?**”, or “**is this request authorized to read record X?**”

## 1. Protection layers diagram: where does NetworkPolicy sit?

~~~mermaid
flowchart LR
    CLIENT["Client / Source Pod"] -->|"Network flow TCP/UDP..."| NP["NetworkPolicy enforced by CNI"]
    NP -->|"Allows or disallows connection"| TLS["TLS/mTLS or encryption at another layer"]
    TLS --> AUTHN["Authentication: who is calling?"]
    AUTHN --> AUTHZ["Authorization: what may they do?"]
    AUTHZ --> APP["Application: processes request/data"]
~~~

The diagram illustrates **responsibilities**, not a mandatory pipeline with an identical order for every dataplane. TLS may terminate at a Gateway, service mesh proxy, or the application; L3/L4 policy may be enforced at the Pod interface, node, eBPF hook, or elsewhere. What stays constant is that **NetworkPolicy does not automatically supply the missing layers**.

| Security question | Primary mechanism | Does standard NetworkPolicy handle it itself? |
| --- | --- | --- |
| Can a Pod in namespace A open TCP to a Pod in namespace B on port 8080? | Ingress/egress NetworkPolicy if enforced by plugin | **Yes**, within supported selectors/protocols |
| Are packets encrypted against eavesdropping in transit? | TLS, mTLS, IPsec/WireGuard, or designed encryption mechanism | **No** |
| Is the backend truly the intended server rather than spoofed? | TLS/mTLS certificate verification, service identity | **No** |
| Which user is the client calling as? | OIDC/OAuth2, JWT verification, session authentication | **No** |
| Is that user allowed to read invoice 123? | Application authorization, app RBAC/ABAC, policy engine | **No** |
| Does a ServiceAccount have permission to read Kubernetes Secrets? | Kubernetes RBAC/admission | **No** |
| Block HTTP `POST /admin` while allowing `GET /health`? | L7 proxy/Gateway/service mesh/app policy | **No** in standard NetworkPolicy |
| Allow connections only to `api.vendor.example` by DNS name? | FQDN-aware extension/proxy/egress gateway | **No** in standard NetworkPolicy |
| Allow or block pod-to-pod at L3/L4 by labels? | CNI with NetworkPolicy enforcement | **Yes**, if the plugin enforces accurately |

A connection allowed by policy can still receive HTTP 401/403 from the application; conversely, a request with a valid JWT can still time out because NetworkPolicy blocks it. Those are **two independent outcomes**.

## 2. NetworkPolicy API and conditions for it to take effect

Kubernetes defines the namespaced resource:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-frontend
  namespace: app-prod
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Meaning in namespace `app-prod`:

1. `spec.podSelector` selects **target Pods with `app=web`** in the NetworkPolicy's namespace.
2. Because the policy selects the `Ingress` direction, target Pods become **ingress-isolated** under NetworkPolicy: ingress traffic is only allowed if it matches **at least one ingress rule of an applicable NetworkPolicy**.
3. The rule allows `role=frontend` Pods in **the same namespace** to call TCP/8080 on `app=web` Pods.
4. This policy **does not automatically restrict egress** of `app=web` Pods. Egress is an independent direction.
5. This policy **does not install a firewall by itself**; the cluster needs a CNI/network plugin supporting enforcement.

### 2.1. Having an API object does not guarantee packets are blocked

The Kubernetes API server stores the NetworkPolicy resource and validates its schema. It **does not run a network enforcement engine itself**. A CNI that does not support or has not enabled policy enforcement can let Pods communicate normally even while `kubectl get networkpolicy` displays the policy.

To call a deployment successful, you must verify **both**:

- **Desired state:** NetworkPolicy exists, selectors/rules are right, Pod labels and namespaces are right.
- **Observed data plane:** allowed traffic still passes, disallowed traffic is genuinely blocked, across the right ingress/egress paths, IPv4/IPv6, and Service/Pod IPs.

A test on a simulated cluster/Minikube/managed cloud does not prove every CNI on every cluster behaves identically. Before choosing policies as a security boundary, check the compatibility matrix, plugin version, and implementation requirements.

### 2.2. NetworkPolicy's scope is Pods, not Service objects

A NetworkPolicy resource is created in a namespace and **selects Pods in that namespace**. Peer selection can refer to Pods in other namespaces using `namespaceSelector`. The standard API **has no fields**:

~~~yaml
# NOT valid NetworkPolicy schema:
egress:
  - to:
      - serviceName: payments
      - fqdn: api.vendor.example
~~~

This is an **intentionally invalid** example solely to recognize non-existent fields. If you want egress by Service name or DNS domain, you need a dedicated plugin/proxy/Gateway solution, rather than inventing fields inside `networking.k8s.io/v1`.

## 3. Isolation model and additive allow rules

Standard NetworkPolicy is not an ordered firewall list like “rule 1 deny, rule 2 allow.” It uses **directional isolation** and **sets of additive allow permissions**.

### 3.1. When no policy selects a Pod

If no NetworkPolicy selects a Pod for the corresponding ingress or egress direction, under NetworkPolicy API semantics that Pod is **not isolated by NetworkPolicy in that direction**. This does not mean traffic is guaranteed to pass: cloud firewalls, plugin-specific NetworkPolicies, service meshes, node routing, and app listeners can still block it.

### 3.2. Default deny ingress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: sandbox-demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

`podSelector: {}` selects **all Pods in namespace `sandbox-demo`**. Because the policy creates ingress isolation without ingress allow rules, ingress traffic is blocked per NetworkPolicy, excluding node/implementation-level exceptions that must be evaluated separately.

### 3.3. Default deny egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: sandbox-demo
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

When applied and enforced by the plugin, all Pods in this namespace become egress-isolated. **DNS, calls to other Services, registry/API access from inside Pods, and all outbound dependencies can be affected**. Use only after having an inventory of allowed flows, observability, and rollback.

### 3.4. Default deny both directions

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: sandbox-demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

These policies isolate Pods in the selected directions; **they do not prevent administrators from accessing the API server or directly revoke Kubernetes RBAC permissions**. Node/`hostNetwork` traffic has implementation-dependent rules and exceptions; do not treat this as an absolute network sandbox.

### 3.5. Two policies selecting the same Pod: allow permissions are unioned

Suppose policy A lets frontend call `web:8080`; policy B lets monitoring call `web:9090`. For the same `web` Pod, both rule sets **merge via union**:

~~~text
Policy A: allow frontend → web:8080
Policy B: allow monitoring → web:9090
---------------------------------
Result: both flows are allowed if other conditions are met.
~~~

There is no concept of “newer policy overrides older policy” or “default-deny takes higher priority than allow.” Default-deny creates isolation; allow rules in other policies can still open flows.

### 3.6. Pod A → Pod B connection requires both sides to agree

~~~mermaid
flowchart LR
    A["Pod A"] --> EA{"Is A's egress allowed?"}
    EA -->|"Yes"| IB{"Is B's ingress allowed?"}
    IB -->|"Yes"| B["Pod B receives traffic if app/network OK"]
    EA -->|"No"| DROP["Drop/deny"]
    IB -->|"No"| DROP
~~~

If A is **not egress-isolated**, it needs no separate egress allow policy; same if B is **not ingress-isolated**. However, when both are isolated in their respective directions, both **A's egress** and **B's ingress** must allow. Beyond NetworkPolicy, there are also routing, TLS, application listeners, proxies, and infrastructure policies.

## 4. Selector semantics: Pod, Namespace, IP, and AND/OR operators

Wrong selectors are a common cause of policies being too broad or too narrow. In particular, distinguish **one peer element** from **two separate peer elements**.

### 4.1. `podSelector` without `namespaceSelector`

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
~~~

A peer `podSelector` without `namespaceSelector` selects `role=frontend` Pods **in the policy's namespace**.

### 4.2. `namespaceSelector` without `podSelector`

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
~~~

Selects **all Pods belonging to namespaces** with label `team=payments`, not just Pods with a specific app name. Namespace labels should not be applied arbitrarily by tenants if they impact network permissions.

### 4.3. AND: inside the same peer entry

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
        podSelector:
          matchLabels:
            role: api
~~~

This is **AND**: the Pod must belong to a namespace labeled `team=payments` **and** the Pod must carry label `role=api`.

### 4.4. OR: two separate peer entries

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
      - podSelector:
          matchLabels:
            role: api
~~~

This is **OR**: allows all Pods in `team=payments` namespaces **or** `role=api` Pods in the policy's namespace. Only indentation/leading dashes differ, yet the trust boundary changes dramatically.

### 4.5. `ipBlock` and `except`

~~~yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.128/25
    ports:
      - protocol: TCP
        port: 443
~~~

Example uses documentation IP ranges, not a real Internet destination. It allows TCP/443 egress to IPs in `203.0.113.0/24`, excluding the `203.0.113.128/25` half, if implemented properly by the dataplane. `except` only excludes sub-CIDRs belonging to `cidr`; it does not express “deny before allow” in rule ordering.

**Do not use `ipBlock` to select in-cluster Pod IPs** when `podSelector`/`namespaceSelector` can be used. Pod IPs change, IP ranges can overlap, Service translation alters visible addresses, and how the policy engine handles `ipBlock` for Pod traffic can depend on the plugin. For some plugins, `ipBlock` is primarily useful for traffic to/from IP ranges **outside the cluster** under supported models.

### 4.6. Named ports and port ranges

NetworkPolicy `ports[].port` can be numeric or a named port where supported. Names usually resolve against the container port of the **target Pod** for the relevant traffic; verify behavior with your plugin/version, especially for egress named ports and mixed endpoints.

~~~yaml
ports:
  - protocol: TCP
    port: http
~~~

Some versions support `endPort` to declare a numeric port range (e.g., 8000–8010); conditions and plugin enforcement may vary:

~~~yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
~~~

Do not assume every older CNI handles named ports, `endPort`, or SCTP identically just because the API server accepts the manifest.

## 5. NetworkPolicy does not encrypt data

### 5.1. “Allowed connection” does not mean “secure connection”

Suppose:

~~~text
Pod frontend → TCP/8080 → Pod backend
NetworkPolicy: only frontend can open TCP/8080 connections.
Backend app: plaintext HTTP, no TLS.
~~~

The policy can stop other Pods from initiating connections to the backend, yet the HTTP bytes between the two Pods **remain plaintext** per the application protocol. Any component capable of observing packets along the path, having high enough kernel/node privileges, or controlling underlying infrastructure can read the contents depending on the threat model and other encryption layers.

**CNI policy enforcement does not automatically add TLS handshakes, certificates, key exchange, or encryption at rest.**

### 5.2. TLS at Ingress/Gateway does not guarantee TLS to the backend

~~~mermaid
flowchart LR
    U["User browser"] -->|"HTTPS/TLS"| G["Ingress/Gateway terminates TLS"]
    G -->|"May be plaintext HTTP"| S["Service → Backend Pod"]
    NP["NetworkPolicy"] -.->|"L3/L4 allow/deny"| S
~~~

An `HTTPS listener` proves (if properly configured) TLS on the client→Gateway hop. It **does not by default guarantee** the Gateway→backend hop is encrypted. Backend TLS/mTLS can be deployed using Gateway API/backend TLS policies, mesh, or appropriate app protocols, but that is a **separate configuration requiring verification**.

If Gateway/Ingress routes to backend Service TCP/8080 while the backend uses HTTP, a `NetworkPolicy` selecting port 8080 still does not turn HTTP into HTTPS.

### 5.3. Application-level TLS and mTLS

| Mechanism | What does it provide? | What does it NOT supply on its own? |
| --- | --- | --- |
| **TLS server authentication** | Encryption in transit and client verifies server certificate if configured properly | Authenticating which user/service the caller is |
| **mTLS** | Mutual certificate authentication and encryption on both sides | Authorization per record/HTTP operation at the business layer |
| **Service mesh mTLS** | Identity/traffic protection via configured mesh proxies or dataplane | Automatically protecting bypass/`hostNetwork` paths if not enforced consistently |
| **CNI IPsec/WireGuard encryption** | Can encrypt network-layer traffic between nodes/Pods within solution scope | App-level TLS identity, JWT auth, end-to-end user authorization |
| **NetworkPolicy** | Blocks/allows network flows by Pod/Namespace/IP/port | TLS, mTLS, identity certificates, encryption at rest |

A CNI having an **encryption feature** (such as IPsec/WireGuard in some networking solutions) does not mean standard Kubernetes `NetworkPolicy` automatically enables that feature. Each capability has its own configuration, key management, protected paths, and limits. Node-to-node encryption may not protect certain intra-node flows or termination points; confirm via plugin docs and tests matching your threat model.

### 5.4. TLS certificates and Secrets still need management

Applications or proxies need certificates with the right SANs/hostnames, trust roots, rotation, private-key protection, and appropriate revocation/expiry mechanisms. K8s Secrets holding key material must be protected by RBAC, encryption at rest, and secret management. NetworkPolicy does not stop someone permitted to read the Kubernetes API from fetching Secrets directly; nor does it protect credentials logged to output or baked into images.

## 6. NetworkPolicy does not authenticate or authorize applications

### 6.1. “Pod with right label” differs from “authorized user”

Suppose backend `invoice-api` is allowed by policy only for `role=frontend` Pods on TCP/8080. That tells you nothing about whether the request:

~~~http
GET /invoices/123 HTTP/1.1
Host: invoice-api
Authorization: Bearer <TOKEN>
~~~

is valid. The app must still verify the token, issuer/audience, expiry, signature, scopes/claims, and which tenant's invoices may be read. Blocking Pods with the wrong label cannot replace those checks.

**Do not put real credentials into labs or tests.** `<TOKEN>` is a placeholder explaining request structure, not a valid token example.

### 6.2. Network peer identity is not end-user identity

Even when the dataplane knows the source Pod IP/namespace label, it might belong to:

- A reverse proxy serving **thousands of users**.
- A batch job granted L4 backend access that is only supposed to perform certain operations.
- A compromised Pod sending unauthorized requests from an allowed network identity.
- A Pod with a valid ServiceAccount that lacks permission to read another tenant's data.

Therefore, application authorization must check **end-user identity** and **object-level permissions**, rather than merely trusting that the source network is on the allowlist.

### 6.3. Kubernetes RBAC differs from NetworkPolicy

| Resource/permission | Mechanism |
| --- | --- |
| Can a ServiceAccount `get secrets` in a namespace? | Kubernetes **RBAC** |
| Can a Pod call TCP/443 to the API server? | NetworkPolicy, CNI, node/firewall rules per scope |
| Is the ServiceAccount token accepted by the API server? | Kubernetes authentication |
| Can a ServiceAccount `create deployment`? | Kubernetes RBAC authorization |
| Can a frontend Pod connect to `invoice:8080` Pod? | Ingress/egress NetworkPolicy |
| Can a user refund a payment? | App authorization/policy engine |

A ServiceAccount without RBAC `list pods` can still make HTTP calls to an app via a Service if networking allows; conversely, a ServiceAccount with `get secrets` permissions may reach the Kubernetes API via another path not restricted by a specific Pod's policy. **Do not treat network segmentation as a replacement for least-privilege RBAC.**

### 6.4. Pod labels are policy inputs; ownership must be governed

If a tenant has permission to create/modify Pods with `role=trusted` in a namespace relied on by allow policies, that tenant can spin up a Pod inside the allowed peer set. The scope of manipulation depends on RBAC/admission and ownership of labels/Namespaces.

Especially if NetworkPolicy uses `namespaceSelector.matchLabels: trust=internal`, anyone permitted to edit Namespace labels can expand who is allowed. Proper admission policies, namespace ownership management, and RBAC are required; **labels are not themselves unforgeable cryptographic identities**.

## 7. Plugin-dependent behavior: why the same YAML can give different results

CNI is an ecosystem of plugins/dataplanes, not a single engine. A networking solution may use iptables, nftables, eBPF, OVS, cloud-native routing, or a combination of layers. **Kubernetes NetworkPolicy describes common intent**, while enforcement resides in a supporting implementation.

### 7.1. Differences that must be verified

| Area | Issue | What NOT to assume |
| --- | --- | --- |
| **Enforcement** | Does the plugin support ingress/egress NetworkPolicy, and is it enabled? | API accepting YAML means it is enforced |
| **Service VIP/NAT** | Does DNAT/SNAT happen before or after the policy engine inspects the packet? | `ipBlock` matches Service IP as expected on every plugin |
| **Node traffic** | How is traffic from host node to Pod or Pod to local node/`hostNetwork` handled? | Default-deny isolates Pods from every process on the node |
| **hostNetwork** | Pods using the host's network namespace lack regular Pod networking | Every policy selecting Pods blocks `hostNetwork` Pods identically to regular Pods |
| **Named ports/endPort** | Does the plugin implement them completely? | Every plugin supports names/ranges identically |
| **IPv4/IPv6** | Which family is the `ipBlock` rule for, and is dual-stack dataplane complete? | IPv4 CIDR blocks IPv6 too |
| **SCTP/UDP/TCP** | Protocol support, conntrack/stateful return traffic | Testing TCP proves UDP/SCTP works |
| **Default-deny + DNS** | Does DNS go to DNS Pods, NodeLocalDNSCache, proxy, or node IP? | Selecting CoreDNS Pods is always enough on every node |
| **Policy propagation** | When Pods/labels/policies change, how fast does the dataplane update? | The very first packet after apply already reflects the policy |
| **Vendor policies** | Custom L7/FQDN/deny-precedence CRDs differ from standard API | Vendor CRDs have identical semantics to Kubernetes NetworkPolicy |

### 7.2. Check the actual CNI, do not guess from cluster name

Common solutions include Calico, Cilium, Antrea, cloud/managed plugins, and multi-component combinations. Do not assert that every installation supports the exact same features simply from the product name. In shared clusters, check platform docs, actual namespaces/DaemonSets, or ask the CNI owner:

~~~bash
kubectl get nodes -o wide
kubectl get networkpolicies -A
kubectl get daemonsets -A
~~~

`get daemonsets -A` may be denied by RBAC. Host access or editing CNI config is not needed to test the lesson lab. Do not delete/restart node agents/network plugins in `kube-system` just to “reset rules.”

### 7.3. Avoid concluding from a single `wget`

If a connection still succeeds after applying a policy, it may be that:

- The plugin does not enforce or the policy has not converged.
- The client is reusing an existing TCP connection/conntrack entry.
- Another NetworkPolicy is additively granting allow permissions.
- The selector does not match the expected Pod/Namespace.
- The client goes via node/proxy/`hostNetwork` or an unintended traffic path.
- Packet matching occurs after NAT/Service translation differently than expected.

To verify, test **new connections**, inspect all policies, Pod/Namespace labels, direct PodIP and Service VIP, and the right dataplane's logging/counters. A single test alone is insufficient to prove consistent enforcement.

## 8. NAT, Service ClusterIP, and `ipBlock`: addresses can change

Suppose a client Pod calls:

~~~text
http://orders:8080/
       ↓ DNS
Service ClusterIP 10.96.18.70:8080
       ↓ Service dataplane picks backend
PodIP 10.244.2.15:80
~~~

Egress NetworkPolicy at the source Pod or ingress at the destination Pod may be enforced at different hooks/points, while the Service VIP may already have been destination-translated to PodIP. **Kubernetes NetworkPolicy does not guarantee a universal NAT before/after policy ordering across every plugin, infrastructure, and Service implementation.**

### 8.1. Avoid putting a Service CIDR into `ipBlock` and assuming the policy is right

For example, wanting to allow egress only to Service `orders`, **do not assume**:

~~~yaml
# UNSAFE example when used as a rule for a Service by name:
egress:
  - to:
      - ipBlock:
          cidr: 10.96.18.70/32
~~~

If the dataplane evaluates packets after DNAT to PodIP, the ClusterIP rule may fail to match. With another implementation, behavior may differ. If the backend app consists of Pods selected by labels, prefer `podSelector`/`namespaceSelector` in standard NetworkPolicy.

If you need authorization by **logical Service** rather than Pod sets, explore dedicated capabilities of your CNI/mesh/Gateway; do not simulate a security model with a mutable ClusterIP without verifying.

### 8.2. `ipBlock` for Pod IPs is also risky

Pod IPs can change on reschedule, IP pools differ by CNI, multi-cluster/dual-stack setups vary, and source NAT can rewrite addresses. If a CIDR covers the entire Pod range, the rule can open access to many unintended tenants. Use `ipBlock` for external destinations per threat model and plugin docs, not as a shortcut to grant “just one Pod.”

### 8.3. NodePort, LoadBalancer, and source IP

Out-of-cluster traffic may arrive at `NodeIP:nodePort`, via cloud load balancer, reverse proxy, Gateway, or `externalTrafficPolicy: Cluster/Local`. SNAT/DNAT mechanisms can alter the source IP seen by the ingress policy engine. This impacts `ipBlock` for source IPs:

- `externalTrafficPolicy: Local` typically helps preserve source IPs in suitable cases, yet does not remove NAT/proxies sitting in front of the node.
- `Cluster` can cause source IPs to be rewritten in some dataplanes.
- Execution order of NetworkPolicy and translation steps is not uniformly standardized across all solutions.

**Do not use an `ipBlock` allowlist based on user IPs as a standalone identity control.** Verify packet paths and use appropriate auth/TLS/ingress restrictions.

## 9. Node traffic, `hostNetwork`, and out-of-scope traffic

### 9.1. Node networking differs from regular Pod networking

Regular Pods have CNI-managed network namespaces/PodIPs; `hostNetwork: true` Pods use the node's network namespace. NetworkPolicy behavior for `hostNetwork` Pods and processes running directly on the node **is not uniform across plugins**. Some CNIs have dedicated host/node policies to protect nodes, distinct from `networking.k8s.io/v1`.

Kubernetes documents significant limitations regarding traffic between a Pod and **the node hosting that Pod** (host-originated/local-node traffic); you should not expect standard NetworkPolicy to cut all traffic to/from kubelet/host solely via default-deny. Cases outside the Pod-vs-Pod model may be handled differently by plugins and must be verified per implementation.

### 9.2. NetworkPolicy does not replace firewalls or host protection

If the goal is:

- Blocking SSH/host API access from the VPC.
- Restricting cloud metadata services, node-local proxies, or host-local ports.
- Preventing host processes from calling sensitive Pods.
- Blocking traffic on physical interfaces before the CNI processes it.

then you generally must combine **host firewalls, cloud security groups, node-network policies/vendor CRDs, workload identities, and platform configuration**. Applying Namespace default-deny alone and claiming the host is protected is wrong.

### 9.3. Loopback within the same Pod

Containers inside one Pod **share a network namespace** and can typically connect over `localhost:<port>`. NetworkPolicy is not a barrier isolating containers **internally within the same Pod** or distinguishing two processes in the same Pod by labels. If a sidecar is compromised, it can reach local listeners/volumes depending on config, even if external policies select the Pod.

Do not place untrusted workloads inside the same Pod as a process holding secrets and rely on NetworkPolicy to isolate them. Use Pod separation, permissions, and process/container security boundaries.

## 10. DNS, FQDN, and egress default-deny

### 10.1. Standard Kubernetes NetworkPolicy does not select destination hostnames

There is no standard selector:

~~~yaml
# INVALID in Kubernetes NetworkPolicy v1:
to:
  - dnsName: api.partner.example
~~~

Standard policy peers use `podSelector`, `namespaceSelector`, or `ipBlock`. Some networking solutions provide custom **FQDN policies**, usually via CRDs, DNS proxies, and IP mappings cached from DNS responses. These have limitations around TTLs, multi-IP CDNs, DNS bypass, certificate verification, and caching.

**Allowing by FQDN does not verify certificate hostnames or authenticate the server.** If the app skips TLS certificate verification, DNS spoofing/compromised endpoints remain risky. TLS server identity and application-layer verification are still required.

### 10.2. Default-deny egress easily blocks DNS

A Pod with `dnsPolicy: ClusterFirst` typically queries the cluster DNS Service (e.g., CoreDNS) over UDP/53, sometimes TCP/53. If egress is isolated while you allow only TCP/443 to the backend API, DNS names may fail to resolve. App logs then report “cannot resolve host” or timeouts, easily mistaken for broken CoreDNS.

Before allowing DNS, determine:

- Which namespace is the `kube-dns`/corresponding DNS Service in?
- Which labels do CoreDNS Pods have? Is NodeLocal DNSCache present?
- What is the DNS server IP in the Pod's `/etc/resolv.conf`?
- How does the network plugin apply policy before/after Service translation?
- Are both UDP **and** TCP port 53 needed?
- Do DNS queries to upstream or DoH/DoT go through another proxy?

### 10.3. Example allowing DNS egress by selectors — must verify real labels

~~~yaml
# Illustrative rule snippet ONLY, DO NOT apply without inspecting the cluster.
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
~~~

`kubernetes.io/metadata.name` is a common label on Namespaces in modern versions; CoreDNS Pods **do not necessarily** carry `k8s-app=kube-dns` in every distribution. Clusters using **NodeLocal DNSCache** may receive queries at a node-local/`hostNetwork` address, not necessarily matching a CoreDNS Pod selector like the example. In that case, follow the exact plugin/cluster policy guidance rather than broadly allowing the entire node subnet.

Inspect:

~~~bash
kubectl -n <APP_NAMESPACE> exec <POD> -- cat /etc/resolv.conf
kubectl get namespace kube-system --show-labels
kubectl -n kube-system get service kube-dns -o yaml
kubectl -n kube-system get pods --show-labels
~~~

If RBAC prohibits viewing `kube-system`, ask the platform team for DNS parameters to write accurate policies. **Do not escalate your own RBAC** to practice.

### 10.4. Allowing DNS does not replace egress identity

If you let a Pod send DNS queries to the resolver, the Pod can look up many domains; standard NetworkPolicy **does not inspect/block query QNAMEs**. In an exfiltration threat model, DNS channels can leak data without DNS-specific controls. Restricting egress requires combining resolver policies, controlled domain filtering, logging/alerting, network proxies, app auth, and other controls.

## 11. L7 HTTP policies, service meshes, and CNI extensions

Some products offer features beyond basic NetworkPolicy:

| Capability | Common API/mechanism | Included in `networking.k8s.io/v1` NetworkPolicy? |
| --- | --- | --- |
| HTTP method/path/headers | L7 proxy, service mesh `AuthorizationPolicy`, vendor network CRDs | No |
| HTTP JWT verification | Gateway/Ingress auth filters, mesh/ext auth, application | No |
| TLS client/server certificate validation | TLS/mTLS endpoints, mesh identity | No |
| DNS/FQDN egress allow | Vendor-specific FQDN policy, egress proxy | No |
| Explicit deny/priority/tiered policy | Certain network plugin CRDs | No |
| Host/node firewall policy | Host endpoints/host policies/cloud firewalls | No |
| Pod L3/L4 connectivity allow/deny | Kubernetes NetworkPolicy + supported dataplane | Yes |

For instance, a vendor may provide `CiliumNetworkPolicy` or `GlobalNetworkPolicy` CRDs with **their own** L7, FQDN, or deny semantics. Resource names, field locations, precedence rules, and interaction with Kubernetes NetworkPolicy **vary by vendor and version**. Do not copy a vendor manifest and swap `kind: NetworkPolicy` expecting semantics to stay the same.

### 11.1. L7 policy is also unsafe without identity

Allowing `GET /health` and blocking `POST /admin` controls HTTP path/method, yet if the proxy does not verify JWT/mTLS identity, it still does not know who is sending GET or POST. L7 filters and auth are separate layers; if a proxy terminates TLS, protect the subsequent hop or ensure backend policies are appropriate.

### 11.2. Inconsistent policy ordering across tools

Standard Kubernetes NetworkPolicy is **additive allow**. A CNI providing **deny rules/tiered policies** via CRDs can make network behavior differ from the union of standard NetworkPolicies. When investigating “allowed yet still blocked,” check **every active policy layer**, not just `kubectl get netpol`.

### 11.3. CNI encryption still needs threat modeling

Node-network WireGuard/IPsec can encrypt a segment of the path, yet:

- Traffic may be decrypted at the node before reaching the application.
- Certain intra-node, `hostNetwork`, or external egress flows may fall outside encryption scope.
- Encrypted network packets do not automatically carry application user identities.
- Clients/proxies may terminate TLS across multiple hops before entering the Pod.

Therefore, explicitly document **which hops are encrypted, who holds keys, and which parties are trusted**. Claiming “traffic is encrypted” is only meaningful when stating scope.

## 12. Practical threat model and defense-in-depth

Consider an internal payment API:

~~~mermaid
flowchart LR
    USER["User"] -->|"HTTPS"| EDGE["Gateway / WAF / auth"]
    EDGE --> FRONT["Frontend Pod"]
    FRONT -->|"Allowed flow per NP"| API["Payments API Pod"]
    API -->|"mTLS or TLS"| DB["Database"]
    ID["Identity/OIDC/JWT"] -.-> FRONT
    AUTH["App authorization + audit"] -.-> API
    POL["NetworkPolicy + CNI enforcement"] -.-> FRONT
    POL -.-> API
    RBAC["RBAC + Secret management"] -.-> API
~~~

| Threat | Primary control | Complementary role of NetworkPolicy |
| --- | --- | --- |
| Pod from another team scans cluster | Pod/namespace segmentation, least privilege | Reduces unnecessary L3/L4 paths |
| Traffic eavesdropped on network path | TLS/mTLS or appropriate encryption | Does not encrypt; only restricts who connects |
| Forged/expired JWT | Authn verifies issuer/audience/signature/expiry | Does not inspect tokens |
| User accesses another tenant's data | App-level authz, object ownership checks | Cannot see request bodies/resource IDs |
| Compromised Pod abuses valid API to leak data | Egress controls, app authz, detection, secrets hygiene | Can narrow connection targets; cannot stop abuse of allowed flows |
| Worker Pod reads Secrets via API | RBAC, workload identity, admission, encryption at rest | Does not replace API permissions |
| App calls rogue endpoint via spoofed DNS | TLS cert verification, DNS security, egress proxy | Does not prove endpoint identity |
| CNI agent compromised or node root taken over | Node hardening, RBAC, secure boot/OS, monitoring | Policy enforcement sharing the same trust domain can be bypassed |
| Admin port exposed via NodePort/Gateway | Gateway/firewall/WAF/auth, Service exposure review | Can help limit Pod ingress, but is not the sole defense |

### 12.1. Zero Trust is more than “default deny”

Default-deny is a useful guardrail, yet **Zero Trust** demands strong identity, least privilege at every layer, continuous authorization, segmentation, encryption where needed, monitoring, and incident response. A Namespace labeled “trusted” does not make Pods inside it cryptographically trustworthy.

### 12.2. Delegating policy management permissions

A policy can be rendered meaningless if the workload operator has permission to delete it or attach labels to slip into the allowlist. Designing ownership:

- Platform/security teams own baseline policies, Node/CNI config, and namespace trust labels.
- App teams declare required egress/ingress flows, while permissions to edit/delete baselines are controlled.
- RBAC/admission/GitOps reviews protect permissions to create/delete NetworkPolicies and metadata affecting selectors.
- Audit logs and change tracking record changes to labels, policies, plugin versions, and deployment annotations.

Not every cluster must use the exact same ownership model, but there must be **an accountable owner** for policies and a clear rollback mechanism.

## 13. Safe hands-on lab: ingress isolation with Nginx and two clients

The lab creates only namespace **`np-boundaries-lab`**, an Nginx Deployment, a ClusterIP Service, and two BusyBox Pods. No `hostNetwork`, no `privileged`, no editing CNI/DaemonSets/host firewalls, and no opening NodePorts. Nginx serves its default page with no sensitive information. The goal is **observing enforcement** and understanding that a network-allowed client still accesses HTTP without authentication because the demo app **implements no auth**.

### 13.1. Prerequisites before running

- Confirmed test cluster and context; permissions to create Namespace/Pod/Deployment/Service/NetworkPolicy in lab scope.
- Plugin known or needing verification to support NetworkPolicy; if unsupported, policies can still be created, though traffic will not be blocked.
- Nodes can pull Nginx/BusyBox images or approved mirrors.
- No organizational baseline policies/admission unexpectedly blocking the lab; if present, **do not bypass policies**—adjust per authorized procedures.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace np-boundaries-lab
~~~

If a namespace with that name already exists and holds someone else's workloads, do not delete/modify it. Pick a lab namespace per procedure and update the name across all manifests.

### 13.2. Web and two client Pods manifest

Save `np-boundaries-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: np-boundaries-lab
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
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: np-boundaries-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: client-allowed
  namespace: np-boundaries-lab
  labels:
    role: allowed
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
---
apiVersion: v1
kind: Pod
metadata:
  name: client-untrusted
  namespace: np-boundaries-lab
  labels:
    role: untrusted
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

~~~bash
kubectl apply -f np-boundaries-lab.yaml
kubectl -n np-boundaries-lab rollout status deployment/web --timeout=180s
kubectl -n np-boundaries-lab wait --for=condition=Ready pod/client-allowed --timeout=180s
kubectl -n np-boundaries-lab wait --for=condition=Ready pod/client-untrusted --timeout=180s
kubectl -n np-boundaries-lab get deployments,services,pods -o wide --show-labels
~~~

Expected: Deployment has two Ready Pods, Service `web:8080`, and two Running/Ready clients. If rollout fails due to image pull, Pod Security Admission, quota, or scheduling, **resolve that cause before testing NetworkPolicy**.

### 13.3. Baseline before applying policy

~~~bash
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- http://web:8080/

kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- http://web:8080/
~~~

In a lab cluster without restrictive ingress policies, both usually receive Nginx's default HTML. This is **HTTP requiring no credentials** because the demo app implements no authentication. That does **not** mean either client is authenticated or data is encrypted.

If the baseline fails, check `kubectl describe pod`, `EndpointSlice`, Service `targetPort`, DNS, and baseline policies from plugins. Do not claim enforcement when the basic connectivity path does not work yet.

### 13.4. Applying ingress policy for the right client

Save `web-allow-only.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-only-client
  namespace: np-boundaries-lab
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
~~~

~~~bash
kubectl apply -f web-allow-only.yaml
kubectl -n np-boundaries-lab get networkpolicy
kubectl -n np-boundaries-lab describe networkpolicy web-allow-only-client
kubectl -n np-boundaries-lab get pods --show-labels -o wide
~~~

Important point: NetworkPolicy rule port **80** is the backend Pod/Nginx port in the lab; the Service uses `port:8080`, `targetPort:http` (resolving to 80). Where the policy matches relative to Service DNAT still depends on the dataplane, yet **selecting the right Pod and backend port** reflects the standard ingress NetworkPolicy model.

### 13.5. Comparing `allowed` and `untrusted`

~~~bash
# Client with role=allowed: expected to succeed.
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- http://web:8080/

# Client role=untrusted: usually times out/fails if CNI enforces.
kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- http://web:8080/
~~~

If the plugin enforces policies properly and no other policy opens a path, `client-allowed` keeps connecting and `client-untrusted` is blocked. Do not expect HTTP 403: L3/L4 firewalls usually **drop/time out** rather than returning an HTTP authorization response. When the policy blocks, `wget` exit codes may vary.

**Do not equate** “allowed succeeded” with “authenticated”: `client-allowed` sent unauthenticated HTTP and Nginx returned its default page because the app has no auth. NetworkPolicy only picks allowed network sources by labels.

### 13.6. Direct PodIP to isolate Service DNS/NAT

If Service tests behave unexpectedly, use Bash/Unix to get a `web` Pod:

~~~bash
WEB_POD=$(kubectl -n np-boundaries-lab get pods \
  -l app=web -o jsonpath='{.items[0].metadata.name}')

WEB_IP=$(kubectl -n np-boundaries-lab get pod "$WEB_POD" \
  -o jsonpath='{.status.podIP}')

echo "Selected web Pod: $WEB_POD"
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"
kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"
~~~

The example assumes an IPv4 PodIP; for IPv6, wrap the literal in square brackets in the URL. When direct PodIP and Service produce different results, inspect Service DNAT, endpoint selection, where policy enforcement occurs, DNS, and plugin docs, rather than drawing conclusions about a single layer from an anomalous test.

### 13.7. Recording evidence in a table

| Test | Before ingress policy | After ingress policy if CNI enforces |
| --- | --- | --- |
| `client-allowed → web:8080` | Usually OK | OK |
| `client-untrusted → web:8080` | Usually OK | Blocked |
| `client-allowed → direct WebPodIP:80` | Usually OK | OK |
| `client-untrusted → direct WebPodIP:80` | Usually OK | Blocked |
| `client-allowed → web:8080` has token? | None | Still not needed, since demo Nginx has no auth |
| Does connection use HTTPS? | No | No — NetworkPolicy does not enable TLS |

If the denied client **still reaches the server**, check whether the CNI plugin enforces, whether the policy selects the right web Pods, namespace labels, other allow policies, dataplane convergence, `hostNetwork`, and Service NAT. **Do not arbitrarily alter Nodes/DaemonSets or add host firewalls** on a shared cluster.

## 14. Additive policy lab: why doesn't default deny “beat” another allow?

In the lab namespace, intentionally create **one broad ingress allow** to prove NetworkPolicy rules merge via union, then delete it immediately. Do not deploy this example into production.

Save `web-allow-all-lab.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-all-lab
  namespace: np-boundaries-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector: {}
      ports:
        - protocol: TCP
          port: 80
~~~

~~~bash
kubectl apply -f web-allow-all-lab.yaml
kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- http://web:8080/

kubectl -n np-boundaries-lab get networkpolicies

# Delete the overly permissive policy after the test.
kubectl -n np-boundaries-lab delete networkpolicy web-allow-all-lab
~~~

Within the same namespace, `podSelector: {}` in `from` selects all Pods; the new policy allows `client-untrusted` to reach `web:80` too even though the older policy allowed only `role=allowed`. Because NetworkPolicy is **additive**, the broader policy opened additional traffic.

After deleting the broad policy, wait for the dataplane to converge and re-test `client-untrusted` to confirm it is blocked again. Do not assume an immediate test on an old connection reflects the final outcome; open a new connection and check controller/plugin observability.

## 15. Optional lab: egress allow and DNS impact

Goal: observe that an egress-isolated Pod can be allowed to call the **backend Pod directly** yet fail to resolve `web` if DNS is not allowed. This step targets **only `client-allowed`** in the lab namespace, avoiding namespace-wide default-deny egress.

### 15.1. Creating an egress policy only for web backend TCP/80

Save `client-web-only-egress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-web-only-egress
  namespace: np-boundaries-lab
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
~~~

~~~bash
kubectl apply -f client-web-only-egress.yaml

# Direct connection, using WEB_IP retrieved in section 13.6.
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"

# DNS may no longer be allowed depending on dataplane/DNS path.
kubectl -n np-boundaries-lab exec client-allowed -- \
  nslookup web
~~~

With a plugin enforcing egress as expected, direct `PodIP web:80` is allowed by policy (and ingress also allows it), whereas DNS to CoreDNS is usually not in the allowlist. However, **do not promise DNS will definitely fail on every CNI**, because NodeLocal DNSCache/host-network exceptions, service translation, and plugin baseline policies can produce different behavior. Record your actual DNS setup and observed result.

### 15.2. Do not copy “allow DNS” before knowing the DNS target

To combine egress deny with Service DNS in a real application, add a DNS rule matching **the exact destination address and plugin semantics**; the `namespaceSelector`/`podSelector` pattern in section 10 applies only when CoreDNS Pod labels are confirmed. If NodeLocal DNSCache runs at a node-local address, a different design may be needed. Do not broadly allow `0.0.0.0/0` just to fix DNS resolution.

### 15.3. Restoring egress before cleanup

~~~bash
kubectl -n np-boundaries-lab delete networkpolicy client-web-only-egress
kubectl -n np-boundaries-lab exec client-allowed -- nslookup web
~~~

Once egress isolation is removed and no other policy blocks it, DNS normally works again after dataplane convergence. If not, check CoreDNS, Pod resolver, plugin logs, and other policies.

### 15.4. Cleaning up the lab namespace

~~~bash
kubectl delete namespace np-boundaries-lab
~~~

**Run only when this namespace was created specifically for this lesson and holds no data to keep**. Deleting a namespace affects all namespaced resources inside; do not run cleanup commands on shared/production namespaces.

## 16. How to verify encryption and authentication — outside NetworkPolicy

The lab illustrated **flow authorization**. To verify higher-level security requirements, use separate checks:

| Requirement | Appropriate verification method | Why NetworkPolicy is insufficient? |
| --- | --- | --- |
| TLS client→Gateway | TLS handshake, certificate hostname/SAN, cipher/protocol, trusted CA | NP does not participate in certificate verification |
| TLS/mTLS Gateway→backend | Gateway/backend TLS policy, proxy/app config, cert identity, and logs | NP only controls network flows |
| mTLS between services | Mesh/dataplane mTLS status, peer certificates, fail-closed policy | NP does not issue or verify workload identity |
| User auth | Request without token → 401; invalid token → 401; valid token → succeeds per role | NP does not inspect JWTs/cookies |
| Authorization | User A token accessing user B resource → 403/404 per app policy | NP has no knowledge of object ownership |
| Secret security | RBAC review, encryption-at-rest config, rotation, audit logs | NP does not stop API server reads of Secrets |
| DNS/FQDN egress | Actual DNS/proxy/FQDN policies and TLS server identity | Standard NP lacks DNS-name selectors |
| Packet confidentiality | Hop-by-hop tests, authorized lab pcap, or platform encryption telemetry | Seeing TCP allow/drop does not tell whether payloads are encrypted |

If you want packet captures to confirm plaintext/TLS on a lab cluster, use platform-approved debug tools limited to demo data and scoped permissions. **You do not need and should not deploy privileged sniffers in production or capture real payload data** just to prove NetworkPolicy does not encrypt.

### 16.1. HTTP 401, 403, timeouts, and TLS errors have distinct meanings

~~~text
TCP connect timeout/drop → possibly network policy, firewall, route, app.
TLS handshake/cert error → TLS config, trust, SNI/certificate mismatch.
HTTP 401                 → app/proxy did not accept identity.
HTTP 403                 → app/proxy denied authorization.
HTTP 404                 → path/service route or app resource does not exist.
HTTP 5xx                 → backend/proxy/app/dependency failure.
~~~

Do not deduce from a single error code that the intended security layer worked. For instance, a reverse proxy may return HTTP 403 before the app while TCP policy did not block at all; a firewall may send TCP RST instead of timing out depending on implementation.

## 17. Troubleshooting: policy applied yet traffic “still passes” or “loses network”

### 17.1. Inspection chain starting from desired state

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get networkpolicies -o yaml
kubectl -n <NAMESPACE> get pods -o wide --show-labels
kubectl get namespaces --show-labels
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get services
kubectl -n <NAMESPACE> get endpointslices
~~~

Inspect specific fields:

- `NetworkPolicy.metadata.namespace`: which namespace's Pods does the policy select?
- `spec.podSelector`: do target Pods have the right labels?
- `policyTypes`: does the policy isolate Ingress, Egress, or both?
- `ingress[].from` and `egress[].to`: do peer AND/OR operators match intent?
- `ports[].protocol/port/endPort`: TCP/UDP/SCTP, do backend named ports exist?
- `Namespace.metadata.labels`: does `namespaceSelector` match?
- **Other** policies selecting the same Pod: is there a broader allow?
- Pod `hostNetwork`, DNS mode, NodeLocalDNSCache, Service dataplane, and CNI plugin support?

### 17.2. Symptoms and isolation table

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| `kubectl apply` succeeds yet blocks nothing | CNI does not enforce, wrong selector, another allow policy | Plugin capability, labels, all policies, direct PodIP |
| Blocked at PodIP yet works via Service | NAT/Service policy enforcement behavior or alternate path | Service VIP/EndpointSlice, CNI dataplane logs, kube-proxy/eBPF |
| `default-deny-egress` breaks DNS | Missing DNS allow or different NodeLocalDNSCache path | `resolv.conf`, UDP/TCP 53, DNS pods/node-local, policies |
| Only traffic from node still gets through | Node/`hostNetwork` exception or different host policy | Source node, dataplane docs, host firewall |
| Egress to external IP unexpectedly blocked | `ipBlock` mismatch after NAT, wrong CIDR, cloud firewall | Real source/destination IP, plugin behavior, egress gateway |
| Only some IPv6 flows still pass | Policy has only IPv4 CIDRs, different dual-stack enforcement | PodIPs, Service IP families, IPv6 rules/plugin |
| Named port rule does not work | Pod lacks matching port name, plugin lacks support | PodSpec ports, plugin version, CNI logs |
| `endPort` port range wrong | Feature/dataplane support or invalid value | API validation, plugin support, tests |
| Policy A allows, policy B default-denies yet traffic passes | Additive union of allow rules | Aggregate rules across all policies |
| Client goes via proxy so policy allows it unintentionally | Network source identity differs from real client | Packet path, SNAT, proxy IP, Gateway ingress |
| HTTP traffic remains plaintext despite active policy | Missing TLS/mTLS | App listener/Gateway backend protocol, TLS test |
| Forged JWT still accesses API from allowed Pod | Missing or broken app authn/authz | Auth middleware/proxy policy, app tests |
| App uses TLS yet still cannot call | NetworkPolicy/firewall/route blocks before TLS | TCP connectivity then TLS handshake |
| Pod uses ServiceAccount with excessive permissions | Broad Kubernetes RBAC | Role/RoleBinding/ClusterRole review; NP won't fix it |
| Traffic flaps after applying policy | Policy propagation, conntrack/keep-alive, endpoint churn | Fresh connections, CNI counters, Pod restarts/events |
| NP does not stop intra-Pod localhost | Containers share network namespace | Separate Pod/process trust boundaries, don't use NP for localhost |

### 17.3. Reading the right sequence across DNS, Service, Pod, and app

~~~text
1. Is the source Pod scheduled and Ready?
  ↓
2. Does target Pod/Service have Ready backends and right port?
  ↓
3. Does DNS return the right address? (if using Service name)
  ↓
4. Does direct PodIP:targetPort succeed?
  ↓
5. Do ingress/egress NetworkPolicies select these Pods?
  ↓
6. Does the CNI policy engine enforce and are other allow/deny rules present?
  ↓
7. Do Service NAT, hostNetwork, node traffic, or ipBlock affect it?
  ↓
8. Are TLS handshake/cert identity valid?
  ↓
9. Are app authentication/authorization and HTTP behavior valid?
~~~

At each step record **source namespace/Pod/IP**, **destination namespace/Pod/IP/Service**, **protocol/port**, test timestamp, and policy/Pod state; a vague “network is down” is not enough to reproduce the fault.

### 17.4. Checking dataplane with the right owners

In environments with proper permissions, administrators can inspect policy hit/drop counters, flow logs, CNI agent logs, or network observability. DaemonSet/CRD/metric names depend on the implementation. Do not copy commands like `iptables -F`, restart CNI DaemonSets, or modify host routes to “diagnose quickly”: those actions can break networking for many tenants.

### 17.5. Do not rely on only one traffic direction

If Pod A calling B fails:

1. Check whether **A's egress** is isolated and needs an allow to B.
2. Check whether **B's ingress** is isolated and needs an allow from A.
3. Confirm protocol/port, Pod labels, and namespace labels.
4. Confirm the return path under conntrack/implementation, and that no other policy overrides under vendor semantics.

Standard Kubernetes NetworkPolicy normally supports return traffic of an allowed connection via a stateful dataplane; you do not need to write a reverse rule for every regular response packet. However, secondary traffic like callbacks/new TCP connections from B→A **are new connections**, which may require separate directional allows.

## 18. Runbook for safe policy rollout on multi-team clusters

### Step 1 — Define threat model and scope

List the risks to address: Pod lateral movement, database exposure, external egress, DNS exfiltration, privileged host workloads, multi-tenant identity, plaintext data, user authorization. Map each risk to **its corresponding control**, rather than assuming NetworkPolicy solves everything.

### Step 2 — Inventory traffic before blocking

Gather Service→Service dependencies, control-plane/kubelet interactions, observability, DNS, NTP if needed, service mesh, secrets store, databases, external APIs, callbacks/health checks, and Gateway/Ingress traffic. Use flow logs/app traces within authorized scope; do not capture unnecessary real payloads.

### Step 3 — Verify CNI support and test enforcement

Check plugin version, enforcement modes, supported peers/protocols, dual-stack, NodeLocalDNSCache, Service NAT, and `hostNetwork`/host policies. Run a **canary test** in a lab namespace with allowed and denied clients as in section 13, checking both direct PodIP and Service VIP.

### Step 4 — Design least-privilege rules

Select Pods using labels with clear ownership, preferring `namespaceSelector` + `podSelector` combined via AND. Avoid namespace-wide allows, overly broad `ipBlock: 0.0.0.0/0`, or wildcard ports unless required. Document each rule's owner and dependency verification source.

### Step 5 — Test egress/DNS separately

Before default-deny egress, identify cluster DNS IPs/Pods/NodeLocalDNSCache and outbound dependencies. Test UDP/TCP 53, API endpoints, sidecars, metrics, and external services. Do not hardcode Service CIDR ranges or Cloud NAT IPs before understanding CNI NAT behavior.

### Step 6 — Pair with encryption and identity

Configure hop-appropriate TLS/mTLS, workload identity, secret rotation, least-privilege RBAC, Gateway/Ingress auth, application authentication, and fine-grained authorization. Run negative tests: missing token, expired token, wrong audience, wrong-tenant user, untrusted cert, unauthorized app state changes.

### Step 7 — Roll out with observability and rollback

Use GitOps/manifest reviews, roll out by namespace/team, watch policy drop counters, error rates, latency, DNS failures, connection resets, and CNI agent health. Maintain rollback **via the managed source**; do not patch live directly and let controllers unexpectedly overwrite it.

### Step 8 — Periodically review exceptions

Review policies opened too wide during incidents, trusted namespace labels, unused ports, egress destinations, expired grants, and plugin upgrades. When apps add new dependencies, update policies and SLO validations alongside the Deployment, rather than treating policies as “set and forget.”

## 19. Real-world cases to sharpen reasoning

### Case A — NetworkPolicy blocks rogue clients, yet the API still leaks data

Backend `orders-api` allows ingress only from `role=frontend`. Frontend is compromised or has broken auth logic and sends `GET /orders/other-user`. NetworkPolicy passes TCP because the source Pod has the right label, while the app returns data due to missing object-level authorization.

**Lesson:** segmentation reduces exposure, yet **API authorization** must verify each user/tenant's permissions and audit behavior. Do not use source Pod labels as proof of end-user identity.

### Case B — Egress policy using Service ClusterIP fails after CNI upgrade

A team sets `ipBlock` to `ClusterIP:8080` to allow egress. When upgrading the dataplane, post-DNAT IP matching changes; requests get blocked even though DNS remains correct.

**Lesson:** NAT ordering/Service path semantics should not be assumed for `ipBlock`. Use Pod/namespace selectors when targeting Pods; for external egress/FQDNs use solutions with clear contracts and canary test before upgrades.

### Case C — Default deny makes the entire app “lose network”

A team applies `default-deny-egress` and opens only TCP/443 to the API. The app calls `payments.api.svc`, yet DNS UDP/TCP 53 is blocked. Logs report “host not found,” and the team tries restarting CoreDNS.

**Lesson:** before fixing DNS, inspect Pod resolvers/egress policies. Add a DNS allow matching your CoreDNS/NodeLocalDNSCache implementation; do not broad-allow the entire Internet.

### Case D — Gateway has HTTPS, yet database queries remain plaintext

Client→Gateway uses TLS; Gateway→backend Service uses HTTP; backend→database uses plaintext TCP. NetworkPolicy only lets the backend Pod call the DB port, without encrypting that hop.

**Lesson:** write down trust zones and verify encryption on **each hop**, rather than inferring end-to-end confidentiality from edge HTTPS. Use TLS/mTLS per business requirements and verify identities/trust roots.

### Case E — Plugin does not enforce policies in a test cluster

An engineer applies default-deny ingress; `kubectl get networkpolicy` shows everything cleanly, yet the denied client still reaches Nginx. Reading the plugin docs reveals the network plugin in use does not implement NetworkPolicy enforcement in that configuration.

**Lesson:** valid YAML is a **necessary condition**, not sufficient. You need a capable dataplane and integration tests verifying live policies.

### Case F — Namespace selector opens too wide due to wrong indentation

The intent was allowing only `role=api` Pods in `team=payments` namespaces to call the database. The YAML put the two peers as two separate list items, so all `team=payments` Pods **or** all `role=api` Pods in the policy's namespace were allowed.

**Lesson:** `namespaceSelector` and `podSelector` in **the same peer** form AND; separating peers forms OR. Policy reviews must inspect YAML structure, not just readable labels.

## 20. Self-check questions

**1. Does `kubectl apply -f policy.yaml` succeeding prove traffic is blocked?**  
No. The API server only stores/validates the resource; a supporting plugin and real dataplane tests are required.

**2. Does NetworkPolicy automatically enable TLS when allowing TCP/443?**  
No. Port 443 is just a number; the app/proxy must actually use TLS and verify certificates.

**3. Does allowing only frontend Pods to call the backend replace JWT authentication?**  
No. Network policy checks network peers; it does not identify users or verify tokens.

**4. Does default-deny ingress need an explicit deny rule?**  
No. Selecting Pods and enabling `policyTypes: [Ingress]` without ingress allow rules establishes ingress isolation.

**5. If policy A allows frontend and policy B allows monitoring to the same backend, which policy “wins”?**  
Both policies **additively combine** permissions; both flows are allowed if other conditions hold.

**6. Pod A→B fails when both A is egress-isolated and B is ingress-isolated. What must be checked?**  
Both A's egress for the destination/port and B's ingress for the source/port must allow, plus routing/app conditions.

**7. Do `namespaceSelector` and `podSelector` in the same peer use AND or OR?**  
AND. If separated into two peer list items, it is OR.

**8. Is `ipBlock` for a Service ClusterIP safe on every CNI?**  
No. NAT/Service translation and policy hook order can vary; use selectors with Pod endpoints where appropriate.

**9. One Pod has two containers; does NetworkPolicy block them from calling each other over localhost?**  
Do not use standard NetworkPolicy to isolate processes/containers sharing a network namespace.

**10. Can default-deny egress break DNS?**  
Yes. You must allow traffic to the right resolver, usually UDP/TCP 53, and account for NodeLocalDNSCache and plugin behavior.

**11. Can standard NetworkPolicy allow `api.vendor.example` by hostname?**  
No. That is an FQDN extension/proxy-specific capability, not part of `networking.k8s.io/v1`.

**12. Can `ClientIP`, NAT, or proxies make ingress `ipBlock` hard to use?**  
Yes. The address observed by the plugin's policy engine may differ from the original address depending on the packet path.

**13. Does Gateway HTTPS mean the backend Service always uses HTTPS?**  
No. TLS termination at the Gateway can continue as plaintext HTTP; verify backend protocol/encryption.

**14. Does NetworkPolicy replace Kubernetes RBAC `get secrets`?**  
No. RBAC governs API call permissions; NetworkPolicy governs network flows in the applied Pod direction.

**15. Is a Pod with `role=trusted` a cryptographic identity of the workload?**  
No. Labels can be managed/modified by Pod/Namespace owners per permissions; appropriate admission, identity, and RBAC are needed.

**16. Does HTTP 403 prove NetworkPolicy blocked the packet?**  
No. HTTP 403 usually comes from app/proxy authorization; L3/L4 policies normally drop/reject before HTTP.

**17. If a CNI has WireGuard encryption, does NetworkPolicy automatically encrypt all traffic by default?**  
No. Encryption is a separate capability/config; protected hops depend on the plugin and topology.

**18. Why shouldn't you apply default-deny egress to `kube-system` for testing?**  
It can block DNS/control-plane/system dependencies, breaking the entire cluster. Use a lab namespace and rollback plan.

**19. Why can a request via Service behave differently from direct PodIP for the same backend?**  
Due to DNS, Service DNAT, policy hook order, endpoint readiness, proxy/NAT, or dataplane; test both.

**20. What should you use to block HTTP `POST /admin`, verify JWT issuers, and authenticate mTLS clients?**  
The application, a supporting API Gateway/Ingress/L7 proxy, or a service mesh—not standard Kubernetes NetworkPolicy.

## 21. Checklist and references

| What to verify | Field/tool |
| --- | --- |
| Is policy in the right namespace? | `metadata.namespace` |
| Selects right Pods? | `spec.podSelector`, Pod labels |
| Ingress/Egress isolation? | `spec.policyTypes` |
| Right peers/AND/OR? | `ingress[].from`, `egress[].to`, pod/namespace selectors |
| Right port/protocol? | `ports[].port/protocol/endPort`, Pod container port names |
| Right CIDR/except? | `ipBlock.cidr/except` and IP family |
| Does CNI enforce? | Platform documentation, CNI capabilities, and connectivity tests |
| Other additive policies? | `kubectl get networkpolicies -A` per granted permissions |
| Direct Pod access? | `PodIP:targetPort` |
| Access via Service? | `ServiceIP:port`, EndpointSlice, and DNS |
| Is DNS blocked? | `/etc/resolv.conf`, DNS Pods/NodeLocalDNSCache, UDP/TCP 53 |
| `hostNetwork`/node exceptions? | PodSpec, plugin-specific node/host policies |
| Encrypted in transit? | TLS/mTLS/IPsec/WireGuard configuration and hop verification |
| Valid server identity? | Certificate chain, hostname/SAN, trust roots |
| Valid client identity? | mTLS identity, OAuth/OIDC/JWT validation |
| Valid application authorization? | Object-level permission tests, audit logs |
| Valid Kubernetes API access? | RBAC Role/RoleBinding/ClusterRole review |
| Egress FQDN/L7 policies? | Vendor CRD/egress proxy/mesh, not standard NetworkPolicy |
| Alerts on policy drops? | CNI flow logs/counters, application SLOs |
| Rollback ready? | GitOps source manifest, owner, Namespace scope |

Kubernetes documentation and standard references to verify against your cluster version:

- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — NetworkPolicy standard, isolation, peers, default-deny, unspecified behaviors.
- [Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/) — how to create policies and test applications.
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Pod/Service IPs, DNS, and traffic paths.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, `targetPort`.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — CoreDNS/resolvers and discovery.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Kubernetes API access permissions, distinct from NetworkPolicy.
- [Security](https://kubernetes.io/docs/concepts/security/) — defense-in-depth, Pod and node security.
- [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — credential handling and sensitive data.
- [Gateway API](https://gateway-api.sigs.k8s.io/) — Gateway/HTTPRoute/TLS and boundaries with backend security.
- [Container Network Interface Specification](https://github.com/containernetworking/cni/blob/main/SPEC.md) — CNI plugin interface; the CNI spec itself does not imply NetworkPolicy enforcement.

**Conclusion:** Kubernetes NetworkPolicy is a useful tool for **restricting L3/L4 connections between workloads**, with clear boundaries: it **does not encrypt payloads**, **does not authenticate servers/clients at the application layer**, **does not inspect JWTs or per-resource permissions**, **does not replace RBAC/Secret security**, and **does not promise identical behavior across different CNIs/dataplanes**. To genuinely protect Kubernetes, combine a plugin with verified enforcement, narrowly scoped policies with clear owners, TLS/mTLS/workload identity, application authorization, API access controls, DNS/egress guardrails, and continuous monitoring. Only when evaluating each layer separately and testing both allowed flows and flows that must be blocked does a configuration truly reflect **desired state and safe operations**.
