# Least Privilege for Internal Connectivity in Zero Trust Network Access

**Least privilege for internal connectivity** is the principle of granting a user, device, or workload **only the resource access capabilities required to perform a valid task**, with the appropriate **scope, conditions, and lifetime**. In traditional network designs, accessing a VPN or residing on the same subnet sometimes implied the ability to connect to many servers. In **Zero Trust Network Access (ZTNA)**, presence on the internal network, possessing a private IP, or connecting over a VPN **does not automatically make a principal trustworthy**.

Proper protection is not simply blocking all ports except TCP/443. It requires combining **subject identity, resource identity, device health, request context, network segmentation, channel authentication, business authorization, validity duration, and operational evidence**. An engineer may open a session to an approved administrative interface without scanning the entire network range; a service may call inventory-api without permission to read payroll-db; a CI pipeline may deploy to its designated namespace without creating cluster-wide policies.

This lesson belongs to the **Zero Trust Network Access** chapter of the **SECURITY_NETWORK_SECURITY** module and connects directly to **network segmentation, firewall/NGFW, VPN, IDS/IPS, TLS/PKI, DNS security, cloud infrastructure, container/Kubernetes networking, traffic analysis, and threat modeling**. The goal is to design **explainable and verifiable internal connectivity**, rather than merely placing a product labeled Zero Trust in front of the system.

Examples use the hypothetical resources **finance-portal**, **orders-api**, **inventory-api**, **payroll-db**, **bastion-admin**, and the **orders/inventory** namespaces. The ranges **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, and **2001:db8::/32** are used strictly for documentation. Sample policies are not configurations that can be deployed verbatim to every vendor; attributes and policies must be verified against the actual product/version.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **least privilege**, **default deny**, **explicit allow**, **continuous evaluation**, and how they differ from perimeter-based trust.
2. Identify the **principal, resource, action, context, session, and enforcement point** of an internal connection.
3. Distinguish between **network reachability, authentication, authorization, application business permission, and permitted data scope**.
4. Design a **ZTNA model** consisting of policy engine/decision, policy administrator, policy enforcement point, and identity/device signal sources.
5. Apply least-privilege rules to **users, endpoints, service accounts, CI jobs, cloud workloads, and partners**.
6. Build a **dependency graph** to translate business requirements into **source → destination → protocol/port → identity → time** connections.
7. Apply **MFA, device posture, conditional access, short-lived credentials, Just-in-Time (JIT), and Just-Enough-Administration (JEA)** with bounded scope.
8. Combine **ZTNA gateway/proxy, VPN, VPC/VNet firewall, Kubernetes NetworkPolicy, mTLS/service mesh, and API RBAC/ABAC**.
9. Identify weaknesses from **overly broad IP allowlists, wildcard FQDNs, shared credentials, stale entitlements, IPv6 bypasses, hostNetwork, and paths bypassing the PEP**.
10. Design **session revocation and policy updates** without implicitly assuming all open sessions terminate instantaneously.
11. Establish **telemetry, decision logs, alerts, policy tests, exception workflows, and runbooks** to verify allow/deny behavior.
12. Analyze a scenario where a laptop or Pod is compromised, yet the attacker cannot move laterally beyond the genuinely granted permissions.

## 2. What Does Least Privilege Mean in Networking?

At the system layer, least privilege is often described as **granting only enough permissions**. For network connectivity, it must be specified as **enough to do what**.

Examples:

- **User Alice**, a member of the finance group, can open **finance-portal** over ZTNA via HTTPS with MFA and a compliant device; Alice **is not** permitted to connect directly to the database port.
- **orders-api** can call **inventory-api TCP/8080** using a specific workload identity; it cannot call **payroll-db TCP/5432**.
- A **CI job** can deploy an application in an approved namespace; it must not share a cluster-admin credential.
- An **on-call SRE** can open an approved administrative session to a specific group of nodes during an incident window, rather than permanently holding SSH access to all of production.

### 2.1. Six Dimensions of a Connection Permission

| Dimension | Question | Narrow Permission Example |
| --- | --- | --- |
| **Principal** | Which user or workload is making the request? | user/alice; serviceaccount/orders-api |
| **Resource** | Which specific service is being accessed? | finance-portal, not all of 10.0.0.0/8 |
| **Action** | Which port, API method, or resource is targeted? | HTTPS GET /reports, not DELETE /users |
| **Context** | Is authentication strong and does the device meet policy? | Managed device, MFA, acceptable risk |
| **Duration** | How long is the permission valid? | 30 minutes or tied to an on-call assignment |
| **Data boundary** | Which tenant/region data is permitted? | Only department=finance, assigned tenant |

An L3/L4 firewall can express source/destination/port; it **cannot natively understand** MFA, user roles, or per-report permissions. Therefore, multiple control points are required.

### 2.2. Least Privilege Does Not Mean “Every Connection Must Traverse One Proxy”

Organizations can use a ZTNA broker, identity-aware proxy, microsegmentation firewall, cloud security groups, service mesh, or other mechanisms. What matters is that **each request has an access decision authenticated and enforced at the proper trust boundary**. Not every packet must hairpin through a centralized network choke point if doing so harms availability or creates a single point of failure.

## 3. From Perimeter Trust to Zero Trust

In legacy models, a VPN user entering the internal network might receive routes to an entire subnet. Firewalls sometimes filtered only at the Internet edge, while internal **east–west traffic** was broadly permitted.

Zero Trust replaces the question:

> “Is the device already inside the corporate network?”

with:

> “Is the current identity permitted to use this specific application/resource, for this action, under current conditions and within this time window?”

### 3.1. Comparison

| Aspect | Common Perimeter-Based Approach | Zero Trust / Least-Privilege Goal |
| --- | --- | --- |
| **Trust signal** | Internal network/VPN/subnet | Identity, device/workload posture, policy, context |
| **Post-connection scope** | Broad hosts/ports by route | Specific application/resource |
| **Administrative access** | VPN + shared admin credential | JIT, per-user identity, audited session |
| **Service-to-service** | IP/namespace assumed trusted | Workload identity, mTLS, API AuthZ |
| **Lateral movement prevention** | Large segments or perimeter firewall | Microsegmentation, default deny east–west |
| **Revocation** | Disconnect VPN or delete account | Revocation per resource/session/credential |
| **Logging** | VPN connected/disconnected | Access decision, identity, resource, policy, result |

Not every VPN is “wrong”; **a VPN is a connectivity transport mechanism that can be configured with very tight restrictions**. The mistake is treating **VPN connected** as equivalent to **authorized to access every resource**.

## 4. Trust Boundaries and Internal Connection Flows

```mermaid
flowchart LR
    User["Employee\nManaged device + MFA"]
    Z["ZTNA / Identity-aware PEP"]
    F["finance-portal\nPrivate application"]
    DB["finance-db\nPrivate datastore"]
    O["orders-api\nWorkload identity"]
    I["inventory-api\nmTLS + API AuthZ"]
    Pay["payroll-db\nSensitive"]
    P["Policy decision\nIdentity + posture + entitlement"]
    User -->|"TLS to named app"| Z
    P -. "Permit or deny" .-> Z
    Z -->|"Authorized session"| F
    F -->|"DB role, narrow port"| DB
    O -->|"Approved TCP/8080"| I
    O -. "Denied: no dependency" .- Pay
```

A single boundary may enforce multiple policies concurrently:

1. **User → ZTNA gateway:** user identity, MFA, device posture, session policy.
2. **Gateway → finance-portal:** route, TLS, source allowlist, resource identity.
3. **finance-portal → finance-db:** service identity, network segmentation, database role.
4. **orders-api → inventory-api:** NetworkPolicy, mTLS, workload AuthZ.
5. **Principal → control plane:** IAM/RBAC/admin access policy, audit.

**Do not trust identity headers added by a proxy if the backend still has a direct public/internal bypass path** allowing a caller to spoof headers. The backend must restrict traffic to trusted proxy paths or independently verify signed identity tokens/mTLS as designed.

## 5. Zero Trust Access Architecture Components

A Zero Trust reference architecture includes **Policy Decision Point (PDP)** functions—often split into **Policy Engine (PE)** and **Policy Administrator (PA)**—alongside the **Policy Enforcement Point (PEP)**.

```mermaid
flowchart TD
    Subject["Subject: user/device/workload"]
    PEP["Policy Enforcement Point\nGateway / host agent / proxy / firewall"]
    Resource["Protected resource\nAPI / DB / admin endpoint"]
    PE["Policy Engine\nAccess decision"]
    PA["Policy Administrator\nSession enable/disable"]
    ID["Identity Provider\nGroups, MFA, credentials"]
    Dev["Device / workload posture\nHealth, attestation, risk"]
    Pol["Policy / entitlement inventory\nOwners, purpose, expiry"]
    Tele["Logs / SIEM / threat signals"]
    Subject --> PEP --> Resource
    ID --> PE
    Dev --> PE
    Pol --> PE
    Tele --> PE
    PE --> PA
    PA -. "Decision / setup / revoke" .-> PEP
    PEP -. "Audit + events" .-> Tele
```

### 5.1. Role of Each Component

| Component | Role | What Must Be Protected |
| --- | --- | --- |
| **PE/PDP** | Decides allow or deny based on policy/context | Policies, risk signals, availability, integrity |
| **PA** | Establishes/tears down/adjusts connection paths per decision | Credentials, session lifecycle, control-plane privileges |
| **PEP** | Enforces allow/deny on traffic or requests | No bypasses, protect data plane and logs |
| **IdP** | Authenticates users/groups/MFA, manages identity lifecycle | Tokens/keys/issuer, account lifecycle, phishing-resistant MFA |
| **Device posture** | Evaluates device health and management level | Freshness, telemetry integrity, spoof resistance |
| **Workload identity issuer** | Issues/rotates credentials for machines/services | Trust root, certificate/token issuance and rotation |
| **Policy repository** | Defines who can access which resource and why | Approval, least privilege, change audit |
| **Telemetry/SIEM** | Captures access signals, anomalies, and incidents | Confidentiality, retention, and integrity |

