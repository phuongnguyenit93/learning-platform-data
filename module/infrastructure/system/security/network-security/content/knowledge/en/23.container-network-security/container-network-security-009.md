# Container Egress Control: Restricting Outbound Traffic by Least Privilege

**Egress control** is the set of measures determining **where a container, Pod, or workload is allowed to initiate outbound connections, over which protocol, under which identity conditions, and through which control point**. While ingress answers "who can reach this service?", egress answers "where can this service reach out?". In practice, a Pod serving a REST API may need to call a database, DNS, a payment provider, or an observability system, yet it has no reason to reach every internal subnet, the entire Internet, or cloud management endpoints.

Within the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, egress control integrates **network segmentation, firewalls, Zero Trust, TLS/mTLS, VPNs, DNS, IDS/IPS, API security, and cloud network security**. Its goal extends beyond reducing data exfiltration, SSRF, or lateral movement: egress control also helps **separate production from development privileges, contain the impact of a compromised container, govern partner connectivity, and produce audit evidence**.

This lesson uses Kubernetes as its primary example because it is widespread for dynamic container lifecycles, while also explaining boundaries across Docker/Podman, cloud VPCs, proxies, CNIs, and service meshes. **Standard Kubernetes NetworkPolicy primarily governs by Pod, IP, port, and protocol; it does not natively inspect DNS names, HTTP paths, JWTs, TLS identities, or business intent.** Enforcing policies by domain name, workload identity, or payload requires components with those capabilities.

All hostnames ending in `.example` and IP addresses from documentation ranges serve as hypothetical examples, not production endpoints. Commands are intended strictly for authorized labs or infrastructure. Any YAML marked *pseudopolicy* is not directly deployable configuration.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **egress, ingress, east–west, north–south**, source workloads, and policy enforcement points.
2. Build **destination allowlists driven by business needs**, rather than letting every Pod reach the entire network by default.
3. Understand **Kubernetes NetworkPolicy egress isolation, `policyTypes`, `podSelector`, `namespaceSelector`, `ipBlock`, `ports`**, and additive policy combination.
4. Configure **default-deny egress** templates and grant minimal exceptions for DNS, internal services, or static IP destinations.
5. Explain why egress filtering by **FQDN, URL, HTTP method, and workload identity** requires mechanisms beyond standard NetworkPolicy.
6. Analyze **egress gateways, forward proxies, NAT/SNAT, security groups, VPC routes, and cloud firewalls**.
7. Recognize risks from **SSRF, cloud instance metadata, DNS tunneling, DoH, IPv6, `hostNetwork`, and privileged workloads**.
8. Verify **both outbound and return paths**, allow/deny logs, actual CNI enforcement, and alternate bypass routes.
9. Design rollouts that preserve DNS, container image pulls, service meshes, monitoring, and legitimate application flows.
10. Construct a test matrix, investigate incidents, and operate egress policies with owners, expiration dates, auditing, and rollback.

## 2. What Is Egress and the Scope of the Concept

At the network layer, **egress** is traffic leaving an endpoint or a protected domain. **Perspective matters**: the same request can be egress from Pod A while acting as ingress to Pod B.

~~~mermaid
flowchart LR
    A[Pod Orders API] -->|Orders Egress| B[Pod Catalog]
    A -->|Egress outside cluster| G[Egress gateway / firewall]
    G -->|Approved connection| P[Partner HTTPS API]
    B -.Catalog Ingress.-> A
    G -.Flow logs / verdict.-> S[Security monitoring]
~~~

### 2.1. Flow Types

| Type | Example | Control Significance |
|---|---|---|
| **Pod → Pod (same namespace)** | Orders calls Catalog | Egress for Orders, ingress for Catalog |
| **Pod → Pod (cross-namespace)** | App calls Payment | Cross-namespace segmentation, identity, and both endpoints |
| **Pod → internal database** | App calls PostgreSQL | Port/IP or service identity, DB authentication |
| **Pod → DNS resolver** | Service/partner lookup | Allow only approved resolvers; check DNS policy and cache |
| **Pod → Internet** | Calling a vendor API | Egress allowlist, TLS verification, proxy, and quotas |
| **Pod → cloud API/metadata** | Acquiring tokens or control calls | IAM/service identity, restrict sensitive endpoints |
| **Node → container registry** | Kubelet/runtime image pull | Typically **node/runtime egress**, not app Pod egress |
| **Control plane → node/Pod** | Kubernetes probes or management | Distinct path; do not treat as regular Pod egress |

**Do not equate containers with Pods:** multiple containers inside one Kubernetes Pod typically **share a network namespace, Pod IP, and port space**. Core NetworkPolicy selects **Pods**, not separate allowlists between two containers in the same Pod.

### 2.2. Egress Control Does Not Replace Authorization

A Pod permitted to reach TCP/443 on a partner API is not automatically authorized to read another tenant's records. You still need **TLS server identity, properly scoped/audience tokens, business authorization, logging, and key rotation**. Nor does an "internal" source IP prove the caller is trustworthy.

## 3. Why Broad Default Outbound Access Is Dangerous

A compromised container may attempt to:
- Exfiltrate data to the Internet over HTTPS or other protocols.
- Reach remote command-and-control infrastructure when network paths exist.
- Access databases, Redis instances, message brokers, or APIs in other namespaces.
- Query metadata or control-plane endpoints for credentials if cloud settings allow it.
- Probe internal management ports even when those ports are not Internet-facing.
- Abuse URL-fetching or webhook features in the app to trigger **SSRF**.
- Use unapproved DNS resolvers or tunnel data through DNS.
- Contact registries or repositories outside supply-chain policy.
- Exhaust outbound NAT ports, conntrack tables, or cloud quotas.

**Egress denial does not cure container compromise.** It shrinks the set of reachable targets and raises detection signals. If an allowed destination is a service capable of forwarding data indiscriminately, an attacker can still abuse it; always inspect **paths through intermediate proxies**.

### 3.1. Zero Trust Model for Outbound Traffic

Instead of "cluster Pods can call anything," define:

\[
\text{Allowed Flow} =
\text{Source Workload} \land
\text{Destination} \land
\text{Protocol/Port} \land
\text{Identity/Authorization} \land
\text{Context/Policy}
\]

This is a **conceptual framework**, not a formula enforced wholly by Kubernetes NetworkPolicy. Core NetworkPolicy covers part of this at the Pod/CIDR/port level; identity, hostnames, HTTP methods, and resource attributes must be enforced at other layers.

## 4. Mapping Trust Boundaries in a Container Platform

A modern container platform contains multiple egress paths.

~~~mermaid
flowchart TB
    POD[App Pod] --> DNS[Cluster DNS / NodeLocal DNS]
    POD --> INT[Internal API / DB]
    POD --> GW[Proxy or Egress Gateway]
    GW --> FW[Cloud Firewall / NAT]
    FW --> PARTNER[External Partner]
    NODE[Worker Node / Kubelet] --> REG[Container Registry]
    POD -.Blocked by policy.-> META[Cloud Metadata]
    POD -.Blocked by policy.-> MGMT[Management Networks]
    CTRL[Network policy + IAM + GitOps] -.Governs.-> POD
    CTRL -.Governs.-> GW
    FW -.Traffic logs.-> SIEM[SIEM]
    POD -.CNI/flow logs.-> SIEM
~~~

Four critical boundaries:

1. **Container/Pod → cluster network:** who may reach DNS, internal APIs, DBs, and the service mesh?
2. **Cluster → cloud VPC / on-premises:** which routes, SGs, firewalls, and VPNs allow traffic?
3. **Cloud network → Internet:** are proxies, NATs, gateways, egress inspection, or allowlists in place?
4. **Workload → identity/control plane:** are IAM, cloud metadata, Kubernetes API, and secrets restricted?

A flow may bypass an expected gateway via **PrivateLink/private endpoints, VPC peering, `hostNetwork`, NodePort, direct Internet routes, or out-of-policy DNS-over-HTTPS**. Inventorying **every path** is therefore just as vital as writing individual rules.

## 5. Defense in Depth for Egress

| Layer | What It Controls | What It Cannot Solve Alone |
|---|---|---|
| **Core Kubernetes NetworkPolicy** | Selects Pods and allows ingress/egress by Pod/namespace/CIDR/port | FQDNs, HTTP paths/URLs, JWTs; depends on CNI enforcement |
| **CNI-specific policy** | May add FQDN, DNS proxy, L7, or cluster-wide rules | Non-portable semantics; requires product verification |
| **Cloud SG/NACL/firewall** | IPs, subnets, protocols, stateful/stateless cloud rules | Pod identity and app authorization may be invisible |
| **Routing / Transit hub** | Network reachability, next hops, inspection paths | Not application authorization |
| **Egress gateway / forward proxy** | Egress choke point, identity, host/URL rules per capability | Cannot force traffic through itself if bypass routes remain |
| **DNS resolver/filter** | DNS queries, domain policy, query logging | Hardcoded IPs, cached DNS, rogue DoH/DoT |
| **Service mesh** | Service identity/mTLS, proxy-layer policies/telemetry | Does not stop out-of-proxy bypass without enforcement |
| **IAM + application** | Cloud API permissions, token scopes, business rules | Does not restrict raw TCP/UDP to the Internet |
| **Runtime hardening** | Prevents containers from altering networking, capabilities, secrets | Does not replace routing/egress allowlists |
| **Monitoring/response** | Detects anomalous flows and route/policy drift | Does not guarantee blocking every flow in real time |

**No single YAML protects all outbound flows from Kubernetes, nodes, `hostNetwork`, and cloud APIs.** Your process must place enforcement at the right points and test each path.

## 6. How Core Kubernetes NetworkPolicy Works

Kubernetes **NetworkPolicy** is a declarative API specifying allowed traffic into/out of **selected Pods** atop a supporting CNI plugin. It is not a firewall daemon embedded in YAML; controllers and the dataplane enforce it per environment.

### 6.1. Key Fields

- **`metadata.namespace`:** namespace owning the NetworkPolicy object.
- **`spec.podSelector`:** selects Pods **within the NetworkPolicy's namespace**. Empty selector `{}` selects every Pod in that namespace.
- **`spec.policyTypes`:** **`Ingress`**, **`Egress`**, or both.
- **`spec.ingress`/`egress`:** lists of **allow rules**; the core API offers no ordered explicit-deny rules.
- **`egress[].to`:** destination Pods/namespaces or CIDRs matched.
- **`egress[].ports`:** destination protocols and ports for the rule.
- **`ipBlock`:** specified CIDR, optionally with `except` exclusions per API.

