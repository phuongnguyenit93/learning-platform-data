# Defining Trust Boundaries Before Choosing Tools

## 1. Why Must Security Architecture Start from Trust Boundaries?

When designing a secure network, the first question should not be “which firewall should we buy?”, “do we need a service mesh?”, or “should we choose VPN or Zero Trust?”. The better question is: **which principals are allowed to interact with which assets, with what types of data, across which boundaries, and under what conditions?**

A **trust boundary** is a logical or physical location where a request, data, or principal transitions from **one trust context** to **another context with different assumptions, assurance levels, or privileges**. At the handoff point, the system must re-verify what cannot be implicitly trusted: identity, origin, integrity, authority, data classification, and permitted behavior.

In the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module, defining trust boundaries forms the foundation for selecting and coordinating network segmentation, firewalls, VPNs, IDS/IPS, DNS security, Wi-Fi protection, mTLS, WAF, identity services, and cloud policies. Choosing tools before understanding boundaries often leads to:

- Having a strong firewall at the Internet edge while flows between internal workloads are overly permissive.
- Having an encrypted VPN while implicitly trusting all users once they enter the network.
- Having a WAF on public APIs while administrative paths or internal endpoints can reach the origin directly.
- Having security groups without verifying traffic through NAT, proxies, overlays, or a service mesh.
- Having many security products without clarity on which layer makes the **allow** decision, which layer only **observes**, and who is responsible for verification.

**Lesson objectives:** identify boundaries from assets and business flows; model subjects and trust assumptions; select controls by function; clarify enforcement, detection, and observability responsibilities; document trade-offs in architectural decisions; and design test cases that prove boundaries are enforced as intended.

## 2. Concepts to Distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| **Trust domain** | A scope sharing a specific set of assumptions and assurance mechanisms | A workload identity domain with a common identity issuance policy |
| **Trust boundary** | Transition point between two contexts with different verification requirements | Internet → API gateway; workload → database |
| **Security zone** | A group of assets to which a set of network policies is applied | GUEST, APP, DATABASE, ADMIN |
| **Asset / crown jewel** | An asset or data requiring protection, based on business impact | Payment system, customer identity data |
| **Principal / identity** | An authenticated subject requesting a resource | User, service account, workload, device |
| **Policy enforcement point (PEP)** | Point that enforces allow/deny or restricts actions | Firewall, API gateway, proxy, workload policy |
| **Policy decision point (PDP)** | Component that evaluates access conditions against policy | Authorization service, IAM policy engine |
| **Control plane** | Where configuration and policy are changed, distributed, or orchestrated | Cloud API, Kubernetes API, SDN controller |
| **Data plane** | Where actual application traffic is forwarded or processed | Router, load balancer, service-to-service path |
| **Management plane** | Administrative and system monitoring interfaces | SSH, admin API, bastion, NMS |
| **Attack surface** | Interaction points that can be abused | Listener, API, admin endpoint, trust relationship |

**A trust boundary is not synonymous with a VLAN, subnet, firewall, or a line on a diagram.** A VLAN is a network organization tool; within the same VLAN, multiple identities and trust levels may still coexist. Conversely, an application boundary may lie **inside the same machine or pod**, where traffic over loopback does not traverse an external network firewall.

### 2.1. “Trusted Network” Does Not Mean Every Component Is Trustworthy

A packet arriving from an internal subnet does not prove that the sender is authenticated, authorized to call an API, or using a secure device. Source IPs can change through DHCP/NAT, proxies can obscure origin, and an internal workload can still be compromised.

In a **Zero Trust**–oriented design, access is never granted solely because of a convenient network location: the system explicitly verifies identity and access conditions, enforces least privilege, and continuously evaluates when appropriate. This **does not eliminate the need for network segmentation**; network segmentation and identity-aware authorization are complementary layers, not full replacements for each other.

## 3. Start from Assets, Data, and Business Impact

Before deciding where to place a firewall or gateway, compile a realistic inventory:

| Question | Information to collect |
| --- | --- |
| Which functions are critical? | Ordering, payment, authentication, administration, backup flows |
| Which assets process them? | APIs, queues, databases, DNS, identity providers, VPNs, certificate authorities |
| What is the data sensitivity level? | Public, internal, confidential, data governed by specific regulations |
| Who is allowed to access? | End users, employees, contractors, applications, automated jobs |
| What is the impact of unauthorized access? | Data leakage, transaction tampering, privilege escalation |
| What is the impact of disruption? | Revenue loss, inability to log in, loss of administrative control |
| Who is the owner? | Business owner, service owner, IAM owner, network owner |
| RTO/RPO or recovery requirements? | Acceptable outage duration and data loss threshold |

