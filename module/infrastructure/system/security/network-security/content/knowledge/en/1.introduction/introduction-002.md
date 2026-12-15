# The Relationship Between Network, Application, Identity, and Data

> **Chapter:** Introduction  
> **Module:** SECURITY_NETWORK_SECURITY — Network Security  
> **Focus:** Understanding how network, application, identity, and data controls coordinate to enforce access control, limit damage, and detect intrusions.

A system is only truly secure when the **right subject** performs the **right action**, on the **right resource**, over a **controlled connection path**, with data protected throughout its lifecycle. A firewall can block unauthorized connections, yet it does not know whether an authenticated user is authorized to view another person's orders. Conversely, an application with solid permission checks can still be compromised if its database is exposed directly to the Internet, a service account is leaked, or backups are left unprotected.

This lesson sets the foundation for the **SECURITY_NETWORK_SECURITY** module: from network segmentation, firewalls, VPNs, IDS/IPS, and connection authentication to DNS, wireless networks, cloud environments, traffic analysis, threat modeling, and secure network architecture. The focus is on **the relationship among defense layers**, rather than treating each technology as an isolated solution.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct roles of the network, application, identity, and data layers, as well as the limitations of each layer.
2. Trace a request from a user's device to a database and identify where authentication, authorization, encryption, logging, and monitoring are needed.
3. Identify **trust boundaries**, **data flows**, and scenarios where one defense layer is bypassed while other layers must still hold.
4. Distinguish between connection authentication, identity authentication, authorization, and data ownership.
5. Sketch a defense-in-depth architecture for a web/API application and identify the signals to monitor.

## 2. Four Perspectives on a System

Consider an order management application: customers use a browser, support staff use an admin portal, the application service queries a database, and the system sends notifications through an external service.

| Perspective | Question to Answer | Typical Assets and Control Points | What This Layer Does Not Guarantee Alone |
|---|---|---|---|
| **Network** | From where to where does the connection travel, over which protocol and port? | DNS, network routes, firewalls, network segmentation, VPNs, security groups, gateways, IDS/IPS | Whether the caller is authorized to view a specific record |
| **Application** | What business operation is the request attempting, and is it valid? | Web/API, session validation, input validation, object-level authorization, rate limiting, WAF | Whether network paths and storage infrastructure are adequately isolated |
| **Identity** | Which user or service is calling, what is the authentication evidence, and what are the permissions? | IdP, MFA, OAuth 2.0/OIDC, service accounts, certificates, roles, policies | That a request should access all data merely because the subject logged in |
| **Data** | What information needs protection, where does it reside, and who may use it? | Databases, object storage, encryption keys, data classification, backups, audits, retention policies | Whether external network ports are properly controlled |

A way to remember:

- **Network** controls *the path and reachability of connections*.
- **Identity** verifies *the accessing subject* and provides permission context.
- **Application** decides *which business actions are allowed* in a given context.
- **Data** is *the asset to protect*, and also where access permissions ultimately take effect.

These four perspectives are interconnected. For example, the same order-reading API may be called over a valid network path with a valid access token, yet must still be denied if the order belongs to a different customer. Checking **object-level permissions** is the decisive final link.

### 2.1. Three Commonly Confused Concepts

**Connection authentication** answers: *Are the two ends of the connection communicating with the right technical peer?* TLS encrypts and protects data integrity in transit; validating the server certificate lets the client authenticate the endpoint. With mTLS, both sides present certificates to mutually authenticate each other.

**Identity authentication** answers: *Which subject is making the request?* For example, a user logs in via an Identity Provider (IdP) using a password and MFA; or a workload proves its identity with a dedicated certificate/credential.

**Authorization** answers: *What can this subject do with this resource, right now?* The decision may depend on roles, permissions, record ownership, transaction state, device posture, sensitivity level, and additional conditions.

A successful TLS connection does **not** mean the caller is logged in; a successful login does **not** mean access to every function; a valid role does **not** replace record-ownership checks.

## 3. Tracing a Request from User to Data

The following diagram illustrates a web/API application deployed across multiple zones. Dashed lines represent supporting functions that may occur outside the main data flow.

