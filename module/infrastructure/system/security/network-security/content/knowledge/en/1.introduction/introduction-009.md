# Security Controls at the Host, Network, and Application Layers

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **security controls** across the **host**, **network**, and **application** layers by protected asset, enforcement point, and risk mitigated.
- Design complementary defense layers instead of relying on a single firewall, VPN, or WAF.
- Choose **preventive**, **detective**, and **responsive/recovery** controls for a specific access flow.
- Understand how to combine network segmentation, connection authentication, access control, logging, and intrusion monitoring across on-premises, container, or cloud systems.
- Build a verification plan to confirm protective policies are genuinely enforced.

## 1. What Are Security Controls and Why Are Multiple Layers Needed?

A **security control** is a technical mechanism or process applied to reduce the likelihood, blast radius, or dwell time of a security risk. For example, applying OS patches, allowing connections only to required ports, checking permission to view an order, and alerting on anomalous logins are all security controls.

Three commonly protected objectives are **confidentiality**, **integrity**, and **availability**. A single control may support multiple objectives, yet rarely solves every problem. TLS encryption protects data in transit, yet does not prove the user is authorized to read a resource. A firewall can block a database port from the Internet, yet cannot block an authorization flaw inside an API permitted to receive traffic.

**Defense in depth** places controls at multiple points along a request's path. If one layer is bypassed, remaining layers can still limit damage, detect anomalous behavior, or buy time for operations to respond. **Zero Trust** thinking adds the principle of never granting implicit trust merely because a device or account sits inside the internal network: every access must be authenticated, appropriately authorized, and re-evaluated in context.

| Layer | Primary Target | Typical Controls | Limitations to Remember |
|---|---|---|---|
| **Host** | Servers, VMs, workstations, container nodes, OS, and processes | Hardening, patching, service account permissions, EDR/HIDS, host firewall, file and log controls | A hardened host can still run an app with business-logic bugs or open unneeded network connections. |
| **Network** | Communication flows among hosts, subnets, services, and trust zones | ACLs/firewalls, security groups, segmentation, VPN/TLS, DNS filtering, IDS/IPS, DDoS protection | Network devices typically lack full visibility into user identity and business rules inside app payloads. |
| **Application** | APIs, web apps, business services, data, and sessions | Authentication, authorization, input validation, injection defense, session protection, rate limiting, logging | Secure code does not replace OS patching, secret management, or restricting network paths. |

Controls can also be grouped by function: **preventive** (blocking unauthorized access), **detective** (identifying suspicious activity), and **responsive/recovery** (isolating hosts, revoking tokens, restoring services). A healthy system requires all three, along with a person or system accountable for acting on alerts.

## 2. Example Model: Online Ordering System

Consider a system with a public reverse proxy, an order API, and a database. Administrators connect through a separate management gateway; end users access only HTTPS. This is an illustrative model, not a ready-made configuration blueprint for every environment.

```mermaid
flowchart LR
    U[Users] -->|HTTPS 443| EDGE[Reverse proxy / WAF]
    EDGE -->|Allowed API routes only| API[Order application]
    API -->|TCP 5432| DB[(Database)]
    ADM[Administrators] -->|MFA + VPN / ZTNA| MGMT[Management zone]
    MGMT -->|Restricted admin connections| API
    MGMT -->|Restricted admin connections| DB
    EDGE -. Logs / alerts .-> SIEM[Centralized monitoring]
    API -. Logs / alerts .-> SIEM
    DB -. Logs / alerts .-> SIEM
```

To manage risk, first identify **assets** (accounts, orders, customer data, secret keys), **entry points** (HTTPS, admin APIs, internal links), **trust boundaries** (Internet → public zone → application zone → data zone), and **valid data flows**. For instance, only the API needs to connect to the DB on port 5432; browsers and the reverse proxy have no need to reach that port directly.

A `GET /api/orders/42` request passes through multiple independent controls:

1. At **network**, the reverse proxy accepts HTTPS on the published port; firewalls and segmentation prevent Internet hosts from connecting straight to the database.
2. At **host**, the machine running the reverse proxy/API restricts active services, process privileges, patches, and unnecessary connections; monitoring agents can spot unusual behavior.
3. At **application**, the API authenticates the caller, checks whether they have permission to view order `42`, and returns only permitted fields.
4. At **monitoring**, failed logins, denied accesses, and unusual connections flow to a central place for correlation and alerting.