A device with low traffic volume but high administrative power can be more critical than many application servers. For example, **PKI, IdP, authoritative DNS, VPN gateways, and cloud organization administrators** are shared dependencies; compromise or failure in them can affect multiple trust domains.

### 3.1. Classify Flows by Data, Not Only by Port

Two requests both traversing TCP/443 can carry completely different risks: one fetches a public image, while another modifies user permissions or downloads customer data. Therefore, a boundary matrix must record **business purpose, operation type, and application-level permissions**, not only source IP, destination IP, and port.

Examples:

| Flow | Data/action | Risk level |
| --- | --- | --- |
| User → public catalog API | Read public information | Usually lower than privileged operations |
| User → orders API | Create order, change business state | Requires authentication and object-level authorization |
| Payment service → payment database | Write transaction state | High privilege, requires strict restriction |
| Administrator → firewall management API | Modify network-wide segmentation | High sensitivity despite very few requests |
| Backup service → repository | Read or write configuration backups containing secrets | Sensitive regarding secrecy, integrity, and recovery |

## 4. Map Data Flows Before Placing Boundaries

A **data-flow diagram (DFD)** is more useful than a diagram that only lists device boxes because it expresses **principals, data, direction, and where trust decisions occur**.

~~~mermaid
flowchart LR
    U[Internet User] --> E[Public DNS / Edge]
    E --> W[WAF / Reverse proxy]
    W --> A[Order API]
    A --> P[Payment service]
    P --> D[(Payment database)]
    A --> Q[(Order database)]
    I[Identity provider] -. Issue and verify identity .-> A
    I -. Workload identity .-> P
    O[Admin via MFA] --> B[Bastion / Privileged access]
    B --> M[Management plane]
    M -. Config and policy .-> W
    M -. Config and policy .-> A
    T[Telemetry] -. Collect events .-> W
    T -. Collect events .-> P
~~~

The primary trust boundaries might be:

1. **B1 — Internet → Edge:** unauthenticated external users reaching public services.
2. **B2 — Edge → Application:** proxy forwarding requests, potentially modifying IP, TLS, and headers.
3. **B3 — Service → Service:** application calling a service with different business privileges.
4. **B4 — Service → Database:** crossing into a resource holding sensitive data.
5. **B5 — Admin → Management plane:** privileged principal modifying configuration or policy.
6. **B6 — Workload → Identity/PKI:** requesting issuance or verification of identity and certificates.
7. **B7 — Workload → Telemetry/Backup:** transferring operational data that may contain secrets or sensitive information.

This is a **logical map**, not yet asserting physical packet paths. The next step is adding subnets, VPCs/VNets, VLANs/VRFs, NAT, proxies, VPNs, service mesh, and enforcement interfaces to each branch.

### 4.1. Every Arrow Is a Security Question

For each flow, record:

- **Who initiates?** User, service identity, device, or an administrative process?
- **Where to?** FQDN, service, API route, workload ID, and IP/port at each hop.
- **For what purpose?** Read, write, administrative action, health check, or replication?
- **What information crosses the boundary?** Payload, credentials, tokens, metadata, or configuration?
- **Which controls verify it?** Identity, authorization, network ACL, encryption, rate limit, schema validation?
- **Who observes and proves it?** Access logs, audit, firewall, flow logs, traces, NDR, or endpoint logs?
- **What if the control fails?** Data exposure, lateral movement, loss of availability, or policy drift?

If you cannot answer who originates a connection and why it is needed, do not create broad rules just to “make sure the service works”.

## 5. Classify Trust Boundaries by Role

| Boundary type | Example | How trust changes | Controls to consider |
| --- | --- | --- | --- |
| **Internet / external edge** | Internet → public API | Unauthenticated outsiders entering the system | DDoS protection, TLS, gateway, risk-based WAF |
| **Network zone** | GUEST → APP, APP → DATABASE | Network origin and asset sensitivity | Firewall, ACL, microsegmentation, routing |
| **Identity** | Contractor → admin portal | User privileges and device posture | MFA, IdP, PAM, conditional access |
| **Service identity** | Order service → Payment service | Workload privileges and API scope | mTLS/workload identity, application authz |
| **Data classification** | API → sensitive data | Confidentiality/integrity requirements increase | Least privilege, object-level control, audit, encryption |
| **Control/management plane** | Admin → cloud API, firewall CLI | Ability to alter the system itself | PAM, MFA, account separation, audit, approval |
| **Cloud tenancy** | Account/project A → B | Different ownership, IAM, billing, policy | Cross-account role, explicit trust, private connectivity |
| **Cluster/namespace** | Pod in namespace X → namespace Y | Different workload/policy owners | NetworkPolicy, service auth, CNI/mesh controls |
| **Wireless/remote access** | Guest Wi-Fi or VPN user → LAN | Lower-assurance device and source network | NAC/802.1X, client isolation, identity-aware access |
| **Third party / supply chain** | SaaS, CDN, vendor → system | Incomplete control over the other party's policies | Contract, scoped integration, token scope, audit |