**A Pod is egress-isolated only when at least one NetworkPolicy selects it and places it under Egress isolation** explicitly or via defaulting semantics. Once isolated, permitted outbound connections equal the **union of allow rules** across all matching policies. Adding another policy can only **grant more** access; you cannot write a standard policy to "deny override" an overly permissive allow in another policy.

### 6.2. How Multiple Policies Combine

Suppose:
- Policy A lets Orders Pods call DNS.
- Policy B lets Orders Pods call Catalog.
- Policy C is added later with no egress rules.

If all three select the same Pod and specify Egress isolation, permissions from A and B remain unioned; **Policy C does not revoke A or B**. To narrow permissions, edit/delete the permissive policy or use another enforcement mechanism with verified semantics.

### 6.3. Unidirectional or Bidirectional?

When Pod A calls Pod B:
- A needs **egress** permission if A is outbound-isolated.
- B needs **ingress** permission if B is inbound-isolated.
- Return traffic for an allowed connection is generally handled via connection tracking in the NetworkPolicy model; you do not need an independent outbound allow-all rule merely for replies.

However, exact behavior of **state tracking, NAT, Service translation, and host networking** depends on the network plugin. NetworkPolicy never replaces application-layer checks.

### 6.4. Limitations to Keep in Mind

1. Core NetworkPolicy has no **DNS name/FQDN** rules.
2. Core NetworkPolicy has no **HTTP method/path, Kafka topic, or database table** rules.
3. Selecting Pods by labels does not prevent callers from forging labels if Kubernetes RBAC is misconfigured.
4. Enforcement for **`hostNetwork`, node-originated traffic, or host-to-Pod traffic** varies by implementation; never extrapolate Pod-to-Pod denial into full node isolation.
5. There is no ordering or deny precedence among Core NetworkPolicies.
6. Permitting an **L4 port** does not mean server certificates were verified.
7. Service IP / Pod IP NAT differences cause **`ipBlock`** scope to vary across implementations.
8. If the CNI lacks NetworkPolicy support, creating the API object **does not enforce blocking**.

## 7. Creating Default-Deny Egress for a Namespace

A practical baseline selects every Pod in a namespace while omitting egress allow rules.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders-prod
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

Meaning:
- Selects all Pods in namespace **`orders-prod`**.
- Isolates them for **egress**.
- Grants zero egress allowances inside this policy.
- **Does not alter ingress isolation** via this policy alone.
- **Does not override** egress already granted to those Pods by another policy.

### 7.1. Why Default Deny Often Breaks Applications

If an app requires DNS, databases, IdPs, metrics, NTP/time sync, or outbound HTTPS without exceptions, those flows can be blocked. While intentional for default deny, **enabling it wholesale without dependency inventory easily causes outages**.

### 7.2. One Baseline Is Not a Complete Policy

A namespace often hosts diverse Pods:
- Orders API.
- Queue worker.
- Migration/maintenance job.
- Metrics exporter.
- Sidecar / service mesh proxy.
- Init container.
- Scheduled CronJob.

Each workload may need distinct outbound access; **workload-specific policies** reduce blast radius far better than reopening the entire namespace after default deny.

## 8. Allowing Controlled DNS Egress

DNS is the first dependency commonly overlooked when turning on default deny. In CoreDNS clusters, a common pattern permits UDP/TCP 53 strictly to **DNS Pods** from selected workloads.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-cluster-dns
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app: orders-api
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

**Exact note:** within a single **`to`** list element, placing **`namespaceSelector` and `podSelector` at the same level** selects **matching Pods inside matching namespaces**—not "all Pods in that namespace" plus "matching Pods in the current namespace."

This example works only if:
- Namespace `kube-system` bears **`kubernetes.io/metadata.name=kube-system`**.
- DNS Pods actually carry **`k8s-app=kube-dns`**; labels vary by distribution.
- The CNI evaluates selectors accurately and DNS traffic reaches those Pods.
- CoreDNS or the DNS implementation has proper forwarding/return paths.
- **NodeLocal DNSCache**, a CNI DNS proxy, or Service IP translation does not require different selectors.

### 8.1. NodeLocal DNSCache and Special DNS IPs

If workloads query a **link-local address** for NodeLocal DNSCache, policies matching CoreDNS Pods might miss traffic seen by the CNI. Depending on your CNI, you may need policies targeting the node cache IP/process or a vendor-supported DNS proxy.

**Never add `0.0.0.0/0:53` to "fix" DNS blindly**, as it allows queries to rogue resolvers and opens an exfiltration channel.

### 8.2. DNS Over TCP Is Not a Rare Edge Case

DNS normally uses UDP 53, yet **TCP 53 is still needed** for large/truncated responses, fallbacks, or specific mechanisms. DNS policies should therefore cover both UDP and TCP 53 to the actual resolver. DoT (TCP/853) and DoH (HTTPS/443) are distinct flows and are not governed merely by permitting port 53.

### 8.3. DNS Requests vs. DNS Responses

Allowing a query packet to the resolver does not constrain what IP an app subsequently connects to. For dynamic hostnames, enforce **FQDN policies or an egress proxy** rather than opening broad IP ranges just because DNS returned them.

## 9. Allowing Calls to an Internal Service

Example: **Orders API** is allowed to call **Catalog API** in namespace **`catalog-prod`** on port 8443.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-catalog
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: catalog-prod
          podSelector:
            matchLabels:
              app: catalog-api
      ports:
        - protocol: TCP
          port: 8443
~~~

For this call to succeed:
1. Catalog Pods must carry the expected label.
2. The Kubernetes Service must route to Catalog Pods on the matching **`targetPort`**; the NetworkPolicy port must reflect traffic at the enforcement point (pre-/post-NAT depending on CNI).
3. If Catalog Pods are ingress-isolated, **Catalog's ingress policy** must also admit Orders.
4. Applications must validate server identity via TLS/mTLS and enforce API permissions.
5. With a service mesh sidecar, inspect proxy policies and actual listening ports used.

**NetworkPolicy never handles per-item Catalog permissions.** Once L4 succeeds, Catalog must still enforce business authorization.

### 9.1. Risk of Mismatching Namespace/Pod Labels

Consider this selector:

~~~yaml
# Illustrates incorrect intent when trying to select a Pod in another namespace.
to:
  - namespaceSelector:
      matchLabels:
        team: catalog
  - podSelector:
      matchLabels:
        app: catalog-api
~~~

Here there are **two separate items**, giving **OR** semantics: any destination Pod in a namespace labeled **`team=catalog`**, **OR** any Pod labeled **`app: catalog-api` inside the policy's own namespace**. That differs sharply from targeting Catalog Pods inside one specific namespace.

**Do not rely on YAML syntax linting alone; inspect selector semantics and test actual reachability.**

## 10. Allowing Access to an External IP Address

When a destination holds a **static, governed address**, Core NetworkPolicy can use **`ipBlock`**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-allow-external-partner-ip
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 198.51.100.10/32
      ports:
        - protocol: TCP
          port: 443
~~~

**`198.51.100.10` is a documentation-reserved address**, not a real partner IP; this example is illustrative.

### 10.1. When Is `ipBlock` Appropriate?

- Target systems use **static IPs** or CIDR blocks with clear ownership and contracts.
- IP/allowlist updates can be governed safely.
- Destinations are not in-cluster workloads better matched by Pod/namespace selectors.
- CNI routing/NAT semantics are well-understood at the policy enforcement point.

### 10.2. When Should You Avoid Relying on `ipBlock`?

- SaaS backends behind CDNs or frequently rotating IP pools.
- FQDNs returning multiple regional A/AAAA records.
- Requirements to filter by **HTTP Host, URI/path, or server identity**.
- NAT/proxy hops making the Pod's destination IP differ from the ultimate endpoint.
- Pod/Service IPs whose CNI NAT timing is unverified.
- Shared multi-tenant CIDRs making IP allowlists overly broad.

**A NetworkPolicy `ipBlock` checks an IP address, not whether callers truly reach the right hostname or partner.** When IPs churn, use verified update pipelines or an egress proxy with domain/identity controls.

## 11. Comparing Destination Selectors and `ipBlock`

| Selection Method | Best For | Risks / Caveats |
|---|---|---|
| **`podSelector`** | Pods within the policy's namespace | Depends on accurate labels and RBAC |
| **`namespaceSelector`** | One or more namespaces | Can be overly broad if used without `podSelector` |
| **`namespaceSelector` + `podSelector` in one element** | Specific workloads across namespaces | Verify both selectors carefully |
| **`ipBlock` CIDR** | External / static IP destinations | No DNS/TLS identity check; NAT and overlap issues |
| **Service name (DNS)** | No native field in Core NetworkPolicy | Requires CNI FQDN policy or proxy for L7/domains |
| **Workload identity / SPIFFE** | Internal mTLS/mesh services | Outside Core NetworkPolicy; needs dedicated engine |
| **HTTP Host/path** | API calls via proxy | Requires L7 gateway/proxy and bypass prevention |

### 11.1. Why a Service IP in `ipBlock` Can Mislead

A Kubernetes Service may present a **virtual IP** translated to Pod IPs by `kube-proxy`, eBPF load balancing, or dataplane components. **Whether NAT happens before or after policy enforcement** varies across CNIs and datapaths, affecting whether an **`ipBlock` targeting a ClusterIP** works.

For internal services, prefer label selectors where appropriate and test behavior; never treat a ClusterIP `ipBlock` as portable across distributions.

## 12. FQDN Egress: Domain Names Are Not Static Addresses

A common requirement reads: "Pods may only call **`api.partner.example`** over HTTPS." Core NetworkPolicy **has no `toFQDNs` attribute** in the standard API. Some CNIs/vendors add **FQDN policies** or DNS proxies; alternatively, deploy an **HTTP CONNECT forward proxy / egress gateway** with domain allowlists.

### 12.1. Prerequisites for FQDN Controls

- Clients must use the monitored resolver / egress path.
- The policy engine must map DNS names to IPs with clear semantics.
- DNS records involve **TTLs, multiple IPs, CDNs, failovers, and caches**.
- Handle **A and AAAA** records, CNAME chains, and dynamic address pools.
- Mitigate **hardcoded IPs, rogue DoH/DoT, host files, local caches, or proxy bypass**.
- If policies inspect HTTP Host/SNI, account for **TLS encryption, proxy modes, QUIC/HTTP/3, and ECH** per product support.

