# Trust Boundaries Between Clients, Services, and Network Zones

A system can place its database in a private network, use HTTPS, and enable firewalls, yet still suffer unauthorized access if the API assumes every request coming from the internal network is safe. The flaw lies at the **trust boundary**: the point where data, identity, or control passes from one domain with a certain assurance level to another. Every time a boundary is crossed, the system must verify the appropriate security assumptions.

This lesson belongs to the **Introduction** chapter of **SECURITY_NETWORK_SECURITY**. It provides the foundation for understanding network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networks, and cloud infrastructure; while supporting traffic flow analysis, threat modeling, and secure network architecture design.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **client**, **service**, **network zone**, and **trust boundary**; identify boundaries on a data flow diagram.
2. Explain why an internal IP, a VPN connection, or passing through an API gateway does not automatically make a request trustworthy.
3. Map each boundary-crossing flow to corresponding controls: routing and firewalls, TLS/mTLS, authentication, authorization, input validation, egress control, and monitoring.
4. Read a basic network segmentation policy and test both allowed paths and paths that must be blocked.
5. Spot design flaws such as trusting client-sent headers, leaving direct paths open to backends, or allowing workloads to connect arbitrarily to the data zone.

## 2. Foundational Concepts

**Client** is the party initiating a request: a browser, mobile app, IoT device, CLI, or another service. A client may be a legitimate user yet still send malformed data, run malware-infected software, or act maliciously. Therefore, information controlled by the client must be treated as *untrusted input* until verified.

**Service** is a component providing functionality through an interface: REST API, gRPC, worker, login service, database, or DNS resolver. A service acts as a *server* to its callers and can also act as a *client* when calling other services. Its role shifts depending on the flow.

**Network zone** is a group of resources organized by connectivity requirements and protection level, such as Internet, edge/DMZ, application zone, data zone, and management zone. Zones can be implemented using VLANs, subnets, VPCs/VNets, security groups, firewalls, Kubernetes NetworkPolicies, or equivalent segmentation mechanisms. A zone name only states architectural intent; actual isolation depends on configuration and enforcement.

**Trust boundary** is the dividing line between two scopes that have **different trust assumptions, privileges, or controlling authorities**. It may coincide with a firewall or subnet, yet also exist between two processes on the same machine, two microservices in the same subnet, a browser and a public API, or two tenants sharing one application.

| Concept | Question to Answer | Example |
|---|---|---|
| Zone | Where does the component sit, and where can it connect? | API in a private subnet accepts connections only from the gateway |
| Boundary | When a flow crosses here, what can no longer be assumed? | Identity headers entering the system from the Internet |
| Authentication | Who or which entity is connecting? | Verifying signature and claims of an access token; mTLS verifying a service peer |
| Authorization | Which operation may that subject perform on which resource? | User A cannot view User B's orders |
| Enforcement point | Which component actually blocks invalid requests? | Firewall, API, ingress gateway, or policy engine |

A boundary **does not have to be** a network hop. For example, when a service receives a `tenantId` value from a request, using that value to query tenant data crosses a **data-permission boundary**, even when all processing occurs inside a single process.

### Three Core Principles

- **Do not inherit trust solely from network location.** "Coming from a private IP," "connected to the VPN," or "in the same cluster" describes the connection path, not sufficient proof of identity and access rights.
- **Verify at the right layer.** TLS protects the transport channel; authentication identifies the subject; authorization decides the action; data validation mitigates input risk. One control does not replace the others.
- **Least privilege, default deny.** Each zone and service permits only genuinely necessary flows, while logging and monitoring major boundary crossings.

## 3. Identifying Boundaries on an Architecture Diagram

Suppose an order management application consists of a customer browser, gateway, API, PostgreSQL, and an administrative path. Every arrow is a **data flow**; `TB` markers denote points to inspect changes in trust domains.

```mermaid
flowchart LR
    C["Client: browser / mobile"]
    A["Administrator"]
    subgraph EDGE["Edge zone / DMZ"]
        G["WAF / reverse proxy / API gateway"]
    end
    subgraph APP["Application zone"]
        S["Order API"]
    end
    subgraph DATA["Data zone"]
        D[("PostgreSQL")]
    end
    subgraph MGMT["Management zone"]
        B["Bastion / identity-aware access"]
    end
    C -->|"TB1: HTTPS"| G
    G -->|"TB2: TLS/mTLS + policy"| S
    S -->|"TB3: DB protocol + DB identity"| D
    A -->|"TB4: MFA + device + session"| B
    B -->|"TB5: restricted admin path"| S
```