**Boundaries can overlap.** When a request from an Internet user goes through a WAF to a service in Kubernetes and the service queries a database, Internet, identity, workload, data, and management boundaries may all appear along the same business path.

### 5.1. Dynamic Boundaries Cannot Be Expressed Solely by Static Subnets

In cloud and container environments, pod IPs, instance IPs, or load balancer targets can change with autoscaling. A service may consist of multiple endpoints newly provisioned within minutes. In such cases, policies should prioritize **identities and manageable resource groups** (labels/selectors, security groups, service accounts, workload identities) rather than hand-written IP lists, within platform capabilities.

## 6. Construct the Exact Request and Response Paths

A common design mistake is placing a control where it **does not actually see the traffic it needs to control**.

~~~text
Internet Client
   |
   | TCP/TLS to public VIP
   v
CDN / WAF / Reverse proxy  <-- TLS may terminate here
   |
   | new TCP/TLS to backend; IP/port and HTTP version may change
   v
API gateway / Service mesh
   |
   | service call via workload identity
   v
Application service
   |
   | database permissions via application account
   v
Database
~~~

Do not assume a proxy forwards packets verbatim or preserves the same TCP sequence across two hops. An **L7 reverse proxy** is typically a separate TCP/TLS endpoint that establishes a new upstream connection. An edge WAF can block a request before the backend receives it; conversely, internal communication or a misconfigured direct-to-origin path may **bypass the WAF**.

### 6.1. NAT and Original Addresses

After SNAT, a server may only see the IP of a proxy or NAT gateway. The **X-Forwarded-For** header is not IP-layer proof and can be spoofed if the gateway does not normalize it from trusted sources. If policy enforcement relies on client identity, you must define how verified identity crosses the boundary rather than relying solely on self-asserted caller headers.

### 6.2. Return Paths and Asymmetric Routing

A stateful firewall must see or maintain appropriate state for bidirectional traffic. With ECMP, policy routing, multiple VPN gateways, or multi-region setups, requests and responses may take different paths. A packet getting in does not guarantee the response returns properly. When choosing an enforcement point, check the **forward path, return path, failover path**, and log locations.

### 6.3. Encryption Does Not Replace Authorization

TLS/mTLS protects the transport channel and can authenticate endpoint identities when configured, but it **does not by itself decide** which transaction a user may modify, which records a service may query, or which sensitive APIs a workload may invoke. The receiver must still enforce resource/action-level authorization; network ACLs cannot replace object-level authorization either.

## 7. Threat Modeling at Each Boundary

Threat modeling should start from **what needs protection, who controls each side, where an attacker might start, and the impact if a control fails**, rather than listing vulnerabilities from a pre-selected product.

The **STRIDE** framework can be used to formulate questions:

| Threat category | Question at boundary | Suggested architectural measures |
| --- | --- | --- |
| **Spoofing** | Can a caller or workload forge its identity? | Authentication, mTLS, signed identity, network anti-spoofing |
| **Tampering** | Can data or policies be modified in transit? | TLS, integrity checks, signed configs, policy audit |
| **Repudiation** | Can we trace who called and what changed? | Audit trail, request ID, trusted time, log integrity |
| **Information disclosure** | Can secrets, payloads, or metadata cross the boundary improperly? | Encryption, data minimization, ACLs, token scope |
| **Denial of service** | Which component can have its resources exhausted? | Rate limits, quotas, isolation, capacity, circuit breakers |
| **Elevation of privilege** | Can privileges from a lower zone become higher privileges? | Least privilege, IAM/PAM, resource-level authz, isolation |

Do not mechanically apply every measure to every flow. For example, a WAF does not replace mTLS between backends, and a service mesh does not protect cloud management APIs if IAM permissions are overly broad.

### 7.1. Analyzing a Hypothesis

**Asset:** payment database. **Assumed compromised principal:** `order-service` workload compromised at application privilege level. **Boundary:** `order-service` → `payment-service` → payment database.

Questions:

1. Does `order-service` need to call the database directly, or only through `payment-service`?
2. If allowed to call `payment-service`, which APIs/actions are permitted?
3. Is the workload's identity verified independently of IP and hostname?
4. Are database secrets scoped with least privilege to only the proper service?
5. If `order-service` is compromised, how far is lateral spread constrained?
6. Do audit logs contain sufficient service identity, request/correlation ID, and authorization results for investigation?

