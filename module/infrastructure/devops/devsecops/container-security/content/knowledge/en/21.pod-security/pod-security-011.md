# Default-Deny Network Policies and DNS Exceptions

## 1. Why Do Pods Need Default-Deny Networking?

An application running in Kubernetes may only need to accept requests from an API gateway and call a single internal service; however, without network segmentation, that Pod can often open connections to many Pods, Services, and addresses outside the cluster permitted by the underlying routing infrastructure. When a container is exploited, broad network reachability increases the risk of **lateral movement**, unauthorized database access, probing of administrative endpoints, calling metadata services, or data exfiltration.

Kubernetes **NetworkPolicy** lets you describe permitted flows at the network layer (primarily L3/L4), by Pod/namespace and protocol/port. A **default-deny** strategy starts by isolating Pods, then declares required paths as an **allowlist**. DNS is a critical exception: if all egress is blocked without permitting legitimate DNS, applications typically fail to resolve Service names even when business ports are allowed. Yet opening DNS too broadly hands over name resolution paths and sometimes unintended data exfiltration channels.

The lesson **“Default-Deny Network Policies and DNS Exceptions”** belongs to the **Pod Protection** chapter in the **DEVSECOPS_CONTAINER_SECURITY** module. Network controls here pair with image/SBOM/registry protection, Linux privileges, Secrets, ServiceAccount/RBAC, Pod Security Standards, runtime monitoring, and incident response. NetworkPolicy **does not replace** application authentication, TLS/mTLS, database authorization, node firewalls, or DNS resolver policies.

### Learning Outcomes

After this lesson, learners can:

1. Explain the differences between **default-deny ingress**, **default-deny egress**, and **default-deny in both directions**.
2. Write NetworkPolicies selecting the right Pods, namespaces, protocols, and ports; understand that policies **combine permissions additively** rather than executing sequentially.
3. Distinguish **Pod → DNS Service → CoreDNS** connections from **NodeLocal DNSCache** and external cluster resolvers.
4. Design **UDP 53 and TCP 53** exceptions to the real DNS resolver, instead of opening the entire Internet or all Pods in `kube-system`.
5. Distinguish successful DNS resolution from whether a workload is allowed to connect to the resolved IP; understand limitations regarding DNS-over-HTTPS (DoH) and DNS-over-TLS (DoT).
6. Practice applying default-deny in a test namespace, configuring DNS exceptions and business flows, and building repeatable **positive/negative tests**.
7. Identify failures caused by a CNI not enforcing NetworkPolicy, Service NAT, host-networking, node-local DNS, readiness, or misconfigured selectors.
8. Prepare rollout checklists, monitoring, rollback, and runbooks when default-deny disrupts services or unexpected egress is detected.

**Safety boundary:** Hands-on labs use only a dedicated lab namespace and synthetic data. Do not apply default-deny to `kube-system` or production namespaces, and do not alter CoreDNS/NodeLocal daemonsets, node firewalls, or CNI plugins without approval and a recovery plan. Only consider a rule effective once **tested on the actual CNI**.

## 2. Three Flows to Model

### 2.1. Ingress, Egress, and DNS

~~~mermaid
flowchart LR
    GW["Ingress controller"] -->|"TCP 8080 allowed"| FE["Frontend Pod"]
    FE -->|"TCP 8080 allowed"| API["API Pod"]
    API -->|"TCP 5432 allowed"| DB["Database Pod"]
    FE -. "Blocked" .-> DB
    FE -->|"UDP/TCP 53"| DNS["CoreDNS / approved DNS resolver"]
    API -->|"UDP/TCP 53"| DNS
    FE -. "Egress outside allowlist" .-> EXT["Internet / admin host"]
    POLICY["NetworkPolicy + CNI dataplane"] --> FE
    POLICY --> API
~~~

- **Ingress:** Traffic **entering** policy-selected Pods; for example, gateway calling frontend or frontend calling API.
- **Egress:** Traffic **leaving** policy-selected Pods; for example, frontend calling API or API calling DNS resolver.
- **DNS:** A separate egress connection to the resolver; it typically occurs **before** the business connection to the resolved IP. Allowing DNS does not mean allowing connections to every returned IP address.

### 2.2. Connectivity Matrix Before Writing Policies

| Source | Destination | Protocol/port | Reason | Policy |
| --- | --- | --- | --- | --- |
| Approved gateway | frontend | TCP 8080 | Receive incoming traffic | Allow frontend ingress |
| frontend | api | TCP 8080 | Business API | Allow frontend egress **and** API ingress |
| api | database | TCP 5432 | Query data | Allow API egress **and** DB ingress |
| frontend/api | Cluster DNS resolver | UDP **53**, TCP **53** | Service discovery | Allow per real DNS path |
| frontend | database | TCP 5432 | Not needed | Deny |
| frontend | kubelet/host metadata | Varies by port/address | Not needed | Protect with both NetworkPolicy **and** host/cloud controls |
| frontend | Arbitrary Internet | TCP 443 or other ports | No approved need | Deny; if needed, use proxy/allowlist |
| Approved operator | Kubernetes API | HTTPS 443/6443 per endpoint | RBAC-governed operations | Dedicated scope, do not open to all apps |

A **private IP**, **ClusterIP**, or hostname ending in **.svc** is not an ACL on its own. NetworkPolicy must select accurately, be enforced by the CNI, and be verified at the dataplane. Likewise, if frontend is allowed to call API, **the API must still authenticate and authorize** request payloads.

### 2.3. Lateral Movement Prevention Model

When a Pod is compromised, an attacker usually gains the capabilities the normal application holds: reading permitted env/mounts, using the process identity, and calling network endpoints and DNS resolvers the Pod is allowed to reach. Default-deny narrows **network reachability**, yet it does not patch application vulnerabilities, invalidate already issued Kubernetes tokens, or protect data the Pod already has permission to access.

Apply **defense-in-depth**:

- Digest-pinned images, CVE scanning, SBOM, and signatures/provenance.
- Avoid unnecessary `privileged`/`hostNetwork`; enforce `runAsNonRoot`, capability drops, and seccomp.
- Least-privilege ServiceAccount/RBAC and avoid mounting tokens when Kubernetes API access is unnecessary.
- Default-deny NetworkPolicy for both ingress and egress, with allowlists matching the business matrix closely.
- Managed DNS resolvers, logging, and egress proxies when FQDN/HTTP control is required.
- Host firewalls, cloud metadata hardening, and node endpoint policies.
- Flow log monitoring, network-policy drift detection, and incident response drills.

## 3. Conditions for NetworkPolicy to Truly Take Effect

### 3.1. Kubernetes API Accepting YAML Does Not Prove Enforcement

NetworkPolicy is a standard **networking.k8s.io/v1** object, while packet inspection is handled by the **network plugin/CNI** or integrated dataplane. Some clusters accept creating valid policies while the network plugin **does not enforce** those rules. In that case, **`kubectl get networkpolicy`** still displays the resource even though traffic continues flowing.

Before deployment:

1. Identify which CNI the cluster runs and its deployed version.
2. Verify the CNI supports ingress/egress NetworkPolicy in its actual configuration.
3. Check **`hostNetwork`, node-local DNS, Service NAT, `ipBlock`, IPv6/dual-stack** against documentation and staging tests.
4. Ensure access to flow logs or equivalent observability mechanisms.
5. Build a **negative test**; if traffic still succeeds after default-deny, **do not** record the policy as secure.

Some CNIs provide extensions like FQDN-aware egress, host endpoint policies, or `GlobalNetworkPolicy`. Those capabilities **are not universal features of standard Kubernetes NetworkPolicy**; use them only when genuinely supported by the platform.

### 3.2. Per-Direction Isolation Mechanism

A Pod is considered isolated for **ingress** when at least one NetworkPolicy selects that Pod and includes **Ingress** in **`policyTypes`**. The same applies to **egress** and **`Egress`**.

- If no policy selects a Pod for **egress**, under the standard NetworkPolicy model, the Pod's outbound traffic **is not restricted by NetworkPolicy** in that direction.
- If a Pod is isolated for egress, only egress permitted by the **union** of egress rules across all policies selecting that Pod is allowed, within the scope enforced by the CNI.
- If a Pod is isolated for ingress, only ingress permitted by the **union** of ingress rules across all policies selecting that Pod is allowed.
- For Pod→Pod connections, when both directions are isolated, **both source egress and destination ingress must allow** the flow.
- Standard NetworkPolicy has no **priority-ordered deny rule**. An allow rule in another policy can widen permissions beyond the policy you are viewing.