~~~mermaid
flowchart LR
    U["User<br/>Browser / device"] --> DNS["DNS Resolution"]
    DNS --> EDGE["Network Edge<br/>CDN / WAF / Gateway"]
    EDGE --> API["Application / API"]
    API --> DB[("Database")]
    U -. "Sign in" .-> IDP["Identity Provider<br/>MFA / OIDC"]
    API -. "Verify token / policy" .-> IDP
    API -. "Logs / alerts" .-> OBS["Monitoring / SIEM"]
    EDGE -. "Logs / alerts" .-> OBS
    DB -. "Audit" .-> OBS
    KMS["Key / Secret Management"] -. "Issue and manage keys" .-> DB
~~~

The diagram simplifies deployment placement: DNS resolves a domain name to an address so the client can locate the destination; the actual connection is established to the edge system. A CDN, WAF, load balancer, or API gateway may be separate components.

### Step 1 — Finding the Right Destination and Establishing the Channel

The user opens an HTTPS page. The device typically performs a DNS lookup before establishing a connection to the server or edge service. TLS protects confidentiality and integrity of content during the session, while verifying the server through a properly validated certificate.

Key points to note:

- **DNS** can be manipulated to steer users to another destination; TLS certificate verification remains critical. **DNSSEC** helps verify the integrity/origin of DNS data when properly configured and validated, but it **does not encrypt** DNS queries. **DoH/DoT** encrypts the DNS query channel, but does not by itself replace DNSSEC or application authentication.
- **Public Wi-Fi** and intermediate networks can observe connection metadata; HTTPS must still be used. Connecting to internal Wi-Fi must not be treated as proof that the user is trusted.
- **VPNs** establish a protected access path to a network scope, yet a successful VPN connection does not grant permission to use every API or dataset within that scope.

### Step 2 — Controlling Network Entry and the Application Zone

Gateways and firewalls allow only required flows to pass. For example, the Internet can reach the gateway's HTTPS port; the gateway may call the application service; only the application service may connect to the database port. IDS can detect and alert on suspicious traffic; IPS can enforce blocking policies accordingly.

Network policies reduce the **attack surface** and **blast radius**. However, for many systems, all end users enter through the same HTTPS port. To distinguish customer A from customer B, the network layer must rely on the application/identity layer or context-aware policy enforcement points.

### Step 3 — Identifying the User or Service

The application redirects the user to an IdP to authenticate via an appropriate flow. With OIDC, an **ID token** describes the authentication event and identity for the application needing that information; with OAuth 2.0, an **access token** is designed for a client to call resources/APIs within granted scopes. The API must use the appropriate token type, verify the signature or validate the token via the defined mechanism, and check attributes such as **issuer, audience, expiration**, and required permissions/scopes.

For service-to-service calls, the system needs dedicated workload identities: service accounts, short-lived credentials, certificates/mTLS, or platform-managed mechanisms. **Do not share a single privileged account** across all services just because they reside on the same network.

### Step 4 — Application Enforces Business Rules

The API identifies the requested operation and target object. For **GET /api/orders/8471**, the question does not stop at "does the token have the `orders:read` scope?"—it also includes "does order 8471 belong to the caller, or does the caller hold an appropriately scoped support permission?"

The application also validates request structure, parameters, size limits, business state, and object-level permissions. A WAF can reduce common exploitation traffic, but it cannot understand every ownership rule or system-specific business state.

### Step 5 — Accessing and Protecting Data

The application service uses its own identity with only the minimum database or bucket permissions required for its function. Sensitive data is encrypted at rest where appropriate; encryption keys are managed separately with tightly controlled usage permissions. Backups, test environments, exported reports, and logs must also be protected.

**Encryption at rest does not automatically stop valid queries executed by a compromised service.** Therefore, it must be combined with data authorization, limiting which services can connect, anomalous behavior detection, and egress data controls.

### Step 6 — Recording Evidence for Detection and Investigation

The gateway can log request sources and connection states; the application logs subject, action, object, authorization decision, and error codes; the database logs sensitive access and administrative actions. Monitoring systems correlate events using **request ID / correlation ID**, timestamps, and associated identities.

Logs should not contain passwords, access tokens, secret keys, or raw sensitive data. Record only fields sufficient for incident analysis and apply appropriate log retention/deletion policies.