The three layers are tightly linked yet distinct: a request may arrive on the right port over valid TLS and still be rejected because the user does not own the order.

## 3. Security Controls at the Host Layer

**Host security** protects the foundation where applications run: physical servers, VMs, workstations, database servers, and container nodes. A compromised host can become a pivot point for lateral movement even when initial incoming traffic appeared completely legitimate.

### 3.1. Reducing Attack Surface and Patching

- Install only packages, services, and listening ports required for functionality; remove default accounts, test services, and unused management interfaces.
- Run supported OS and runtime versions; track CVEs and prioritize patches by exploitability, exposure, and asset criticality. Maintain testing, rollout, and rollback procedures if a patch breaks functionality.
- Enforce security baselines for SSH/RDP, account policies, time synchronization, and logging. For SSH, prefer strong keys and source restrictions; admin accounts should require MFA or an MFA-backed admin access solution.
- Use a **host firewall** to control inbound and, where appropriate, outbound traffic right on the machine; network policies do not replace host firewalls, especially when machines move across networks.

For example, an API server only needs to accept connections from the reverse proxy and send queries to the DB. Leaving a debug service listening on all addresses (`0.0.0.0`) creates unnecessary attack surface; disable the service or restrict access via both host configuration and network policy.

### 3.2. Limiting Privileges and Protecting Secrets

- Run services under **non-administrator/non-root accounts**; grant directory and resource read/write rights strictly by need. Separate application, deployment, and administrative accounts.
- Store passwords, API keys, and certificates in a secrets manager; avoid hardcoding them in source code, container images, or logs. Rotate and revoke secrets during incidents.
- Restrict container privileges, capabilities, mounts, and access to container runtime sockets; isolate workloads and protect the underlying host.
- Encrypt data at rest where aligned with the risk model, while also protecting encryption keys and access to decrypted data.

**Least privilege** limits blast radius: if an API suffers remote code execution, the app process should lack permission to alter system configuration or read secrets belonging to other services.

### 3.3. Detection and Response on the Host

**HIDS** monitors host intrusion indicators such as login logs, file changes, or anomalous processes; **EDR** typically adds endpoint telemetry collection, investigation, and isolation/response capabilities. These components require tuning, updates, and alert-handling procedures; installing an agent alone does not guarantee detection.

Useful indicators include: new services absent from the baseline, privileged commands outside maintenance windows, modified binaries, web server processes spawning unexpected shells, or hosts initiating connections to previously unseen addresses. Ship logs to centralized storage with strict access controls and retention to reduce the risk of attackers wiping tracks on compromised hosts.

## 4. Security Controls at the Network Layer

The network layer governs **which users/devices/services can talk to whom, over which protocols and ports**. This is the core of secure network architecture: zoning, ingress/egress control, connection authentication, curbing lateral movement, and monitoring traffic.

### 4.1. Network Segmentation and Firewalls

Distinguish two traffic directions:

- **North–south:** between the Internet/external users and internal zones, such as user → reverse proxy.
- **East–west:** among internal services/zones, such as reverse proxy → API or API → DB. Lateral movement by attackers typically occurs here.

**Segmentation** partitions the network into trust or functional zones; **microsegmentation** narrows policies further to workloads, labels, or service identities. VLANs, subnets, or VPCs are partitioning mechanisms, yet **do not automatically create security boundaries** if routes and ACLs still allow unrestricted communication between zones.

L3–L4 firewalls/ACLs typically decide based on source, destination, protocol, port, and connection state. **Stateful** firewalls track valid sessions to handle return traffic; **stateless** ACLs require explicit rules for return paths. L7 proxies/WAFs can inspect HTTP context at TLS termination, yet lack full visibility into resource ownership and application authorization rules.

Example **allowlist** matrix for the ordering architecture:

| Source | Destination | Allowed | Rationale |
|---|---|---|---|
| Internet | Reverse proxy | TCP 443 | Serves public HTTPS traffic. |
| Reverse proxy | API | Declared internal API port | Forwards valid requests into application zone. |
| API | Database | TCP 5432 | PostgreSQL queries; only from intended workloads. |
| Authenticated admins | Admin gateway via VPN/ZTNA | Required admin port | Controlled operational access. |
| Internet | Database | **Deny** | Do not expose data services externally. |
| Other workloads | Database | **Default deny** | Prevent unauthorized access and lateral movement. |

For **egress**, avoid allowing every server to connect to any Internet address by default. Restrict destinations and protocols to genuine needs such as software updates, partner APIs, or managed DNS resolvers; egress plans must also account for cloud service IP changes and operational workflows.

### 4.2. Microsegmentation Example with Kubernetes NetworkPolicy

In namespace `shop-prod`, suppose the API carries label `app: order-api` and PostgreSQL carries label `app: postgres`. The following policy permits only API pods in the same namespace to **initiate ingress connections** to database pods on TCP 5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-from-order-api
  namespace: shop-prod
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 5432
```

Points to verify when applying:

1. The policy selects only pods labeled `app: postgres` in the specified namespace. Once a pod is selected by an ingress NetworkPolicy, ingress connections are permitted only if allowed by at least one matching policy.
2. The cluster's networking/CNI layer **must support NetworkPolicy enforcement**; Kubernetes accepting the manifest does not prove traffic is actually blocked.
3. This policy sets no **egress** rules for the API pods; if the environment enforces a default-deny egress policy, corresponding egress rules must be added on the API side, including DNS flows if name resolution is needed.
4. NetworkPolicy governs network connectivity, not PostgreSQL account authentication. The DB still requires app-scoped user permissions, encrypted connections where appropriate, and access logging.

The same mindset applies to cloud security groups and inter-subnet firewalls: allow by **required source and exact port**, verify both ends, and test connections from both permitted and forbidden sources.

### 4.3. Connection Authentication and Traffic Protection

- **TLS/HTTPS** protects confidentiality and integrity of data in transit, while allowing clients to verify server identity via trusted certificates and matching domain names. TLS does not decide which business actions a user may perform.
- **Mutual TLS (mTLS)** has both sides present certificates, helpful for service-to-service traffic; requires policies for certificate issuance, rotation, revocation, and mapping service identities to access rights.
- **VPN** creates a protected tunnel for remote or site-to-site access. Users inside the VPN still require resource restrictions and app-level authentication/authorization; a VPN does not make every endpoint safe.
- **ZTNA** can grant access per identity, device, and specific application rather than exposing an entire network to the client. Specific design depends on the provider and trust model.
- In Wi-Fi, use appropriate authentication and encryption such as WPA3-Enterprise/802.1X where supported, isolate guests from internal networks, and monitor for rogue access points.

**DNS** is a distinct defense point: manage resolvers, log necessary queries, verify domain configs, and filter malicious domains under controlled policies. DNS filtering reduces connections to dangerous targets, yet does not replace IP, HTTPS, or service identity checks. **DNSSEC** authenticates DNS records when the validation chain is properly deployed; it does not encrypt DNS queries and does not guarantee a visited website is benign.

### 4.4. IDS, IPS, and DDoS

**NIDS** inspects packets/flows to alert on attack indicators; **NIPS** sits inline along the path to block traffic per rules. Detection can rely on signatures, behavior, or event correlation. Un-decrypted TLS limits payload visibility; metadata, logs from TLS termination points, and application telemetry help fill the picture.

When deploying inline IPS, balance blocking capability against false-positive risk and performance overhead. For DDoS attacks, combine edge rate limiting, CDNs/scrubbing, resource limits, and provider response plans; a single host firewall cannot absorb arbitrary traffic floods.

## 5. Security Controls at the Application Layer

The application handles user identity, data semantics, and business rules. This is where the system decides whether a request is **business-valid**, even after packets have passed the network firewall.

### 5.1. Authentication, Authorization, and Sessions

- **Authentication** answers *who is calling?* Examples include login sessions, OAuth 2.0/OIDC, or machine identities in internal calls. Verify token signatures, expiration, and issuer/audience per the protocol used; never trust client-asserted claims.
- **Authorization** answers *what may the caller do with a specific resource?* Must be checked server-side for every action and object. RBAC, ABAC, or ownership checks each fit specific problems.
- **Session/token security** includes appropriate lifetimes, revocation when needed, `Secure`/`HttpOnly`/`SameSite` cookie flags matching the auth model, CSRF protection for cookie-based flows, and token theft protections.

For `GET /api/orders/{id}`, verifying a signed-in token is **not enough**. After loading the order, the server must confirm it belongs to the caller or that the caller holds a permitted role. Skipping this check lets users swap IDs to read others' orders (**Broken Object Level Authorization / IDOR**); firewalls and TLS would still view that traffic as valid.

Pseudocode highlighting where authorization belongs:

```text
GET /api/orders/42
  identity = verifySessionOrToken(request)
  if identity is invalid: return 401

  order = loadOrder(42)
  if order does not exist: return 404
  if not canRead(identity, order): return 403

  audit("order.read", identity.id, order.id, "allowed")
  return onlyPermittedFields(order)