**Consequence:** Reading a single default-deny file alone is insufficient. You must evaluate **all policies selecting the Pod**, including policies created by Helm charts, controllers, or other teams.

### 3.3. Scope and Selectors

- A NetworkPolicy always resides in **one namespace**.
- **`spec.podSelector`** selects Pods **in the policy's namespace**.
- **`podSelector: {}`** selects every Pod in the current namespace.
- A standalone **`from`/`to.podSelector`**, without a `namespaceSelector`, references Pods **in the same namespace** as the policy.
- **`namespaceSelector`** selects namespaces by label.
- When **`namespaceSelector`** and **`podSelector`** sit **within the same item** of a **`from`/`to`** list, the two conditions combine with **AND**.
- When split into **two separate items** in the **`from`/`to`** list, items combine with **OR**, which can widen access unintentionally.

Labels are not cryptographic identities on their own. If users can create Pods/modify labels inside an allowed namespace, they can spoof the label **`app=trusted`**. Production requires RBAC/admission governing Pod creation and label edits; for sensitive APIs, add application authentication/mTLS identity.

## 4. Three Standard Default-Deny Patterns

### 4.1. Deny All Ingress to Pods in a Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

When no other policy allows ingress to Pods in namespace **`orders`**, this template blocks ingress within NetworkPolicy scope. **It does not isolate egress**; Pods can still call the Internet or services outside the namespace unless egress is restricted by another policy or firewall.

### 4.2. Deny All Egress from Pods in a Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

This is the case that commonly breaks DNS: Pods may fail to send UDP/TCP 53 to the resolver, causing **`nslookup`** and Service access by name to fail. It can also impact databases, the API server, external auth, telemetry, webhooks, or cloud services.

**Do not conclude DNS is blocked solely because `nslookup` times out.** The issue could be the resolver, routing, CoreDNS, or NetworkPolicy. Conversely, **`nslookup` still succeeding** does not by itself prove egress policy failed: DNS traffic to host/node-local addresses sometimes has CNI-specific exceptions.

### 4.3. Deny Both Ingress and Egress Simultaneously

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This is the starting point for **zero-trust-style segmentation** at the Pod traffic level. Namespace **`orders`** is only an example; **do not apply to production** without a connectivity matrix, allow rules, CNI verification, and rollback.

**Syntax distinction:** A policy containing **`policyTypes: [Ingress, Egress]`** alongside **`ingress: []`** and **`egress: []`** clearly expresses two-way deny intent. In NetworkPolicy, omitting **`policyTypes`** triggers defaults based on the presence of `ingress`/`egress`; declare it explicitly to prevent misunderstandings when editing YAML.

### 4.4. There Is No “Deny a Specific IP” Policy in Standard NetworkPolicy

In the standard Kubernetes NetworkPolicy API, rules under **`ingress`** and **`egress`** are **allow rules**. There is no standard field like:

~~~yaml
# INCORRECT example; explains the idea only, DO NOT apply:
spec:
  deny:
    - to: "169.254.169.254/32"
~~~

To block a metadata endpoint, design **default-deny egress + open only required destinations**, and use node/host/cloud metadata controls for paths not covered by the CNI. If priority-based deny or FQDN policies are needed, use managed capabilities from your CNI/firewall.

## 5. Where Does DNS Actually Travel in Kubernetes?

### 5.1. Common Path with CoreDNS

A Pod typically has **`dnsPolicy: ClusterFirst`** and an **`/etc/resolv.conf`** file provisioned by kubelet based on cluster DNS settings. Example:

~~~text
nameserver 10.96.0.10
search orders.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

**`10.96.0.10`** is an illustrative IP, **not a fixed DNS IP** across every cluster. The **`cluster.local`** domain may also be replaced with another cluster domain. Inspect a real Pod instead of copying IPs.

Common path:

~~~mermaid
sequenceDiagram
    participant W as Application Pod
    participant S as DNS Service / ClusterIP
    participant C as CoreDNS Pods
    participant UP as Upstream DNS
    W->>S: UDP/TCP 53: query service namespace
    S->>C: Routed to CoreDNS endpoint via kube-proxy/CNI
    C-->>W: In-cluster A/AAAA/SRV record
    W->>S: Query external domain (if needed)
    S->>C: Forwarded to CoreDNS
    C->>UP: Forwarded per CoreDNS config
    UP-->>C: DNS answer
    C-->>W: DNS answer
~~~

**Whether NetworkPolicy evaluates before or after Service DNAT/SNAT** depends on how the CNI/kube-proxy implements the packet path. Rules selecting **CoreDNS Pods by label** are generally easier to maintain than Pod IPs, yet do not automatically guarantee matching every Service VIP path across all dataplanes. **Verify with packet/flow logs and live DNS tests**.

### 5.2. Distinguish the Resolver from the Resolved Address

A DNS query to resolver/53 yields an answer, e.g., **`api.orders.svc... → Pod/Service IP`**. Afterward, the application opens TCP 8080 to the destination IP. These are **two distinct connections**:

1. **DNS egress:** Pod → DNS resolver, UDP/TCP 53.
2. **Application egress:** Pod → API/database/HTTP endpoint, TCP/UDP as required.

Consequently, a Pod can get **`nslookup PASS` yet `curl/wget FAIL`** due to missing API egress, blocked destination ingress, TLS/app errors, or a Service lacking endpoints. Conversely, an application can connect directly by IP even when DNS is blocked. **Blocking DNS is not a substitute for blocking IP access.**

### 5.3. Why Open Both UDP and TCP 53?

UDP is the common transport for standard DNS queries. However, TCP 53 is used in several scenarios, such as truncated responses, DNSSEC, or specific client/resolver behaviors. Opening UDP alone can cause apps to “sometimes resolve, sometimes time out”, especially for large multi-record answers.

In a typical workload DNS allowlist, when the resolver uses standard DNS, include **both UDP 53 and TCP 53** to the **right resolver**. Do not open **all IPs:53**, and never open port 53 to the entire Internet just because you have not checked the current DNS server yet.

### 5.4. Ways DNS Can Differ from the Common Model

- **NodeLocal DNSCache:** Pods send queries to a node-local address (often link-local, though not fixed); the cache agent runs on the node while CoreDNS acts as upstream. Rules selecting only CoreDNS Pods may **fail to match the Pod→NodeLocal path**.
- **`hostNetwork` Pods:** Have different DNS policies and network paths; when `hostNetwork` uses ClusterFirst, evaluate **`ClusterFirstWithHostNet`** if cluster DNS is needed. Standard Pod NetworkPolicy typically does not govern `hostNetwork` identically.
- **`dnsPolicy: Default`:** Pods inherit DNS configuration from the node; nameservers may be external to the cluster.
- **`dnsPolicy: None` with `dnsConfig`:** Pods use custom resolvers; dedicated allowlists and approval checks are needed to verify resolvers are authorized.
- **Service mesh/transparent proxy:** DNS or outbound traffic may pass through a sidecar/agent with extra processing; identify which process/namespace handles packets.
- **Dual-stack IPv4/IPv6:** Resolvers, Pod CIDRs, DNS Services, and policies must be verified for both address families if the cluster uses them.

## 6. Minimal DNS Exception When CoreDNS Runs as Pods

### 6.1. Inventory Before Writing Selectors

Read-only commands on a test cluster or authorized audit namespace:

~~~bash
# Check the actual resolver from a running Pod:
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- cat /etc/resolv.conf

# Identify the DNS Service and endpoints.
kubectl -n kube-system get svc kube-dns -o wide
kubectl -n kube-system get endpointslice \
  -l kubernetes.io/service-name=kube-dns

# Inspect actual labels on CoreDNS Pods.
kubectl -n kube-system get pods --show-labels

# Inspect namespace labels for namespaceSelector.
kubectl get namespace kube-system --show-labels
~~~

**`YOUR_NAMESPACE`** and **`YOUR_POD`** are placeholders to replace with real test Pods. Service name **`kube-dns`** and Pod label **`k8s-app=kube-dns`** are common yet not universal across every cluster. When names or labels differ, **do not copy the rule below verbatim**. If you lack read permissions for `kube-system`, request approved details from the platform team; do not escalate privileges just to run a lab.

### 6.2. Template Allowing DNS to Specific CoreDNS Pods