## 4. Trust Boundaries: Where Re-Verification Is Mandatory

A **trust boundary** appears whenever information or requests cross from a domain with one policy, operator, or assurance level into the next. Every crossing involves assumptions that must be verified.

| Boundary | Risk If Implicitly Trusted | Required Checks |
|---|---|---|
| User device → Internet/gateway | Source device or network may be untrusted | TLS, request validation, rate limiting, appropriate DDoS protection |
| Gateway → application | Requests arriving from the gateway are not necessarily business-valid; source headers can be spoofed if uncontrolled | Trust only headers set by trusted proxies, validate tokens/sessions, input validation |
| User → API | Logged-in users may request resources outside their scope | Check roles/scopes **and** per-object permissions |
| Service A → Service B | An internal service may be compromised or over-privileged | Workload identity, mTLS where appropriate, authorization, network path restrictions |
| API → DB/object storage | Service credentials leaked or storage permissions overly broad | Dedicated accounts, least privilege, segmentation, encryption, auditing |
| System → partners/Internet | Data exfiltration to unexpected destinations or via compromised integrations | Egress policy, destination checks, limiting shared data, and partner authentication |
| Production → backup/dev/analytics | Data copies may have weaker security than production | Classification, anonymization/minimization, permission separation, encryption, retention controls |

For instance, a backend service inside a private network still needs to authenticate its identity when calling a payment service. Internal IP addresses can change in Kubernetes or cloud environments, and an internal workload can be compromised. **"Being inside" is a location attribute, not proof of authorization.**

### How Do Defense in Depth and Zero Trust Complement Each Other?

**Defense in depth** combines relatively independent controls so that a single failure is unlikely to cause total compromise: firewalls restrict network paths, identity authenticates the subject, applications enforce business checks, data layers restrict read/write permissions, and monitoring detects deviations.

**Zero Trust** is an architectural approach that does not grant default trust merely because a request originates from an internal network. Every access request must be evaluated based on identity, device, resource, context, and policy; permissions should be minimal, time-bounded, and continuously monitored. Zero Trust **does not mean** abandoning firewalls, VPNs, or network segmentation; those mechanisms remain valuable when paired with identity verification and authorization.

## 5. Relationship Between Network Security Technologies and the Four Layers

| Technology / Control | Primary Role | Layers That Must Coordinate |
|---|---|---|
| **Segmentation, VLANs, security groups, network policies** | Partition zones and restrict east–west flows between systems | Workload identity and service/data access permissions |
| **L3/L4 Firewalls** | Filter by IP, protocol, port, and connection state | API authorization, since many users share the same HTTPS port |
| **WAF / API gateway** | Inspect HTTP requests, rate-limit, enforce centralized policies | Application must still enforce business rules and object permissions |
| **VPN / ZTNA** | Control connection paths or remote access per policy | Login/MFA, device posture, resource-level authorization |
| **TLS / mTLS / PKI** | Protect transport channel, authenticate endpoints and optionally mutual authentication | Certificate lifecycle management, user identity, authorization |
| **IDS/IPS, NDR** | Identify suspicious traffic patterns or network behavior; IPS can block | Application, IdP, and DB logs to interpret the meaning of alerts |
| **DNS filtering, DNSSEC, DoH/DoT** | Block/detect risky domains, verify DNS records, protect resolution channel | TLS, endpoint security, and application request controls |
| **Enterprise Wi-Fi, 802.1X/NAC** | Control devices/users joining wireless or internal networks | Device identity policies, network segmentation, application TLS |
| **Cloud IAM, private networking, KMS** | Manage cloud resource permissions, restrict network paths, and govern key usage | Business permissions at the API and application-level data controls |

**No single technology replaces the remaining layers.** For example, mTLS can prove "the `orders-api` service is calling `database-proxy`," but it cannot prove "customer Nguyen A is authorized to view customer B's order." User identity context and data policies must be included in application decisions.

## 6. End-to-End Example: Order Viewing API

### 6.1. Scenario and Assets

Suppose the system has three types of subjects:

- **Customer:** views orders they own.
- **Support agent:** views an order only when there is a valid support case within their job scope.
- **Notification service:** receives only the minimal data needed to send notifications, and cannot read full customer profiles.