### 12.2. DNS-Based Policy Does Not Authenticate Servers

Even when the resolver returns an IP for `api.partner.example`, the app still needs:
- TLS certificate and hostname verification.
- Certificate pinning or trust constraints where justified with a rotation plan.
- Properly scoped tokens with verified issuer/audience.
- Redirect protections blocking redirects to unapproved hosts.
- Endpoint/response validation at appropriate layers.

**Allowing a domain does not guarantee every URL/path on that domain is safe.** Shared hosting and CDNs can serve multiple tenants.

### 12.3. Caution with Wildcard Policies

Permitting **`*.example`** may expose staging systems, partner subdomains, takeover-prone endpoints, or future subdomains. Restrict to exact hostnames and owners whenever possible. Wildcard matching semantics differ across CNIs and proxies—check whether apex domains or nested subdomains match.

## 13. DNS Tunneling and Unauthorized Resolvers

When outbound HTTP/HTTPS is restricted yet UDP/53 remains open to arbitrary Internet IPs, a workload could establish an out-of-policy channel over DNS if resolvers and queries are abused.

### 13.1. DNS Controls

1. Allow Pods to query only **approved resolvers**, never port 53 to all destinations.
2. Verify NodeLocal DNSCache / cluster DNS paths and enforce accordingly.
3. Enable **DNS filtering/logging** with defined retention, privacy, and access controls.
4. Detect anomalous DNS query volumes, query lengths, rates, and domain entropy via monitoring.
5. Govern applications attempting direct **DoH/DoT** bypassing policy.
6. Correlate DNS query logs with outbound flows; never assume a DNS lookup proves an app connection succeeded.
7. For private zones, prevent misconfigured forwarding from leaking internal names.

### 13.2. DoH/DoT Do Not Vanish from Egress

DoH typically runs over **HTTPS/443**, and DoT over **TLS/853**. A NetworkPolicy blocking external UDP/53 does not block DoH if an overly broad HTTPS egress rule exists. Controlling them requires combining **network allowlists, proxy/domain policies, and application configuration**.

**Do not label encrypted DNS inherently malicious**; enterprise policies may approve encrypted DNS to trusted resolvers. The risk lies in **unauthorized resolution paths, blind spots, or data leakage**.

## 14. Egress Gateways and Forward Proxies

An **egress gateway** centralizes outbound traffic before it reaches external destinations. A **forward proxy** handles requests on clients' behalf and can enforce policies on destination hosts, URLs, or identities depending on mode and product.

~~~mermaid
flowchart LR
    POD[App Pod] -->|By policy| EG[Egress Gateway / Proxy]
    EG -->|Approved destinations only| FW[Firewall / NAT]
    FW --> EXT[External API]
    POD -.Blocked.-> EXT
    EG -.Auth + routing decisions.-> SOC[SIEM]
    FW -.Flow/NAT logs.-> SOC
~~~

### 14.1. Proxy Modes

| Type | How It Works | Key Considerations |
|---|---|---|
| **Explicit forward proxy** | App uses `HTTP(S)_PROXY` or proxy endpoint | App can bypass proxy if direct egress remains; enforce at network layer |
| **HTTP CONNECT proxy** | Client requests TCP tunnel to host/port | Verify destination, identity, TLS, and CONNECT policy |
| **Transparent proxy** | Traffic redirected by network/sidecar | Complex DNS/NAT/MTU, state, and protocol handling |
| **Service mesh egress gateway** | Mesh routes outbound traffic through gateway | Does not guarantee all traffic passes without direct-bypass blocking |
| **Cloud managed firewall/egress** | Cloud routes, NAT, firewall | May lack Pod/user identity or HTTP URL visibility |
| **Application-level broker** | Service calls internal broker, broker calls partner | Enforces business control, making the broker a high-value asset |

### 14.2. Do Not Assume Proxies Decrypt TLS

An **HTTP CONNECT** forward proxy may simply forward TLS tunnel bytes without decrypting payloads. Inspecting URLs/paths/bodies requires an **application gateway** authorized to terminate TLS or carefully evaluated TLS interception. **TLS interception** introduces privacy, private key, truststore, mTLS, and performance risks; never enable it blindly.

### 14.3. Forcing Traffic Through the Gateway

Ensure:
1. Pods only have outbound paths to the gateway and approved internal targets.
2. Direct Internet routes do not permit bypass.
3. The gateway enforces caller identity, permissions, and per-consumer allowlists.
4. Cloud firewalls/networks permit external egress only from the gateway/egress subnet.
5. Backup/failover paths enforce equivalent controls.
6. Alternate IPv6, UDP, or QUIC paths cannot skip enforcement.
7. Logs attribute traffic to specific workloads, tenants, or service identities.

**Setting `HTTPS_PROXY` environment variables alone does not prevent bypass** if the container can still open direct TCP sockets.

## 15. NAT, SNAT, and Source Identity After Egress

In many cloud/Kubernetes environments, Pod outbound traffic undergoes **SNAT** to a node IP, gateway IP, public NAT IP, or proxy IP. External targets may see only **a shared IP**, hiding which Pod sent the traffic.

### 15.1. Consequences

- Partners allowlist the **NAT egress IP**, not Pod IPs.
- Partner logs see only the gateway, requiring internal correlation.
- IP-based rate limits may affect multiple workloads sharing the NAT IP.
- Multi-region setups or failovers may change egress IPs.
- NAT port exhaustion or conntrack limits can trigger timeouts.
- Source-IP firewall rules must reflect **the IP visible at that enforcement point**.
- A firewall seeing node IPs lacks namespace/service identity by itself.

~~~text
Pod A: 10.244.1.10:54001 ----+
                             |
Pod B: 10.244.2.20:55002 ----+--> SNAT / Egress IP 203.0.113.25 --> Partner
                             |
Pod C: 10.244.3.30:56003 ----+

Partner sees 203.0.113.25; internal systems need NAT mappings
and timestamps to attribute back to a Pod/workload.
~~~

**`203.0.113.25` is a documentation address**, not a real NAT endpoint.

### 15.2. Egress IP per Namespace or Workload

Some CNIs and cloud platforms support **per-workload, namespace, or node-pool egress IP assignment**. This helps with partner allowlists and attribution, yet:
- It does not replace workload identity or TLS.
- Failover may shift IPs; check capacity, support, and HA.
- If multiple Pods share an IP, detailed auditing is still needed.
- Semantics are non-portable across Core Kubernetes NetworkPolicy.
- Restrict who can alter assignments, labels, or routes.

## 16. Cloud Instance Metadata and SSRF

A Pod or container able to call an infrastructure metadata/identity endpoint may retrieve environment info or credentials depending on cloud configuration, workload identity, and permissions. **SSRF** magnifies this risk when an app accepts caller-supplied URLs and fetches internal network resources.

### 16.1. Risk Model

~~~mermaid
flowchart TD
    USER[API Caller] --> FETCH[App with URL fetch capability]
    FETCH -->|Unrestricted internal request| META[Cloud metadata / node credentials]
    FETCH -->|Legitimate request| PARTNER[Approved partner]
    META -.Credential exposure risk.-> INCIDENT[Security incident]
    POLICY[Egress allowlist + app URL validation + IAM] -.Must protect.-> FETCH
    POLICY -.Block unauthorized path.-> META
~~~

In real environments, **metadata endpoints, hop limits, authentication tokens, and protections** differ by cloud provider. For example, AWS IMDSv2 uses session tokens and configurable hop limits; while it mitigates certain SSRF vectors, **it does not replace IAM least privilege, workload isolation, or egress controls**.

### 16.2. Combined Mitigations

- Assign **workload identities** per service/namespace with least privilege, avoiding shared node-wide credentials.
- Never keep overly broad credentials inside container environments.
- Restrict access to metadata/control-plane endpoints for workloads that do not need them, per cloud/CNI capabilities.
- Enforce governed URL destination allowlists in apps; guard redirects and DNS rebinding.
- Validate resolved and final connection targets at the appropriate layer rather than relying solely on regexes.
- Separate management networks from service data paths.
- Restrict Kubernetes API permissions and token auto-mounts on Pods that need none.
- Log anomalies with data minimization, never exposing secrets.
- Test flows using representative lab workloads rather than trusting a single environment variable.

### 16.3. Do Not Block Metadata Blindly

Some platforms **require** communication with provider metadata/identity endpoints for workload identity or bootstrapping. Blocking them blindly can break AWS/GCP/Azure workload identity or managed agents. Identify **which Pods legitimately require access**, use provider-hardened flows, and adopt safer identity mechanisms.

## 17. Container Runtimes, Docker, Podman, and Host Networking

Kubernetes handles orchestration, while Docker, Podman, containerd, and Linux networking introduce distinct low-level behaviors.

### 17.1. Docker Bridges and Default Outbound Traffic

On standard Docker bridge networks, containers can initiate outbound connections via host NAT/firewalls whenever host routes exist. **Placing a container on a private bridge does not automatically mean "no Internet."** Actual reachability depends on host routing, firewalls, network drivers, and runtime flags.

### 17.2. Docker `network=none`

Running a container with **networking disabled** (a network namespace with no uplink) sharply curtails outbound traffic, fitting completely offline batch jobs. However, it also disables DNS, service calls, and ordinary telemetry.

~~~text
Offline file-processing container
  - Needs no DNS/HTTPS/API/DB
  - network=none (when runtime permits)
  - Input/output via governed volumes or mechanisms
~~~

This is an architectural pattern, **not a default setting for microservices**.

### 17.3. Host Networking and Network Privileges

Workloads using **`hostNetwork`**, `privileged` mode, or strong network capabilities like **`NET_ADMIN`** interact directly with the node's network stack unlike ordinary Pods. Core NetworkPolicy **should not be relied upon as a solid barrier for such privileged workloads**, because support and enforcement vary across CNIs.

Controls needed:
- Restrict **`privileged`/`hostNetwork`/`hostPID`/`hostPath`** via admission policies.
- Drop unnecessary Linux capabilities.
- Enforce Pod Security Admission / policy engines at appropriate standards.
- Govern Kubernetes RBAC for creating/modifying workloads.
- Isolate privileged workloads onto dedicated node pools if needed.
- Protect host firewalls, node IAM, and runtime sockets.
- Audit changes and run negative tests whenever labels or host networking change.