Assume:

- Namespace **`kube-system`** carries system label **`kubernetes.io/metadata.name: kube-system`**.
- Approved resolver Pods carry label **`k8s-app: kube-dns`**.
- The CNI enforces NetworkPolicy along the CoreDNS path after Service translation.
- The workload needing DNS resides in namespace **`orders`** with label **`app=frontend`**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-coredns
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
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
~~~

**Key points to note:**

1. **`namespaceSelector` + `podSelector` reside in the same `- to` item**, so logic is **AND**: only CoreDNS Pods with the required label in the selected namespace.
2. **`ports`** limits DNS to UDP/TCP 53, **not** every port in `kube-system`.
3. **`podSelector`** under `spec` selects only `frontend`; other API/worker Pods needing DNS require their own allow rule or an appropriate group selector.
4. This policy **also** selects the Pod with `Egress`, so if no other egress policies exist, the Pod becomes egress-isolated and only rules permitted across all policies apply.
5. Source/destination matching still depends on the dataplane: if traffic actually traverses NodeLocal DNSCache, this rule alone may not suffice.
6. **Do not** allow frontend to call databases/Internet just because DNS succeeded. Business flows need separate egress rules.

### 6.3. Turning AND into OR Widens Permissions

Correct: one list item containing **both** selectors.

~~~yaml
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: kube-system
    podSelector:
      matchLabels:
        k8s-app: kube-dns
~~~

Wrong for DNS intent: two separate list items.

~~~yaml
# DANGEROUS example if the intent is only CoreDNS in kube-system.
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: kube-system
  - podSelector:
      matchLabels:
        k8s-app: kube-dns
~~~

The second pattern allows port 53 connections to **every Pod in `kube-system`** or to Pods in the same namespace bearing label **`k8s-app=kube-dns`**. If untrusted Pods can alter labels or `kube-system` hosts unexpected DNS endpoints, blast radius expands.

**Another YAML mistake:** An empty **`to`** item or an egress rule omitting **`to`** can allow broad destinations under NetworkPolicy semantics. During reviews, always read the effective rendered YAML rather than just policy names.

### 6.4. Distinguish Service VIP from CoreDNS Endpoints

A DNS Service normally has a virtual **ClusterIP**, not the fixed IP address of CoreDNS Pods. Allowing egress only to the Service IP via **`ipBlock`** can behave differently depending on the CNI and NAT handling. With a compatible CNI, Pod selectors are generally preferred and follow CoreDNS scaling/rollouts automatically.

However, some platforms do not match a Pod-selector rule against the DNS Service path as expected. **Do not fix that with `0.0.0.0/0:53` before verifying**; inspect CNI flow logs, endpoint IPs, NAT paths, and platform guidance. You might need a narrow exception for a Service CIDR, DNS ClusterIP, or specialized dataplane—apply only after measuring the path and understanding the impact.

## 7. NodeLocal DNSCache: A DNS Exception You Cannot Copy Blindly

### 7.1. NodeLocal DNSCache Changes the Destination Path

When **NodeLocal DNSCache** is present, Pods may send queries to a node-resident resolver address (for example, link-local **`169.254.20.10`** in some setups). NodeLocal DNSCache forwards cache misses upstream to CoreDNS and caches answers.

~~~mermaid
flowchart LR
    APP["App inside Pod"] -->|"UDP/TCP 53"| NL["NodeLocal DNSCache on node"]
    NL -->|"Upstream DNS per config"| CD["CoreDNS"]
    CD -->|"External lookup if needed"| EXT["Upstream resolver"]
    CD --> NL
    NL --> APP
~~~

**`169.254.20.10` is only an example**—do not assume that IP exists in your cluster. Some NodeLocal deployments listen on both the DNS ClusterIP and a node-local IP, while others differ. Check `resolv.conf`, managed ConfigMaps/DaemonSets, and CNI documentation before choosing rules.

### 7.2. Why Can a CoreDNS-Only Policy Fail?

Because the packet from the Pod **does not go straight to a CoreDNS Pod** on the first hop; it goes to a node-local address or a Service VIP intercepted by NodeLocal. That can cause a rule targeting CoreDNS Pods not to match, timing out DNS. Conversely, some CNIs exempt node traffic, causing node-local DNS **to continue working despite Pod default-deny**. Both possibilities require real testing.

Key point: **Standard NetworkPolicy does not guarantee uniform control of all Pod↔node/`hostNetwork` traffic across every CNI.** Host-networked resolvers, kubelet, metadata endpoints, and node-local services may fall under separate CNI/host firewall policies.

### 7.3. Reference Exception Pattern After Verification

If DNS genuinely targets a verified node-local IP and the CNI supports egress IP rules along that path, an **`ipBlock`** rule might look like:

~~~yaml
# DO NOT apply if the address/CNI path is unverified.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: dns-to-verified-nodelocal
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - ipBlock:
            cidr: 169.254.20.10/32
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Critical limitation:** This is **not a universal solution**. NodeLocal/host paths may bypass or be processed outside standard policy scope, node-local IPs may vary, and CNI backends do not necessarily enforce this rule identically to Pod-to-Pod rules. If the organization requires blocking DNS to unapproved node-local endpoints, use host endpoint/VPC/firewall policies or verified dataplane extensions.

### 7.4. NodeLocal Verification Checklist

- [ ] Current nameserver in **`/etc/resolv.conf`** is recorded.
- [ ] DNS Service IP and resolver endpoints are inspected.
- [ ] Mounted Pod **`dnsPolicy`** and actual cluster domain are known.
- [ ] Whether NodeLocal DNSCache is deployed, plus its bound IP and ports, is verified.
- [ ] Flow logs exist for Pod→resolver and resolver→CoreDNS.
- [ ] Both UDP and TCP 53 are tested when supported by the backend.
- [ ] Policy is re-verified after CoreDNS rollout/restart and Pod rescheduling across nodes.
- [ ] Single-node results are not used as proof for all node pools if topologies differ.

## 8. DNS Egress Is Not a Domain Name Allowlist

### 8.1. Standard NetworkPolicy Does Not Filter FQDNs

Standard Kubernetes NetworkPolicy lets you specify **IP blocks, Pod/namespace selectors, ports, and protocols**, yet has **no** standard predicate like “only allow `*.company.example`”. Resolving a domain name is separate from opening TCP/UDP flows to the returned IP.

~~~yaml
# SYNTAX IS NOT STANDARD NetworkPolicy API:
egress:
  - toFQDNs:
      - matchName: api.example.test
~~~

Some CNIs provide extensions like **`toFQDNs`** or egress proxy/L7 filtering. Use them only when operationally supported by your CNI and after accounting for caching, DNS TTLs, resolver paths, IP reuse, and CDNs/shared IPs.

### 8.2. Why Does Allowing DNS Not Mean Allowing HTTPS?

After DNS returns an answer, an app calling **`https://service.example.test`** still needs outbound TCP 443 to the destination IP and must pass all applicable egress policies/firewalls. Therefore:

- **DNS PASS + TCP FAIL** can be the expected state when the name resolves yet the endpoint is not on the allowlist.
- **DNS FAIL + TCP PASS by IP** demonstrates that blocking DNS does not prevent direct-IP connections.
- **TCP PASS + HTTP 403** usually means the network allowed the flow while application authorization rejected it.
- **TLS certificate error** is an identity/CA/SAN issue; never disable TLS verification just to test a NetworkPolicy rule.

### 8.3. DNS Can Be Abused as a Data Exfiltration Channel

A compromised workload can encode sensitive data inside long subdomain labels and send queries to an allowed resolver, which may forward them toward external authoritative servers. A DNS allow rule to CoreDNS **merely permits a necessary channel** without inspecting query contents.

Additional safeguards:

1. Use managed resolvers and DNS query logging with sensitive-data redaction.
2. Monitor unusually long domain labels, high entropy, NXDOMAIN spikes, or high query rates per second.
3. Evaluate resolver domain allowlists/denylists and disable unnecessary recursion.
4. Restrict direct egress to external resolvers (UDP/TCP 53) with network policies/firewalls.
5. Route outbound HTTP through a proxy or egress gateway to control **DoH (HTTPS/443)**; control **DoT (TCP/853)** if covered by your threat model.
6. Apply application-level URL validation against SSRF/redirects/DNS rebinding.
7. Never publish raw DNS queries containing personal data/tokens on public dashboards.