An order contains an order ID, item list, amount, shipping address, and contact details. Contact information, addresses, and purchase history are data requiring protection under applicable policies and legal requirements.

The user calls:

~~~http
GET /api/orders/8471 HTTP/1.1
Host: shop.example
Authorization: Bearer <redacted-access-token>
X-Request-ID: req-demo-001
~~~

This is an illustrative example; the bracketed string is a placeholder, not a real token. Clients may supply a tracing ID, but the system must sanitize or regenerate trace identifiers if they are used for trust decisions.

### 6.2. Set of Conditions to Allow Access

The API must combine checks rather than concluding from a single attribute:

~~~text
function mayReadOrder(request, order):
    token = authenticateAccessToken(request)
    if token is invalid:
        return DENY

    if token.audience != "orders-api":
        return DENY
    if "orders:read" not in token.scopes:
        return DENY

    if order.customerId == token.subjectId:
        return ALLOW

    if token.role == "support"
       and request.supportCase.isActive
       and request.supportCase.orderId == order.id
       and request.supportCase.assigneeId == token.subjectId:
        return ALLOW_WITH_AUDIT

    return DENY
~~~

This is **policy-illustrating pseudocode**, not production-ready implementation code. In a real system, the support case must be loaded/verified from a trusted server-side source, not trusted from a client-supplied ID or flag. Validating a token also requires checking the issuer, expiration, signature or introspection, key management, and constraints appropriate to the system design.

Core takeaways:

1. **Firewall** permits the necessary connection to the API, but makes no decision on permission to read order 8471.
2. **IdP** authenticates identity, while the **API** checks scopes and order-level permissions.
3. **Database** accepts connections only from authorized workloads and grants those workloads only the permissions they need.
4. **Audit logs** record who read which order, when, the allow/deny outcome, and the reason at an appropriate level of detail.
5. **Response data** includes only the fields needed for the current screen or business operation.

### 6.3. What Happens If One Check Is Missing?

If the API only checks whether the token has the **orders:read** scope and then returns any order matching the URL parameter, customer A can retrieve customer B's order data even though both use HTTPS and A's token is valid. This is **Broken Object Level Authorization (BOLA)**, sometimes discussed in the context of Insecure Direct Object References (IDOR).

Conversely, if the application enforces authorization properly but the database is exposed on the Internet with default credentials, an intruder can bypass the entire API. **Application permission controls and network isolation defend against different attack paths.**

### 6.4. When an Internal Service Is Compromised

Suppose a service whose sole purpose is sending notifications is compromised. The extent of the damage depends on multiple conditions:

| Available Control | Expected Damage Limitation |
|---|---|
| Network segmentation: `notification-service` cannot connect directly to the database | Reduces the chance of unauthorized network access to the DB |
| Dedicated service identity and short-lived credentials | Reduces the risk of a single credential working across multiple services |
| Internal API authorization by scope and business logic | Prevents requests from fetching full customer lists beyond functional permissions |
| Sending only minimal data to the notification service | Reduces the amount of information exposed even if the service is compromised |
| Egress control, auditing, and anomalous traffic alerts | Restricts certain exfiltration paths and supports detection |

A single control reduces risk without eliminating it completely. For instance, an egress policy based on domain/IP cannot by itself stop data from being sent to an allowed destination misused for the wrong purpose; data minimization and application-level behavior controls are also necessary.

## 7. Threat Modeling Along Data Flows

Threat modeling should begin with **assets to protect**, **subjects**, **data flows**, **trust boundaries**, and **attacker capabilities**. The STRIDE framework can be used to prompt risk categories; there is no need to mechanically force every category onto every component.

| STRIDE Category | Example in the Order System | Related Defense Layers |
|---|---|---|
| **Spoofing** | Stolen customer or service credentials | Phishing-resistant MFA where appropriate, session management, workload identity, credential restrictions |
| **Tampering** | Request, price, or order status modified in transit or in the application | TLS, request authentication, validation, business logic checks, write access controls |
| **Repudiation** | Inability to determine who accessed or modified an order | Tamper-protected auditing, synchronized time, request IDs, proper log retention |
| **Information disclosure** | Customer viewing another's order; backups downloaded | Object-level permissions, least privilege, encryption, backup policies, appropriate DLP |
| **Denial of service** | High traffic overloading the gateway/API/DB | Rate limiting, DDoS protection, quotas, autoscaling, resource limits |
| **Elevation of privilege** | Routine service account granted administrative privileges | Least-privilege permissions, separation of duties, policy reviews, monitoring permission changes |