### 17.4. Multi-Container Pods

Sidecar proxies, init containers, and application containers share **a single Pod network namespace**. Core NetworkPolicy cannot differentiate "app may call the API, sidecar may not" within the same Pod. Separating outbound privileges requires **splitting workloads into separate Pods**, enforcing proxy/application identities, or stronger sandboxing.

### 17.5. Kubelet Image Pulls Are Not App Pod Egress

**Image pulls** are typically performed by kubelet or the node's container runtime **before the Pod runs**, so a Pod's egress NetworkPolicy **does not control node image pulls**. Govern these separately:
- Node egress to registries and artifact mirrors.
- Registry authentication and image pull secrets.
- Image signing, verification, and admission controls where applicable.
- Supply-chain policy and SBOM/vulnerability management.
- Node firewalls, DNS, caching, and control-plane networking.

Conversely, if a **running container** downloads binaries/packages from the Internet itself, that traffic is workload egress and must obey application egress allowlists.

## 18. IPv4, IPv6, and Dual-Stack Egress

A dual-stack cluster can carry both **IPv4 and IPv6 Pod addresses**, Service addresses, and egress routes. If controls govern only **`0.0.0.0/0`** or IPv4 NAT, workloads might still reach external destinations over **IPv6** when routes/policies allow.

### 18.1. Areas to Inspect

| Aspect | IPv4 | IPv6 |
|---|---|---|
| Destination address | A records, IPv4 literals | AAAA records, IPv6 literals |
| Default route | `0.0.0.0/0` | `::/0` |
| NetworkPolicy `ipBlock` | IPv4 CIDR | IPv6 CIDR; requires CNI support |
| Egress translation | SNAT/NAT gateway or proxy | Direct routing, NAT66/NAT64/egress-only gateway per platform |
| Firewall | Security groups/iptables/eBPF rules | Matching IPv6 rules and attachments required |
| DNS | IPv4 or dual-stack resolver | Matching resolver and AAAA handling |
| Metadata / link-local | Specific private addresses | Provider-specific IPv6 addresses/mechanisms |
| Observability | IPv4 flow logs | Verify IPv6 flows are also captured |

### 18.2. Designing for Dual-Stack

1. Inventory IPv4/IPv6 ranges across Pods, Services, nodes, and external targets.
2. Verify whether the CNI and cloud firewalls **enforce IPv6 NetworkPolicies accurately**.
3. Never configure an IPv4 allowlist and assume IPv6 is automatically governed.
4. Apply routes, SGs, firewalls, and proxy rules across **both address families**.
5. Check DNS A/AAAA records and client address-selection behavior.
6. Test IPv4 and IPv6 sources and destinations separately.
7. Verify Services, NodeLocal DNS, and NAT64 if used.
8. Verify logging, SIEM ingestion, route changes, and failovers over IPv6.

**IPv4 NAT does not block IPv6.** If egress monitoring inspects only public IPv4 NAT logs, add Pod/CNI or IPv6 gateway telemetry to eliminate blind spots.

## 19. Kubernetes API and Workload Identity

Pods occasionally need to call the **Kubernetes API server** to watch ConfigMaps, metadata, or resources per assigned permissions. Never allow all Pods unrestricted connectivity to the API server merely because they live inside the cluster.

### 19.1. Two Coordinate Permission Layers

- **Network reachability:** which workloads have a TCP/TLS path to the Kubernetes API endpoint?
- **Kubernetes RBAC:** which ServiceAccounts may run which verbs on which resources?

A Pod with a route to the API server but lacking RBAC permission must still be rejected by the API. Conversely, even with broad ServiceAccount grants, blocking API egress from Pods that need no API access cuts exposure if compromised.

### 19.2. ServiceAccount Tokens

A Pod needing no Kubernetes API access can:
- Use a minimal-privilege ServiceAccount.
- Consider setting **`automountServiceAccountToken: false`** where workload-compatible.
- Restrict RBAC permissions for Secrets, Pods, NetworkPolicies, and Namespaces.
- Use managed workload identity / cloud IAM for required cloud APIs.
- Keep private keys and cloud credentials out of images and ConfigMaps.

**Blocking egress does not invalidate a stolen token** if an attacker finds another route to the API server. Manage credential scope, lifetimes, and access logs in parallel.

### 19.3. Cluster Service IP and API Endpoints

The Kubernetes API may be reached via a **Service IP**, DNS name, or provider-managed endpoint. When writing NetworkPolicies, verify **CNI handling of Service VIPs and endpoint translation**, rather than blindly copying an `ipBlock` from another cluster.

Never open **`0.0.0.0/0:443`** merely because one component calls the Kubernetes API; doing so permits HTTPS to countless unrelated endpoints.

## 20. Service Mesh and Identity-Based Egress

A service mesh can provide **mTLS, service identities, traffic routing, authorization, and telemetry** between workloads or toward an egress gateway. However, a mesh does not replace egress network policies by default.

### 20.1. Two-Layer Architecture

~~~mermaid
flowchart LR
    APP[App Pod + Sidecar / Ambient] --> MESH[Mesh Egress Gateway]
    MESH -->|Destination identity/policy| EX[Partner Service]
    NET[CNI NetworkPolicy] -.Allow only gateway and approved targets.-> APP
    AUTH[Identity & mTLS policy] -.Authenticate service.-> MESH
    FW[Cloud Firewall / NAT] -.Block direct bypass.-> EX
    MESH -.Audit flows.-> SOC[SIEM]
~~~

### 20.2. Two Bypass Vectors to Test

1. **Direct network bypass:** an app or Pod connects straight to an external IP, skipping the gateway.
2. **Proxy configuration bypass:** a workload uses TCP/UDP protocols or ports outside proxy interception, or a privileged container modifies redirect rules depending on mesh mode.

Pair mesh policies with **CNI/network enforcement and pod permissions**. A mesh policy tied to a sidecar egress gateway only protects traffic that actually passes through the gateway.

### 20.3. Identity Does Not Replace Domain Verification

A mesh validates internal service identities (such as mTLS URI SANs). For public SaaS, the gateway may see only **FQDN/CONNECT/SNI** or rely on app-supplied headers. **Source Pod service identity** does not authenticate the external server; clients still need TLS hostname validation and correct CA trust.

### 20.4. Centralized Gateway Risk Model

The gateway becomes:
- A traffic and cost aggregation bottleneck.
- A point observing destinations and request metadata.
- Infrastructure requiring patching and HA.
- A target for credential abuse or traffic laundering.
- A log source needing redaction, retention, and IAM.

Establish capacity budgets, autoscaling, token/certificate rotation, least privilege, and **explicit fail-closed or fail-open rules**. Never allow failover to open direct Internet routes silently without approval.

## 21. Egress to Cloud, On-Premises, and Management Networks

In multi-VPC/VNet or hybrid environments, "no Internet" **does not equal safe**. A Pod may have routes to on-premises data centers, control-plane endpoints, VPC peerings, or shared-services hubs.

### 21.1. Destination Zones

| Destination Group | Example | Control Objective |
|---|---|---|
| Approved public SaaS | Partner APIs | HTTPS identity, domain/IP allowlist, quotas |
| Cloud provider APIs | Object storage, queues, KMS | Private endpoints / IAM and endpoint policies |
| Internal applications | Catalog/Payments services | Selectors + mTLS + app authorization |
| Databases / caches | PostgreSQL/Redis | Authorized workloads, ports, and DB credentials only |
| Control / management | K8s API, bastions, metrics admin | Least privilege; never expose entire node subnets |
| On-premises | Directory, ERP, legacy APIs | Transit/VPN/BGP routes and firewall allowlists |
| Updates / telemetry | Artifact mirrors, metrics collectors | Consistent package sources and retention |
| Untrusted networks | Unlisted Internet | Deny by default |

### 21.2. Private Endpoints Are Not Automatically Secure

Using a private endpoint keeps traffic off public Internet paths, yet:
- The endpoint still carries service access policies and IAM.
- DNS must resolve accurately to the private endpoint.
- Caller/workload identity must be checked.
- Private endpoint routes can bypass centralized egress proxies if unmonitored.
- Endpoint policies can vary across regions or accounts.
- Network logs may show private IPs rather than hostnames.
- Access to cloud data still depends on IAM and resource policies.

### 21.3. Hub-and-Spoke and Centralized Egress

When a spoke VPC workload traverses a transit hub to firewalls/NAT:
1. Source NetworkPolicy/CNI filters Pod egress.
2. VPC subnet routes steer traffic to transit/egress attachments.
3. Hub route tables pick the next hop.
4. Firewalls inspect source/destination/port and state.
5. NAT/proxies may rewrite source or destination addresses.
6. Return traffic must remain symmetric through the same security context.
7. Cloud IAM / service identity guards the destination API.

**A VPC route may exist while NetworkPolicy denies**, or NetworkPolicy may allow while a VPC firewall blocks. That reflects defense in depth, not a contradiction.

## 22. TLS, mTLS, Egress Identity, and Data Controls

### 22.1. Why Allowing TCP/443 Alone Is Insufficient

A firewall rule allowing **TCP/443 to the entire Internet** cannot tell whether a workload calls an approved API or uploads data to a rogue HTTPS endpoint.

Evaluate:
- Exact destination (IP/FQDN) and valid hostname/TLS certificate.
- Access tokens carrying the right audience, scope, and issuer.
- Whether the app follows HTTP redirects to unapproved domains.
- Whether proxies restrict allowed `CONNECT` destinations.
- Whether egress logs and audits track by workload/tenant.
- Whether exported data matches permitted classifications.
- Whether an allowed intermediate service/proxy relays into prohibited networks.

### 22.2. TLS Interception Is Not a Default Cure-All

If an enterprise considers decrypting outbound HTTPS at a proxy, evaluate:
- Who holds authority to decrypt and read payloads.
- Which clients trust the proxy's root CA.
- How the proxy CA private key is safeguarded.
- Impact on mTLS, certificate pinning, and regulatory compliance.
- Risk of logging leaked secrets, tokens, or sensitive content.
- Fail-open vs. fail-closed behavior per asset when the proxy fails.

Often **domain allowlists + application TLS verification + workload identity + auditing** suffice when payload inspection is disproportionate or violates privacy boundaries.

### 22.3. DLP and Data Classification