### 8.4. DNS Wildcards and Search Domains

With **`options ndots:5`**, clients may try search suffixes before querying the full name as an FQDN. This increases query volume and can leak internal names if resolver forwarding/search is misconfigured. When troubleshooting, inspect **`ndots`**, search domains, trailing-dot FQDNs, caching config, and CoreDNS rewrite/forwarding rules.

Network egress policy neither replaces secure resolver configuration nor ensures DNSSEC verification (if required) or protection for upstream resolver queries.

## 9. Business Allowlists After Default-Deny

### 9.1. Only Frontend Can Call API/8080 in the Same Namespace

**API ingress** selects the target with **`app=api`** and allows only source **`app=frontend`** on port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

**Frontend egress** selects source **`app=frontend`** and permits calls only to API Pods on port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

These two policies **do not automatically open DNS**; if frontend needs to resolve the API Service name, add an appropriate DNS egress policy. When the API calls a database, the API needs its own egress policy and the database needs ingress. Splitting policies by responsibility makes review/rollback easier than one large allow-all file.

### 9.2. Allowing from a Gateway in Another Namespace

Example allowing only Pods **`app=ingress-gateway`** in namespaces labeled **`purpose=edge`** to reach frontend/8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-from-approved-gateway
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              purpose: edge
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

**Namespace labels must be protected.** If an untrusted actor can attach **`purpose=edge`** to their namespace, they widen permitted sources. Similarly, Pods could spoof **`app=ingress-gateway`** without admission/RBAC controls.

### 9.3. Do Not Over-Open “Just to Make It Work”

Fixes to avoid:

~~~yaml
# DANGEROUS: egress rule missing `to` -> all destinations on port 53.
egress:
  - ports:
      - protocol: UDP
        port: 53
~~~

~~~yaml
# EVEN MORE DANGEROUS: opens egress to every IPv4 destination/port.
egress:
  - to:
      - ipBlock:
          cidr: 0.0.0.0/0
~~~

Especially avoid **`egress: - {}`** when the goal is default-deny; an empty item opens broad traffic under allow-rule semantics. If an app needs Internet egress, document owner, destination, port, egress proxy/gateway, and exception expiration instead of mixing it into the minimal DNS policy.

## 10. Lab A — Kubernetes: Default-Deny, DNS Exception, and Ingress Verification

### 10.1. Objective and Prerequisites

This lab uses a dedicated namespace containing:

- **`mock-api`**: a dummy HTTP endpoint on TCP port 8080.
- **`approved-client`**: authorized client.
- **`other-client`**: client not authorized to call the API.
- **`mock-api`** ClusterIP Service.
- Default-deny for both ingress/egress; policy for DNS to the right resolver; policy allowing both clients **egress to the API**; policy allowing **only `approved-client`** ingress to the API.

**Because both clients are allowed egress to the API**, seeing **`other-client` blocked** after DNS passes demonstrates **the API's ingress allowlist**, rather than merely missing source egress permission.

Prerequisites:

1. A test/staging Kubernetes cluster with a CNI that **enforces ingress and egress NetworkPolicy**.
2. Permission to create/delete an **isolated namespace** and create Pods, ConfigMaps, Services, and NetworkPolicies inside it.
3. Working cluster DNS prior to the lab, with known CoreDNS Pod selector or NodeLocal DNSCache setup.
4. Image **`busybox:1.36`** approved or available (use verified digests in production rather than copying lab tags).
5. Do not run in **`kube-system`** or shared namespaces. Lab namespace: **`netpol-dns-lab-011`**. If it already exists and belongs to someone else, pick another name and update all manifests/commands consistently.
6. If the namespace enforces Pod Security, the sample containers run non-root, disallow privilege escalation, drop capabilities, and use seccomp `RuntimeDefault`; if your CNI/cluster has extra constraints, adjust within the lab namespace without relaxing cluster-wide security.

**Note:** BusyBox images typically include the **`httpd`** applet; if your specific build omits it, the `mock-api` Pod may fail. Check logs and swap for an organization-approved HTTP test image. Never enable `privileged` or `hostNetwork` to make the lab run.

### 10.2. Inspect Resolver and CNI Before Creating the Namespace

~~~bash
# Requires read access to CNI info approved by the platform team.
# Do not apply policies if the CNI only accepts the API without enforcing.
kubectl get namespace kube-system --show-labels

kubectl -n kube-system get svc kube-dns -o wide

kubectl -n kube-system get pods --show-labels

kubectl -n kube-system get endpointslice \
  -l kubernetes.io/service-name=kube-dns
~~~

**No single universal `kubectl` command proves the CNI enforces NetworkPolicy.** Rely on platform documentation and the negative tests in later steps.

If NodeLocal DNSCache or provider-managed DNS is active, **do not copy the CoreDNS demo rule blindly**: adapt it in Step 10.7. You can complete the default-deny and IP-based tests before finalizing the DNS exception, but do not mark the whole lab PASS until DNS is verified.

### 10.3. Create the Namespace and Test Workloads

~~~bash
kubectl create namespace netpol-dns-lab-011
~~~

Save as **`netpol-dns-workloads-011.yaml`** in your own lab directory—**do not create files inside the learning repository**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: mock-api-page
  namespace: netpol-dns-lab-011
data:
  index.html: "NETPOL_DNS_LAB_011_OK\n"
---
apiVersion: v1
kind: Pod
metadata:
  name: mock-api
  namespace: netpol-dns-lab-011
  labels:
    app: mock-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: busybox:1.36
      command: ["httpd", "-f", "-p", "8080", "-h", "/www"]
      ports:
        - name: http
          containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: www
          mountPath: /www
          readOnly: true
  volumes:
    - name: www
      configMap:
        name: mock-api-page
---
apiVersion: v1
kind: Service
metadata:
  name: mock-api
  namespace: netpol-dns-lab-011
spec:
  type: ClusterIP
  selector:
    app: mock-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: approved-client
  namespace: netpol-dns-lab-011
  labels:
    role: client
    access: approved
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: other-client
  namespace: netpol-dns-lab-011
  labels:
    role: client
    access: unapproved
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**The ConfigMap contains test text only.** **`mock-api`** stores no production data, uses no ServiceAccount token, and exposes no NodePort/LoadBalancer. BusyBox `httpd` serves a static file at **`/www`**, a read-only ConfigMap volume; no writes to the root filesystem are required.

~~~bash
kubectl apply -f netpol-dns-workloads-011.yaml

kubectl -n netpol-dns-lab-011 wait \
  --for=condition=Ready pod/mock-api --timeout=120s

kubectl -n netpol-dns-lab-011 wait \
  --for=condition=Ready pod/approved-client --timeout=120s

kubectl -n netpol-dns-lab-011 wait \
  --for=condition=Ready pod/other-client --timeout=120s

kubectl -n netpol-dns-lab-011 get pod,svc,endpointslice -o wide
~~~

If **`mock-api`** fails to become Ready, inspect:

~~~bash
kubectl -n netpol-dns-lab-011 logs pod/mock-api
kubectl -n netpol-dns-lab-011 describe pod/mock-api
~~~

If the pulled BusyBox image omits **`httpd`**, substitute an approved non-root HTTP test server; never escalate privileges to fix it. Resolve readiness/backend issues **before** evaluating policies.

### 10.4. Baseline: Before Any NetworkPolicy

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  nslookup mock-api

kubectl -n netpol-dns-lab-011 exec approved-client -- \
  wget -q -T 3 -O - http://mock-api:8080/

kubectl -n netpol-dns-lab-011 exec other-client -- \
  wget -q -T 3 -O - http://mock-api:8080/
~~~

**Expectation:** DNS resolves the Service name, and both clients read **`NETPOL_DNS_LAB_011_OK`**. If baseline DNS/HTTP fails right away, check CoreDNS, Pod readiness, Service/EndpointSlice, image/app, and CNI. Do not mistake baseline failures for proof of default-deny.

### 10.5. Apply Default-Deny for Both Ingress and Egress

Save as **`default-deny-011.yaml`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: netpol-dns-lab-011
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

~~~bash
kubectl apply -f default-deny-011.yaml

kubectl -n netpol-dns-lab-011 describe \
  networkpolicy default-deny-all
~~~

Test a connection:

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  wget -q -T 3 -O - http://mock-api:8080/
~~~