When analyzing, ask sequentially:

1. **What needs protection?** Examples: shipping addresses, access tokens, encryption keys, API availability.
2. **Who can reach it?** Users, staff, devices, partner apps, workloads, and administrators.
3. **What does the system trust?** Examples: "requests from the gateway are trusted" or "internal services are not compromised."
4. **Which assumptions could fail?** Exposed tokens, widened security group rules, over-provisioned DB privileges.
5. **Which layer prevents/detects/mitigates impact?** Map specific controls to each point along the flow.
6. **How is it verified?** Use access control tests, configuration reviews, log evaluations, and authorized incident drills.

### Attack Paths and Blast Radius

Risk should not be assessed merely by asking "has the attacker entered the network yet?" An attack path can span multiple steps: obtain an identity → call an API → exploit overly broad permissions → access sensitive data → exfiltrate the data. Every arrow is a point where controls can be deployed.

**Blast radius** is the scope of resources/data that can be impacted when a component or identity is compromised. Network segmentation, dedicated accounts, least privilege, environment isolation, query limits, and data classification are ways to shrink that radius.

## 8. Designing a Sample Architecture for a Multi-Tier Application

A reference architecture may include the following zones:

~~~mermaid
flowchart TB
    CLIENT["Internet / user devices"]
    EDGE["Edge zone: CDN, WAF, API gateway"]
    APP["Application zone: orders-api, auth middleware"]
    DATA["Data zone: database, object storage, backups"]
    EXT["Authorized external services"]
    ID["IdP / IAM / workload identity"]
    MON["Logs, IDS/IPS, monitoring and response"]
    CLIENT -->|"HTTPS 443"| EDGE
    EDGE -->|"Required service ports only"| APP
    APP -->|"Authorized DB connections only"| DATA
    APP -->|"Restricted egress"| EXT
    CLIENT -. "Sign in / MFA" .-> ID
    APP -. "Authentication / authorization" .-> ID
    EDGE -. "Telemetry" .-> MON
    APP -. "Telemetry" .-> MON
    DATA -. "Audit" .-> MON
~~~

In an actual design, you may choose private subnets/VPCs, Kubernetes NetworkPolicies, cloud security groups, a service mesh, or equivalent solutions depending on the environment. Technology names may differ, but functional requirements remain similar:

- **Ingress:** expose only components required to serve external callers; enforce HTTPS, gateway policies, and high-volume traffic protection.
- **Internal paths:** services may call only destinations required for their function; sensitive communications need endpoint/workload authentication and appropriate encryption.
- **Egress:** restrict outbound connections to external services, manage certificates and secrets, and observe data transfer behavior.
- **Identity:** use distinct identities for humans, machines, and workloads; grant permissions by function with processes for revocation, updates, and periodic review.
- **Data:** minimize unnecessary collection, separate read/write permissions, encrypt, manage keys, maintain backup/recovery, and manage data lifecycle.
- **Monitoring:** correlate events across network, application, IdP, and data layers to spot activity chains rather than isolated alerts.

### 8.1. Role of Policy Enforcement Points

In complex systems, the **Policy Decision Point (PDP)**—which decides allow or deny—can be separated from the **Policy Enforcement Point (PEP)**—which enforces the decision. A PEP may sit at a gateway, proxy, middleware, or inside the application service itself. Authorization involving **record ownership, order status, or business conditions** typically requires trusted application data; it should not be delegated entirely to a firewall or gateway that only sees IPs and URL paths.

For cloud workloads, IAM permissions protect infrastructure resources (such as calling object storage or retrieving secrets), whereas application authorization protects business resources (such as ensuring only the order owner can read an order). Both policies complement each other and should have clear owners.

### 8.2. When Connections Traverse Wi-Fi, VPN, and Cloud