**PDP and PEP positions are logical functions**, not necessarily separate physical servers. Cloud IAM/identity-aware proxies, endpoint agents, and service meshes distribute these roles according to implementation.

### 5.2. “Continuous Verification” Does Not Mean Calling the IdP on Every Packet

A system can evaluate policy **at session creation, on token expiration, when device/risk scores change, or per API request**, depending on design. You should not promise that an active TCP session will close within milliseconds when a user changes groups. **Session TTL, re-authentication, revocation propagation, and kill-session capability** must be explicitly tested.

## 6. Internal Assets: A Private IP Does Not Make a Resource Inherently Trusted

An application at **10.20.10.12** is not restricted solely to “trusted insiders” by virtue of its address. Reachability to it may come from:

- Users behind VPN/ZTNA.
- Pods in the same cluster or workloads in another VPC.
- Hybrid data centers over private interconnect.
- CI jobs using cloud-hosted runners.
- Partners via B2B private connectivity.
- A compromised VM in another subnet.
- A public load balancer forwarding to the backend.
- Operators via a bastion/managed session.

### 6.1. Inventory Needs More Than IP Addresses

A protected resource should be described using:

| Field | Example |
| --- | --- |
| Resource ID | service/finance-portal-prod |
| Owner and data class | Finance, confidential |
| Hostname/service identity | finance.internal.example; svc/finance |
| Network placement | VPC app subnet, private LB |
| Allowed principals | group/finance-readers |
| Allowed operations | reports:read |
| Allowed environment | corporate-managed device, production |
| Authentication | OIDC + MFA / mTLS |
| Enforcement points | ZTNA gateway + app AuthZ |
| Connection ports | HTTPS 443 to gateway; backend 8443 |
| Session TTL/expiry | 30 minutes (example only) |
| Log/alert owner | IAM + SOC |
| Exception/change record | Access request ID, approval date |

**A CIDR block without a defined owner/resource** is insufficient for a resource-centric policy.

## 7. Principals: User, Device, Workload, and Delegated Identity

An internal request may carry multiple identities:

- **Human user**: a person authenticated with an IdP.
- **Device identity**: an enrolled machine with certificate, posture, and risk status.
- **Workload identity**: service account, certificate, or cloud managed identity.
- **Delegated end-user identity**: a token issued downstream to perform on-behalf-of actions.
- **Gateway/proxy identity**: infrastructure forwarding the request, not inherently representing the end user.
- **Partner organization identity**: partner organization, B2B trust, and specific scope.

### 7.1. Do Not Equate Gateway Identity with User Identity

If finance-portal always receives connections from the **ZTNA gateway IP**, the firewall may only see the gateway. The backend must determine **whether the caller is Alice or Bob**, which groups/claims apply, and which resources are permitted via a trusted identity mechanism. Never grant “system-wide admin” to all requests originating from the gateway IP.

### 7.2. Do Not Trust User-Supplied Headers

Headers such as **X-User, X-Email, X-Forwarded-User** can be forged if callers can send HTTP directly to the backend. Trust them only when:

1. The **gateway → app** path is restricted.
2. The gateway strips/overwrites client-supplied headers per configuration.
3. The app verifies the source of the identity assertion using **mTLS or signed tokens** appropriately.
4. The app still enforces **resource-level authorization**.

## 8. MFA and Identity Assurance Levels

**Multi-factor authentication (MFA)** reduces credential compromise risk, though strength depends on the factor method and phishing resistance.

### 8.1. Designing MFA for Internal Access

- Prefer **phishing-resistant authentication** for admins and sensitive data applications where supported by the IdP.
- Use **step-up authentication** when operations are more sensitive than standard viewing sessions.
- Do not share admin accounts; bind users to individual identities with audit logging.
- Define **session freshness** for high privileges, not merely “performed MFA months ago”.
- Maintain secure fallback/break-glass procedures for IdP outages without enabling anonymous access.
- Reduce privileges/revoke access when personnel transfer teams or leave.

### 8.2. MFA Does Not Replace API Permissions

A strongly authenticated user should still only **read reports belonging to their own department** if policy dictates so. MFA increases identity assurance; it **does not automatically grant CRUD privileges or database access**.

### 8.3. Service Accounts Do Not Use Human MFA

An automated workload cannot enter an OTP for every request. Use **workload identity, mTLS, managed credentials, short-lived tokens, and machine-to-machine authorization**, never MFA bypasses or shared human accounts for services.

## 9. Device Posture and Context-Aware Access

User-facing ZTNA commonly pairs **user authentication** with **device compliance/posture**. Posture may include:

- Organizationally managed/enrolled devices.
- OS patch status, disk encryption, and host firewall status.
- Endpoint protection/EDR signals.
- Device certificates bound to the user session.
- Risk levels / anomalous login behavior.
- Jailbreak/root detection or disabled security controls.
- Timestamp indicating telemetry freshness.

### 9.1. Posture Is a Signal, Not Absolute Proof

A “compliant” device can still be compromised mid-session. Signals may lag, miss telemetry, or be tampered with. Therefore, **application-level authorization, operation limits, logging, session TTLs, and appropriate continuous checks** remain essential.

### 9.2. Risk of Using Geo-IP as a Proxy for Trust

Requests coming from an office IP or familiar country **do not prove** that the user or device is trustworthy. Addresses change due to proxies, VPNs, or CGNAT. Location/risk may serve as **an additional factor**, never the sole basis for trust.

### 9.3. Unmanaged Devices

For contractors/BYOD, policies can:

- Allow only **browser-based isolated sessions** or low-sensitivity apps.
- Require strong MFA and restrict file transfers if supported by the product.
- Disallow direct SSH/RDP or access to sensitive data.
- Grant time-bounded access tied to contract terms, sponsor/owner, and audit.

Do not claim browser isolation eliminates all data exfiltration risk; evaluate actual capabilities.

## 10. Sessions and Temporary Privileges: JIT, JEA, and PAM

**Just-in-Time access (JIT)** grants privileges only when needed and for a bounded time. **Just-Enough-Administration (JEA)** limits access strictly to allowed administrative operations. **Privileged Access Management (PAM)** governs privileged credentials, sessions, and approvals under policy.

### 10.1. Sample Access Request

```text
Requester: sre/oncall-17
Resource:  production/orders-db-read-replica
Purpose:   incident INC-EXAMPLE-042
Action:    SELECT/diagnostic queries only
Network:   approved managed session, no public DB port
Duration:  30 minutes, start after approval
Controls:  phishing-resistant MFA, device posture, audit
Result:    permission auto-expires, session reviewed
```

### 10.2. Network Permission Is Not Enough for Admins

Allowing an SRE to reach TCP/5432 on a database while sharing a **superuser password** remains over-privileged. Require a **read-only database role**, per-user session identity, audit logging, and private path access. Likewise, reaching TCP/22 on a node should not mean running arbitrary commands as root.

### 10.3. Emergency Administration

Break-glass access must be designed in advance:

- Dedicated principals with tightly protected credentials.
- Clear activation criteria/owners and comprehensive logging.
- Minimum privileges required to restore critical systems.
- Alerting and post-incident review.
- Never used as a shared everyday administrative account.

## 11. Workload Identity: Least Privilege for Machine-to-Machine Calls

The **orders-api → inventory-api** path requires internal connectivity without human login. Decisions must rely on **workload identity** rather than Pod IP alone.

### 11.1. Identity Layers

- **Kubernetes ServiceAccount** represents workload identity in-cluster, though Kubernetes API permissions differ from application permissions.
- **SPIFFE ID/X.509-SVID** or equivalent binds workloads to certificates issued by a trusted authority.
- **mTLS** enables two proxies/services to verify peer identity at the transport layer.
- **Service-to-service authorization policy** restricts which principals may call which services/routes.
- **OAuth 2.0 client credentials / token exchange** can be used when resource servers require tokens with specific audience/scope claims.

### 11.2. Principal Example

```text
source identity:
  spiffe://corp.example/ns/orders/sa/orders-api
destination identity:
  spiffe://corp.example/ns/inventory/sa/inventory-api

network access:
  orders-api -> inventory-api, TCP 8080

service authorization:
  allow GET /v1/stock/...
  deny payroll API; deny unrelated inventory admin actions
```

The SPIFFE string above uses a **sample trust domain**. A specific mesh may use different identity formats or trust domains; verify the issuer and ServiceAccount/workload mapping.

### 11.3. Expiring Certificates Do Not Automatically Create Least Privilege

When every workload holds a valid certificate from the same CA, a policy allowing **all authenticated services** remains overly broad. Check **expected peer identity**, route/action, and namespace/environment so “having a cert” does not turn into “calling every API”.

## 12. mTLS, TLS, and Application Authorization

### 12.1. Three Distinct Questions

| Layer | Question | Tools |
| --- | --- | --- |
| **Network access** | Is there a connectivity path from source to destination? | Firewall, SG/NSG, NetworkPolicy, PEP |
| **Transport identity** | Is this the right peer service over a secure channel? | TLS/mTLS, CA/SAN, trust domain |
| **Resource authorization** | Is the caller allowed to perform this action on this data? | RBAC/ABAC/ReBAC, OAuth scopes, app rules |