Egress controls shrink exit channels, yet **cannot inherently classify whether file contents are sensitive**. For sensitive data:
- Enforce data access permissions at the source.
- Keep unnecessary data out of memory and logs.
- Govern destination endpoints and partner contracts.
- Apply Data Loss Prevention (DLP) only at points with legitimate visibility and authority.
- Audit exports and bulk API calls by user/tenant.
- Alert on anomalous transfer volumes, targets, or timing patterns.

## 23. Observing Egress: Where to Log

Combine signals across layers:
- **CNI/eBPF flow telemetry** tied to Pod, namespace, node, and policy.
- **NetworkPolicy verdicts** (allow/deny) where CNI logging is supported.
- **Node firewall/conntrack metrics**, per environment capability.
- **Cloud VPC flow logs / firewall logs**.
- **Egress proxy/gateway access and decision logs**.
- **DNS query/response logs**.
- **TLS/service mesh identity and upstream logs**.
- **Application audit logs** per API call, tenant, and action.
- **Cloud audit logs** tracking edits to NetworkPolicies, SGs, IAM, routes, and endpoints.

### 23.1. Ideal Data Trail for an Outbound Request

~~~mermaid
sequenceDiagram
    participant A as Orders Pod
    participant D as Cluster DNS
    participant C as CNI Policy
    participant G as Egress Gateway
    participant P as Partner API
    A->>D: Resolve api.partner.example
    D-->>A: Allowed destination IP
    A->>C: TCP/TLS outbound request
    C-->>A: Policy decision for Pod/port/destination
    A->>G: Traffic via approved path
    G->>P: TLS to verified partner
    P-->>G: Response
    G-->>A: Policy-verified response
    Note over A,P: Logs bind workload, destination, TLS identity, timestamp, and decision
~~~

This diagram shows a logical sequence, not the datapath internals of every CNI or gateway. In real CNIs, NetworkPolicy checks run **inline on the datapath** rather than an app calling a "CNI API."

### 23.2. Valuable Log Fields

| Field | Value | Notes |
|---|---|---|
| UTC timestamp and ingest time | Timeline, ingestion lag | Synchronize clocks |
| Pod UID / namespace / workload owner | Source attribution | Pod IPs get reused |
| Node, cluster, environment | Policy scoping | Workloads may span regions |
| Destination IP/port/protocol | L3/L4 analysis | May reflect post-NAT / Service translation |
| DNS query name (if available) | Hostname context | Do not infer connectivity from DNS alone |
| TLS server identity / proxy route | Verify external target | Subject to visibility and privacy rules |
| Policy ID / version / action | Prove allow/deny | Policy edits shift verdicts |
| Egress gateway / NAT mapping | Trace back to workload post-SNAT | Govern retention and access |
| Connection bytes / duration | Detect exfiltration/abuse | Tune for false positives |
| IAM / API identity | Distinguish cloud operations | Never log raw credentials/tokens |
| Request / correlation ID | Link app with gateway | Client-supplied IDs are not trusted identity |

### 23.3. Keep Secrets Out of Logs

Never store:
- Authorization bearer tokens, API keys, or client secrets.
- Full query strings carrying passwords or signed URLs.
- Unnecessary private response bodies.
- TLS session secrets and private keys.
- Cloud metadata credentials.
- User/tenant PII outside investigative scope.

**Scrubbing app logs while letting a forward proxy log raw HTTP headers still leaks secrets.** Audit every logging and TLS termination point.

### 23.4. Never Conclude "Zero Egress" from One Log Source

Flow logs may sample traffic, lag, see only node/subnet IPs, or omit certain traffic classes. A DNS lookup does not always produce a TCP connection; a firewall block may never appear in application logs.

Combine **policy inventory + dataplane tests + properly placed telemetry sources** before concluding a flow is blocked.

## 24. Policy Governance: Labels, Namespaces, and RBAC

When security relies on labels, permissions to **create/edit Pods, namespaces, and policies** become part of network security.

### 24.1. Label Spoofing and Privilege Risks

Suppose a policy allows outbound access for any Pod labeled **`egress-tier=trusted`**. If an unauthorized developer can apply that label to their Pod manifest, they grant unintended egress.

Controls needed:
1. Define **ownership of security labels** and how they are applied.
2. Enforce admission policies restricting or validating workload/namespace labels where applicable.
3. Separate permissions to deploy Pods from permissions to edit NetworkPolicies or namespace labels.
4. Restrict privileged, `hostNetwork`, and bypass-capable workloads.
5. Audit policy edits and relevant Kubernetes events.
6. Test that altering labels cannot escalate network privileges under your governance model.

### 24.2. Namespaces Are Not Complete Security Boundaries

Namespaces organize resources and scope RBAC/NetworkPolicy selectors, yet:
- Clusters may share nodes and kernels.
- Host-networked or privileged workloads bypass Pod rules.
- Cross-namespace Kubernetes RBAC may allow lateral actions.
- Over-scoped ServiceAccounts or Secrets weaken boundaries.
- Ingress/egress traverses shared gateways.
- Pod-to-Pod flows are not blocked automatically across namespaces.

Layer **NetworkPolicy + IAM/RBAC + admission + runtime controls + node isolation** according to workload sensitivity.

### 24.3. Core NetworkPolicy Has No Explicit Deny Priority

Some CNIs provide **cluster-wide deny or priority-ordered** extensions. Since these are vendor-specific, you must:
- Study exact product semantics and caveats.
- Distinguish core Kubernetes APIs from custom resources.
- Check precedence conflicts between Core NetworkPolicy and CNI extensions.
- Test actual enforcement rather than guessing from YAML order.

**Never document a standard Kubernetes NetworkPolicy with `deny: true`**, as the core specification defines no such field.

## 25. Phased Egress Control Rollout

Flipping on default deny across an entire cluster at once can break DNS, telemetry, token refreshes, node image operations, and uninventoried flows. Roll out controls incrementally.

### Phase 1 — Discovery

1. Inventory **namespaces, workloads, and service owners**.
2. Extract outbound destinations from app traces, DNS, proxies, and CNI/cloud flow logs.
3. Classify targets as **must-have, optional, deprecated, or unknown**.
4. Separate **Pod vs. Node** traffic, Pod-to-Pod vs. Internet/hybrid.
5. Record IP/FQDN, port/protocol, identity, cadence, TLS requirements, and data sensitivity.
6. Catch flows triggered only at startup, nightly batch jobs, failover, or certificate renewal.
7. Check IPv6, hardcoded IPs, DoH, NodeLocal DNS, PrivateLink, and mesh paths.
8. Capture availability/security baselines before making changes.

### Phase 2 — Policy Design

1. Pick a low-risk pilot workload/namespace.
2. Define **default deny + minimal explicit allows**.
3. Write DNS exceptions aligned with the cluster CNI/topology.
4. Target internal services via **Pod/namespace selectors** plus matching target ingress rules.
5. Route dynamic external SaaS through **egress proxies / FQDN policies**.
6. Restrict cloud metadata and control-plane endpoints strictly to workloads needing them.
7. Map metrics, logs, certificate rotation, and secret retrieval paths.
8. Audit RBAC/admission governing label and policy changes.
9. Attach owner, ticket, risk sign-off, and rollback plan.

### Phase 3 — Test / Staging

1. Run **positive tests** for every required flow.
2. Run **negative tests** for unapproved destinations.
3. Test both IPv4 and IPv6.
4. Test DNS with warm/cold caches and over TCP/UDP.
5. Test startup tasks, scheduled jobs, token renewal, and certificate rotation.
6. Test egress gateway HA across multiple nodes and AZs.
7. Measure app SLOs, latency, timeout/error rates, and NAT/proxy utilization.
8. Collect CNI/firewall/proxy/app evidence; refine policies minimally.

### Phase 4 — Production Rollout

1. Deploy to canary / small cohorts and verify **live CNI enforcement**.
2. Monitor success rates, 4xx/5xx, latency, DNS failures, and network drops.
3. Never open allow-all to silence an undiagnosed error.
4. Issue narrow, time-bounded exceptions if an urgent need is approved.
5. Use safe rollback to an approved baseline when recovery is required.
6. Keep availability triage and security exception reviews disciplined.
7. Verify policy parity across regions, node pools, and DR clusters.

### Phase 5 — Operations

- Review unknown targets and active exceptions monthly/quarterly by risk tier.
- Monitor policy drift and anomalous egress volumes/destinations.
- Re-verify during CNI upgrades, Kubernetes upgrades, DNS changes, and node image updates.
- Verify newly onboarded workloads inherit default deny automatically.
- Re-run **negative deny tests**, not just happy-path functional checks.
- Alert on **telemetry loss** and unapproved configuration changes.

## 26. Sample Design Scenario: Orders API Restricted to Three Targets

Assumptions:
- Namespace **`orders-prod`** runs Pods labeled **`app=orders-api`**.
- The API must query **cluster DNS**.
- The API calls Catalog Pods in **`catalog-prod`** on TCP/8443.
- The API calls one static partner HTTPS lab endpoint at **`198.51.100.10:443`**.
- No direct access is needed to Dev, other teams' databases, or the broader Internet.

### 26.1. Objectives

~~~text
ALLOW: orders-api -> cluster DNS UDP/TCP 53
ALLOW: orders-api -> catalog-prod/catalog-api TCP/8443
ALLOW: orders-api -> documented partner IP TCP/443
DENY:  orders-api -> other outbound destinations
REQUIRE: Catalog ingress policy + TLS/mTLS + separate authZ
OBSERVE: DNS, network verdicts, gateway/app traces
~~~

### 26.2. Required Policy Set

1. **`default-deny-egress`** selecting all Pods in `orders-prod`.
2. **`orders-allow-cluster-dns`** selecting Orders Pods to the real DNS targets.
3. **`orders-allow-catalog`** targeting Catalog Pods across namespaces.
4. **`orders-allow-external-partner-ip`** matching the exact lab IP/port.
5. **Ingress policy at Catalog**, if Catalog is ingress-isolated.
6. Matching VPC firewalls/routes and real TLS/application authorization.

Policies in Sections 7–10 **coexist** and union permissions. However, if a legacy policy allows **egress to `0.0.0.0/0`** on Orders Pods, effective permissions exceed intent. Always **inventory all matching policies** and verify at runtime.

### 26.3. Decision Matrix