A sound design may include **forbidding direct DB paths**, granting only minimal business API permissions, authenticating workloads, checking action-level authz, and ensuring full observability. Do not just add a firewall appliance and conclude all questions are solved.

## 8. From Boundaries to Control Requirements

Once boundaries are understood, write requirements in terms of **protective capabilities** first, then map them to products.

| Control requirement | Possible location/mechanism | Verification evidence |
| --- | --- | --- |
| Block traffic between two zones outside allowlist | Firewall, router ACL, CNI network policy | Rules, flow logs, allow/deny tests |
| Authenticate users at access gateway | Identity provider, MFA, access gateway, NAC | Auth logs, session identity |
| Authenticate service-to-service | mTLS, workload identity, signed tokens | Certificate/principal, handshake, logs |
| Authorize API by action/object | Application authz, appropriate API gateway | 403 responses, audit decisions, test cases |
| Protect data in transit | TLS, VPN/IPsec at appropriate boundary | Config, negotiated protocol/cipher, cert validation |
| Filter inbound HTTP input | WAF, input validation, API schema/rate limit | WAF decisions, request traces and negative tests |
| Restrict privileged administration | PAM, bastion, admin MFA, JIT access | Login/session logs, change records |
| Detect anomalous activity | IDS/NDR, endpoint telemetry, SIEM | Alerts + raw events, sensor coverage |
| Restrict egress by service | Egress firewall, proxy, DNS policy, identity policy | Destination mapping, deny/allow logs |
| Protect cloud control plane | IAM least privilege, org policy, audit, scoped roles | Policy evaluation, change logs, reviews |
| Recover from misconfiguration | Versioned/immutable backups, runbooks, restore drills | Restore tests, RPO/RTO, evidence |

**Enforcement differs from detection.** An NDR sensor can detect behavior but cannot block if it lacks IPS capability/authority. A firewall can block at L3/L4 but does not know which order a user is allowed to edit. Choose the right **enforcement duty** and assign an owner to each layer.

## 9. Architecture Decision Process: Requirements Before Tools

~~~mermaid
flowchart TD
    A[Identify business risks and assets] --> B[List principals, flows, and sensitivity levels]
    B --> C[Mark trust boundaries, including management paths]
    C --> D[Analyze threats and failure scenarios]
    D --> E[Write policy: who, can do what, under what conditions]
    E --> F[Define enforcement, identity, and telemetry requirements]
    F --> G[Compare options and trade-offs]
    G --> H[Decide and record ADR]
    H --> I[Test positive, negative, and failure paths]
    I --> J[Observe, review changes, and improve]
~~~

### 9.1. Example of Choosing Tools in the Wrong Order

Initial proposal: “Deploy a WAF because the network has many APIs.” However, the biggest risk might be **internal workloads sharing database credentials** and being able to read data outside their function. A WAF at the Internet edge only inspects HTTP passing through it; it does not replace database permissions or internal communication controls.

Better proposal: define permissions between services, separate DB accounts, restrict network connectivity, enforce business-level authz, and then evaluate a WAF as an additional layer for public requests. This sequence creates an architecture where the need for each control can be justified.

### 9.2. Compare Options Against Criteria

For the same boundary, compare options based on:

- **Is the policy enforcement point actually on the data path?**
- **Which identity is trustworthy?** IP/subnet, user, service account, certificate, workload ID?
- **Policy granularity:** L3/L4, URL/method, object permission, data?
- **Scope:** on-prem, cloud, container, IPv4/IPv6, east-west, multi-region?
- **Fault tolerance:** fail-open vs. fail-closed, IdP/KMS/CA dependencies, HA and disaster recovery?
- **Operational impact:** latency, throughput, log volume, cost, policy drift, upgrades/cert rotation?
- **Verifiability:** log types, source/target mapping, test cases, alerts and response?
- **Ownership:** who edits policy, handles incidents, audits, and justifies exceptions?

The outcome does not have to be a single tool. Often it requires combining **network isolation + identity + authorization + encryption + telemetry** at appropriate points.

## 10. Build a Per-Flow Policy Matrix Instead of Opening by “Internal Network”

Example order/payment system:

| Verified source | Destination | Protocol and operation | Authorization requirement | Network policy | Observability |
| --- | --- | --- | --- | --- | --- |
| Internet user | Public API gateway | HTTPS/443, public requests | Authn/Authz for routes requiring login | Designated public listener only | WAF/access logs |
| Order service identity | Payment service | mTLS HTTPS/8443, create payment request | Permitted APIs only by service role | Order → payment only | Request/trace/mesh audit |
| Payment service identity | Payment DB | TCP/5432, access payment data | Least-privilege DB account | Payment → DB only | DB audit/flow |
| Order service identity | Payment DB | No business need | Issue no credentials | **Deny** | Firewall/CNI deny |
| Contractor VPN user | Admin console | Not permitted | No admin role | **Deny** | VPN/IAM/firewall |
| Admin in operations team | Management plane | HTTPS/SSH via managed bastion | MFA/PAM/JIT per policy | Admin zone only | Session audit |
| Workload | Internal DNS resolver | UDP/TCP/53 to designated resolver | Zone-based DNS policy | Restrict to resolver | DNS logs and flow |
| Backup service | Backup repository | TLS/443, designated repository | Service identity and scoped write | Egress allowlist | Backup/KMS audit |

The ports are **illustrative**, not a default template for every system. The policy matrix must tie to real assets, owners, and cases where applications may run HTTP/2, QUIC, or other management protocols.

### 10.1. Default Deny Does Not Mean Blind Deployment

The goal is usually to **deny undeclared traffic**, but before enforcing it, inventory DNS, NTP, telemetry, health checks, secret delivery, control plane, and application startup connections. Applying broad rules in production without testing can break services and administrative access. Roll out in small groups using staging/canary, inspect logs, and maintain an approved rollback plan.

## 11. Management Boundaries Are Often More Dangerous Than Application Traffic

An architecture with tightly protected public APIs but a firewall, VPN, DNS, or cloud controller management interface open to the entire user network still lacks a critical boundary.

Guiding rules:

1. Separate the **management plane** from the data plane using appropriate network and identity policies.
2. Restrict administrative access sources to controlled points (PAM/bastion, admin VPN, private access).
3. Use MFA and individual accounts or dedicated service identities; avoid untraceable shared admin accounts.
4. Limit privileges by role, time, and task; revoke when no longer needed.
5. Protect API keys, backup configs, certificate private keys, DNS admin, and IAM admin.
6. Audit policy changes, logins, granted privileges, and sensitive actions.
7. Test **controlled** break-glass/recovery accounts, because total reliance on an IdP can lock out the entire response team during an IdP outage.

**A management boundary is not just TCP/22 or /443.** A cloud API might be reachable from anywhere, while real power comes from IAM; evaluate the combination of identity, authorization, token lifetime, session protection, and audit.

## 12. VPN, Wi-Fi, DNS, and Identity: Easily Misjudged Boundaries

### 12.1. VPN Does Not Turn Users into “Trusted Internals”

VPN/IPsec provides a protected connection at the appropriate layer, yet users behind a VPN may still be contractors, unmanaged devices, or compromised accounts. Restrict reachable resources by **identity, device posture, permission group, zone, and intended purpose**. Split tunneling, pushed routes, and DNS suffixes can cause paths to differ from the intended diagram.

### 12.2. Guest Wi-Fi and Enterprise Wireless Networks

An SSID does not guarantee isolation on its own. Define boundaries between guest, BYOD, corporate-managed, IoT, and management networks. 802.1X/RADIUS/NAC helps verify devices/users or assign roles, but you still need to check VLAN mapping, client isolation, ACLs, DHCP, and DNS policies. A device connecting successfully to an SSID does not prove it is allowed to access backends.

### 12.3. DNS Is Both a Dependency and a Path-Determining Surface

A trusted DNS resolver does not make resolved domain names safe services. Check **who is allowed to use which resolver**, whether split-horizon/DoH/DoT is present, how records are managed, DNSSEC where needed, and zone modification permissions. Changing a DNS record can steer requests to a different processing point, bypassing security controls placed along the old path.

### 12.4. IDS/IPS Is a Vantage Point, Not Proof of Complete Coverage

A sensor on an interface only sees traffic passing through it; east-west traffic inside pods, loopback, cloud private links, or encrypted networks may not appear at edge sensors. Model **coverage** per flow and supplement with application logs, EDR, or cloud telemetry when needed. TLS decryption for inspection carries its own privacy, key handling, and availability risks, and should only be done within appropriate authorization.

## 13. Cloud and Kubernetes: Boundaries Based on Workload Identity

### 13.1. Cloud VPCs and Accounts/Projects

VPCs/VNets, subnets, route tables, security groups/NSGs, NACLs, and cloud firewalls provide enforcement points at different layers. **Network isolation is not equivalent to IAM isolation**: a workload might not reach a database over TCP yet still have overly broad cloud API permissions to read snapshots or modify security policies.

When analyzing a cloud boundary, draw two diagrams:

- **Data path:** workload → gateway/LB → private endpoint → data.
- **Control path:** principal → IAM role → cloud API → modify network resources or access data.

A design that only evaluates the data path may miss permissions capable of altering the boundary itself via the control plane.

### 13.2. Kubernetes NetworkPolicy and Its Limits