```

Whether to return `403` or conceal resource existence with `404` depends on the application's information-disclosure policy. Either way, authorization checks must run **on the backend**, never relying on hidden UI buttons.

### 5.2. Protecting Inputs, Dependencies, and APIs

Applications should validate data types/lengths/constraints, use parameterized queries to mitigate SQL injection, contextually encode output to curb XSS, and restrict file/URL access to mitigate SSRF or path traversal. Never rely on regexes or ad-hoc escaping as the sole defense against injection classes.

Apply additional controls aligned to risk: per-user/IP/client rate limiting, request size bounds, brute-force protection, strict origin CORS settings, appropriate security headers, dependency updates, SBOM management, and vulnerability scanning in build/deploy pipelines. A **WAF** can block common web attack patterns, yet WAF rules do not understand full business logic and never replace fixing flaws in code.

Events to log include failed logins, authorization denials, privilege changes, sensitive data access, and unusual errors. Logs need timestamps, request/correlation IDs, outcomes, and normalized identities; avoid logging passwords, full tokens, payment details, or unnecessary sensitive data.

## 6. Mapping Controls to Attack Scenarios

Suppose an attacker compromises a normal user account, tries fetching another user's order, and then tries opening a connection to the DB. The three-layer model prompts asking **which control sits at each stage, and what happens next if that control fails?**

| Scenario / Risk | Host | Network | Application | Signals to Monitor |
|---|---|---|---|---|
| Unauthorized order access by ID | Restrict API process rights, protect logs | Open HTTPS route only to API | Object-level authorization; return minimal fields | Spikes in 403/404, sequential ID probing, per-account spikes |
| Compromised workload probes DB | Non-privileged service account, EDR | Only valid API workloads reach DB:5432; east–west limits | DB user holds minimal privileges; connection auth | Denied connections, anomalous DB queries and logins |
| Admin account password brute-forced | SSH/RDP hardening, login monitoring | Strongly authenticated admin path only, block invalid sources | MFA, rate limiting, and admin authorization | Consecutive failed logins, unfamiliar device/location |
| App has command-execution flaw | Runtime privilege limits, patching/EDR, secret protection | Egress allowlist and segmentation limit spread | Patch input/library flaws; testing and supplemental WAF | Unexpected child processes, anomalous outbound connections |
| Public service overloaded | Host resource limits and resilience | CDN/DDoS protection, edge rate limiting | Identity-based throttling, queues/backpressure | Requests/sec, error rate, latency, saturation |

Examples show that one layer's controls can **reduce the likelihood** of intrusion while other layers **bound the impact** when a control is bypassed. Distinguish **intended controls** from **controls verified to be working**.

## 7. From Threat Modeling to Control Design

A practical workflow for operations and engineering teams:

1. **Map assets and data flows:** identify critical data, entry points, senders/receivers, service accounts, admin paths, and third parties.
2. **Identify trust boundaries:** where requests cross from Internet to app zone, API to DB, standard accounts to privileged tasks, or on-premises to cloud.
3. **Model threats:** use STRIDE as a prompt—spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege. Tie each threat to specific assets and exploitation conditions.
4. **Select controls and owners:** at each boundary, specify what host/network/application prevents, what detects, and who receives alerts. Prioritize by real risk, not by count of security products.
5. **Write verification criteria:** valid sources must connect, invalid sources must be blocked, unauthorized users must receive denials, and required events must appear in logs.
6. **Review periodically:** when adding APIs, subnets, service accounts, or cloud providers, update flow diagrams and prune obsolete rules.

In the cloud, pay close attention to the **shared responsibility model**: the provider secures portions of infrastructure, while customer IAM, security groups, secrets, workloads, and data typically remain the customer's responsibility. These layers appear across cloud firewalls, VM hosts, Kubernetes NetworkPolicies, service meshes, API gateways, and application code.

## 8. Verifying and Monitoring Effectiveness

A syntactically valid policy is not guaranteed to work. For instance, rules may be attached to the wrong security group, pods may carry unexpected labels, log agents may stop forwarding centrally, or ingress may bypass the reverse proxy. Therefore, verify **configurations**, **actual traffic paths**, and **access outcomes**.

| Test Case | Expectation | Layer Tested |
|---|---|---|
| Access DB port from Internet host | Cannot establish connection | Network |
| Query DB from valid API using app account | Succeeds, with minimal data privileges | Network + Application |
| Attempt DB connection from another workload | Connection denied; telemetry recorded | Network + Detective control |
| User A calls API for User B's order | Denied on backend, no data leaked | Application |
| API process attempts to read host admin secret | Denied by operating system | Host |
| Multiple failed logins in test environment | Logs/alerts generated at expected threshold | Application + Monitoring |
| Simulate incident via approved drill | Operations detects, isolates, and recovers per playbook | Response + Recovery |

Operational monitoring should track **policy deny counts**, 401/403 rates, prioritized EDR/IDS events, redundant rules, patch age, alert-handling latency, and event correlation via request IDs. Metrics require baselines and context to avoid mistaking a valid deployment for an intrusion. Log collection and storage must comply with security policies, access limits, and retention rules.

When an intrusion is detected, a typical workflow is: **verify alert → assess scope → isolate endpoint or workload / revoke credentials → preserve evidence → remediate root cause → recover and monitor for recurrence**. Evaluate the impact of isolation actions on critical services and maintain appropriate rollback plans.

## 9. Common Misconceptions

- **"We have a firewall, so the application is safe."** A network firewall can permit valid HTTPS port traffic while the API still contains SQL injection, XSS, or authorization flaws.
- **"Using a VPN is enough authentication."** A VPN can authenticate network entry, yet per-resource authorization and endpoint/session controls are still required.
- **"Using TLS means request contents are trustworthy."** TLS protects the transport channel and authenticates endpoints per config; it does not ensure inputs are valid or users are authorized to access data.
- **"Separating VLANs blocks lateral movement."** You must inspect routes, ACLs/firewalls, and management channels bridging zones.
- **"With IDS/EDR, hardening and patching aren't needed."** Agents only shorten detection/response times when well operated; many flaws can be exploited before alerts fire.
- **"Default deny everything without testing."** Blocking policies must follow a valid-flow inventory and testing; overlooking DNS, health checks, or supporting services can cause outages.

## 10. Applied Exercise

An internal reporting service uses the architecture `Employee browser → API gateway → Report service → Database`. Employees need to view reports for their own department; administrators have permission to export consolidated reports. Operations discovers that `Report service` can connect to all subnets and is running under a privileged OS account.

Complete three tasks:

1. **Host:** propose at least three changes to reduce compromise likelihood or limit damage if `Report service` is exploited.
2. **Network:** draw permitted flows, pick two flows that must be blocked, and explain why both inbound and egress must be inspected.
3. **Application + monitoring:** describe how to verify employees can view only their own department's reports, plus three events to log/alert on.

**Evaluation hint:** a sound design includes a low-privilege service account, patching/host firewall, and process monitoring; gateway talks only to `Report service`, and the service talks only to the DB/genuinely needed targets; the API checks user, role, and department scope on every request; alerts fire on denied accesses, unusual queries, and off-baseline network connections. Always specify how to test both **allowed** and **blocked** cases.

## Summary

**Host** protects the execution environment and limits process privileges. **Network** protects connection paths, trust boundaries, and movement across zones. **Application** decides what users or services can do with specific data and functions. Combining all three layers with segmentation, firewalls, VPN/mTLS, IDS/IPS, monitoring, and incident drills builds a verifiable, continuously improving defense architecture.