**A successful TCP connection and TLS handshake do not prove the API request is authorized.** An application can return HTTP **403** after transport succeeds; opening more firewall ports will not fix that.

### 12.2. mTLS at Every Hop

When a service mesh or gateway terminates TLS, the backend may receive traffic over another hop. Verify:

- Where does TLS terminate?
- Is the **gateway → app** hop encrypted and authenticated?
- Does the origin/backend allow any bypass paths?
- Is end-user identity propagated to the backend via a verifiable mechanism?
- Does certificate rotation disrupt long-lived connections or sidecars?

Do not treat **TLS at the public ingress** as proof that all east–west hops enforce mTLS.

## 13. Dependency Graph: Translating Business Needs into Network Permissions

A sound least-privilege policy must start from an **application dependency graph**, rather than writing allow rules based on static network diagrams.

### 13.1. Sample Flow

```mermaid
flowchart LR
    Front["private front-end"]
    Orders["orders-api"]
    Inv["inventory-api"]
    Pay["payments-api"]
    DB["inventory-db"]
    DNS["cluster DNS"]
    Logs["telemetry collector"]
    Payroll["payroll-db"]
    Front -->|"HTTPS API"| Orders
    Orders -->|"GET stock 8080"| Inv
    Orders -->|"Charge 8443, narrow AuthZ"| Pay
    Inv -->|"SQL 5432 + DB role"| DB
    Orders -. "DNS lookup" .-> DNS
    Inv -. "OTLP 4317" .-> Logs
    Orders -. "No business dependency" .- Payroll
```

### 13.2. Connection Permission Matrix

| Caller | Destination | Port/protocol | Operation | Required controls |
| --- | --- | --- | --- | --- |
| finance user | finance-portal | HTTPS/443 | Read own reports | IdP/MFA/posture + app AuthZ |
| gateway | finance-portal backend | TLS/8443 | Proxy approved requests | Gateway identity, no direct bypass |
| orders-api | inventory-api | TCP/8080 | GET stock | CNI allow + mTLS principal + AuthZ |
| orders-api | payments-api | TLS/8443 | Create authorized charge | mTLS + OAuth + idempotency |
| inventory-api | inventory-db | TCP/5432 | Scoped SQL queries | DB service credential/role |
| workloads | approved DNS | UDP/TCP 53 | Resolve service names | Resolver/source policy |
| selected workloads | telemetry | TCP/4317 | Emit metrics/traces | Collector identity/token |
| orders-api | payroll-db | Any | None | **Deny** |
| contractor device | production database | Any | None | **Deny** |
| SRE on-call | target admin API | HTTPS/443 | Time-bounded diagnostics | JIT + PAM + audit |

### 13.3. Every Flow Needs an Owner and Justification

Each rule should record **source principal**, **destination resource ID**, **operations/ports**, **business owner**, **ticket/approval**, **expiry/review date**, **enforcement point**, and **evidence test**. If you cannot explain why an allow rule exists, it is a signal for review.

## 14. Default Deny and Microsegmentation

**Default deny** means connections not explicitly approved are denied within the enforcement scope. **Microsegmentation** divides network access into granular groups around workloads/services rather than allowing arbitrary host communication across an entire subnet.

### 14.1. Three Types of Segmentation

1. **Macrosegmentation:** dev vs prod, partner vs internal, office vs data center, VPC/VNet.
2. **L3/L4 Microsegmentation:** specific workload → specific service, port/protocol.
3. **Identity-/application-aware segmentation:** authenticated principal → API/resource/action.

Good architectures typically combine **all three**, rather than trying to turn a security-group CIDR into a data-level authorization system.

### 14.2. Stateful vs. Stateless Policies

A **stateful** firewall allows return traffic belonging to an already-permitted connection. A **stateless** network ACL requires explicit rules for both return traffic and ephemeral ports according to topology. Do not open all inbound/outbound traffic simply because requests time out; analyze **flow direction, conntrack, NAT, and return paths**.

### 14.3. Default Deny Must Not Break Essential Dependencies

An overly restrictive policy can break DNS, certificate issuance/rotation, identity providers, logging, time synchronization, health checks, or backups. Maintain a **dedicated control-plane dependency inventory** and test before deploying to production.

## 15. Application-Specific ZTNA vs. Network-Level VPN

### 15.1. Traditional VPN

A VPN establishes a private encrypted tunnel or trusted connection per configuration. After authentication, clients may receive routes to one or more subnets depending on split-tunnel/full-tunnel settings and firewall rules.

### 15.2. Application-Specific ZTNA

ZTNA targets **specific resources**: finance-portal, wiki, or admin endpoints. The PEP allows the connection/application session only when identity, posture, and entitlement align, rather than routing to an entire CIDR.

### 15.3. Do Not Dismiss the Role of VPNs

VPNs can remain appropriate for **private routing, site-to-site links, legacy protocols, or backend connectivity**, and can be paired with MFA, segmentation, and per-resource controls. Zero Trust does not mandate eliminating every VPN; what must be avoided is treating a **VPN session as default permission to reach every host**.

### 15.4. Contrasting Scenarios

```text
Legacy broad network access:
  Alice --VPN--> route 10.40.0.0/16
  Firewall permits many internal hosts/ports

Least-privilege application access:
  Alice --IdP/MFA/device posture--> finance-portal
  Entitlement: reports:read, department=finance
  Other internal hosts: not reachable through that access path
```

In practice, a device might still sit on an office LAN or have alternate routes to resources; always **verify bypass paths** rather than looking only at the ZTNA console.

## 16. Policy-Based Access: RBAC, ABAC, and ReBAC

**RBAC** evaluates roles/groups, **ABAC** evaluates subject/resource/context attributes, and **ReBAC** evaluates relationships (such as owner/member) to reach access decisions.

### 16.1. When to Use Which Model?

| Model | Best Suited For | Limitations |
| --- | --- | --- |
| **RBAC** | Stable permissions tied to job roles/teams | Role explosion, overly broad groups |
| **ABAC** | Contextual attributes like department, environment, risk, device | Attribute freshness, harder policy debugging |
| **ReBAC** | Users belonging to teams/projects/tenants and ownership links | Relationship graphs can get complex; consistency needs |
| **JIT/PAM** | High-privilege, short-lived, approval-gated access | Requires emergency procedures and revocation handling |
| **Network ACL** | IP/subnet/port boundaries | Unaware of user/tenant/resource actions |

Decouple **entitlement decisions** from transport connectivity: ZTNA lets Alice open finance-portal, while the application still checks **whether report X belongs to an authorized department**.

### 16.2. Avoid Granting Access via an “All Employees” Group for Convenience

If every employee can access an administrative dashboard because everyone belongs to the employee group, the trust perimeter has simply been recreated at the identity layer. Scope groups/claims by **role and resource**.

## 17. Vendor-Neutral Policy Template

This is an **intent-describing pseudo-policy**, not a directly executable configuration:

```yaml
policy_id: ZTNA-FINANCE-REPORT-READ
version: 1
effect: allow

subject:
  type: human
  group: finance-report-readers
  require_phishing_resistant_mfa: true
  require_managed_device: true
  max_posture_age_minutes: 15

resource:
  id: service/finance-portal-prod
  hostname: finance.internal.example
  allowed_actions:
    - reports:read
  data_scope:
    department: finance

connection:
  frontend_protocol: https
  frontend_port: 443
  require_verified_tls: true
  allowed_through:
    - finance-ztna-gateway
  prohibit_direct_backend_bypass: true

session:
  max_duration_minutes: 30
  reauthorize_on_material_context_change: true
  terminate_on_confirmed_revocation: true

audit:
  record_principal_resource_action_and_decision: true
  correlate_session_id_and_policy_version: true
  redact_credentials_and_sensitive_report_content: true

exceptions:
  owner: finance-security
  require_approval: true
  require_expiry: true
```

### 17.1. What Cannot Be Inferred from a Pseudo-Policy

- Whether the PEP enforces **max_posture_age_minutes** accurately depends on the vendor.
- **Application-level reports:read** requires corresponding enforcement; a pure TCP network proxy cannot inspect report semantics.
- **Terminate-on-revocation** must be verified against actual session/protocol behavior and transport paths.
- Department data scope must be enforced by the app/database, never trusted from client-asserted headers.

## 18. Kubernetes NetworkPolicy: L3/L4 Least Privilege

Standard Kubernetes NetworkPolicy allows declaring **ingress/egress** rules by Pod/Namespace selectors, ports, and IP blocks according to CNI capabilities. It is useful for limiting **east–west network reachability**, though it **does not authenticate users or authorize API calls**.

### 18.1. Default Deny for the Entire orders Namespace

```yaml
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
```

This policy selects all Pods in the `orders` namespace and isolates both directions **if the CNI enforces NetworkPolicy**. It will break DNS and dependencies until allow rules are added.

### 18.2. Allow inventory-api to Receive Requests Only from orders-api

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-to-inventory
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: inventory-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

**A single peer item** containing both `namespaceSelector` **and** `podSelector` forms an **AND** condition. Putting them in **two separate peer items** creates **OR** logic, which can open access wider than intended.

### 18.3. Allow Only orders-api to Send Requests to inventory-api

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-egress-to-inventory
  namespace: orders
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
              kubernetes.io/metadata.name: inventory
          podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 8080