**Interpreting the boundaries:**

| Boundary | Assumption Likely to Fail | Controls to Verify |
|---|---|---|
| TB1 – Client → edge | Headers, parameters, cookies, and IP presented by the client are trustworthy | HTTPS; abuse protection; input validation; user authentication; proper proxy header handling |
| TB2 – Edge → service | Every request reaching the API was already fully authorized by the gateway | Allow only the gateway to connect; service authentication where appropriate; token/permission verification at API; protect internal headers |
| TB3 – Service → data | Workloads in the application zone can read all tables or all DBs | ACLs/security groups/NetworkPolicy; dedicated DB identity; schema and data permissions; transport encryption |
| TB4 – Admin → management | Having VPN access equals having administrative privileges | MFA; user and device verification; role-based access; audit logging; short-lived sessions |
| TB5 – Admin channel → service | Anyone reaching the bastion has shell or configuration privileges | Command/resource restrictions; least privilege; appropriate approvals; activity logs |

In practice, there are also paths from the API to the Internet, DNS, message brokers, object storage, third-party services, and peer services (*east–west traffic*). Every such path must be drawn as well, because **outbound flows** can leak data or be exploited via SSRF.

### How to Mark Boundaries When Reading a Diagram

For each arrow, ask in order:

1. **Who is the source?** A user, workload, device, or third party? Which actor controls the message?
2. **Where is the destination?** A process, API, subnet, tenant, data store, or management interface?
3. **What sensitive data is involved?** Tokens, personal info, admin commands, secrets, tenant records, query results?
4. **Which assumptions change?** From public to internal, from user to service, from tenant A to tenant B's data, from read to write?
5. **Who enforces the control?** Writing "secure" on a diagram is insufficient: name the gateway, service, firewall, identity provider, or database policy that decides accept/reject.

A private subnet establishes a **connectivity boundary**. Having the API verify "is this person allowed to read order `orderId`?" establishes an **authorization boundary**. The two boundaries complement each other.

## 4. Following a Request from Client to Data

Consider a `GET /api/orders/827` request from a signed-in user.

**Step 1 – Client to gateway:** The browser opens HTTPS to the public domain. TLS protects data in transit and authenticates the server via its certificate, yet an encrypted request can still carry a malicious payload. The gateway limits request size, rate, and applies appropriate filtering.

**Step 2 – Establishing identity:** If an access token is used, the verifying component must check the signature with the appropriate key and validate claims such as issuer (`iss`), audience (`aud`), expiration (`exp`), not-before (`nbf` if present), accepted algorithms, and permission scopes (`scope` or equivalent claims). A token with a valid signature still does not prove permission to read **order 827**. The system must have appropriate key rotation/revocation and leaked-token handling policies.

**Step 3 – Gateway to API:** Firewalls/security groups allow only the gateway to open connections to the API on the required port. If mTLS is used, the API can authenticate the gateway workload via certificate and service identity. The API must not trust a header like `X-User-Id: 42` merely because that header appears in the request.

**Step 4 – Authorization at the API:** The API determines the subject from verified information, retrieves the order owner from trusted data, and applies the rule: users read only their own orders or orders within delegated authority. Return an appropriate denial when authentication is missing (commonly HTTP 401) or authorization is lacking (commonly HTTP 403), while avoiding error messages that leak unnecessary details.

**Step 5 – API to DB:** The API connects using a dedicated DB identity scoped to ordering functionality. Network policies permit only the required flow, while DB permissions constrain tables, operations, and schemas. Parameterized queries protect against SQL injection. Results are returned to the client only after authorization logic completes.

**Step 6 – Monitoring:** Logs should capture timestamps, request IDs, source/destination services, authentication results, and authorization decisions; do not log raw tokens, passwords, or full personal data. Combine application logs with gateway, firewall, network flow, and intrusion alerts to investigate a sequence of events.

Notably: even if the gateway and API sit in the same application zone, **TB2 still exists** because they have distinct responsibilities and privileges.

## 5. Common Mistakes When Crossing Boundaries

### 5.1. Trusting Client-Asserted Headers

Suppose a backend uses the following headers for identity:

```http
GET /api/orders/827 HTTP/1.1
Host: orders.example.test
X-User-Id: admin
X-Forwarded-For: 10.0.0.15
```