| Source | Destination | Expected Network Outcome | Expected Application Outcome |
|---|---|---|---|
| `orders-api` | Cluster DNS | Allow UDP/TCP 53 | Resolver answers per policy |
| `orders-api` | `catalog-api:8443` | Allow | mTLS/token + valid business permission |
| `orders-api` | `198.51.100.10:443` lab | Allow | TLS hostname verification and partner authZ |
| `orders-api` | `dev-api` | Deny | Blocked before reaching app layer |
| `orders-api` | Other tenant's DB | Deny | Even over alternate path, DB auth still denies |
| `orders-api` | Unlisted Internet | Deny | No connection permitted |
| Arbitrary Pod in `orders-prod` | Partner | Deny unless explicitly covered | Cannot reuse Orders credentials |
| `orders-api` | Unauthorized node metadata endpoint | Deny per cloud/CNI design | Workload IAM also holds no excess permissions |

### 26.4. Items to Verify in a Live Environment

- Do DNS Pods match the expected labels and datapath?
- Does the CNI enforce Core NetworkPolicy egress?
- Do policies cover node-local DNS or proxy redirects?
- Does the Catalog namespace carry proper labels and ingress policy?
- Does HTTPS to the partner IP match hostname and certificates properly?
- Do backend workers or init containers have extra startup dependencies?
- Do cloud firewalls affect node egress or image pulls?
- Are IPv6 paths or alternate egress gateways bypassing controls?
- Does the app follow HTTP redirects to external URLs?

**Never label an example "production-ready policy" before verifying every point above.**

## 27. Safe Verification Commands in a Kubernetes Lab

These commands are **read-only**, except when intentionally initiating controlled connectivity checks from an authorized Pod. Run strictly in authorized clusters. Replace **`orders-prod`**, Pod names, and labels with lab values; never post outputs containing topology or secrets publicly.

### 27.1. Inventory NetworkPolicies

~~~bash
# List policies in an authorized lab namespace
kubectl get networkpolicies -n orders-prod

# Inspect rule details and selectors
kubectl describe networkpolicy default-deny-egress -n orders-prod

# View namespaces with labels to reconcile selectors
kubectl get namespaces --show-labels
~~~

### 27.2. Reconcile Pod Labels and Policy Selectors

~~~bash
# Read-only check of Pod selectors; labels here are illustrative
kubectl get pods -n orders-prod -l app=orders-api --show-labels
kubectl get pods -n catalog-prod -l app=catalog-api --show-labels

# Inspect live endpoints of the Catalog Service
kubectl get services,endpointslices -n catalog-prod
~~~

Service/Pod labels can change across rollouts. **A NetworkPolicy never selects Pods by Service name**; identify the live matched Pods and enforcing CNI.

### 27.3. Check Operator RBAC

~~~bash
# Inspect current caller permissions without changing cluster state
kubectl auth can-i get networkpolicies -n orders-prod
kubectl auth can-i create networkpolicies -n orders-prod
kubectl auth can-i patch networkpolicies -n orders-prod
~~~

Outputs reflect RBAC/admission permissions for the current context; **they do not prove a user lacks access under another role or credential**.

### 27.4. Check DNS from an Authorized Existing Pod

~~~bash
# Example assuming nslookup exists in the container; substitute real lab Pod name
kubectl exec -n orders-prod orders-api-lab-0 -- \
  nslookup catalog-api.catalog-prod.svc.cluster.local
~~~

Minimal containers may **lack `nslookup`**. Never install debugging utilities into production images solely for testing. You may use a dedicated lab test workload with strict policies and permissions, provided **the test Pod matches the exact selectors of the target workload** so results remain representative.

### 27.5. Minimal HTTPS Check to an Approved Endpoint

~~~bash
# Lab-only: placeholder illustrative endpoint
kubectl exec -n orders-prod orders-api-lab-0 -- \
  curl --silent --show-error --connect-timeout 2 --max-time 5 \
  -I https://api.partner.example/
~~~

This check assumes `curl` and real DNS/routing are present. **Never pass `-k`/`--insecure` to skip TLS verification** just to make a test pass. With IP-based allow rules, a synthetic hostname may not resolve to that IP; valid lab servers, certificates, and DNS are required for real verification.

### 27.6. Pinpoint Root Causes Without Blind Edits

When a test fails, check sequentially:
1. App DNS and `/etc/resolv.conf` for the environment.
2. Pod labels, namespace labels, `policyTypes`, and all matching policies.
3. Whether CNI enforces egress and handles NodeLocal DNS paths.
4. Destination Pod labels, `targetPort`, and **ingress policies**.
5. VPC routes, SGs, firewalls, egress gateways, and NAT.
6. TLS/HTTP responses and application authorization.
7. IPv6, service mesh redirects, proxies, and `hostNetwork`.
8. CNI, firewall, and app logs for matching timestamps.

**Never delete all NetworkPolicies in production to troubleshoot**, as that opens uncontrolled reachability.

## 28. Egress Control Test Matrix

Every test record requires **test owner, environment, namespace, workload/Pod UID, CNI/provider version, source/destination, policy version, timestamp, and evidence**. Execute only in lab/staging or during approved production change windows.

| ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| E01 | New Pod in default-deny namespace | Egress isolated unless another allow applies | Policy match + CNI verdict |
| E02 | Orders Pod → DNS UDP 53 | Allowed to approved resolver | DNS + CNI flow log |
| E03 | Orders Pod → DNS TCP 53 | Allowed to approved resolver | DNS/TCP test + log |
| E04 | Orders Pod → unapproved resolver | Denied | Network verdict |
| E05 | Orders Pod → Catalog 8443 | Permitted at network layer | CNI + app request |
| E06 | Catalog ingress policy missing | Connection refused/timed out despite Orders allow | Ingress/egress policy diff |
| E07 | Orders Pod → Dev Pod | Denied | CNI deny + label evidence |
| E08 | Orders Pod → fixed partner IP:443 | Permitted in lab per IP+TLS policy | Flow + TLS verification |
| E09 | Orders Pod → unapproved external IP:443 | Denied | Network verdict |
| E10 | Unselected Pod in namespace → Partner | Denied | Pod selector + flow |
| E11 | Legacy allow-all policy selects same Pod | Unintended permission union detected | NetworkPolicy inventory |
| E12 | `namespaceSelector` + `podSelector` in one `to` item | Matches only target Pod in target namespace | Label + connectivity test |
| E13 | Two separate `to` items (OR) | Review flags unintended scope expansion | Policy semantic check |
| E14 | DNS via NodeLocal DNSCache | Handled accurately per CNI/provider | DNS path + policy |
| E15 | Pod uses IPv6 to external endpoint | Allowed/denied accurately by IPv6 policy | IPv6 flow + logs |
| E16 | Hardcoded IP skips DNS | Still restricted by network policy | Direct-IP negative lab test |
| E17 | Unapproved DoH/DoT attempt | Blocked or routed via approved resolver | Egress/proxy logs |
| E18 | External FQDN rotates A/AAAA records | Policy/proxy adapts within contract safely | DNS TTL + gateway verdict |
| E19 | Pod attempts direct connect bypassing proxy | Direct path blocked | CNI + gateway logs |
| E20 | Egress gateway failover | Valid flows recover; denied stays denied | HA test, app SLO |
| E21 | External HTTPS invalid certificate | Client rejects despite TCP/443 network allow | TLS validation logs |
| E22 | Wrong mTLS service identity | Destination rejects per policy | Mesh auth logs |
| E23 | Cloud metadata queried from disallowed workload | Isolated per design | Lab policy evidence; no credential access |
| E24 | Over-scoped IAM / cloud API attempt | Denied by resource/IAM policy | Cloud audit |
| E25 | Node image pull from approved registry | Node egress works independently of Pod policy | Node registry logs |
| E26 | App downloads packages inside running Pod | Permitted only to approved repo or denied | CNI/proxy logs |
| E27 | Unauthorized `privileged`/`hostNetwork` Pod | Rejected by admission/RBAC | Admission audit |
| E28 | Same-node Pod-to-Pod traffic | Core policy enforced by CNI as expected | CNI verdict + app |
| E29 | Unauthorized namespace label edit | Caught/blocked by admission/RBAC | K8s audit |
| E30 | Cloud NAT rewrites source IP | Proper mapping and attribution preserved | NAT + proxy + Pod metadata |
| E31 | Partner rate limit behind shared NAT IP | Quotas/identities remain governed per policy | Partner logs + counters |
| E32 | Private endpoint bypasses Internet gateway | Inventoried and separately governed | Routes + endpoint policy |
| E33 | On-prem traffic through transit hub | Firewalls/identities enforced at each hop | Route + VPN/flow logs |
| E34 | DNS cache/TTL shifts post-rollout | Does not trigger sustained false denials | DNS/cache/gateway telemetry |
| E35 | NetworkPolicy created without CNI support | Caught by negative testing | Runtime flow evidence |
| E36 | SIEM/CNI logging interrupted | Telemetry loss triggers alert | Collector/pipeline health |
| E37 | Autoscaling adds Pods/nodes | New Pods inherit identical egress controls | Rollout/canary test |
| E38 | Multi-AZ/region failover | Security parity holds for allows and denies | Failover matrix |
| E39 | Egress proxy/NAT saturation in authorized POC | Stays within budget; does not fail-open | CPU/conntrack/latency |
| E40 | Empty deny policy added beside active allow | Legacy allow stays active via union semantics | Matching policies + test |

**Never mark PASSED without execution and evidence.** If CNI flow logs are absent, combine policy inventory, route/firewall telemetry, and tests from matching source Pods. Metadata and sensitive-resource tests must target **synthetic/governed endpoints** purely to confirm denial **without retrieving credentials**.

## 29. Failure Triage: Why Did a Pod Lose Outbound Connectivity?

### 29.1. DNS Timeout After Default Deny

**Likely causes:** missing DNS allow rule; mismatched CoreDNS labels; NodeLocal DNSCache using another IP/path; missing UDP/TCP 53; CNI evaluating post-NAT differently than assumed.

**Check:** Pod `/etc/resolv.conf`, DNS Pod/namespace labels, DNS Services/endpoints, NodeLocal DNS behavior, and CNI verdicts. Never open `0.0.0.0/0:53` as a shortcut.

### 29.2. DNS Succeeds Yet HTTPS Times Out

**Likely causes:** target IP absent from `ipBlock` allowlist, rotated FQDN IP, client picked IPv6 lacking IPv6 policy, routing/SNAT/firewall fault, or proxy down.