```

A flow is permitted when **source egress and destination ingress** both allow it under current isolation states. **NetworkPolicy rules are additive**, with no priority or explicit deny in core policy; another allow-all policy can negate a narrow policy.

### 18.4. Limitations That Must Not Be Overlooked

- Separate namespaces **do not automatically** create network isolation.
- A CNI without NetworkPolicy support → the YAML exists, yet traffic still passes.
- Core policy **lacks FQDN/HTTP route selectors**; extended capabilities are vendor-specific.
- **hostNetwork, NodePort, cloud LBs, secondary interfaces, and node-originated traffic** follow different enforcement paths.
- **DNS/CoreDNS/NodeLocal** and control-plane dependencies need accurate allow rules.
- Labels must be protected with RBAC/admission control; a label **is not a cryptographic identity**.
- Test **both IPv4 and IPv6**, Service IPs/Pod IPs, NAT, and out-of-mesh paths.

## 19. Service Mesh mTLS and Identity-Based Authorization

L3/L4 NetworkPolicy can permit orders Pods to reach inventory Pods. **mTLS** adds peer authentication, while a **service mesh AuthorizationPolicy** (where supported) can restrict methods/paths.

### 19.1. Istio PeerAuthentication STRICT Example

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: require-mtls
  namespace: inventory
spec:
  mtls:
    mode: STRICT
```

This example follows Istio CRD syntax; verify **API version, data plane mode (sidecar/ambient), selectors, and enforcement points**. Strict mTLS does not replace backend resource authorization.

### 19.2. Example Restricting the Exact Workload Identity to Specific Routes

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-read-stock
  namespace: inventory
spec:
  selector:
    matchLabels:
      app: inventory-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            methods: ["GET"]
            paths: ["/v1/stock/*"]
            ports: ["8080"]