**Expectation:** The connection fails when enforced by the CNI and no other allow policy exists. However, this result **does not yet distinguish** whether failure is due to DNS, egress, or ingress. If the hostname still resolves, it could be caching or a NodeLocal DNS path handled differently by the CNI; do not declare the entire policy broken solely because DNS still responds.

**Apply standalone default-deny only in a lab to observe behavior.** Production generally requires preparing allow rules beforehand and rolling out with controlled safeguards to avoid severing active traffic.

### 10.6. Open DNS Egress to the Verified CoreDNS Resolver

This step **applies only if the CoreDNS selectors were verified in 10.2**: namespace label **`kubernetes.io/metadata.name=kube-system`**, DNS Pod label **`k8s-app=kube-dns`**, and a DNS path enforced compatibly by the CNI.

Save as **`dns-egress-011.yaml`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: clients-egress-coredns
  namespace: netpol-dns-lab-011
spec:
  podSelector:
    matchLabels:
      role: client
  policyTypes: [Egress]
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

~~~bash
kubectl apply -f dns-egress-011.yaml

kubectl -n netpol-dns-lab-011 exec approved-client -- \
  nslookup mock-api

kubectl -n netpol-dns-lab-011 exec other-client -- \
  nslookup mock-api
~~~

**Expectation in clusters with a matching CoreDNS path:** Both clients can resolve the Service. **Do not** expect HTTP connections to succeed yet: default-deny still blocks ingress on `mock-api`, and no business egress rule points to that Pod yet.

If DNS fails, check the nameserver, CNI flow logs, and Service NAT first; do not fix by adding **allow all egress**.

### 10.7. If the Cluster Uses NodeLocal or Different DNS

Do not run the template on a cluster with a different DNS path and mark PASS. Instead:

1. Read **`/etc/resolv.conf`** inside **`approved-client`**.
2. Confirm whether the nameserver is the CoreDNS Service IP or a node-local address.
3. Review platform-managed NodeLocal DNSCache settings and CNI docs.
4. Write an exception matching **the verified address and dataplane**, permitting only UDP/TCP 53 to the real resolver.
5. If Pod→node-local DNS sits outside standard NetworkPolicy scope, combine with **host endpoint policies/node firewalls** or platform DNS controls.
6. Re-run **`nslookup`** from both clients and cross-check flow logs.
7. Proceed with the lab only once DNS resolution passes or a controlled alternative path with documented limits is in place.

An **`ipBlock /32`** rule to a node-local IP is conditional; do not treat it as a universal exception for all CNIs. If you lack visibility into the resolver path or the cluster lacks required enforcement mechanisms, record **`BLOCKED_BY_DNS_PATH_PREREQUISITE`** rather than opening UDP 53 everywhere.

### 10.8. Add Business Egress for Both Clients and Ingress Only for approved-client

Save as **`api-access-011.yaml`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: clients-egress-to-api
  namespace: netpol-dns-lab-011
spec:
  podSelector:
    matchLabels:
      role: client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: mock-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-approved-only
  namespace: netpol-dns-lab-011
spec:
  podSelector:
    matchLabels:
      app: mock-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: client
              access: approved
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f api-access-011.yaml

kubectl -n netpol-dns-lab-011 get networkpolicy -o yaml
~~~

**Meaning:** Both `approved-client` and `other-client` carry **`role=client`**, so both are allowed egress to `mock-api/8080`. Only `approved-client` matches **both `role=client` and `access=approved`**, so API ingress accepts only that client. If other policies in the same namespace widen API ingress, results will differ; the lab assumes a dedicated namespace with no extra rules beyond these manifests.

### 10.9. Positive and Negative Tests After Allow Rules

**DNS positive**:

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  nslookup mock-api

kubectl -n netpol-dns-lab-011 exec other-client -- \
  nslookup mock-api
~~~

**HTTP positive — approved-client**:

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  sh -ec '
    result="$(wget -q -T 3 -O - http://mock-api:8080/)"
    test "$result" = "NETPOL_DNS_LAB_011_OK"
    echo "PASS: approved-client -> mock-api:8080"
  '
~~~

**HTTP negative — other-client**:

~~~bash
kubectl -n netpol-dns-lab-011 exec other-client -- \
  sh -ec '
    if wget -q -T 3 -O /dev/null http://mock-api:8080/; then
      echo "FAIL: unapproved client reached mock API"
      exit 1
    fi
    echo "PASS: unapproved client denied by API ingress policy"
  '
~~~

**Expectation:** DNS passes for both; HTTP passes for `approved-client`; HTTP fails for `other-client`. Blocking behavior depends on the dataplane (timeout/drop/reject) rather than requiring a specific HTTP status code. An HTTP 403 returned by the app indicates network traffic likely got through, **not NetworkPolicy blocking**.

### 10.10. Separate DNS Errors from NetworkPolicy Errors Using Pod IP

If HTTP by hostname fails, first inspect:

~~~bash
kubectl -n netpol-dns-lab-011 get svc mock-api -o wide
kubectl -n netpol-dns-lab-011 get pod mock-api -o wide
kubectl -n netpol-dns-lab-011 get endpointslice \
  -l kubernetes.io/service-name=mock-api
~~~

From an allowed source, test the **Pod IP address** of `mock-api` (replace **`REPLACE_WITH_MOCK_API_POD_IP`** with the exact IP just retrieved):

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  wget -q -T 3 -O - \
  http://REPLACE_WITH_MOCK_API_POD_IP:8080/
~~~

If Pod-IP passes while Service-name fails, focus investigation on DNS/service routing/NAT. If both Pod-IP and Service-name fail despite a Ready endpoint, inspect source egress, destination ingress, and CNI flow logs. **Never hardcode Pod IPs in production policies**, because Pods get rescheduled and IPs change.

### 10.11. Verify the DNS Exception Does Not Open Arbitrary Internet Access

Commands to inspect policy state:

~~~bash
kubectl -n netpol-dns-lab-011 describe networkpolicy \
  clients-egress-coredns

kubectl -n netpol-dns-lab-011 describe networkpolicy \
  clients-egress-to-api

kubectl -n netpol-dns-lab-011 describe networkpolicy \
  api-ingress-approved-only
~~~

With a CNI providing flow logs, inspect denied egress from `approved-client` to addresses outside the **allowlist**. Do not treat a failed query to an unmanaged external Internet endpoint as mandatory proof; it can fail due to external network issues even when policy is unenforced. If you need an external negative test, use an authorized test endpoint with a working baseline and verify flow verdicts.

**Evidence-based lab self-check:**

| Test | Expectation | Required evidence |
| --- | --- | --- |
| Before policies: both call mock-api | PASS | Correct response marker |
| After default-deny before allows | HTTP FAIL | Policy present and flow handled by CNI |
| After DNS allow: `nslookup` | PASS | DNS response + matching resolver path |
| After API allow: `approved-client` HTTP | PASS | Response marker |
| After API allow: `other-client` HTTP | FAIL | DNS still passes; ingress policy/flow logs |
| DNS exception limited to UDP/TCP 53 to right resolver | PASS upon YAML and path review | No unintended broad allow rules |
| No policy opens full egress | PASS upon full policy-set review | Reviewed all policies in namespace |

### 10.12. Clean Up Lab Resources Only

~~~bash
# Stop and verify the namespace only contains resources you created.
kubectl -n netpol-dns-lab-011 get all
kubectl -n netpol-dns-lab-011 get networkpolicy,configmap

# Only run if this namespace belongs exclusively to this lab.
kubectl delete namespace netpol-dns-lab-011
~~~

Deleting a namespace deletes everything inside it; never run on shared namespaces or namespaces containing other people's data. Never run cluster-wide label-based cleanup scripts.

## 11. Lab B — Docker User-Defined Bridge and Internal DNS: Comparison Exercise

Kubernetes NetworkPolicy and Docker bridge networking **are not equivalent**. This supplementary lab shows that a Docker user-defined network provides embedded DNS, yet it is **not** per-Pod NetworkPolicy and cannot apply Kubernetes-style selectors.

### 11.1. Prerequisites and Network Creation

On a test Docker Engine where you have permission to create/remove your own networks/containers:

~~~bash
docker network create --internal lab011-dns-internal

docker run -d \
  --name lab011-http \
  --network lab011-dns-internal \
  nginx:1.27-alpine

docker network inspect lab011-dns-internal
~~~

**`--internal`** restricts external connectivity for this network per Docker's mechanism, yet **does not** prevent containers **on the same network** from calling each other. It does not replace firewalls/IAM/app auth and does not block every host path across all network modes.