If clients can send these headers and the backend accepts them as a source of truth, an attacker can spoof a user or source address. `X-Forwarded-For` is trustworthy for IP information only when a **trusted reverse proxy** manages the header chain and the application restricts the set of trusted proxies. Source IP itself is not an authorization mechanism.

A safer design: the gateway strips/overwrites internal identity headers sent by clients; passes identity information through a protected mechanism (such as a verified token with the right audience, or identity over mTLS); and the backend verifies the source and performs resource-level authorization. If the system chooses to trust assertions issued by the gateway, the entire path to the backend must be protected so clients cannot call the backend directly.

### 5.2. Treating Any Private Address as Proof of Trust

"Open the API only to `10.0.0.0/8`" can still allow unrelated corporate machines or compromised workloads to connect. Private IP ranges are vast; scope policies by specific service, subnet/identity, and required port. For sensitive transactions, verify identity and permissions at the application layer.

### 5.3. Leaving Shortcut Paths to the Backend

If the API gateway enforces authentication yet the backend still has a public IP, NodePort, debug port, or directly reachable separate load balancer, callers can bypass the gateway. Audit **every entry path** to the API, including IPv4, IPv6, secondary ingresses, staging environments, admin endpoints, VPN paths, and internal routes.

### 5.4. Equating TLS with Authorization

HTTPS protects a transport channel; it does not decide which account the client may modify. mTLS authenticates both ends of a connection, yet "Service A may call Service B" does not mean "A may read all data through B." Authorization by action, resource, and tenant remains essential.

### 5.5. Failing to Control Outbound Traffic

A feature that fetches images from a user-supplied URL can trick the server into sending requests to internal addresses, cloud metadata endpoints, or admin services: this is a form of **server-side request forgery (SSRF)**. Do not rely solely on URL string checks; maintain a destination allowlist matching business needs, control DNS resolution and redirects, block unnecessary internal/link-local/metadata address ranges, and restrict egress at the network layer. Concrete rules must account for both IPv4 and IPv6 and where workloads run.

### 5.6. Extending Trust Across Tenants

A `tenant_id` received from a payload or URL cannot by itself establish data scope. Tenant identity must be derived from authenticated context and bound to the subject's permissions; every query must enforce corresponding data isolation. This is a logical boundary that exists even when all tenants reside in the same database.

## 6. Mapping Defense Layers to Each Boundary

Network security relies on **defense in depth**. Each layer addresses a different question:

| Control Layer | Primary Function | Limitations to Remember |
|---|---|---|
| Network segmentation (VLAN, subnet, VPC, security group, NetworkPolicy) | Limits where workloads can connect | Does not authorize individual orders or tenants |
| Firewall / ACL | Blocks unneeded protocols, sources, destinations, and ports | Overly broad policies or alternate routes can nullify protection intent |
| TLS / mTLS | Protects channel, authenticates endpoint or service peer | Does not replace business permission checks |
| VPN / ZTNA | Provides remote access path and access conditions | Entering the network still requires authentication and authorization at target systems |
| Gateway / WAF | Centralizes ingress, applies policies, mitigates some abuse patterns | Does not replace backend authorization logic; direct backend calls must be prevented |
| IAM / JWT / OAuth 2.0 / OIDC | Provides identity assertions, tokens, and delegated permissions | Claims, scopes, and permissions on actual resources must still be checked |
| IDS / IPS, logs, flow monitoring | Detects or blocks anomalous behavior in observed flows | Encrypted traffic can limit payload visibility; supporting telemetry is needed |
| DNS controls | Restricts/observes domain queries, reduces certain resolution risks | DNS provides name mapping; a domain name itself does not prove a service is trusted |
| Wi-Fi and device controls | Separates guest/corporate, authenticates devices, reduces lateral access | Joining the corporate SSID does not grant all privileges |

**Design takeaway:** firewalls typically enforce network boundaries, whereas applications enforce object and data boundaries. Both are needed. In cloud or Kubernetes architectures, infrastructure controls must coordinate with IAM, admission controls, workload configuration, and application permissions.

### North–South and East–West Traffic

- **North–south:** external clients entering or traffic leaving the infrastructure. Typical controls: edge firewalls, reverse proxies, gateways, egress gateways, DNS policies.
- **East–west:** traffic among internal workloads. Risks include lateral movement after compromise, service impersonation, and over-privileged access. Requires inter-service policies, workload identities, API-to-API authorization, and internal flow visibility.