Standard Kubernetes **NetworkPolicy** typically describes L3/L4 rules for selected pods, depending on CNI enforcement support. It does not perform authorization by HTTP method or object on its own. **Ingress and egress isolation are separate dimensions**; creating a default-deny ingress rule does not automatically block all egress.

Conceptual policy example for the **payments** namespace (adjust labels and DNS/telemetry dependencies for your actual cluster):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payment-ingress-only-from-order
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payment-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: order-service
      ports:
        - protocol: TCP
          port: 8443
~~~

**Accurate interpretation:**

- The policy selects pods labeled **app=payment-service** in the **payments** namespace.
- For selected pods, ingress permits only traffic allowed by this rule, combined with any other NetworkPolicies selecting the same pods (allow rules are unioned under Kubernetes semantics).
- Because **namespaceSelector** and **podSelector** appear in the same item of the **from** list, they combine to select **order-service pods in the orders namespace**. Separating them into two distinct items would change the meaning and potentially widen scope unintentionally.
- This policy **does not define egress isolation**, does not cryptographically verify service identity, and does not replace authorization within `payment-service`.
- Support conditions, behavior across Services, node/host networks, overlays, or additional policies depend on the CNI and cluster architecture; test on the actual target platform.

Inside the same pod, containers usually share a network namespace; NetworkPolicy is not a tool to isolate containers over loopback. If a boundary is needed between two processes in a pod, reconsider packaging, identity, and application design.

### 13.3. Service Mesh and mTLS

A service mesh can issue workload identities and enforce mTLS/authorization between proxies, but verify:

- Which traffic passes through the sidecar/ambient dataplane and which traffic might bypass it?
- Which identity is bound to the certificate or token?
- Do policies accurately check **source principal, service, action, and namespace**?
- Is there any risk of fail-open, policy drift, or certificate issuance failure?
- Do mesh logs map requests accurately to workloads or only record proxy identity?

Enabling mTLS **does not automatically make all permitted traffic minimal**; authorization and egress policies are still required.

## 14. Operations and Availability Are Also Part of the Boundary

Placing an enforcement point often introduces dependencies and potential failure points. Before choosing a placement, evaluate:

| Operational risk | Design question |
| --- | --- |
| IdP outage | What can users and services still access, and is there an emergency recovery mechanism? |
| Certificate expiration | Will mTLS halt all service-to-service traffic? |
| WAF/API gateway overload | Are there appropriate HA, rate limiting, or degradation plans? |
| Firewall state table exhaustion | Do failover and routing preserve sessions and policies? |
| DNS resolver failure | What are resolver redundancy, caching, and application behaviors? |
| Loss of network telemetry | Are there alerts for sensor blind spots and log pipeline outages? |
| Cloud region/network partition | Does the failover scenario cross new boundaries? |
| Bad policy rollout | Are there canary, rollback, admin permission checks, and re-testing? |

**Fail-open/fail-closed** has no universal answer. A gateway protecting sensitive data often needs to restrict access when verification fails; however, that can also impact availability. The decision must rest on business risk, safe degradation options, and tested recovery procedures—not set as a default out of operational convenience.

## 15. Complete Example: Decision to Protect a Payment Service

### 15.1. Context and Requirements

A hypothetical system consists of:

- Public order API: receives requests from the Internet.
- Order service: processes orders, calls payment service.
- Payment service: processes transactions and has access to the payment database.
- Admin portal: administered exclusively by the operations team via strong identity.
- Cloud control plane: manages load balancers, security groups, and data resources.

**Primary risk:** if the order service or a contractor account is abused, the actor must not be able to directly read/write the payment database or modify configuration to escalate privileges. **Availability requirement:** the order API should continue serving non-payment functionality when the payment service experiences an outage, if business-appropriate.

### 15.2. Identifying Boundaries

| Boundary | Assumptions not to trust automatically | Control requirements |
| --- | --- | --- |
| Internet → Edge | Callers and request contents | TLS, input validation, rate limits, auth for appropriate APIs |
| Edge → Order service | Headers, source IP, and request identity | Trust headers only from verified proxy; authn/authz |
| Order → Payment | Workload identity and business call permissions | Network allowlist + workload auth + API authz |
| Payment → DB | Data access rights and DB secrets | Only payment connects; least-privilege DB role |
| Contractor → Management | User/device not in admin group | Grant no management route/role, deny and audit |
| Operator → Cloud control plane | Rights to edit policies/open access paths | MFA/PAM/JIT, scoped IAM, and audit |

### 15.3. Selecting Options by Requirements

**Option A: subnet-only blocking.** Useful for reducing reachability, but lacks granularity when pod IPs change, multiple services share a subnet, and an application can still abuse permissions once it reaches an API.