```

**Important deployment considerations:**

1. **cluster.local** is only a sample trust domain and not universal across meshes.
2. L7 method/path matching requires **proxies/waypoints capable of HTTP authorization**, not available by default in L4-only modes.
3. Other policies may alter the resulting allow/deny set; verify **evaluation order and exact product semantics**.
4. If requests reach the backend directly outside the mesh or via alternate Pod paths, policy can be bypassed.
5. The app must still verify **tenant/SKU/resource-level authorization**.
6. Identities must be issued/rotated via a trusted authority; never treat labels alone as proof.

## 20. Cloud VPC/VNet: Security Groups, NSGs, and Private Endpoints

In cloud environments, internal apps may reside in dedicated subnets/VPCs/VNets yet remain interconnected through peering, transit hubs, or private interconnects. Evaluate both **intra-VPC** and **cross-network** paths.

### 20.1. Intent-Based Firewall Matrix

```text
SOURCE                       DESTINATION               ALLOW
finance-ztna-gateway         finance-portal:8443       YES
finance-portal workload      finance-db:5432           YES
orders-api workload          inventory-api:8080        YES
orders-api workload          payroll-db:any            NO
contractor-subnet            production-db:any         NO
internet-any                 internal-db:any           NO
approved-admin-session       bastion-admin:443         JIT ONLY
```

**Translate the matrix into provider-specific policies**:

- AWS: security groups, VPC routing, NACLs, VPC endpoints, IAM, network firewall depending on use case.
- Azure: NSGs, Azure Firewall, VNet routes/peering, private endpoints, identity access.
- Google Cloud: VPC firewall policies, routes, Cloud NAT/Private Service Connect, and IAM per deployment.

Source identity/SG references, statefulness, rule priority, private endpoint permissions, and FQDN filtering **vary across providers**. Never copy one cloud's rule semantics blindly onto another.

### 20.2. Private IP Is Not Data Authorization

A private endpoint to object storage or a database only creates a **private network path**. The service still requires **IAM/resource policies, TLS/hostname validation, and least-privilege application roles**.

## 21. On-Premises, Hybrid, and Partners

ZTNA is not limited to cloud environments. On-prem environments may include VLANs/VRFs, campus NAC, inter-zone firewalls, remote desktop gateways, and Active Directory or federated IdPs.

### 21.1. The Flat Internal Network Problem

A laptop connected to an employee VLAN with TCP reachability to finance servers, domain controllers, backups, or hypervisor management creates an easy path for **lateral movement** once compromised.

### 21.2. Appropriate Hybrid Architecture

- Separate **employee, admin, app, database, domain services, and backup management** zones.
- Apply ZTNA/PAM for specific administrative and application access.
- Treat VPN/private interconnects purely as a **transport path**, not as inherently trusted.
- Enforce default-deny firewalls between zones with documented policy owners and logs.
- Authenticate machine/service identities via PKI/mTLS where feasible.
- Restrict domain/service account privileges and avoid broad credential reuse.
- Restrict partners to **approved services only**, never the entire internal address space.

### 21.3. DNS and Domain Controllers Are Sensitive Dependencies

Blocking required DNS/Kerberos/LDAP or identity protocols can break authentication. Conversely, opening **all domain controller ports from every host** creates a wide attack surface. Build a **dependency matrix specifying exact sources/destinations/ports per active system**, rather than using this as an excuse to abandon segmentation.

## 22. DNS, Service Discovery, and FQDN-Based Access

Users commonly call **finance.internal.example** while services call **inventory-api.inventory.svc.cluster.local**. DNS resolves targets; it does not make principal-based access decisions.

### 22.1. Issues That Must Be Checked

- **A/AAAA** records may return IPv4 or IPv6 addresses, each potentially following different routes.
- Split-horizon DNS/private zones return different results depending on the network.
- A hostname may change IPs due to load balancing/CDN behavior.
- **DNS rebinding/redirects** can pose risks to apps accepting user-supplied URLs.
- A proxy may **perform DNS resolution itself**, separate from the source workload.
- TLS hostname verification must match service identity, not merely an IP allowlist.

### 22.2. IP Allowlists Differ from FQDN Policies

A firewall rule allowing **10.20.0.0/16** cannot distinguish finance-portal from any other host in that subnet. An FQDN-based rule, when supported by the product, can help, provided you verify **DNS caching, IP reuse, direct-IP bypasses, IPv6, and TLS identity**.

### 22.3. DNS Egress Must Still Be Minimized

Workloads should only reach **approved resolvers** over UDP/TCP 53 or organizationally sanctioned DNS mechanisms, rather than arbitrary Internet DNS servers that bypass policy. If using DoH/DoT or node-local caches, inventory their endpoints, ports, and telemetry separately.

## 23. Privileged Management: SSH, RDP, Kubelet, Databases, and Control Plane

Administrative ports typically carry higher privileges than business APIs.

| Resource | Common Mistake | Least-Privilege Design |
| --- | --- | --- |
| **SSH/RDP** | VPN grants SSH/RDP to all servers | Managed session/Bastion, JIT source, MFA, per-user credentials |
| **Kubernetes API** | Shared cluster-admin kubeconfig | OIDC/RBAC scoped to namespace/verbs, audit, session expiry |
| **Kubelet/etcd** | Opening 10250/2379 from all worker/internal CIDRs | Only designated control-plane/collectors, mTLS, host firewall |
| **Cloud IAM control plane** | Developers can modify SGs, routes, public IPs account-wide | Least-privilege IAM, review, policy-as-code |
| **Database** | Shared superuser password | Individual DB identities, read/write roles, connection policy, audit |
| **Backup/hypervisor** | Trusted because it sits in the management VLAN | Dedicated admin identity, segmentation, access workflow |
| **CI runners** | Permanent SSH private key to all nodes | Workload identity/JIT credential/namespace scope |

**Network permission and command execution permission are separate layers.** Restricting TCP/22 is necessary, yet it does not replace **OS sudo policies**, session recording, or approval workflows.

## 24. Privilege Management for CI/CD and Machine Identities

Automation runs continuously without human interaction per request. Long-lived tokens/keys or over-privileged service accounts make prime targets for attackers.

### 24.1. Workflow-Scoped Permissions

- Pipeline A can only deploy **orders** to staging.
- Pipeline B can deploy **payments production** only after explicit approval.
- Build jobs can read the artifact registry but cannot modify firewall routes.
- Schedulers can access only the databases/APIs needed for their specific job.
- Monitoring agents can only read metrics and cannot exec into containers.

### 24.2. Credential Lifecycle

- Prefer **federated workload identities / short-lived credentials** over static secrets where supported.
- Restrict audience/issuer, role, namespace, repository/ref, and token lifetime by design.
- Rotate keys/certificates and revoke them when pipelines are deleted or services retired.
- Separate build-time and runtime privileges.
- Never store secrets in container images, Git logs, or public environment dumps.

### 24.3. User Devices and Runners Do Not Share the Same Policy

A CI runner authenticated via workload identity **does not use human MFA**; it needs provenance/attestation and machine-to-machine scoping. Conversely, human admins must not log in using pipeline service accounts.

## 25. Permission Revocation and Session Boundaries

A least-privilege design must answer **when access expires** and **what happens to open connections**.

### 25.1. Revocation Triggers

- An employee leaves or changes teams.
- A device is lost or EDR alerts on compromise.
- A contractor reaches contract end.
- A JIT approval expires.
- A ServiceAccount/Pod/CI job is deleted or a credential leaks.
- A resource changes owner or data classification.
- Threat intelligence flags a high-risk session.

### 25.2. Different Time Layers

| Layer | What Must Be Controlled |
| --- | --- |
| **IdP token/session** | Expiry, refresh, revocation, logout |
| **PEP authorization cache** | TTL, invalidation, policy version |
| **Transport session** | Is re-auth/connection termination supported? |
| **mTLS certificate** | Validity, trust bundle, rotation, and revocation model |
| **Application session** | Cookie/session lifetime, AuthZ recheck |
| **Database connection pool** | Do user/service roles update while connections remain open? |
| **JIT entitlement** | Approval window, automatic expiry, and cleanup |

**Do not assume deleting a RoleBinding or removing a group immediately drops every active TCP session.** Understand whether your proxy/PEP evaluates policy at session open, per request, periodically, or via events.

### 25.3. Designing Revocation Verification

1. Allow a valid user into the resource.
2. Revoke the entitlement in a lab environment.
3. Observe that **new sessions** are denied.
4. Observe how **existing sessions** behave.
5. Measure actual propagation latency against security SLOs.
6. Verify logs accurately state the policy version/decision.
7. Confirm no alternate paths remain via VPN/direct IP or unintentionally valid tokens.

## 26. Access Reviews, Stale Permissions, and Exceptions

Least privilege cannot be a “configure once” exercise.

### 26.1. Periodic Review Process

- Aggregate **principal → resources → actions → last used → owner → reason**.
- Identify unused roles/groups.
- Review long-standing permissions on admins, break-glass accounts, and service accounts.
- Reconcile permitted connections against observed traffic over an adequate observation window.
- Consult **owners and compliance** before removing rarely used dependencies.
- Revoke expired or unjustified exceptions.
- Check for route/SG/API endpoint drift after deployments.

### 26.2. Do Not Delete a Rule Just Because No Traffic Appeared for One Day

Backup/DR paths or month-end jobs may run infrequently. Removing rules without checking can cause outages at critical moments. Identify **business owners, dependency SLOs, and drill schedules** before revoking.

### 26.3. Time-Bounded Exceptions

Any exception such as “SRE needs full-subnet access to debug” must have:

- Ticket/approval and specific principal.
- Explicit resource/port/actions.
- Start time and **expiry**.
- Risk acceptance, compensating controls, session recording.
- A plan to replace it with narrow rules and auto-revoke.
- Audit verification that the exception was cleaned up.

## 27. Identity and Resource Policies Must Not Cross Trust Boundaries Unchecked

A request may traverse multiple trust domains or tenants. For example, inventory-api may call storage, yet it must not forward an **end-user token** to a partner API merely because it sits on the network path.

### 27.1. Audience and Delegation

- A token issued for **service A** must not be accepted by **service B**.
- Workload (service account) permissions differ from user-delegated permissions.
- Any **on-behalf-of/token exchange** flow requires proper issuer/audience/scope validation and destination app AuthZ.
- A service mesh proxy identity does not prove end-user authorization.
- A valid mTLS certificate from the same trust CA does not grant unrestricted data access.

### 27.2. Cross-Tenant Protection

Multi-tenant services must validate **tenant IDs from trusted sources** and bind them to resource lookups. Namespace-level network segmentation is only one layer; the same backend may serve multiple tenants, requiring **row-/object-level authorization**.

### 27.3. Lateral Movement Through an Allowed Service

Suppose orders-api is allowed to call inventory-api. An attacker compromising orders-api may abuse an **allowed inventory endpoint** to query excessive data. Therefore, apps must enforce **scopes, request validation, rate limits, and anomaly detection**, rather than assuming mesh-allowed traffic is completely safe.

## 28. Egress and Data Exfiltration: Least Privilege Is Not Only East–West

An internal workload can still transmit data to SaaS/Internet endpoints via NAT or proxies. Blocking lateral movement alone still leaves **exfiltration** possible.

### 28.1. Required Controls

- Allow workloads to reach only approved **external destinations**.
- Use an **egress gateway, forward proxy, or network firewall** when domain/URL-aware policies are needed.
- Control **DNS/DoH/DoT**, direct IPs, IPv6, and alternate paths according to topology.
- Use **private endpoints** for supported cloud services.
- Bind API credentials to specific **audiences and workload identities**.
- Observe **destinations, data volume, process/workload, policy verdicts, and app traces**.
- Maintain anomalous outbound alerts and a response runbook.

### 28.2. NAT Is Not Authorization

A NAT gateway lets private hosts reach the Internet behind an egress IP. It does not check users, data classification, URLs, or entitlements. A **shared public IP allowlist** at a partner also cannot distinguish which internal service sits behind the NAT.

### 28.3. SSRF and Metadata Services

A backend vulnerable to **Server-Side Request Forgery** can be tricked into calling internal admin APIs, link-local metadata endpoints, or external callbacks. Network restrictions, application URL validation, cloud metadata hardening, and least-privilege IAM must work together. Never assume metadata traffic traverses a ZTNA PEP or Internet NAT.

## 29. Hosts, Privileged Workloads, and Bypass Paths

A design that looks solid at the gateway may **fail to enforce along alternate paths**:

- LAN hosts connecting via **direct IP** to the backend, bypassing ZTNA.
- A Pod configured with **hostNetwork: true** or an alternate NodePort/LoadBalancer.
- A VM with a **secondary network interface** or VPC peering route.
- CNI policy enforced only on one interface while SR-IOV/another VLAN lacks enforcement.
- Backend trusting **X-Forwarded-User** from any source.
- Service mesh running in **PERMISSIVE** mode or unmanaged workloads retaining plaintext paths.
- IPv4 blocked while IPv6 **::/0** remains open.
- Partner/VPN tunnels reaching subnets broader than the published application.
- Dev/staging clusters connected to production through a transit hub.

### 29.1. Do Not Verify Through the Product UI Alone

Test **actual source → actual destination → packet path → enforcement point → application decision**. Seeing a policy in a dashboard does not prove the data plane lacks bypasses.

### 29.2. Kernel/Node Boundaries

Pod-to-Pod NetworkPolicy does not inherently protect the host kernel or node credentials. A compromised **privileged container** can bypass policy isolation. Pair policies with **runtime hardening, Pod Security, RBAC, host firewalls, cloud SGs, and node isolation**.

## 30. High Availability and PEP/PDP Unavailability Risks

If all internal connections depend on a single broker/PDP, the system faces availability risks. Design so that **incidents do not force operators to loosen permissions**.

### 30.1. Failure Scenarios

- **IdP outage:** new users cannot authenticate.
- **PDP timeout:** PEP cannot receive fresh decisions.
- **PEP failure:** paths to apps break, or bypass occurs if misconfigured.
- **Certificate issuer outage:** credential rotation fails upon cert expiry.
- **WAN failure:** branch offices cannot reach the central policy service.
- **Bad policy deployment:** all resources are denied or wrongly granted.

### 30.2. Fail Closed, Fail Open, and Cached Authorization

**Fail closed** is generally appropriate when access cannot be proven, especially for sensitive data. However, systems with strict availability needs may use **short-TTL cached allow decisions under explicit risk and scope constraints**, with re-evaluation once connectivity recovers.

Never silently fall back to “subnet-wide fail-open”. Every availability exception must be **threat-modeled, assigned an owner, time-bounded, paired with compensating controls, and tested**.

### 30.3. Capacity Planning

Measure:

- IdP/PDP decision latency p95/p99.
- Connection setup, TLS handshake, and proxy throughput.
- Session concurrency and active connections/streams.
- Certificate renewal rate and trust bundle propagation.
- Cache hit rate and policy update propagation lag.
- PEP node/zone health and failover behavior.
- Genuine policy denials versus connection/identity service errors.

## 31. Observability and Access Decision Evidence

A policy is easily misunderstood if logs only show “connection timed out”. Separate **network deny**, **TLS failure**, **authentication**, **authorization**, and **application-level refusal**.

### 31.1. Sample Log Fields

| Category | Fields | Purpose |
| --- | --- | --- |
| **Who** | principal ID, group, device/workload ID | Identity evaluated |
| **What** | resource ID, action/route, tenant | Resource and operation |
| **Where** | source/destination IP:port, zone, PEP ID | Connection path |
| **How** | TLS/mTLS identity, authn method, device posture | Trust evidence |
| **Why** | policy ID/version, condition, reason code | Explains allow/deny |
| **When** | timestamp, session start/end, token expiry | Timeline |
| **Outcome** | allow/deny, TCP result, HTTP status | Actual result |
| **Correlation** | request ID, session ID, trace ID | Links events across layers |

### 31.2. Synthetic Sample Event

```json
{
  "event_time": "2026-11-28T06:30:00Z",
  "event_type": "ztna_access_decision",
  "principal": "user/alice",
  "device_id": "managed-device-demo-01",
  "resource_id": "service/finance-portal-prod",
  "action": "reports:read",
  "session_id": "session-demo-01",
  "identity_assurance": "mfa_verified",
  "device_posture": "compliant",
  "policy_id": "ZTNA-FINANCE-REPORT-READ",
  "policy_version": 1,
  "decision": "allow",
  "pep_id": "finance-gateway-a",
  "application_authorization": "verified_separately",
  "raw_credential_logged": false,
  "report_contents_logged": false
}
```

This is **not a default log format of any specific ZTNA vendor**. Fields such as posture/mfa should only be recorded as “verified” when the system holds **corresponding evidence**, never inferred from source IP.

### 31.3. Log Privacy and Security

- Never log access tokens, private keys, passwords, or full report contents.
- Restrict log access because identities, hostnames, and source IPs can be sensitive.
- Enforce retention, integrity protection, clock synchronization, and audit trails.
- Correlate **PEP logs + IdP + device posture + cloud flow logs + app/AuthZ logs**.
- Avoid putting high-cardinality user IDs or request IDs into every metric label.

## 32. Threat Modeling: Where Does Least Privilege Fail?

| Threat | Exploitation Path | Required Controls |
| --- | --- | --- |
| **Compromised VPN user credential** | Accesses multiple subnets behind VPN | MFA, per-app ZTNA, network segmentation |
| **Device compromised post-login** | Reuses valid session and privileges | Posture/risk recheck, bounded sessions, anomaly detection |
| **Over-broad IdP group** | “All employees” can reach finance | Entitlement review, resource-based policy |
| **Shared admin identity** | Cannot distinguish individual operators | Per-user identity, JIT/PAM, audit |
| **ZTNA origin bypass** | Direct private IP/NodePort to app | Firewall/NetworkPolicy, trusted proxy identity |
| **Header spoofing** | Spoofing X-User over direct path | Signed assertion, trusted gateway, backend verification |
| **Leaked CI token** | Deploys or alters broad policies | Workload federation, scoped IAM, token TTL |
| **Leaked service certificate** | Impersonates workload | Identity issuance security, rotation, narrow AuthZ |
| **mTLS allow-all** | Any peer with a cert can call all services | Principal-specific AuthorizationPolicy |
| **Kubernetes label spoofing** | Pod sets app=trusted itself | RBAC/admission control, workload identity |
| **IPv6 bypass** | Direct ::/0 evades IPv4 firewall | Dual-stack parity, route/firewall tests |
| **SSRF to metadata** | Obtains temporary credentials | Metadata hardening, app SSRF controls, IAM |
| **PDP/PEP fail open** | Direct access allowed during outage | Bounded failure policy, HA, testing |
| **Unrevoked session** | Privileges persist over old connection | Short TTL, re-evaluation, kill-session |
| **Policy drift** | Routes/SGs changed outside IaC | Audit, detection, reconciliation |
| **Excessive DB role** | Allowed connection accesses unauthorized data | DB roles, row-level/app AuthZ, logging |
| **DNS spoof/rebinding** | Hostname resolves to unauthorized endpoint | Resolver controls, TLS identity, allowlist enforcement |
| **Cross-tenant leak** | Shared backend serves multi-tenant data | Object/row-level authorization |
| **Non-expiring JIT exception** | Temporary access becomes permanent | Expiry/cleanup/review |
| **Insufficient logging** | Cannot explain why connection succeeded | PEP decision + app/flow evidence |

### 32.1. Critical Security Assumption

Zero Trust does not promise **absolute prevention** of every action by an attacker who has already compromised an application. It reduces lateral movement paths and forces subsequent requests to undergo checks at the **destination service, identity, and resource**.

## 33. Layer-by-Layer Troubleshooting of Denied Connections

```mermaid
flowchart TD
    Start["User/workload cannot reach app"]
    D{"DNS/Service discovery\nreturns right endpoint?"}
    R{"Route/Firewall/PEP\nallows path setup?"}
    T{"TLS/mTLS peer\nverification succeeds?"}
    I{"Authentication, token,\nposture valid?"}
    A{"Policy entitlement +\nresource AuthZ allow?"}
    H["Health/Dependency/App status"]
    X["Check DNS, AAAA,\nprivate zone/service endpoint"]
    Y["Inspect SG/NP/PEP verdict,\nVPN, NAT, IPv6"]
    Z["Check CA/SAN,\ncert rotation and trust"]
    P["Check MFA/IdP,\ndevice posture, issuer/audience"]
    Q["Check policy ID,\ngroup, JIT expiry, app AuthZ"]
    V["Correlate request ID\nand positive/negative tests"]
    Start --> D
    D -- No --> X --> V
    D -- Yes --> R
    R -- No --> Y --> V
    R -- Yes --> T
    T -- No --> Z --> V
    T -- Yes --> I
    I -- No --> P --> V
    I -- Yes --> A
    A -- No --> Q --> V
    A -- Yes --> H --> V