**Check:** A/AAAA responses, real destination IP/port, matching policies, egress gateway, cloud routes/SGs, and TLS handshakes. DNS success **never guarantees TCP connectivity**.

### 29.3. Pod A Fails Calling Pod B Despite Allow Egress on A

**Likely causes:** B is ingress-isolated; source/destination selectors mismatch; Service `targetPort` differs from policy port; mesh/port rewriting; CNI behaves differently than expected.

**Check:** both ingress and egress NetworkPolicies, namespace/Pod labels, Service endpoints, `targetPort`, mesh redirects, and flow logs.

### 29.4. One Pod Is Blocked While Sibling Pod in Same Namespace Works

**Likely causes:** differing Pod labels, exclusion from allow policy, differing sidecars/init containers, RBAC/admission label differences, or node/CNI datapath issue.

**Check:** Pod UID, labels, deployment revision, matched policies, and node placement—do not assume parity from namespace name alone.

### 29.5. Default Deny Created Yet Internet Remains Reachable

**Likely causes:**
- CNI does not support/enforce NetworkPolicy.
- Another allow-all egress policy selects the Pod.
- Test Pod resides outside the targeted namespace/selector.
- Traffic originates from **node/`hostNetwork`** rather than an ordinary Pod.
- An intermediate proxy/service remains allowed.
- Plugin handles source/destination NAT with unique semantics.

**Check:** matching policies, CNI feature support, Pod network namespace, logs, and a safe negative test. **API acceptance of a NetworkPolicy does not prove traffic is blocked.**

### 29.6. Works on One Node, Fails on Another

**Likely causes:** CNI agent unhealthy on one node, mismatched MTU/routes/iptables/eBPF state, different node firewall/SG, or unhealthy NodeLocal DNS on that node.

**Check:** node identity, CNI health/metrics, per-node DNS/proxy, interface routes, cluster events, and policy parity.

### 29.7. Egress Proxy Returns 403 for Valid Partner

**Likely causes:** domain not on allowlist, proxy requires caller identity, `CONNECT` port disallowed, DNS/SNI/Host mismatch, or certificate policy violation.

**Check:** redacted proxy logs, authenticated caller, hostname, URI/port, TLS validation, and contract. Do not disable proxy authorization across all tenants for one error.

### 29.8. Rising 5xx / Latency After Egress Centralization

**Likely causes:** cross-AZ hairpinning, overloaded egress gateway, NAT port exhaustion, conntrack saturation, repeated TLS handshakes, DNS latency, or unbounded retries.

**Check:** app p95/p99, connection reuse, conntrack/NAT utilization, proxy CPU, route locality, and timeout budgets. Optimize using telemetry rather than opening direct Internet routes.

### 29.9. Logs Do Not Show Pod IPs

**Likely causes:** node/gateway SNAT, proxy termination, or CNI overlay obscures original Pod IPs at the logging point.

**Check:** time-aligned node-to-Pod mappings, NAT tables/flow logs, proxy identities, and app correlation. Never attribute a shared public egress IP to a single user.

### 29.10. IPv4 Blocked Yet Connects Over IPv6

**Likely causes:** IPv6 routes/policies disabled or unenforced, client prefers AAAA records, firewalls configured only for IPv4.

**Check:** IPv6 Pod/destination addresses, `::/0` routes, CNI support, IPv6 SGs/firewalls, and egress gateways. Never treat IPv4-only negative tests as sufficient.

## 30. Runbook When Unauthorized Outbound Traffic Is Detected

### Phase A — Detect and Verify

1. Identify **source workload/Pod UID, namespace, node, cluster, and owner**.
2. Record destination IP/FQDN/port, timestamps, byte volume, protocol, and egress path.
3. Gather policy ID/version, CNI verdict, proxy route, NAT mapping, and DNS records.
4. Classify: uninventoried legitimate flow, config drift, app bug, SSRF, credential abuse, or suspected container compromise.
5. Check cloud control plane/SGs/routes, Kubernetes policies/admission, and service mesh.
6. Determine whether sensitive data, cloud metadata, partner APIs, or network management planes were touched.
7. Preserve evidence without exposing tokens or private keys in logs or reports.

### Phase B — Contain and Mitigate

- **Unauthorized flow:** tighten allowlists or isolate the workload per incident policy; never wipe all egress policies.
- **Compromised Pod:** coordinate with incident response, assess blast radius, and replace Pod/image/credentials per procedure; capture volatile evidence prior to termination when appropriate.
- **SSRF:** tighten URL allowlists, DNS/redirect validation, egress gateway rules, and IAM.
- **Metadata credential exposure:** assess, rotate, and revoke credentials; tighten IAM and metadata access per cloud provider.
- **Route/NetworkPolicy drift:** roll back to verified policies and close `privileged`/`hostNetwork` bypasses.
- **NAT/proxy abuse:** throttle callers, add caller identities/quotas, and boost telemetry.
- **False-positive block:** grant a narrow, owner-assigned, time-bounded exception with canary rollout and follow-up review.

### Phase C — Recover

1. Confirm authorized workloads reach **exact DNS and approved destinations**.
2. Confirm denied targets directly remain rejected.
3. Verify app AuthN/AuthZ, TLS verification, and live CNI enforcement.
4. Check egress gateway HA, NAT capacity, proxy logs, and dataplane health.
5. Run negative tests across multiple Pods, namespaces, nodes, and IPv4/IPv6.
6. Monitor error rates, p95/p99 latency, retries, and outbound volume.
7. Confirm policies did not widen access to metadata, management networks, or Dev/Prod boundaries.

### Phase D — Post-Incident Review

Document:
- Root cause and compromised trust boundaries.
- Why the destination lacked an owner or how policy drift occurred.
- Whether CNI/NetworkPolicy enforcement had a blind spot.
- Detection/remediation timeline, affected data, and impacted workloads.
- Missing controls: app URL validation, IAM, admission, proxies, or DNS monitoring.
- Regression tests and accountable owners.
- Policy-as-code, runbook, inventory, and alerting updates.

**Silencing an alert or blocking one outbound IP does not close an incident** if alternate routes or stolen credentials still work.

## 31. Analysis Scenarios and Reference Answers

### Scenario A — Default Deny Created Yet Internet Works

A namespace has `default-deny-egress`, yet Pods still open HTTPS connections to the Internet.

**Answer:** inspect whether another NetworkPolicy allows `0.0.0.0/0` for those Pods, whether the CNI enforces egress, whether the test Pod belongs to that namespace, and whether it uses `hostNetwork`. Core policies follow **union allow semantics**, with no ordered deny override.

### Scenario B — Orders API Fails DNS Lookup

Orders Pods just received default deny; resolver config points to the cluster DNS IP, yet names fail to resolve.

**Answer:** permit egress to the real DNS path—accounting for CoreDNS labels, TCP/UDP 53, ClusterIP NAT, and NodeLocal DNSCache. Do not open DNS to arbitrary public resolvers.

### Scenario C — Policy Uses Two Conditions Yet Expands Scope

An engineer writes two separate `to` entries: one `namespaceSelector` for production and one `podSelector` for `app=payments`.

**Answer:** two list items express OR, not AND. To select Payment Pods **inside** the production namespace, place `namespaceSelector` and `podSelector` **within the same `to` element**.

### Scenario D — App Calls Catalog by Service Name, Fails on Pod IP

NetworkPolicy uses a ClusterIP `ipBlock`, while the CNI enforces post-DNAT and sees Pod IPs.

**Answer:** Service translation and IP visibility differ from assumptions. Use label selectors where appropriate, verify CNI enforcement, and test real paths rather than assuming ClusterIP `ipBlock` rules are portable.

### Scenario E — DNS Allowed Yet Traffic Uses DoH

A workload is blocked on outbound UDP/53 yet has broad TCP/443 allow; the app picks a custom DoH resolver.

**Answer:** Core NetworkPolicy cannot recognize DNS inside HTTPS/443. Enforce egress allowlists, proxies, or FQDN policies alongside application resolver/DoH governance rather than relying solely on port 53.

### Scenario F — Partner Rotates IPs Frequently

A partner API sits behind a CDN with changing IPs, while the `ipBlock` policy holds one IP.

**Answer:** adopt an egress gateway/proxy or FQDN policy handling DNS TTLs, CNAMEs, A/AAAA records, and TLS identity. Avoid opening `0.0.0.0/0:443` without explicit risk sign-off.

### Scenario G — Compromised Worker Without Direct Internet Still Leaks Data

An attacker controls a Pod allowed only to call Shared API, which uploads/logs to the Internet on clients' behalf.

**Answer:** direct egress isolation worked, yet **a trusted intermediary** became a data proxy. Enforce authorization on Shared API, restrict methods/targets, bind identities, apply quotas, and audit.

### Scenario H — `HTTPS_PROXY` Set Yet App Calls Internet Directly

NetworkPolicy allows wide direct outbound traffic; developers were merely told to configure proxy environment variables.

**Answer:** proxy variables do not enforce security. Block direct egress at the CNI/SG/firewall so Pods reach only the gateway and approved destinations; test direct bypass.

### Scenario I — CNI Flow Logs Show Only Node IPs

Pods undergo SNAT before traffic leaves nodes, preventing the SOC from pinpointing which Pod generated unusual traffic.

**Answer:** correlate CNI Pod-identity telemetry, NAT mappings, node/Pod UIDs with timestamps, and gateway logs. Never rely on a shared SNAT IP alone to identify one workload.

### Scenario J — Docker Bridge Container Assumed Offline

A container on a bridge network `curl`s the Internet via host NAT; operators assumed bridge networks were private/offline.

**Answer:** a bridge provides connectivity, not egress denial. Apply host firewalls, runtime network policies, internal/isolated network drivers, or proxy controls as needed.

### Scenario K — Running Apps Work Yet New Pod Image Pull Fails

Host firewall locked outbound access to registries, stopping kubelet from pulling images while Pod NetworkPolicies remained unchanged.

**Answer:** image pulls come from the **node/runtime**. Permit approved registries under node egress rules and check mirrors/auth rather than loosening Pod NetworkPolicies pointlessly.

### Scenario L — SSRF Toward Cloud Metadata

An app fetches user-supplied URLs; an unvalidated request reaches the metadata endpoint over cloud routing.

**Answer:** validate URL allowlists/redirects/DNS, restrict network reachability to metadata, scope workload IAM tightly, and enable provider protections. Test denial safely **without retrieving credentials**.

### Scenario M — IPv6 Client Bypasses IPv4 Proxy