Points of concern extend beyond static topology:

- Devices on enterprise Wi-Fi may use **802.1X/NAC** to control network admission, yet each application still requires identity and access policies.
- Remote workers may use a **VPN or per-application access** to protect connections; access privileges must be narrowed to job needs.
- In the cloud, **VPCs/subnets/security groups** protect network paths; **IAM/workload identities** govern resource actions; **KMS** manages key usage permissions; APIs still enforce business permissions.
- In hybrid models, on-premises ↔ cloud links are **trust boundaries** requiring encryption, routing control, segmentation, and monitoring.

## 9. Observing and Responding: Correlating Signals Across Layers

Suspicious activity can be invisible when looking at a single log source. For example, a user logs in successfully from a new device, then sends sequential requests to read order IDs; most are denied, but a few succeed due to a permission misconfiguration. A firewall might see only normal HTTPS traffic. Combining events from the IdP, API, and database reveals the full picture.

| Signal Source | Example Useful Fields | Detections Supported |
|---|---|---|
| **DNS / gateway / firewall** | Timestamp, source/destination, domain name, method, sanitized path, status, bytes transferred | Anomalous connections, surface scanning, traffic spikes, unfamiliar egress destinations |
| **IdP / IAM** | Subject ID, app/client, login outcome, MFA, permission grants/revocations, device | Unusual logins, privilege changes, repeated failed logins |
| **API / application** | Request ID, subject, action, appropriately handled resource type/ID, allow/deny decision, error code | Wrong-object access attempts, spikes in 403/404, operation abuse |
| **Database / data store** | Service identity, admin actions, volume of data read/written, policy-flagged sensitive queries | Bulk queries, anomalous operations, data downloads/exports |
| **Key management system** | Service requesting key, key usage/rotation actions, outcome | Key usage outside expected times/scopes |

Time must be synchronized, log integrity protected, least-privilege log access enforced, retention periods managed, and sensitive data redacted/masked. A high-quality alert is often **an anomalous relationship across sources**, rather than merely an unfamiliar IP address.

### Meaningful Metrics to Track

- Denied access rate by API, resource type, and subject group; watch for spikes after policy changes.
- Number of service accounts with admin privileges or shared credentials; count of excess permissions removed.
- Number of inter-zone network flows lacking business justification or connecting directly to data stores.
- Percentage of critical assets/data that are classified, assigned an owner, and have access logging.
- Time from detection to remediation of anomalous access behavior, plus end-to-end traceability from gateway to data.

Metrics must be interpreted in context. For instance, a rising denial rate may indicate a preventive control working properly, or a permission misconfiguration breaking legitimate business flows.

## 10. Process for Building Defense in Depth

For a new feature or application, follow this sequence:

**Step 1: Inventory assets and classify data.** Identify what types of data the system handles, sensitivity levels, storage locations, copies, retention periods, and owners. For example, payment data may carry stricter requirements than public catalog data.

**Step 2: Map request and data paths.** List actors, endpoints, services, databases, intermediate networks, and external integrations. Mark all ingress, egress, and trust boundaries; do not overlook background jobs, backups, admin dashboards, and report-export workflows.

**Step 3: Build a permission matrix.** Specify what each subject may do with each resource type and under what conditions. The matrix should cover application-level permissions, cloud IAM, and service account database privileges.

**Step 4: Restrict connection paths.** Use segmentation, firewalls/security groups, ingress/egress rules, connection authentication, and the principle of opening only genuinely needed flows.

**Step 5: Place checks at the right points.** Gateways enforce general policies; APIs verify identity, scopes, objects, and business state; the data layer uses minimal credentials and appropriate access controls.

**Step 6: Protect data throughout its lifecycle.** Apply TLS, encryption at rest where needed, secret/key management, backup and recovery, policy-based data deletion, and controls over data exports and use in development environments.

**Step 7: Measure and run drills.** Test both authorized and unauthorized access, review network/IAM configuration changes, verify log pipelines, and test credential revocation and incident response in authorized environments.

This process should repeat whenever services, APIs, data types, partners, or deployment models change. A seemingly minor network change can open a new path to data; a new endpoint can expose permissions not covered by the old access matrix.