### 11.2. Verify Embedded DNS and Internal Connectivity

~~~bash
docker run --rm \
  --network lab011-dns-internal \
  busybox:1.36 sh -ec '
    nslookup lab011-http
    wget -q -T 3 -O /dev/null http://lab011-http:80
    echo "PASS: DNS + HTTP inside Docker network"
  '
~~~

**Expectation:** The container name resolves inside the user-defined bridge and the client succeeds over HTTP. On common user-defined bridge networks, Docker embedded DNS typically appears as **`127.0.0.11`** inside containers; do not assume that IP is invariant across all drivers/runtimes. Inspect **`/etc/resolv.conf`** inside a test container when needed.

~~~bash
docker run --rm \
  --network lab011-dns-internal \
  busybox:1.36 cat /etc/resolv.conf
~~~

**Lesson:** DNS resolution **within the same network** does not mean outbound Internet connectivity is open. Conversely, **`--internal`** is not a per-Pod/port egress policy, and co-located containers on the same network can normally reach one another.

### 11.3. Scoped Cleanup

~~~bash
docker rm -f lab011-http
docker network rm lab011-dns-internal
~~~

Only remove containers/networks created by the lab. Never run **`docker system prune`** or delete other application networks.

## 12. Safe Default-Deny Rollout: Production Sequencing

### 12.1. Labs Intentionally Block First to Observe; Production Needs Another Plan

In the lab, we applied default-deny first and then opened DNS and API step by step to observe each failure. In production, doing that directly can cause outages because probes, API traffic, DNS, webhooks, telemetry, or databases get severed.

A more careful operational sequence:

1. Build an **inventory** of Pod labels, namespaces, ingress gateways, dependencies, and the current DNS path.
2. Verify CNI enforcement and available flow telemetry; capture traffic baselines before restricting access.
3. Classify all egress: DNS, internal APIs, databases, registries (when runtime-relevant), monitoring, service mesh, Kubernetes API, external auth, time sync, or cloud services.
4. Author allowlists for DNS and business flows before applying default-deny, reviewing selectors and ports.
5. Create a staging/canary namespace with representative topology and DNS mode; run negative/positive tests.
6. Roll out per small workload/namespace batch; monitor readiness, error budgets, latency, and packet drops.
7. If legitimate traffic is blocked, roll back the specific policy/selector involved while preserving secure state in other namespaces.
8. Record owner, review date, exception expiration, and revocation steps.

**If an Egress allow policy is added before default-deny**, that policy itself immediately isolates selected Pods for Egress. Hence there is no single universal resource-creation order guaranteed “never to disrupt”; test and apply changes atomically/via canary according to your platform.

### 12.2. Per-Namespace, Workload, or Canary-Label Strategies

A default-deny NetworkPolicy with **`podSelector: {}`** impacts every Pod in the namespace. Before applying namespace-wide:

- Verify in a production-like test namespace.
- Target a canary subset of Pods via labels when needed, then expand incrementally.
- Caution: Pods can alter labels after rollout; protect policy-meaningful labels with admission controls.
- Inspect other Pods sharing the namespace owned by different teams, especially batch jobs/sidecars/controllers.
- Keep rollback runbooks and backup manifests ready before changes.
- Do not apply a blanket default-deny across **`kube-system`** or the control plane without platform specialists and dedicated runbooks.

### 12.3. DNS Exception Scope Must Have an Owner

A solid exception record captures:

~~~text
Workload: orders/frontend
Source selector: app=frontend, namespace=orders
Destination: CoreDNS Pods with verified labels in kube-system
Ports: UDP/53, TCP/53
Reason: Kubernetes Service discovery
DNS mode: ClusterFirst, no NodeLocal (verified)
CNI behavior: policy enforced post-Service translation per test
Owner: orders team + platform DNS
Evidence: positive nslookup; negative egress to unrelated resolver
Review: after CNI/CoreDNS/NodeLocal upgrades or policy releases
~~~

This permission contract is illustrative and contains no real system IPs/names. If a cluster uses NodeLocal, update **DNS mode/path/destination** and tests rather than keeping the contract unchanged.

## 13. DNS, NetworkPolicy, and Boundary-Crossing Paths

### 13.1. HostNetwork and NodeLocal Are Not Governed Like Normal Pod Traffic

A Pod setting **`hostNetwork: true`** uses the host network namespace, affecting DNS, port bindings, and policy applicability. Some CNIs do not enforce regular NetworkPolicy for `hostNetwork` endpoints the same way they do for Pod networking.

To protect kubelet/SSH/CRI sockets, node-local DNS, and metadata:

- Restrict `hostNetwork`/privileged/`hostPath` Pods via Pod Security/Admission.
- Use host firewalls, CNI host endpoint policies, or node security groups per platform guidance.
- Never mount Docker/containerd sockets into regular application Pods.
- Protect kubelet HTTPS with dedicated TLS, authentication, and authorization.
- Use cloud workload identity, restrict metadata endpoints, and harden node IAM.
- Test on representative node pools/staging topologies; do not extrapolate from one Pod NetworkPolicy YAML.

### 13.2. DNS Tunneling and DNS-over-HTTPS

If a workload holds broad TCP 443 egress, it can attempt DNS-over-HTTPS to resolve names outside managed UDP/TCP 53 paths. Some clients use DoT/TCP 853 or custom transports. Standard NetworkPolicy cannot inspect HTTP paths or query payloads to tell application HTTPS apart from DoH targeting the same IP/port.

For environments requiring strict domain/egress governance:

- Restrict outbound HTTPS to approved destinations or an egress proxy.
- Route DNS to managed resolvers and block direct external DNS egress outside the allowlist.
- Review proxy/service mesh policies and TLS compatibility.
- Monitor DNS logs, flow logs, HTTP CONNECT, endpoint identity, and process behavior.
- Do not rely on blocking domain strings to prevent DNS rebinding/SSRF; validate the actual resolved/redirected IP.

### 13.3. ServiceAccount and the Kubernetes API

An app granted **`get pods`** via a ServiceAccount is not automatically prevented by NetworkPolicy from reaching the Kubernetes API if network paths allow it. Conversely, a NetworkPolicy blocking egress to the API server breaks a controller even when RBAC grants full permissions. Both are **independent layers**.

For legitimate controllers/operators needing the Kubernetes API, identify the exact endpoint (ClusterIP Service, external control-plane IP, node proxy, private endpoint), check CNI NAT, and write a **specific**, owned exception. Do not add **`0.0.0.0/0:443`** merely to clear Forbidden/timeout errors.

### 13.4. Ingress Source IP Behind Proxies/NAT

With certain Ingress controllers, LoadBalancers, NodePorts, proxies, or meshes, destination Pods may observe a different source IP than the original client. NetworkPolicy may evaluate source identity pre- or post-NAT depending on the dataplane. **Do not** write external-CIDR ingress rules assuming they always match at the Pod; prefer Pod/namespace selectors whenever possible and test traffic through the real entry path.

## 14. Troubleshooting: DNS, HTTP, CNI, and Diagnostic Order

### 14.1. Cause and Verification Matrix

| Symptom | Possible causes | Proper verification |
| --- | --- | --- |
| **`nslookup` timeout** right after default-deny | Missing UDP/TCP 53, DNS Service route, or CoreDNS failure | Resolver IP, Pods/endpoints, flow logs, egress policy |
| **`nslookup` PASS yet `wget` FAIL** | API egress closed, API ingress blocked, Pod not Ready, or app failure | Test Pod IP, Service EndpointSlice, ingress+egress |
| **TCP 53 works yet UDP 53 times out** | Only TCP permitted or UDP handled differently | Check both UDP/TCP 53 and CNI flows |
| Long names/DNSSEC queries fail | TCP fallback blocked or resolver limit | Check TCP 53, response truncation, CoreDNS logs |
| DNS works despite default-deny | NodeLocal/host exception, policy unenforced, or cache | Distinguish dataplane/flows, test non-DNS traffic |
| Policy exists yet unauthorized client reaches API | CNI not enforcing, another policy allows, or wrong selector | All policies, labels, CNI logs, negative test |
| Gateway cannot reach frontend | Ingress gateway not allowed or different source NAT | Trace actual packet source, check gateway namespace/labels |
| New Pod not Ready | DNS, image pull, sidecar, DB dependency, or health probe | Pod Events, logs, image pull, readiness |
| API returns HTTP 403 | App-level authorization rather than network deny | App auth logs, network flows, TLS |
| Kubelet/metadata still reachable | `hostNetwork`/host endpoint path outside standard NetworkPolicy | Host firewall/CNI node policy, cloud metadata config |
| External upstream DNS fails | CoreDNS forwarding/egress of DNS Pods themselves | CoreDNS logs/ConfigMap per platform access, network ACLs |
| New CNI breaks DNS | Service NAT, NodeLocal mode, labels/endpoints, or policy implementation changed | Compare baseline and flows pre/post rollout |
| **NXDOMAIN** after changing namespace | Wrong search suffix/Service name/cluster domain | `resolv.conf`, Service list, FQDN, and DNS zone |
| Workload blocked calling API server | Default-deny egress missing Kubernetes API exception | Distinguish 403 RBAC from timeout, check endpoint |