**Option B: mTLS/service mesh only.** Improves workload authentication and channel protection, but if all services are allowed to call each other or DB roles are too broad, it fails least privilege; it also adds certificate, mesh dataplane, and fallback management.

**Option C: layered controls by boundary.** Combines segmentation/NetworkPolicy, service identity, API authorization, dedicated DB roles, security groups, and cloud IAM for the control plane; logs are correlated via request ID and workload principal. This option protects against more failure modes, at a higher cost in policy design, observability, and recovery.

The selection may prioritize C on high-risk segments while rolling out in tested phases. It is not necessary to apply the exact same technology across the entire system.

### 15.4. Acceptance Test Matrix

| Test ID | Source | Target/action | Expected outcome | Evidence |
| --- | --- | --- | --- | --- |
| T01 | Public client | GET public gateway route | Allow if route is public | Edge log + HTTP status |
| T02 | Unauthorized public client | Write another user's order | Deny at application | Authz audit + appropriate response |
| T03 | Valid order workload | Call permitted payment API | Allow by identity and scope | Mesh/app trace |
| T04 | Order workload | Connect directly to payment DB | Deny at network policy | Flow/CNI log + bounded DB absence |
| T05 | Workload outside allowlist | Call payment API | Deny | Network/authz log |
| T06 | Contractor VPN test identity | Access admin portal | Deny | VPN/IAM/gateway audit |
| T07 | Admin with MFA/PAM | Approved administrative task | Correct role/session only | Privileged session audit |
| T08 | Identity provider unavailable (lab) | Call sensitive API | Fail mode behavior per design | Health/decision/error logs |
| T09 | Failover to alternate region (lab) | Order → payment flow | Still traverses approved boundaries | Route + network/security logs |

**Tests must be approved and restricted to lab/staging or a controlled maintenance window.** Tests T04/T05 do not need to read real data; use endpoints/test markers and verify policy. For “no logs observed” results, verify source coverage before drawing conclusions.

## 16. Write an Architecture Decision Record (ADR) to Preserve Rationale

An **Architecture Decision Record** does not merely state “use firewall X”; it preserves **context, identified boundaries, security requirements, options, trade-offs, and verification methods**. When topology changes, future teams can understand why a rule or identity policy exists.

~~~markdown
# ADR-EXAMPLE-001: Separating Order and Payment

Status: Proposed
Date: 2026-11-28
Owner: Platform Security + Payment Service Owner

## Context
- Order service calls the Payment API.
- Order service has no need to access the Payment DB directly.
- Workloads can scale dynamically in Kubernetes.

## Boundaries and Risks
- Boundary A: Order workload -> Payment service.
- Boundary B: Payment service -> Payment DB.
- Risks: lateral movement and database credential abuse.

## Requirements
- Only the Order workload is allowed to call the Payment API within scope.
- Only the Payment workload is allowed to open sessions to the DB.
- Requests and deny decisions must have appropriate auditing.
- Positive, negative, failover, and rollback tests are required.

## Options
- A: network IP ACLs only.
- B: service mesh mTLS only.
- C: network segmentation + workload identity + authz + DB role.

## Decision
- Choose C for sensitive boundaries.
- Deploy via canary and test each path before expanding.

## Consequences and Residual Risks
- Increases policy/certificate lifecycle complexity.
- Depends on CNI/mesh/IdP and observability.
- Requires monitoring policy drift and practicing recovery.

## Verification
- T01..T09 in the project test matrix.
- Record owner and re-review date when topology/identity changes.
~~~

This is a documentation template, not an approved production decision. An ADR's status can progress through Proposed → Accepted → Superseded as changes occur; do not rewrite past rationale as though the previous decision never existed.

## 17. Common Design Mistakes Stemming from Premature Tool Selection