```

### 33.1. Do Not Diagnose Every 403 as a Firewall Block

- **Timeout:** could be routing, firewall drop, PEP, wrong DNS, or unavailable backend.
- **Connection refused:** no listener or an intermediate layer returning reset/reject.
- **TLS unknown_ca/hostname mismatch:** trust configuration failure, not a reason to disable TLS.
- **401:** missing credentials or invalid/expired token.
- **403:** principal lacks ZTNA/API permission or an application rule rejected the request.
- **429:** quota/rate limit.
- **502/503/504:** gateway/dependency failures; do not assume access was blocked by policy.
- **Device posture failed:** check which signal failed and follow the remediation flow.
- **Existing session works after revoke:** verify TTL/caching/PEP session semantics.

### 33.2. Evidence Must Come from the Real Data Path

Do not conclude based solely on a policy YAML or a “compliant” badge. Verify **actual source and destination**, trusted-issuer identity verification, PEP enforcement, application responses, and alternate paths.

## 34. Read-Only Observation Commands in Authorized Environments

These commands are intended for **authorized administrative/cluster environments** without modifying policies, scanning broadly, or accessing out-of-scope assets.

### 34.1. Linux Network Inspection on Authorized Hosts/Workloads

```bash
# IPv4/IPv6 addresses and OS-configured routes
ip -br addr
ip -4 route show
ip -6 route show

# Route chosen by OS for a sample destination
ip -4 route get 203.0.113.10

# Inspect listeners and TCP sessions
ss -lnt
ss -tn
```

**Note:** A cloud guest OS may only show a route to the virtual router; effective routes toward ZTNA PEPs, firewalls, NAT, or private endpoints must be inspected in the corresponding **cloud/network control plane**.

### 34.2. Kubernetes/RBAC/NetworkPolicy Inspection

```bash
# Inspect declared network policies
kubectl get networkpolicy --all-namespaces
kubectl -n inventory get networkpolicy allow-orders-to-inventory -o yaml

# Check labels, Services, and endpoints
kubectl get namespaces --show-labels
kubectl -n orders get pods -o wide --show-labels
kubectl -n inventory get services -o wide
kubectl -n inventory get endpointslices

# Check permissions of the current Kubernetes principal
kubectl auth can-i get pods -n orders
kubectl auth can-i create pods/exec -n orders
kubectl auth can-i get nodes/proxy
```

**kubectl auth can-i** checks Kubernetes authorization, not whether a user can call a business API. The existence of a NetworkPolicy API object likewise does not prove the CNI enforces it in the data plane; test actual packets/flows.

### 34.3. Inspecting TLS and Authorized HTTP Endpoints

```bash
# Sample domain; call only approved endpoints.
curl -I -v https://finance.internal.example/

# Inspect server cert/SNI; add CAfile matching private PKI.
openssl s_client \
  -connect finance.internal.example:443 \
  -servername finance.internal.example \
  -verify_hostname finance.internal.example \
  -verify_return_error