A dual-stack Pod receives AAAA records and connects directly over IPv6 while policies only govern `0.0.0.0/0`.

**Answer:** enforce IPv6 NetworkPolicy/CNI support, `::/0` routes, matching cloud firewalls, and dual-stack gateways or explicit IPv6 blocks.

### Scenario N — Labels Abused as Privilege Tokens

A namespace policy lets Pods labeled **`egress-tier=trusted`** go outbound, and developers freely set that label on Deployments.

**Answer:** labels are editable metadata for anyone able to create/patch Pods. Enforce RBAC/admission guardrails, ownership checks, and policy reviews instead of treating labels as self-authenticating credentials.

### Scenario O — Egress Gateway Outage Halts All APIs

One gateway handles outbound payments; when it fails, services time out and the team proposes opening direct Internet for all Pods temporarily.

**Answer:** build HA/multi-AZ gateways, sensible timeouts, failover, and documented fail-closed/fail-open designs. Never open broad unapproved direct egress; restore the gateway or an engineered safe fallback.

### Scenario P — NetworkPolicy Blocks Dev→Prod Yet Private Endpoint Is Open

Dev lacks direct TCP reachability to Prod Pods, yet calls Prod APIs through a shared cloud private endpoint.

**Answer:** that represents an alternate network/application path outside Pod-to-Pod routes. Govern endpoint policies, IAM, API authZ, private connectivity inventory, and Dev negative tests.

### Scenario Q — Pod Gets Egress TCP/443 Yet TLS Fails

TCP passes the firewall, yet the client gets a certificate hostname mismatch.

**Answer:** NetworkPolicy performed its L3/L4 job properly. Fix DNS, SNI, certificates, truststores, or routing to the real endpoint—**never disable TLS verification**.

### Scenario R — Default Deny Breaks Prometheus Metrics

Scrapers or Pod metric push agents need telemetry paths omitted from egress rules.

**Answer:** trace exact directionality: scraper → target is ingress on the target, whereas agent remote-write is egress. Open exact source/destination/port/identity rules instead of granting Internet access just for metrics.

## 32. Common Mistakes

1. **Treating NetworkPolicy as an in-container firewall.** It is a declarative API enforced by the CNI.
2. **Assuming a NetworkPolicy object guarantees blocking.** Runtime dataplane testing is mandatory.
3. **Confusing containers with Pods.** Containers inside one Pod share a network namespace.
4. **Omitting `policyTypes: Egress`.** Fails to isolate outbound flows in many setups.
5. **Creating default deny and assuming external egress is impossible.** Other allow policies may overlap.
6. **Assuming Core NetworkPolicy supports deny priority.** Core APIs union allow rules.
7. **Putting `namespaceSelector` and `podSelector` in two `to` items expecting AND.** That produces OR.
8. **Selecting whole namespaces when one service suffices.** Increases lateral reachability.
9. **Assuming labels are immutable.** Users with Pod/namespace RBAC can modify selectors.
10. **Checking source egress while forgetting target ingress.** Flows still fail.
11. **Using ClusterIP `ipBlock` without verifying NAT/CNI semantics.** Behavior is non-portable.
12. **Opening DNS to the whole Internet to solve one error.** Opens rogue resolvers and exfil paths.
13. **Forgetting TCP/53 or NodeLocal DNSCache.** Causes flaky DNS.
14. **Treating DNS allow as FQDN policy.** Core NetworkPolicy never filters domains.
15. **Relying on FQDN allowlists while skipping TLS hostname verification.** Leaves servers unauthenticated.
16. **Opening HTTPS 443 to `0.0.0.0/0` and calling it least privilege.** Destination scope remains wide open.
17. **Ignoring DoH/DoT and hardcoded IPs.** Bypassing DNS-based policies easily.
18. **Believing `HTTP_PROXY`/`HTTPS_PROXY` enforces outbound security.** Containers can connect directly if routes permit.
19. **Assuming an egress gateway automatically blocks alternate routes.** Verify direct routes and bypass paths.
20. **Treating NAT as identity authentication.** SNAT merely rewrites addresses/ports.
21. **Ignoring NAT port exhaustion.** Causes timeouts despite accurate policies.
22. **Conflating Pod IPs with external source identity.** Proxies/SNAT mask callers.
23. **Forgetting node egress for image pulls.** Pod NetworkPolicy does not govern all node traffic.
24. **Relying solely on Pod policies for `hostNetwork`/`privileged` Pods.** Subject to bypasses or special semantics.
25. **Granting `NET_ADMIN` unnecessarily.** Allows workloads to alter networking.
26. **Treating a namespace as a complete security boundary.** Combine RBAC, admission, isolation, and identity.
27. **Allowing Pods to reach Kubernetes API without tightening RBAC.** Network access does not limit API permissions.
28. **Neglecting cloud metadata and workload identity.** Leaves SSRF/credential risks open.
29. **Blocking metadata indiscriminately without mapping cloud identity flows.** Breaks apps and bootstrapping.
30. **Assuming PrivateLink/private endpoints automatically protect data.** IAM and authorization remain essential.
31. **Securing only IPv4.** IPv6 opens an unmonitored egress route.
32. **Checking only DNS logs to conclude zero exfiltration.** Apps may use direct IPs, caches, or DoH.
33. **Checking only cloud flow logs at the NAT IP.** Cannot easily tie back to individual Pods.
34. **Skipping policy owners and exception expirations.** Allowlists bloat over time.
35. **Skipping startup and scheduled job checks during rollout.** Apps break hours or days later.
36. **Mistaking HTTP 403 for a network drop.** Usually indicates proper app authorization.
37. **Treating failed ping as proof all TCP/UDP is blocked.** ICMP obeys different CNI behavior.
38. **Skipping multi-node, multi-AZ, and failover tests.** Policies or routes drift across zones.
39. **Running only positive connectivity tests.** Leaves unblocked targets undetected.
40. **Disabling all policies to recover one broken app.** Expands blast radius recklessly.

## 33. Container Egress Control Implementation Checklist

- [ ] Identified **workload/Pod/namespace owners, data classifications, and destinations**.
- [ ] Separated Pod egress from node/runtime egress, image pulls, and control-plane flows.
- [ ] Inventoried IPv4/IPv6 ranges, Pod CIDRs, Service IPs, cloud routes, and alternate paths.
- [ ] Confirmed CNI actively enforces **Kubernetes NetworkPolicy egress** features needed.
- [ ] Applied **default-deny egress** per namespace/workload through approved rollout.
- [ ] Inventoried all overlapping policies matching each Pod and verified union semantics.
- [ ] Restricted DNS strictly to approved resolvers; accounted for UDP/TCP 53 and NodeLocal DNSCache.
- [ ] Verified namespace labels, Pod labels, selectors, and governing RBAC/admission.
- [ ] Authored intra-/cross-namespace selectors with accurate AND/OR semantics.
- [ ] Configured matching inbound rules for any ingress-isolated internal target Pods.
- [ ] Checked Service VIPs, `targetPorts`, DNS, and NAT at the CNI enforcement point.
- [ ] Documented owners and minimal ports/protocols for external static IP/CIDR rules.
- [ ] Applied FQDN policies or egress proxies for dynamic SaaS endpoints, handling TTL/A/AAAA/CNAME.
- [ ] Disallowed `0.0.0.0/0:443` convenience rules absent explicit policy and risk acceptance.
- [ ] Blocked direct outbound bypasses instead of trusting proxy environment variables alone.
- [ ] Enforced caller identity, policy, HA, and protected logging on egress gateways/proxies.
- [ ] Tracked NAT/egress IP mappings, capacity, rotation, and historical attribution.
- [ ] Kept TLS hostname verification, mTLS/service identity, and app AuthZ active.
- [ ] Evaluated cloud metadata, IAM / Workload Identity, and SSRF protections.
- [ ] Restricted `privileged`, `hostNetwork`, `NET_ADMIN`, and permissions to alter labels/policies.
- [ ] Restricted network reachability and RBAC to the Kubernetes API strictly to workloads needing it.
- [ ] Verified sidecar/service-mesh proxy paths and bypass protections.
- [ ] Aligned cloud SGs, firewalls, transit hubs, and PrivateLink routes with Pod egress intent.
- [ ] Governed and monitored IPv6/dual-stack egress and `::/0`.
- [ ] Mapped startup, token/cert renewal, logging, and scheduled-job dependencies.
- [ ] Verified positive tests for DNS, internal APIs, external partners, and telemetry.
- [ ] Verified negative tests for Dev→Prod, unauthorized metadata, and external targets.
- [ ] Tested across nodes/AZs, staging/production, and DR environments as scoped.
- [ ] Correlated CNI, proxy, DNS, NAT, cloud flow, and application logs.
- [ ] Scrubbed tokens, API keys, credentials, and out-of-policy sensitive data from logs.
- [ ] Enabled alerts for egress anomalies, policy drift, drops, NAT saturation, and telemetry gaps.
- [ ] Attached owner, rationale, expiration, and review process to every allow exception.
- [ ] Enforced policy-as-code review, CI semantic linting, and rollback readiness.
- [ ] Re-ran egress regression tests after CNI, provider, mesh, or DNS upgrades.
- [ ] Maintained runbooks separating DNS, network, TLS, app AuthZ, proxy, and cloud IAM failures.
- [ ] Never treated YAML alone or a single passing `curl` as full security proof.

## 34. Summary

**Container egress control** turns outbound traffic from "open by default" into **explicit permissions scoped by workload, destination, protocol, and security policy**. In Kubernetes, start with **NetworkPolicy default deny**, then add minimal allow rules for DNS, internal services, and approved external endpoints. Accurately understanding **`podSelector`, `namespaceSelector`, `ipBlock`, `policyTypes`, and union combination**, alongside real CNI, NAT, Service translation, and `hostNetwork` behavior, is vital.

Defending against **SSRF, data exfiltration, lateral movement, cloud metadata abuse, and proxy bypass** requires integrating **egress gateways/forward proxies, FQDN/DNS controls, firewalls/SGs, IPv4/IPv6 policies, workload IAM, TLS/mTLS, RBAC/admission, and multi-layer logging**. Strong execution does not mean breaking availability indiscriminately—it means **proving required connections work, unauthorized connections are genuinely blocked, and policies stay accurate as Pods scale, routes shift, or systems fail over**. This forms a core defensive capability of the **SECURITY_NETWORK_SECURITY** module.