Having a service mesh or ingress controller does not guarantee every connection passes through its policies; inspect coverage and potential bypass paths.

## 7. Segmentation Example in Kubernetes

Suppose namespace `edge` runs pods with `app=gateway`, namespace `app` runs `app=order-api`, and namespace `data` runs `app=postgres`. The API listens on TCP 8080, the DB listens on TCP 5432, and cluster DNS is in `kube-system`.

The following policy **selects `order-api` pods** and declares only the ingress/egress flows they need:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-boundary
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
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

**How to read this and its limitations:**

1. Only gateway pods matching the specified labels and namespace may open TCP connections to `order-api:8080` under this policy. Another pod in the same `edge` namespace does not automatically gain access just by being in the same zone.
2. `order-api` is permitted to connect to the matching PostgreSQL pods on TCP 5432 and cluster DNS on TCP/UDP 53. Any other new flow **is not allowed by this policy**; if the workload needs to call an identity provider, message broker, or external service, those exact required flows must be added by design.
3. NetworkPolicy takes effect only when the CNI/network plugin enforces that policy type. Standard NetworkPolicies are **additive**: other policies selecting the same pods can open additional flows. You cannot infer "fully denied" without auditing other policies.
4. Policies may apply on both ends of a connection: for the API to reach PostgreSQL successfully, the PostgreSQL side must also allow corresponding ingress if it is isolated. DNS pod labels vary across environments and must be verified before applying.
5. NetworkPolicy restricts network connectivity; it does **not** authenticate application users and does not replace DB passwords, TLS, RBAC, backups, or SQL permissions. Special paths like host networking and plugin-specific limitations must also be checked.

Before going to production, compare this policy against your actual flow matrix, test connectivity from both allowed and blocked pods, and verify IPv6 if the cluster uses dual stack. Do not treat an illustrative policy as production-ready without verifying the topology.

## 8. Threat Modeling: Turning Boundaries into Security Questions

A practical approach is drawing a **Data Flow Diagram (DFD)** with actors, processes, data stores, and flow arrows, then marking boundaries. For each flow, analyze **STRIDE** threat categories:

| STRIDE | Question to Ask at the Boundary | Order System Example |
|---|---|---|
| Spoofing | Who can claim another identity? | Client injects `X-User-Id` or service impersonates a peer |
| Tampering | Where can data or commands be altered? | Modifying `orderId` or payload over an unprotected path |
| Repudiation | Is there evidence to trace actions? | Missing audit log for a refund operation |
| Information disclosure | Which flow could leak secrets or data? | API returns another tenant's order; logs contain access tokens |
| Denial of service | Can the boundary suffer resource exhaustion? | Unbounded request size/rate overloading the gateway |
| Elevation of privilege | On what assumption are new privileges granted? | Passing through VPN grants access to admin APIs |

### Example: From a Threat to a Verifiable Control

**Asset:** order records and customer details. **Flow:** browser → gateway → Order API → DB. **Threat:** user A changes `orderId` to B's ID. **Boundary crossed:** from client-controlled request data to record-reading decision at the API. **Controls:** identity authentication, per-record ownership/role check, tenant-scoped queries, cross-account access tests. **Evidence:** tests with two accounts in different tenants show A cannot read B's record, even through the gateway with a valid token.

The core point is identifying **who can produce data**, **who consumes data**, and **who verifies assumptions**. Labeling a service "internal" does not eliminate the threat.

## 9. Testing Boundaries in Both Directions

A policy is valuable only when valid flows succeed and invalid flows are rejected. Build the following test matrix for a staging/test environment:

| Test | Expected Result | Layer Tested |
|---|---|---|
| Client connects directly to backend IP/port | No route or connection blocked | Topology, firewall, security group, ingress |
| Authorized gateway calls Order API on port 8080 | Network connection succeeds | NetworkPolicy/firewall |
| Unlisted pod calls Order API | Connection blocked | NetworkPolicy/firewall and check for additive policies |
| Unauthenticated request calls login-required endpoint | Denied, typically HTTP 401 | API/gateway depending on architecture |
| Valid token for A reads B's order | Denied, typically HTTP 403 or resource-hiding response per design | Business authorization |
| Client sets `X-User-Id` and `X-Forwarded-For` headers | Cannot alter authenticated identity/permissions | Trusted proxy and API |
| API sends traffic to DB on proper port | Allowed with least-privilege DB identity | Network + database |
| API attempts to reach unlisted Internet/metadata destination | Blocked by egress policy | Egress firewall/proxy, DNS, and SSRF handling |
| User connects to VPN then calls unauthorized admin action | Denied by target system | IAM/RBAC, device/session checks |