### 14.2. Layered Diagnostic Sequence

1. **Verify Pods are running:** **`kubectl get pod -o wide`**, **`describe`**, logs, and readiness.
2. **Verify Services/endpoints:** **`kubectl get service/endpointslice`**, `targetPort`, and selectors.
3. **Verify DNS path:** **`/etc/resolv.conf`**, DNS Service, CoreDNS/NodeLocal mode, and **`nslookup`**.
4. **Verify L4 via Pod IP:** Compare direct Pod IP connection vs. Service name; if different, inspect DNS/NAT.
5. **Verify both policy directions:** Source egress, destination ingress, additive union of all policies, selectors, and ports.
6. **Verify enforcement:** CNI flow logs, rule hits, or packet drops on authorized test nodes.
7. **Verify app/TLS/auth:** If an HTTP response arrives, do not rush to loosen network rules.
8. **Fix with minimal scope:** Add only the required destination/port; never open full egress.
9. **Re-run positive and negative tests:** Not only must the happy path work, unauthorized connections must remain blocked.

### 14.3. Non-Mutating Observation Commands

~~~bash
kubectl -n YOUR_NAMESPACE get networkpolicy -o yaml

kubectl -n YOUR_NAMESPACE get pod --show-labels

kubectl -n YOUR_NAMESPACE get svc,endpointslice -o wide

kubectl -n YOUR_NAMESPACE describe pod YOUR_POD

kubectl -n YOUR_NAMESPACE exec YOUR_POD -- cat /etc/resolv.conf

kubectl -n YOUR_NAMESPACE exec YOUR_POD -- \
  nslookup kubernetes.default.svc
~~~

Use **`YOUR_NAMESPACE/YOUR_POD`** only on resources you are authorized to inspect. If a distroless image lacks a shell/`nslookup`, use an approved debug Pod with identical network policy context, or CNI observability. Do not add `privileged`/debug `hostNetwork` merely to make diagnostics work.

## 15. Network Policy Monitoring and Auditing

### 15.1. Signals to Collect

| Source | Useful data | Risk if missing |
| --- | --- | --- |
| Kubernetes audit | Who created/modified/deleted NetworkPolicies or namespace/Pod labels | Unknown who widened a policy |
| CNI flow logs | Source/destination Pod, port, protocol, allow/deny | Cannot distinguish network drop from app failure |
| CoreDNS logs/metrics | Queries, response codes, latency, upstream failures | Hard to detect DNS failures or tunneling |
| NodeLocal DNSCache metrics | Cache hits/misses, errors, upstream reachability | Node-local bugs mistaken for DNS policy issues |
| Application logs | DNS lookup errors, connect timeouts, TLS errors | Unknown which dependency was severed |
| Service mesh/egress proxy | HTTP/TLS destination, identity, policy decisions | Blind to egress paths outside Kubernetes NetworkPolicy |
| Runtime security | New processes calling odd resolvers/metadata/unusual ports | Miss behavioral shifts inside workloads |

**Privacy note:** DNS queries can expose internal hostnames or sensitive data; flow logs hold IPs, accounts, and namespace identities. Enforce RBAC, retention limits, redaction, and alerting per organizational policy.

### 15.2. High-Priority Alerts

- New policy opening **egress without `to`**, or using **`0.0.0.0/0`** outside approved exceptions.
- Namespace default-deny deleted or selector modified so workloads are no longer isolated.
- A namespace given a spoofed label matching a trusted **`namespaceSelector`**.
- Application Pods emitting abnormal DNS query bursts, NXDOMAIN spikes, or DNS tunneling indicators.
- Workloads querying external resolvers directly instead of the approved resolver.
- Elevated DNS timeouts in a node pool or namespace after CNI/NodeLocal rollout.
- Applications calling the API server/kubelet/metadata endpoints outside business need.
- Ingress allow rules inadvertently permitting traffic from all namespaces/Pods.
- Sidecars/mesh/proxies altering connection paths relative to reviewed policies.

Avoid false positives: batch jobs, service discovery, autoscaling, and node migrations can legitimately raise query/connection counts. Evaluate against workload baselines and change records.

## 16. Incident Runbook: Default-Deny Disrupting Services

**Scenario:** A team applies **`default-deny-all`** to a production namespace; frontend cannot reach API, dashboards show widespread DNS timeouts, and Pod readiness drops.

### 16.1. Response Steps

1. **Capture scope:** Namespace, workloads, Pod UIDs/IPs, policy deployment time, CNI version/nodes, recent changes, and approvers.
2. **Classify errors:** DNS timeout, TCP connect timeout, TLS error, HTTP 403, or crashloop? Do not lump every symptom under “NetworkPolicy bug”.
3. **Inspect active policies:** Default-deny + all allow rules selecting affected Pods, exact namespace selectors, ports, and protocols.
4. **Check DNS:** Actual Pod nameserver, CoreDNS/NodeLocal path, UDP/TCP 53, and CNI flows; confirm CoreDNS is not failing independently.
5. **Check service traffic:** Destination ingress and source egress, EndpointSlices, Pod readiness, and post-NAT/proxy source IPs.
6. **Restore with minimal scope:** If a needed dependency is blocked, add a narrow allow rule for the exact destination/port or roll back per the change plan. Never disable protection cluster-wide.
7. **Preserve evidence:** Audit policy changes, flow drops, metrics, and pre/post manifests; do not wipe logs immediately.
8. **Re-run tests:** DNS PASS, workload→service PASS, unauthorized workload→service FAIL, no unnecessary wide egress.
9. **Postmortem:** Update permission matrices, policy templates, canary/rollout plans, alerts, and exception owners.

**Rollback actions** must account for the fact that deleting a default-deny policy can reopen multiple lateral-movement paths. For emergency recovery, apply a scoped, time-bounded mitigation policy with an owner and audit trail rather than removing all NetworkPolicies to hide symptoms.

### 16.2. If Default-Deny Was Bypassed

If tests show a Pod still reaching unauthorized destinations despite an ostensibly isolating policy:

1. Verify the Pod is actually matched by **`spec.podSelector`**.
2. Check whether another policy grants broad permissions (NetworkPolicy rules are additive).
3. Verify whether the destination is a regular Pod vs. `hostNetwork`/node-local/metadata.
4. Evaluate Service NAT/mesh/proxy paths and CNI enforcement support.
5. Inspect CNI agent health, flow logs, node pools, and version drift.
6. Quarantine suspected nodes/workloads per the IR runbook, especially if container compromise is indicated.
7. Apply node firewalls/host endpoint policies when traffic falls outside standard NetworkPolicy scope.
8. Record evidence and escalate to the platform team; do not claim PASS without repeatable negative tests.

### 16.3. If DNS Is Abused for Data Exfiltration

- Record timestamps, workload identity, query patterns, domains, upstream resolvers, and active policies.
- Inspect the process/container generating queries, SSRF vulnerabilities, and readable tokens/Secrets.
- Tighten egress to external resolvers, strengthen DNS resolver policies/logging, and enforce egress proxies.
- Rotate/revoke potentially exposed credentials per IR assessment.
- Handle CNI/DNS logs with privacy protections; do not paste raw query strings containing secrets into general tickets.
- Check for malware/backdoors and rebuild/roll out images from verified sources if necessary.

## 17. Checklist for Deploying Default-Deny and DNS Exceptions

### Pre-Policy Discovery