| Mistake | Why it is wrong | Correction |
| --- | --- | --- |
| Having an Internet firewall so allowing all east-west | Internal boundaries are left unprotected | Define service/data trust boundaries and microsegmentation |
| Treating VPN users as trusted internal accounts | The transport channel does not prove app privileges | Identity-aware access and least privilege |
| Using IP allowlists to replace authentication | IPs can be shared, NATed, or changed | Combine workload/user identity and application authz |
| Enabling mTLS and skipping authorization | Channel encryption and authentication do not define action rights | Check scope/role/object at the API |
| Placing a WAF at the edge and assuming internal protection | Backend paths or direct origin access can bypass WAF | Inspect every ingress path and backend controls |
| Equating a VLAN with a complete security boundary | Hosts inside a VLAN may still be peers | Segment by workload, host, and identity |
| Ignoring the management/control plane | Attackers can alter the security policy itself | IAM, PAM, audit, and policy-as-code review |
| Drawing only the request path | Responses, failovers, and asymmetric routing may differ | Map return paths and failure paths as well |
| Modeling only IPv4 or TCP | IPv6, UDP/QUIC, DNS, and management protocols are missed | Inventory protocols/address families per flow |
| Not checking hostnames behind CDN/LB | Scanned endpoint is not the origin | Record TLS termination, VIP/backend mapping |
| Applying cluster-wide default deny immediately | Dependencies like DNS/NTP/telemetry can break | Inventory dependencies, canary, rollback |
| Assuming security groups suffice to protect cloud | IAM/API permissions can bypass data paths | Model the control plane and resource permissions |
| Relying solely on IDS alerts | Unknown whether traffic reaches the sensor | Assess coverage, packet/flow, and endpoint logs |
| Selecting products via feature checklists without requirements | Control effectiveness cannot be measured | Write boundary policies and acceptance tests first |
| Omitting ADR/owner | Policies get deleted or widened without justification | Document decision, owner, rationale, and review date |

## 18. Practical Workflow for a New Project

A design team can proceed through these steps:

### Step 1 — Gather Context

Collect business information, assets, data sensitivity, users/personas, dependent services, RTO/RPO, and ownership. Do not pick appliances or products yet.

### Step 2 — Diagram Flows and Privilege Transitions

Diagram request/response, management flows, identity, backups, DNS, telemetry, and cloud control plane. For each flow, record origin, destination, and valid access conditions. Mark where **a new principal or trust domain** appears.

### Step 3 — Formulate Threat Hypotheses

For each boundary, ask what happens if the caller spoofs identity, a workload is compromised, a token leaks, routing changes, the control plane is hijacked, or data leaves the authorized zone.

### Step 4 — Write Policies in Business Language

For example: “Order service may request transaction creation via Payment API but may not access Payment DB”, “Contractors may not reach the management network”, “Cloud admins must use role-based MFA/PAM.” These policies are independent of vendor product names.

### Step 5 — Select Enforcement Locations and Mechanisms

Evaluate firewalls/ACLs, security groups, NetworkPolicy, mTLS/mesh, API authorization, IdP/PAM, WAF, DNS policies, EDR/NDR, and auditing according to each control's role. Check bypass paths, HA/failover, and operational cost.

### Step 6 — Record Decisions and Test

Create the ADR, policy matrix, positive/negative cases, identity evidence, network flow logs, application traces, and recovery plan. Run in an authorized environment from the proper zones and identities. Do not declare security based on testing only one source or one port.

### Step 7 — Review Across the Lifecycle

When adding services, regions, VPN profiles, SaaS, changing IAM, enabling IPv6, or changing mesh/CNI, update boundary diagrams and acceptance tests. A control that sits on the path today may no longer be on the path after a routing or topology change.

## 19. Checklist for Defining Trust Boundaries Before Choosing Tools

- [ ] Listed business services, critical assets, sensitive data, and owners.
- [ ] Identified user, device, service/workload identities, and verification conditions.
- [ ] Drawn DFDs for requests, responses, DNS, identity, management, telemetry, and backups.
- [ ] Marked where trust domains, action privileges, data sensitivity, or ownership change.
- [ ] Distinguished network zones, identity boundaries, data boundaries, and the control plane.
- [ ] Verified actual paths through NAT, proxies, TLS termination, load balancers, VPNs, cloud, and service mesh.
- [ ] Considered return paths, failover, asymmetric routing, IPv6, and UDP/QUIC where applicable.
- [ ] Formulated hypotheses for spoofing, tampering, information disclosure, DoS, and privilege escalation.
- [ ] Explicitly written who can do what, on which resource, under what conditions and purpose.
- [ ] Selected enforcement points that **actually see and control** the corresponding traffic/actions.
- [ ] Separated authentication, authorization, encryption, segmentation, and detection into distinct requirements.
- [ ] Protected the management plane, cloud IAM, and secret/PKI dependencies.
- [ ] Analyzed fail modes, HA, recovery, rollback, and performance/cost impacts.
- [ ] Defined logs, request identities, sensor coverage, and verification evidence.
- [ ] Built an authorized test matrix including positive, negative, and failure-path cases.
- [ ] Recorded an ADR with rejected options, trade-offs, owners, and review triggers.
- [ ] Defined triggers to re-review boundaries when topology, service identity, or data changes.

**Conclusion:** trust boundaries are **what must be understood before choosing tools**, not borders drawn onto a diagram after buying a firewall, WAF, or service mesh. Starting from assets, access rights, data, and paths lets the architecture team choose the right control layer for each boundary, prove effectiveness through bounded testing, and maintain a secure network even as applications, identities, and infrastructure continuously evolve.