## 11. Common Misconceptions

| Misleading Claim | Accurate Understanding |
|---|---|
| "We already use HTTPS, so the data is safe." | HTTPS protects data **in transit** when used properly; data still needs authorization, storage protection, and secure operations. |
| "The app is in a private subnet, so internal users are trusted." | Subnets reduce network reachability; every user and workload still needs identity verification and proper permissions. |
| "Having a VPN means we have Zero Trust." | A VPN mainly creates a network access tunnel; Zero Trust requires evaluating access by identity, context, and resource. |
| "A valid token means every API URL is valid to call." | A valid access token is only one condition; the API must also verify audience, scopes, and object-level permissions. |
| "With mTLS, application authorization is unnecessary." | mTLS primarily authenticates endpoints/workloads and protects the channel; it does not replace user-level business rules. |
| "Database encryption is enough to prevent leaks." | An account authorized to read decrypted data can still leak it; least privilege, query controls, and detection are still required. |
| "WAF/IDS/IPS will block every attack." | Tools have visibility and detection limits; business authorization flaws, permission misconfigurations, or abused valid accounts still require separate controls. |
| "In the cloud, the provider is responsible for everything." | Responsibility is shared by service and deployment model; operators still configure identities, permissions, data, network paths, and monitoring for what they control. |

## 12. Paper Design Exercise

No live system is required. Sketch an **invoice viewing** service with four components: browser, API, database, and IdP. Assume customers may view only their own invoices, accountants may view invoices belonging to their assigned organizational unit, and an analytics tool may read only minimized aggregated data.

Create three artifacts:

1. **Flow diagram:** mark DNS lookup, TLS setup, network controls, authentication, authorization, and database queries. Separate user call paths from service-to-service call paths.
2. **Permission matrix:** for each subject, specify allowed actions, resources, authorization conditions, and the trusted data source used to verify those conditions.
3. **Detection table:** pick at least one failure scenario per layer (e.g., overly broad DB connectivity, API skipping ownership check, misused service credentials, sensitive data written to logs) and list corresponding telemetry sources.

A design is consistent when: no sensitive access path relies solely on "being inside the internal network"; invoice access is evaluated by **user, invoice, and context**; the API's DB account lacks DB admin privileges; and logs can trace a denied request without exposing secrets.

## 13. Key Terms to Remember

| Term | Meaning in This Lesson |
|---|---|
| **Trust boundary** | Intersection between two domains where trust assumptions must be re-verified |
| **Least privilege** | Granting only the minimum permissions necessary to accomplish a task |
| **Defense in depth** | Multiple layered controls combined to reduce the risk of a single point of failure |
| **Zero Trust** | No implicit trust based on network location; access is evaluated by subject, resource, and context |
| **IAM / IdP** | Management of identities, authentication, authorization, and account lifecycles |
| **Authentication / Authorization** | Verifying *who is calling* / deciding *what they are allowed to do* |
| **OIDC / OAuth 2.0** | Identity layer protocol on top of OAuth 2.0 / resource access delegation framework |
| **mTLS** | Mutual TLS authentication using certificates from both sides |
| **BOLA / IDOR** | Object-level authorization flaw allowing access to unauthorized resources |
| **Ingress / Egress** | Traffic entering / leaving a network, workload, or protected zone |
| **Blast radius** | Scope of impact when a component or identity is compromised |
| **Telemetry / Audit** | System activity observability data / trail supporting accountability and investigation |

## 14. Conclusion

Network, application, identity, and data are not four separate "security boxes": they participate together in **one end-to-end access decision**. The network governs which paths can connect; identity proves which user or workload is calling; the application verifies operations and business permissions; the data layer protects assets even when another component fails. DNS, TLS, firewalls, VPNs, IDS/IPS, network segmentation, IAM, API policies, encryption, and monitoring achieve full effectiveness only when placed at the right points along the request path and tied together by consistent policies.

When evaluating a secure network architecture, always ask: **What data is being protected, who can reach it, where are identity and permissions checked, what happens if one layer fails, and what evidence will tell us an incident occurred?** These questions form the foundation for deeper study of segmentation, firewalls, VPNs, IDS/IPS, DNS security, and cloud infrastructure security.