- [ ] A source→destination→protocol/port matrix exists with owners and justifications for every allow.
- [ ] The active CNI enforces both ingress **and** egress NetworkPolicy, backed by negative tests.
- [ ] All NetworkPolicies selecting target Pods are inventoried, including additive rules outside the new file.
- [ ] DNS mode (**ClusterFirst/Default/None**), nameserver, domain, and search suffixes are recorded.
- [ ] CoreDNS Pod/namespace labels or actual NodeLocal paths are verified.
- [ ] Who can edit Pod/namespace labels is known and protected by admission controls.
- [ ] Controllers needing Kubernetes API, mesh proxies, monitoring, and external dependencies are classified.

### Rule Design

- [ ] Appropriate default-deny ingress/egress exists without leaving gaps in protected directions.
- [ ] DNS egress targets only approved resolvers on required UDP/TCP 53 ports.
- [ ] **`namespaceSelector + podSelector`** properly use AND logic inside the same item.
- [ ] No egress **`- {}`**, missing **`to`**, or **`0.0.0.0/0`** rules exist outside owned exceptions.
- [ ] Workload→service allowlists specify accurate source/destination Pod labels and ports.
- [ ] Both destination ingress and source egress are reviewed when both directions are isolated.
- [ ] Static Pod IPs are not used instead of selectors when workloads can reschedule.
- [ ] NetworkPolicy is not mistaken for a DNS-domain allowlist or HTTP authorization.
- [ ] NodeLocal, `hostNetwork`, metadata, kubelet, and node firewalls are evaluated separately.

### Testing

- [ ] Baseline DNS/Service connectivity passes **before** applying restrictions.
- [ ] Default-deny blocks unauthorized flows on the test CNI.
- [ ] DNS UDP/TCP 53 works along the real resolver path, with flow evidence when available.
- [ ] Legitimate apps still reach APIs/databases on exact allowed ports.
- [ ] Unapproved apps remain blocked even if DNS resolves the name.
- [ ] DNS failures are clearly distinguished from L4 policy drops, app 401/403 responses, and TLS errors.
- [ ] Node rescheduling, Service scaling, and CoreDNS/NodeLocal rolling updates are tested if required by the environment.
- [ ] On dual-stack clusters, both IPv4 and IPv6 paths are verified.
- [ ] Never self-report PASS when lacking CNI visibility, DNS path knowledge, or feasible negative tests.

### Operations and Recovery

- [ ] Rollout proceeds via canary/staging with a rollback plan and change approval.
- [ ] DNS/egress exceptions list owners, expiration, reviews, and test evidence.
- [ ] CNI flow logs, DNS metrics, and NetworkPolicy audits are monitored.
- [ ] Alerts trigger if default-deny is deleted or policies widen egress excessively.
- [ ] Runbooks exist for DNS outages, policy misconfigurations, and DNS exfiltration.
- [ ] Pod Security/RBAC/privileged settings are never loosened to fix network errors.
- [ ] Documentation clearly separates what Kubernetes NetworkPolicy protects from what requires node/cloud policies.

## 18. Advanced Scenario Exercise

**Scenario:** A payments application in namespace **`payments`** contains **`frontend`**, **`payment-api`**, and **`ledger-db`**. All three must resolve Service names. Infrastructure runs an Ingress controller in namespace **`edge`**, CoreDNS runs in **`kube-system`**, and several node pools enable **NodeLocal DNSCache**. Operations wants two-way default-deny, while keeping `frontend` calling `payment-api`, `payment-api` calling `ledger-db`, and only the gateway from `edge` accessing `frontend`.

**Tasks:**

1. Build a detailed network matrix: source, destination, port, direction, owner, and rationale.
2. Write default-deny ingress/egress for namespace `payments` and explain why ingress-deny alone is insufficient.
3. Determine the true DNS path per node pool; do not assume all Pods call the CoreDNS Service IP.
4. Write UDP/TCP 53 exceptions using CoreDNS Pod selectors for pools using that path; separately design protection for NodeLocal DNSCache.
5. Write API ingress/egress rules for `frontend→payment-api`, `payment-api→ledger-db`, and `gateway→frontend` with accurate selectors.
6. Point out the flaw if `namespaceSelector` and `podSelector` are split into two independent **`from`** items.
7. Propose how to stop actors from creating Pods labeled **`app=ingress-gateway`** or modifying namespace label **`purpose=edge`**.
8. Design tests distinguishing DNS errors, Service NAT, CNI enforcement, and HTTP application authorization.
9. Explain why opening DNS does not let `frontend` call arbitrary HTTPS domains and why DoH remains a separate concern.
10. Propose logs/alerts when NodeLocal fails, CoreDNS latency spikes, or default-deny is removed.
11. Outline a safe production rollout order and scoped rollback strategy.
12. Explain why NetworkPolicy alone is insufficient to protect kubelet, node-local metadata, and container runtime sockets.

### Acceptance Rubric

| Criterion | Evidence |
| --- | --- |
| Accurate scope | All policies reside in proper namespaces with exact workload selectors |
| Default-deny present | Both ingress and egress isolated and verified |
| Valid DNS path | `resolv.conf`, CoreDNS/NodeLocal, and UDP/TCP 53 verified |
| Business allows | `Gateway→frontend`, `frontend→API`, `API→DB` PASS |
| Lateral movement blocked | `Frontend→DB` and unapproved workloads FAIL |
| No over-opening | No unjustified `0.0.0.0/0:53` or empty `to` rules |
| Understands limits | Node/`hostNetwork`/DoH/Service NAT explained accurately |
| CNI enforcement | Negative tests and flow evidence, not just `kubectl apply` |
| Operations | Clear canary, exception owners, rollback, and monitoring |

### Self-Check Questions

1. Does default-deny ingress automatically block a Pod from sending egress traffic to the Internet?
2. Does default-deny egress automatically block other Pods from connecting to a server Pod?
3. Why does Pod→Pod traffic sometimes require both destination ingress allow and source egress allow?
4. In standard NetworkPolicy, does a narrow allow policy override another broad allow policy?
5. What is the difference between **`podSelector: {}`** at `spec` and **`podSelector`** inside a **`to/from`** item?
6. Why should both UDP and TCP 53 be opened for standard DNS?
7. Does allowing DNS to CoreDNS automatically permit frontend to call every HTTP service DNS resolves?
8. Why should the DNS Service **ClusterIP** and CoreDNS Pod IPs not be treated as the same address?
9. With NodeLocal DNSCache, why might a rule targeting CoreDNS Pods fail to match the application's DNS path?
10. When splitting **`namespaceSelector`** and **`podSelector`** into two separate list items, how do permissions widen?
11. Does standard NetworkPolicy natively support filtering domains/FQDNs by name?
12. Why does blocking outbound UDP/TCP 53 to the Internet not necessarily block DoH over HTTPS/443?
13. Why does **`nslookup` PASS while `wget` FAIL** not by itself prove the DNS policy is wrong?
14. If kubelet/node traffic still passes despite default-deny, which defense layer must be investigated?
15. Why should DNS errors never be fixed using **`egress: - {}`**?
16. Is **`kubectl get networkpolicy`** sufficient proof that the CNI is enforcing?

## 19. Reference Documentation and Takeaways

**Official references to verify version- and platform-specific syntax and behavior:**

- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — DNS for Services and Pods: https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- Kubernetes — Customizing DNS Service: https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/
- Kubernetes — Using NodeLocal DNSCache: https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/
- Kubernetes — Service virtual IPs and proxies: https://kubernetes.io/docs/reference/networking/virtual-ips/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — NetworkPolicy API: https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/

**Key takeaways:**

- **Default-deny requires evaluating ingress and egress separately**; standard NetworkPolicy consists of **additive allow** rules rather than ordered deny/allow firewall rules.
- **DNS is an intentional egress exception**, typically requiring UDP/TCP 53 to **the actual resolver**, not opening port 53 network-wide.
- **CoreDNS Pod selectors and NodeLocal DNSCache use different packet paths**; verify real DNS paths and CNI enforcement before applying policies.
- **DNS resolution does not equal application access permission**. Beyond DNS, business egress, destination ingress, TLS, and authorization are still required.
- **Do not rely on standard NetworkPolicy to promise FQDN/DoH filtering or all host/node traffic control**; those needs require resolver policies, egress proxies, CNI extensions, or host/cloud firewalls.
- **Security evidence must include both positive and negative tests**; existing manifests do not prove unauthorized flows are blocked.
- **Production rollouts need a dependency matrix, canary, telemetry, and rollback**, rather than dropping cluster-wide default-deny just to see what breaks.