Test both **IPv4 and IPv6 paths**, active TCP/UDP protocols, public and private routes, secondary endpoints, temporary ingresses, disaster-recovery environments, and post-deploy changes. A connection dropped by a firewall differs from an HTTP 403 response: those two results come from different control layers.

### Telemetry and Investigation

At each significant boundary, define logs/metrics to collect: blocked connections, rejected authentication requests, authorization decisions, anomalous inter-zone traffic, policy changes, and rare outbound connections. Use correlation/request IDs to stitch traces across gateways and services. IDS/IPS or NetFlow can help detect port scans, lateral traffic, or unusual exfiltration; combine with application logs since network sensors may not inspect encrypted HTTPS/mTLS payloads.

Configure conditional alerts and protect log access: logs themselves can become a sensitive asset. Verify that denied events are logged as well; a silent policy is hard to evaluate during an incident.

## 10. Applied Exercise

**Context:** a company operates an order web app. The web frontend calls the gateway over HTTPS; the gateway calls the Order API; the API uses PostgreSQL and must call a third-party payment service; support staff use a VPN to access admin tools. Currently, all VMs and the database sit in a single subnet, and the firewall allows every host in the subnet to access every port.

**Tasks:**

1. Draw at least five meaningful boundaries: client–edge, edge–API, API–DB, API–payment, staff–admin interface. Identify source/destination subjects and data crossing each flow.
2. Propose a connectivity matrix showing source, destination, protocol/port, purpose, and required identity. Identify default connections to block.
3. Answer: If a staff member has logged into the VPN, should they automatically see all orders? If the gateway already verified the JWT, why does the API still need authorization?
4. Write three negative test cases proving that boundaries are genuinely enforced.

**Solution hints:**

- Gateway may call API on the right port; API may call DB on the right port and reach payment via a controlled egress path. Do not expose the DB publicly, and do not leave lateral access open across all services.
- VPN provides only one access path/condition; the admin tool must still authenticate, enforce role-based permissions, and record audit logs. Gateway request authentication does not ensure the caller has rights to individual orders.
- Attempt DB access from a client or unauthorized workload; spoof identity headers on the client side; attempt Account A reading B's order. All must be blocked at the designed control layer.

## 11. Misconceptions to Avoid

**"Two services are in the same VPC, so they can trust each other."** A VPC is a network scope; workload authentication and access rights still need separate enforcement. One compromised workload can become a launchpad for lateral movement.

**"With a WAF enabled, authorization risk is gone."** A WAF can block certain behaviors or payload patterns, yet it cannot know all data ownership relationships and business rules.

**"Enabling HTTPS is enough."** HTTPS protects the transport channel and authenticates the server via certificates; it does not prove the user is authorized to perform the requested action.

**"Denying ingress means the system cannot leak data."** A compromised workload can push data out through outbound connections if egress is overly broad.

**"Having a NetworkPolicy guarantees blocking works."** You must confirm CNI enforcement, ensure other policies do not add extra allowances, account for special flows, and verify with live tests.

## 12. Takeaways and Self-Check

A trust boundary appears whenever data, a subject, or authority enters a domain with different assumptions. For every flow, record **source → destination → asset → threat → enforcement point → test**. Combining network segmentation, identity verification, resource authorization, transport protection, and monitoring reduces the chance that a single flaw leads to widespread compromise.

Answer three questions on your own:

1. **Why is mTLS between the gateway and API insufficient to prevent reading another user's order?** Because service identity and user access rights on individual resources are two distinct decisions.
2. **If the Order API accepts traffic only from the gateway, which boundaries must the API still enforce?** Permissions per function/record/tenant, input validation, DB privileges, and outbound connection controls.
3. **What evidence is needed to confirm the data zone is isolated?** Inspectable policy configurations, desired connectivity matrix, permitted and blocked connection tests from multiple sources, and logs/telemetry confirming enforcement.

Terms to remember: **trust boundary**, **network segmentation**, **least privilege**, **default deny**, **north–south/east–west traffic**, **lateral movement**, **ingress/egress**, **authentication/authorization**.