```

**curl -I** sends HEAD, so HTTP 405 may simply mean the app does not support HEAD. Never use **curl -k** or disable certificate verification to prove a secure design. A valid TLS handshake **does not prove AuthZ** allows the operation.

### 34.4. Correlating PEP/ZTNA Logs

Fields to inspect from authorized management systems:

- Principal and device/workload identity.
- Resource and matched policy rule.
- Allow/deny decision and which posture/MFA conditions passed or failed.
- Session age, token expiry, revocation propagation.
- Target backend, DNS resolution, IPv4/IPv6, and route path.
- HTTP error/trace ID and application authorization result.

Never write log files containing raw tokens or client private keys “for debugging convenience”.

## 35. Scenario A — VPN Allows Overly Broad Lateral Movement

**Context:** Employees need finance-portal, yet after connecting to the VPN they receive routes to all of **10.40.0.0/16**; firewalls permit multiple management and database ports.

**Risk:** If a laptop is compromised, attackers can scan or reach unrelated hosts. VPN MFA alone does not prevent post-authentication impact.

**Redesign:** Protect finance-portal with **per-application ZTNA**, restrict the backend to accept traffic only from the gateway, and isolate admin/database zones with firewalls and IAM. Retain VPN solely for legacy flows that cannot migrate immediately.

**Verification:** Alice can reach finance-portal, while from the same endpoint she **cannot** directly reach payroll-db, node management, or unapproved services.

## 36. Scenario B — Compromised Pod Cannot Call Payroll

**Context:** An RCE vulnerability in orders-api lets an attacker issue requests from the Pod, though the Pod's business dependencies are solely inventory-api and payments-api.

**Risk on a flat network:** The Pod could reach payroll-db or internal credential services.

**Defense:** Kubernetes NetworkPolicy **default deny + explicit allow** solely for dependencies; specific mTLS identities at inventory/payments; API AuthZ and egress firewalls. Restrict ServiceAccount/Kubernetes API permissions.

**Verification:** Legitimate Pods succeed on GET stock; connections to payroll-db and out-of-scope metadata endpoints are denied by policy and logged in telemetry. Do not run live exploits during testing.

## 37. Scenario C — Authenticated Device Transitions to Risky Posture

**Context:** An employee signs into finance-portal from a managed laptop. Later, EDR reports the device is noncompliant.

**Risk:** The existing session continues if the PEP evaluates posture only at login.

**Design:** Posture/risk events trigger **re-evaluation**, bounded session TTLs, step-up for high privileges, and session termination where supported.

**Verification:** New sessions are denied after the policy update; existing sessions behave according to the **published revocation SLO**, without promising instant termination if unsupported by the product.

## 38. Scenario D — Gateway Authenticates Properly, Backend Has Bypass

**Context:** The gateway injects an identity header and enforces MFA, yet the backend has a private IP reachable by all VPN clients. The backend trusts **X-User** without verifying its source.

**Risk:** Callers using the direct IP can spoof admin headers.

**Remediation:** Host/cloud firewalls permit only the trusted gateway; the backend verifies **signed assertions/mTLS**, strips or ignores untrusted headers, and enforces resource AuthZ.

**Verification:** Requests via the gateway succeed; direct backend requests from unauthorized sources are blocked even with forged identity headers.

## 39. Scenario E — Over-Privileged CI Pipeline

**Context:** A runner deploys a small service yet holds a static `cluster-admin` token and has routes to many production endpoints.

**Risk:** A compromised repository or runner could modify network policies, read Secrets, or deploy malicious workloads.

**Remediation:** Use CI workload federation/short-lived tokens; narrow namespace/verb RBAC; restrict runtime network access; enforce production deployment approvals; maintain logging and token revocation.

**Verification:** The runner deploys only its approved resources, while **creating ClusterRoleBindings, modifying firewalls, and reading unrelated Secrets** are all denied.

## 40. Scenario F — JIT Grant Expires While Admin Session Remains Open

**Context:** An SRE receives 30-minute database access. After expiration, the entitlement is revoked, yet an existing DB session stays open.

**Root cause:** The PEP evaluates only at connection setup, the DB session retains credentials/roles, or the connection pool lacks active termination handling.

**Remediation:** Define **revocation semantics** and align JIT privileges, session lifetimes, database identities, and active-session termination where needed; do not assume removing an IdP role drops TCP immediately.

**Verification:** New connections are denied and existing sessions are handled per runbook/security SLO.

## 41. Scenario G — IPv6 or Secondary Interface Bypass

**Context:** Egress policy blocks IPv4 from the app subnet to internal management, yet the workload has a global IPv6 route **::/0** or a secondary interface bypassing the firewall.

**Risk:** An unmonitored path enables unauthorized resource access.

**Remediation:** Inventory **all interfaces, address families, and route tables**, enforce cloud/host firewalls, verify CNI/PEP coverage on secondary interfaces, and block direct paths.

**Verification:** Run negative tests over both IPv4/IPv6 and every authorized interface under test; policy must not depend solely on `eth0`.

## 42. Scenario H — User Changes Department While Old Group Retains Access

**Context:** An employee transfers out of Finance, yet the finance-portal group membership is not removed or policy caches retain old permissions too long.

**Risk:** Stale access exceeding current job duties.

**Remediation:** Integrate **HR lifecycle/IdP provisioning**, periodic access reviews, group ownership, TTLs, and revocation propagation. The backend continues enforcing `reports:read` and department scope.

**Verification:** Unentitled users cannot open the portal; transferred accounts lose access within the committed SLA with full audit logs.

## 43. Scenario I — PDP Loses Connectivity and Fails Open

**Context:** The policy decision service becomes unavailable, and the gateway is configured to allow all internal traffic to preserve uptime.

**Risk:** The authorization boundary disappears precisely when the system is unstable, permitting lateral movement and complicating investigation.

**Remediation:** Evaluate **fail-closed for sensitive data**, deploy HA PDP/PEP, use bounded-TTL/scoped cached decisions only when approved, enforce policy change safety, and maintain audited break-glass.

**Verification:** Simulate a PDP outage in the lab: no allow-all condition occurs, and valid/invalid connections behave according to defined failure modes.

## 44. Scenario J — Partner Needs One API Yet Receives Whole-Subnet Access

**Context:** A vendor receives a B2B VPN connection to `10.70.0.0/16` despite needing only one reporting API.

**Risk:** If partner credentials or endpoints are compromised, attackers can discover other internal systems.

**Remediation:** Deploy per-resource identity-aware APIs/connectors, partner workload identities/mTLS/OAuth, firewall segmentation, time-bounded approvals, and logging. Restrict data to specific tenants/projects.

**Verification:** The partner can invoke the granted reporting API; management, databases, and other services remain unreachable and unauthorized by API AuthZ.

## 45. Least-Privilege Testing Matrix for Internal Connectivity

| ID | Test in Lab / Authorized Scope | Expected Outcome |
| --- | --- | --- |
| **T01** | User in right group + MFA + compliant device calls finance-portal | Allowed via PEP; app AuthZ still checks |
| **T02** | User outside finance group calls same portal | Denied with logged policy reason |
| **T03** | User completed MFA but device is noncompliant | Denied or step-up per policy |
| **T04** | User in right group without sufficient MFA | Denied or prompted for stronger authentication |
| **T05** | User on office IP without credentials | Not trusted automatically by location |
| **T06** | Contractor on unmanaged device accesses restricted app | Denied or limited session per policy |
| **T07** | Approved user requests report of another tenant | Denied at resource/app AuthZ |
| **T08** | User attempts direct backend access bypassing gateway | Denied by network/backend identity controls |
| **T09** | Caller sends self-asserted X-User header to origin | Cannot impersonate user |
| **T10** | User changes group, opens new session | Updated permissions take effect after propagation |
| **T11** | User changes group with an existing session | Revocation behavior matches TTL/SLO |
| **T12** | Break-glass admin with proper approval | Scoped to exact resource/time/actions |
| **T13** | After JIT window expires, attempt new session | Denied |
| **T14** | DB session remains open after JIT expiry | Detected and handled per runbook |
| **T15** | Login with shared admin identity outside policy | Prevented or alerted |
| **T16** | orders-api calls inventory-api TCP/8080 | Allowed by L3/L4 + mTLS + app AuthZ |
| **T17** | orders-api calls inventory-api on another port | Denied absent another policy |
| **T18** | Pod labeled app=orders-api in wrong namespace | Does not satisfy AND condition |
| **T19** | orders-api calls payroll-db | Denied and accurately attributes source |
| **T20** | inventory-api receives peer with mismatched mTLS identity | Denied at transport/mesh AuthZ |
| **T21** | Workload has valid cert but unauthorized route | Resource-specific deny |
| **T22** | Workload token has wrong audience/issuer | Rejected by resource server |
| **T23** | Service has API permission while network path is blocked | No route bypass despite valid token |
| **T24** | Network permits API call while object-level permission fails | HTTP/AuthZ deny |
| **T25** | CNI does not enforce NetworkPolicy | Preflight/tests catch missing enforcement |
| **T26** | Allow-all NetworkPolicy overlaps narrow policy | Unintended rule union detected |
| **T27** | DNS query to approved resolver | Works when proper policy exists |
| **T28** | DNS via alternate unapproved external resolver | Denied per egress strategy |
| **T29** | Workload calls cloud metadata outside entitlement | Blocked via combined runtime/IAM/app controls |
| **T30** | Direct Internet egress bypassing proxy | Denied by network routing/firewall |
| **T31** | IPv4 route blocked while IPv6 ::/0 exists | No out-of-policy bypass |
| **T32** | Pod with hostNetwork/secondary NIC | Host-level controls/compensating tests pass |
| **T33** | User/VPN routes toward out-of-entitlement subnet | Cannot reach out-of-scope resources |
| **T34** | Partner mTLS authorized for one API | Limited strictly to target resource/tenant/action |
| **T35** | Partner attempts node/database management | Denied |
| **T36** | CI job deploys to authorized namespace/resource | Allowed with narrow machine identity |
| **T37** | CI job attempts ClusterRoleBinding creation or SG edit | Denied by IAM/RBAC |
| **T38** | Policy updated outside IaC/approval | Audit/drift detection flags change |
| **T39** | PEP cannot reach PDP | Does not fail open outside approved exceptions |
| **T40** | Planned lab IdP outage | Failure policy behaves properly; no anonymous fallback |
| **T41** | Workload issuer cert rotation | Valid services continue within SLO; bad peers denied |
| **T42** | App service failover across zones/regions | Does not violate trust/data residency policy |
| **T43** | New policy denies a critical dependency | Canary test catches before wide rollout |
| **T44** | API returns HTTP 403 after network/TLS pass | Not misdiagnosed as a firewall issue |
| **T45** | PEP logs and app/flow logs share trace ID | Decision and outcome correlate cleanly |
| **T46** | Expired exception revoked | Access path removed with supporting evidence |
| **T47** | Unused permission belongs to DR use case | Owner review before removal |
| **T48** | Policy rollback during lab outage | Service recovers without opening subnet-wide all-access |

**Positive tests must prove authorized connections continue working. Negative tests must prove prohibited paths are blocked.** Testing must use only authorized assets and identities; never scan partner networks or attempt real credential theft.

## 46. Runbook for Abnormally Broad Network Access Grants

### Step 1 — Identify and Scope

Collect:

- Principal (user/device/workload) and resource IDs.
- Current permissions, owner, expiry, and ticket.
- Route/PEP/policy version, network scope, and alternate paths.
- Grant/modification timestamp and actor from IdP/cloud audit logs.
- Flow/log evidence showing whether traffic occurred or only latent exposure existed.

### Step 2 — Assess Severity

A firewall opening TCP/22 from **0.0.0.0/0** to admin nodes and a user added to a wiki reader group pose very different risks. Evaluate **data sensitivity, privilege level, reachability, active sessions, and exploitability**, avoiding both false alarms and missed lateral movement.

### Step 3 — Isolate at the Right Risk Point

- Revoke out-of-scope **entitlements/JIT sessions**.
- Restrict routes/firewalls/PEP sources per policy.
- Rotate/revoke suspected exposed credentials.
- Close direct backend bypasses or temporary admin tunnels.
- If an asset is compromised, follow the IR playbook to preserve evidence.
- Avoid cutting the entire system before understanding dependencies/HA unless emergency containment requires it.

### Step 4 — Verify

1. Unauthorized principals **cannot** establish new sessions.
2. Legitimate principals retain access to required services.
3. Existing sessions meet **revocation semantics/SLOs**.
4. IPv4/IPv6, VPN, private routing, app gateways, and secondary paths cannot bypass.
5. TLS/identity and app resource-level authorization remain intact.
6. Telemetry captures sufficient evidence of actor, decision, and flow.

### Step 5 — Prevent Recurrence

Update **policy-as-code**, IAM/role ownership, automated expiry, device posture checks, approval workflows, and tests. Record the decision, exception conditions, and root cause; do not simply close the ticket once the rule is deleted.

## 47. Zero Trust Least-Privilege Implementation Workflow

### 47.1. Phase 1 — Discover and Classify

- Inventory **users, devices, workloads, applications, databases, and management endpoints**.
- Classify data and process criticality.
- Map **east–west traffic**, private access, and hybrid VPN/peering links.
- Collect app/API owners and authentication methods.
- Identify permissions **lacking an owner or justification**.
- Measure baseline p95 latency, auth failures, traffic flows, and availability.

### 47.2. Phase 2 — Select Enforcement Points

- Identity-aware ZTNA PEP for user-to-app flows.
- Network firewalls/SGs/NSGs between segments.
- Kubernetes NetworkPolicy/CNI for Pod traffic.
- Mesh mTLS/AuthorizationPolicy for service-to-service traffic.
- PAM/JIT/managed sessions for administrative tasks.
- Application RBAC/ABAC/tenant checks at the resource level.

A single PEP may not cover **every network interface, hostNetwork Pod, or workload**, so verify coverage explicitly.

### 47.3. Phase 3 — Design Resource-Centric Policies

- Start with **default deny** at selected boundaries.
- Add explicit allows derived from owner-backed dependency graphs.
- Define MFA/posture/identity freshness and session expiration.
- Separate environments, tenants, and administrative actions.
- Write **positive and negative tests** before deployment.
- Establish time-bounded exceptions and clear rollback plans.

### 47.4. Phase 4 — Canary and Verification

- Test in staging using realistic identities.
- Canary on a single application, device group, or namespace.
- Monitor **denied flows, auth failures, latency, and SLOs**.
- Verify control-plane dependencies: DNS, CA, and telemetry.
- Test revocation/expiry, failover, IP families, and alternate routes.
- Expand rollout once both the app owner and security sign off.

### 47.5. Phase 5 — Continuous Improvement

- Conduct periodic access reviews and orphan entitlement cleanup.
- Maintain IaC/policy-as-code, change approvals, and drift detection.
- Manage certificate/token lifecycles and integrate with incident response.
- Update threat models alongside architectural changes.
- Connect IAM, HR, CMDB, or asset inventories.
- Run periodic drills for JIT, break-glass, and IdP/PDP failures.

## 48. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| “VPN connected means trusted” | VPN is a connectivity path, not an entitlement | Per-resource authorization |
| “Private IPs are safe by default” | Internal workloads can still be compromised | Identity + segmentation |
| “Zero Trust means trusting no one ever” | Policies still grant access based on evidence | Verify explicitly, least privilege |
| “ZTNA is a single proxy product” | Involves multiple PDP/PEP/identity functions | Architect around trust boundaries |
| “MFA alone is enough” | Device, session, and resource AuthZ still matter | MFA + posture + entitlement |
| “Compliant devices cannot get malware” | Posture telemetry can lag or miss threats | Risk rechecks and blast-radius reduction |
| “Internal source IP equals identity” | IPs/NAT/CGNAT are shared and reassigned | Cryptographic/workload identity |
| “Every finance user can read all finance data” | Tenant, object, and department scopes remain | Resource-level permissions |
| “Firewall TCP/443 suffices for API AuthZ” | Unaware of HTTP methods, tenants, or resources | App AuthZ and L7 policy |
| “A NetworkPolicy object means traffic is blocked” | The CNI might not enforce it | Dataplane tests |
| “Different namespace means isolated network” | Namespaces do not deny Pod connectivity automatically | Explicit network policy |
| “mTLS lets every workload call every other” | Valid certs do not grant authorization | Principal-specific AuthZ |
| “Policy is only needed at the gateway” | Backends may have direct paths | Lock down origin and bypasses |
| “Client-supplied identity headers are trustworthy” | Can be spoofed directly | Signed assertions/trusted proxies |
| “Removing a group drops TCP sessions instantly” | Sessions, caches, and tokens have independent lifecycles | Test revocation semantics |
| “JIT network access suffices for admins” | DB/OS privileges can still be excessive | JEA + PAM + audit |
| “Shared CI tokens save effort” | Blast radius becomes massive | Federated narrow credentials |
| “Private endpoints grant data authorization” | Endpoints only establish private routing | IAM/resource AuthZ |
| “NAT acts as DLP/firewall” | NAT only translates addresses | Egress controls and logs |
| “Blocking IPv4 cuts off the Internet” | IPv6 and secondary interfaces remain | Dual-stack route tests |
| “If PDP fails, fail open to allow all” | Eliminates security boundaries during instability | HA/fail-closed/bounded cache policies |
| “Zero observed traffic means the rule is unused” | DR and periodic jobs run rarely | Owner review before removal |
| “Every 403 is a routing/PEP issue” | Can stem from app AuthZ | Correlate across layers |
| “Zero Trust bans all VPNs” | VPNs can serve as private transport | Constrain entitlements behind VPN |
| “Having YAML policy achieves least privilege” | Requires coverage, identity, enforcement, and audit | Verify live flows and decisions |
| “Blocking all east–west is best” | Breaks legitimate service dependencies | Default deny + approved allows |
| “A principal with a cert can read the whole DB” | Certs verify identity, not DB roles | App/database least privilege |
| “User compliance is static” | Roles and device risk change continuously | Continuous review/session freshness |
| “ZTNA replaces endpoint security” | Workloads and user devices can still be breached | EDR/host security + least privilege |
| “Strong security needs no observability” | Bypass and drift go unnoticed | Audit/flows/positive-negative tests |

## 49. Least-Privilege Checklist for Internal Connectivity

- [ ] Maintained inventory of users, devices, workloads, and internal resources with owners.
- [ ] Every resource defines business purpose, data classification, and authorized operations.
- [ ] IP addresses, subnets, or VPN presence are never used as the sole trust source.
- [ ] User access is protected by IdP, appropriate MFA, and resource-specific entitlements.
- [ ] Device posture aligns with risk policy, including freshness and revocation handling.
- [ ] Dedicated policies exist for contractors/BYOD and restricted applications.
- [ ] Workloads use machine identities/short-lived credentials rather than shared human accounts.
- [ ] mTLS verifies peer identity and trust domain; issuer/cert rotation is monitored.
- [ ] Network reachability and API/resource authorization are verified independently.
- [ ] PEPs sit on all intended access paths with no direct backend bypasses remaining.
- [ ] ZTNA gateway/proxy identity never substitutes for end-user identity at the backend.
- [ ] Identity headers are stripped/verified; user-supplied headers are never trusted.
- [ ] Dependency graph exists mapping source → destination → port/protocol → operation → owner.
- [ ] Default deny is enforced at appropriate boundaries with explicit need-based allows.
- [ ] Firewalls, SGs/NSGs, and Kubernetes NetworkPolicies avoid overly broad subnet opens.
- [ ] Kubernetes CNI enforces policies; AND/OR selectors and additive rule unions are tested.
- [ ] HostNetwork, NodePort, secondary NICs, and IPv6 do not create bypass paths.
- [ ] DNS/CoreDNS, identity/CA, telemetry, and health dependencies have minimal allow rules.
- [ ] Cloud/hybrid peering, VPN, transit hubs, and private endpoints are inventoried.
- [ ] Private endpoints still enforce IAM/resource policies and TLS validation.
- [ ] Egress controls block unauthorized external and metadata connections.
- [ ] Admin/SSH/RDP/DB sessions use PAM/JIT/JEA and auditing instead of broad standing access.
- [ ] CI/CD jobs use scoped federated credentials with limited production/control-plane rights.
- [ ] Role/group/permission owners are assigned and periodic access reviews run on schedule.
- [ ] Exceptions include approvals, owners, scope, TTL/expiry, and revocation tests.
- [ ] User/device/workload revocation is tested for **both new and existing sessions**.
- [ ] Policy cache and PEP/PDP failure modes are defined with no silent fail-open.
- [ ] IdP/PEP/CA maintain HA, lifecycle tracking, monitoring, and runbooks.
- [ ] Failover does not route traffic into unauthorized tenants, regions, or trust domains.
- [ ] Audit logs record principal, device, resource, action, decision, policy version, and timestamp.
- [ ] Network flow, mesh, and app logs correlate cleanly without leaking raw credentials/sensitive payloads.
- [ ] Alerts exist for off-hours access, admin entitlement drift, posture loss, and service identity anomalies.
- [ ] Positive tests cover legitimate users/workloads and negative tests cover prohibited paths.
- [ ] Tests cover IPv4/IPv6, direct IP, API method/tenant, JIT expiry, and device posture.
- [ ] Rollouts use canaries with app owner, security, and SRE sign-off plus safe non-all-access rollbacks.
- [ ] Threat models and policy-as-code stay updated after service changes.
- [ ] All tests target authorized assets/identities without generating harmful load.

## 50. Summary

**Least privilege for internal connectivity** turns Zero Trust principles into concrete access decisions based on **principal, resource, action, context, and duration**, rather than trusting private IPs, VPN membership, or shared namespaces. Proper access must be constrained across the **network path**, **channel identity**, **application/data permissions**, and **session lifecycle**.

An effective model combines **ZTNA PEP/PDP, MFA/device posture, JIT/PAM, service identity/mTLS, microsegmentation, Kubernetes NetworkPolicy, cloud/on-prem firewalls, IAM, and resource-level authorization** aligned to real operational needs. The system must clearly answer **who received what permission, why, for how long, over which path, and what happens when access is revoked or an enforcement point fails**. Reading policy configs alone is never enough; **positive/negative traffic flows and policy decisions** must be verified on live paths.

Within **SECURITY_NETWORK_SECURITY**, least privilege limits lateral movement and privilege abuse when a component is compromised while keeping valid business flows operational. Success means **approved connections follow intended source–destination paths and permissions; unnecessary paths remain blocked; humans and machines hold no expired privileges; and every allow/deny decision yields clear evidence for investigation, auditing, and continuous improvement**.
