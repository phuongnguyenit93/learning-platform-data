# Where Attackers Can Enter

A system can have many places where users, services, or external systems interact with it. Each such place can become a point where an attacker sends data, triggers functionality, exercises an identity, or attempts to cross a trust boundary. These points form the part of the surface that the system needs to protect.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, identifying entry points is the foundation for inventorying assets, understanding data flows, defining trust boundaries, and tracing attack paths. The scope spans applications, APIs, cloud infrastructure, identities, networks, and the software supply chain. The goal is to know what interaction capabilities the system exposes, who can use them, which resources they lead to, and where hardening should be prioritized.

## 1. Entry Points, Attack Surface, and Attack Paths

An **entry point** is an interface, protocol, account, process, or integration mechanism through which an actor can introduce data, requests, code, credentials, or actions into the system. An entry point can be accessed directly from the Internet, across a partner network, from an internal network, or through a privileged identity or service.

The **attack surface** is the set of exploitable interaction points along with the functionality, resources, and permissions those points make reachable. This surface does not consist solely of servers with Internet-facing ports. An internal API, a service account, a CI/CD job, a partner webhook, or an account recovery flow can also open paths to critical data and functionality.

An **attack path** is a sequence of steps linking multiple entry points, permissions, and weaknesses to move from an initial position to a target. For instance, a webhook receiving data from a partner might trigger a processing job; the job uses a cloud identity with overly broad read permissions; from there, sensitive data can be accessed. Each component individually might look low-risk, yet the chained links form a significant attack path.

These three concepts are related but not identical:

| Concept | Question to answer | Example |
|---|---|---|
| Entry point | Where can an actor interact with the system? | Login endpoint, VPN gateway, webhook |
| Attack surface | Which interactions and capabilities are exposed? | Public APIs together with their access permissions and the data they can reach |
| Attack path | Which points and permissions can be combined to reach a target? | Webhook → worker → cloud identity → data store |

Entry points change over time. A release might add an API route; a firewall rule might open another port; a new SaaS application might be granted data access; a new pipeline might allow code from a branch or pull request to trigger a deployment workflow. Therefore, the entry point inventory must be updated alongside system changes.

## 2. Common Categories of Entry Points

Do not limit discovery to the application layer. Review each layer and record both direct entry points and entry points reachable only after obtaining a specific identity or permission.

| System layer | Entry points to inventory | What to determine |
|---|---|---|
| Web and mobile applications | Login, registration, password reset, forms, search, file upload/download, admin pages, support features | Who can access them, what data is accepted, and how sessions and permissions are checked |
| APIs and service communication | REST, GraphQL, gRPC, WebSocket, RPC, webhooks, OAuth callbacks, health/debug endpoints | Enabled routes and methods, authentication mechanisms, rate limits, input validation, and target services |
| Cloud and infrastructure | Load balancers, public IP addresses, buckets, databases, admin ports, Kubernetes API, dashboards, serverless functions, metadata endpoints | From where resources are reachable, which network and IAM policies apply, and which data or workloads are affected |
| Identity and access | Employee accounts, admin accounts, service accounts, workload identities, SSO, MFA, provisioning flows, account recovery, keys, and tokens | Who can log in or grant permissions, whether permissions are scoped to tasks, and how credentials are stored and revoked |
| Network | VPN, bastion, SSH/RDP, network ports, DNS, peering, site-to-site connections, device management interfaces | Which network zones are connected, paths between zones, allowed access sources, and whether traffic is monitored |
| Software supply chain | Source code repositories, pull requests, CI runners, build/deploy pipelines, package registries, dependencies, container images, artifacts, IaC, SaaS integrations | Who or what can trigger pipelines, where code and artifacts come from, what permissions pipeline identities hold, and how integrity is verified |
| Operations and third parties | Support portals, admin tools, vendor accounts, data sync integrations, manual provisioning workflows | Which parties hold access, how long access persists, and how operations are approved and logged |

An entry point can span multiple layers simultaneously. For example, an invoice download endpoint is an entry point at the application layer; it may call a storage API, use a workload identity, and write data to a cloud bucket. When mapping, record each component and the relationships between them rather than lumping everything into a single "application" item.

## 3. How to Find and Record Entry Points

### Step 1: Define System Scope and Boundaries

Specify the environments to examine, such as production, staging, development, cloud accounts, network zones, products, and associated vendors. Identify which systems are in scope, which systems are external dependencies, and who is responsible for each part.

Classify access sources by context:

- **Public:** reachable by any Internet user, even if the feature requires login.
- **Partner:** only integrated systems, accounts, or networks are permitted to access.
- **Internal:** accessible only from the organization's networks or devices.
- **Administrative:** intended for operations, deployment, configuration, or incident handling.
- **Outbound and integration:** the system actively calls other services, sends webhooks, or transfers data externally.

This classification describes how access occurs, not a conclusion that one group is safer than another. Internal entry points can still be reached after an internal account, device, or service is compromised.

### Step 2: Gather from Multiple Authoritative Sources

No single tool sees the entire attack surface. Cross-reference sources appropriate for each layer:

- Asset catalogs, cloud configurations, DNS, load balancers, firewalls, and network management systems to find active servers, addresses, ports, and resources.
- API gateways, reverse proxies, service meshes, and application configurations to find routes, methods, webhooks, and traffic-receiving services.
- Source code, deployment configurations, and infrastructure as code (IaC) to uncover endpoints or resources declared in code that have not yet appeared in operational catalogs.
- IAM systems, SSO, secrets vaults, and authentication logs to enumerate user identities, workload identities, roles, and provisioning flows.
- Code repositories, CI/CD, package registries, SBOMs, and integration catalogs to identify points that can introduce code, dependencies, or artifacts into the release process.
- Access logs, WAF, API gateways, and network monitoring to verify which points are actually used, from which sources, and at what times.

Reconcile desired configuration against running state. Resources present in IaC but not deployed, endpoints still active despite being removed from documentation, or service accounts without an owner are all discrepancies that require investigation. A scan result that fails to find an asset does not prove that the asset does not exist.

### Step 3: Record Enough Information for Assessment

Each entry point should have a stable identifier and at least the following fields:

| Field | Information to record |
|---|---|
| Asset and entry point | Service name, hostname, route, port, account, or trigger |
| Owner | Responsible team and operational point of contact |
| Environment | Production, staging, development, or other environment |
| Exposure | Public, partner, internal, administrative, or outbound |
| Protocol and function | HTTP method, network protocol, trigger event, or provided operation |
| Authentication and permissions | Whether authentication is required, which identities are accepted, and maximum privileges |
| Data | Types of data entering, exiting, or accessible |
| Dependencies and destinations | Downstream services, queues, data stores, APIs, or vendors called next |
| Controls | Input validation, authorization, rate limiting, network segmentation, logging, and alerting |
| Source and verification time | Discovery source, last inspection date, and current status |

Information must be specific enough for another team to locate and verify. For example, "payment API" is too broad; "POST /v1/payment-callback on production, receives webhooks from provider A, verifies signature, writes events to payment-events queue" describes a testable entry point.

### Step 4: Follow Data Flows and Trust Boundaries

An entry point only shows where interaction begins. To understand impact, follow data and permissions from that point to subsequent components.

A **trust boundary** is where data, identities, or permissions cross between two domains with different trust levels. Examples include Internet to corporate network, user to API, API to internal service, workload to cloud control plane, or build pipeline to production environment.

At each boundary, ask:

1. Which actor controls the data or request before it crosses the boundary?
2. By what mechanism does the system verify identity and permissions?
3. How is data validated, normalized, and size-limited?
4. With what permissions does the downstream component receive the data?
5. Can actions crossing the boundary be logged, detected, and traced?

For example, an invoice upload portal may accept files from users, forward them to a processing service, and store the results in object storage. Mark the boundaries between user and application, application and worker, and worker and storage. If the worker has permissions to read the entire bucket or write to multiple other services, a flaw at the upload point could lead to impact beyond the original feature's scope.

The diagram below illustrates how a request traverses multiple boundaries:

```mermaid
flowchart LR
    U["Internet User"] --> B["CDN / WAF"]
    B --> G["API Gateway"]
    G --> A["Application: file upload endpoint"]
    A --> Q["Processing queue"]
    Q --> W["Worker with workload identity"]
    W --> S["Private object storage"]
    W --> D["Database"]
    P["Vendor"] --> H["Webhook"]
    H --> G
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U,P external
    class B,G,A,Q,W,S,D,H internal
```

The diagram is a conceptual example. When applying it to a real system, replace elements with verified assets, flows, and boundaries; do not infer that every system contains these components.

### Step 5: Link Points into Potential Attack Paths

Once you have a list of entry points and data flows, look for chains that could escalate privileges or expand access scope. One approach is to start from a reachable point and trace:

- The triggered functionality or service.
- The identity and permissions used by that component.
- The data resources or management systems accessible by that identity.
- Subsequent connections to other networks, clouds, vendors, or pipelines.
- Preventive, detective, and impact-limiting controls at each step.

For example: partner webhook → event processor → service account with read access to multiple buckets → customer data store. This is an attack path hypothesis that needs verification against actual configurations, permissions, and flows. Documenting paths helps security teams see cumulative risk across multiple components rather than evaluating each endpoint in isolation.

## 4. Prioritizing Entry Points for Hardening

Not all entry points carry equal risk. Prioritize based on reachability, criticality of underlying assets, and effectiveness of existing controls.

Factors to consider:

- **Reachability:** public entry point, reachable from a partner network, or only from a controlled internal zone.
- **Identity and permissions:** whether authentication exists, whether permissions exceed functional necessity, and whether shared accounts or long-lived credentials are used.
- **Data and impact:** sensitive data, financial functions, control systems, or potential availability impact.
- **Connectivity:** which services the entry point can call, which secrets it uses, and how many trust boundaries it crosses.
- **Exploitability and controls:** whether data is validated, authorized, and rate-limited; whether logging, alerting, and isolation capabilities exist.
- **Information certainty:** whether the entry point has been directly verified or merely inferred from outdated documentation.

A qualitative High / Medium / Low scale can be used for each factor, accompanied by rationale and evidence. Avoid fabricating false numerical precision when input data is unreliable. Public entry points that require no authentication, handle sensitive data, or trigger high-privilege components generally require review first.

Example prioritization order:

| Entry point | Assessment | Priority action |
|---|---|---|
| Public file upload endpoint forwarding files to an overly privileged worker | High reachability; path to data and cloud identity | Check authentication/authorization, restrict file types and sizes, isolate processing, narrow worker permissions |
| VPN-only admin portal using legacy unreviewed admin accounts | Not directly public but carries high impact potential | Enforce MFA, review privileged groups, restrict source access, and log actions |
| Public health endpoint returning only liveness status without leaking system details | Broadly reachable but returned functionality and data are limited | Verify response content, maintain monitoring, and reassess if the endpoint changes |
| CI runner accepting code from pull requests with production deployment permissions | External code trigger can connect to deployment permissions | Isolate untrusted runners, restrict secrets, require approvals, and verify artifacts before release |

Priorities must be updated when exposure, permissions, data, or controls change. An entry point previously rated low can become critical after being connected to a new service or granted additional permissions.

## 5. Reducing the Attack Surface at Each Layer

Reducing the attack surface means eliminating unnecessary entry points, narrowing the capabilities each point offers, and limiting impact if a point is abused.

| Layer | Practical hardening measures |
|---|---|
| Applications and APIs | Remove unused routes, methods, and features; require appropriate authentication; enforce object-level authorization; validate input data; enforce size and rate limits; disable debug and internal API documentation in public environments |
| Cloud and infrastructure | Close unnecessary public resources; use private endpoints where appropriate; restrict ingress/egress; narrow IAM permissions; separate environments; protect the control plane and manage configurations with reviewed IaC |
| Identity | Enable MFA for sensitive access; use dedicated workload identities; grant least-privilege and time-bound access; rotate and revoke secrets; review inactive accounts and recovery workflows |
| Network | Segment network zones; open only required ports and sources; restrict administrative paths; control service-to-service connections; log cross-boundary traffic |
| Supply chain | Protect branches and pipelines; restrict runner permissions; pin and audit dependencies; manage secrets; generate and verify SBOMs, signatures, or artifact provenance; control registry write permissions |
| Third parties and operations | Review integration permissions; limit shared data; set expiration for vendor access; record approvals and administrative actions; revoke connections when no longer needed |

Before closing an entry point, verify its owner and active dependencies to avoid disrupting business operations. After making changes, retest from the appropriate access source perspective and confirm that legitimate functionality continues to work. Every exception should have an owner, justification, compensating controls, and a review date.

## 6. Maintaining the Entry Point Map Through Changes

An attack surface map quickly becomes outdated if built only once. Tie updates to events that alter reachability or permissions:

- Creating new services, hostnames, API routes, cloud accounts, or network zones.
- Changing firewalls, ingress, IAM roles, SSO configurations, or integration permissions.
- Adding webhooks, vendors, packages, container images, or pipelines.
- Releasing new features, migrating data to other stores, or modifying processing flows.
- Decommissioning services, accounts, certificates, tokens, or connections no longer needed.

Periodically reconcile the catalog with running state and access logs. For each discrepancy, determine whether it is an unrecorded new asset, an unretired legacy asset, an out-of-band configuration change, or stale inventory data. Track metrics such as the number of unowned entry points, unapproved public resources, overly privileged identities, overdue exceptions, and time from detection to remediation.

A record should only transition to resolved status when backed by evidence: configuration changed, permissions narrowed, entry point closed, or compensating controls verified. Deleting a row from an inventory spreadsheet without checking actual state does not reduce the attack surface.

## 7. Applied Example: Reviewing an Order Portal

Suppose an ordering service has a public website, mobile app API, payment webhook, admin portal, invoice processing worker, and deployment pipeline. An initial review might record:

| Entry point | Access source | Downstream flow to inspect |
|---|---|---|
| Login and password reset | Internet | Identity service, login sessions, recovery workflow |
| Order creation API | Internet via API gateway | Order ownership checks, order service, database |
| Payment webhook | Payment provider | Signature verification, replay protection, event queue |
| Invoice upload | Logged-in users | File validation, worker, object storage |
| Admin portal | VPN and admin group | SSO, MFA, admin permissions, and audit logs |
| Deployment pipeline | Code repo and CI/CD | Runner permissions, secrets, artifacts, and production deployment rights |

The review team does not stop at confirming the six entry points exist. For the order creation API, the team checks whether a user can read or modify another user's orders. For the webhook, the team verifies the sender and replay protection. For the invoice worker, the team checks whether the cloud identity only has access to the required storage area. For the pipeline, the team determines whether pull requests from untrusted sources can access secrets or trigger deployments.

The outcome is an inventory with owners, trust boundaries, associated data and permissions, hypothetical attack paths, verification evidence, and remediation actions. This inventory helps the team choose the right points to harden and scope subsequent testing.

## 8. Self-Check

Upon completing entry point identification, ask yourself:

1. Which points allow external actors, partners, internal users, or workloads to interact with the system?
2. Which protocol, identity, and permissions does each entry point use; is there a clear owner?
3. Which trust boundaries does data cross before reaching services or data stores?
4. Which components can an entry point trigger, and what permissions do those components hold?
5. Which points are currently public or highly privileged but no longer needed?
6. What evidence confirms that an entry point has been closed or hardened?
7. Which change events should trigger an update to the map?

If you cannot answer a question yet, record the missing information, the source to verify, and the responsible person. A useful entry point map must reflect the running system, highlight paths to critical assets, and support verifiable hardening decisions.
# Where Attackers Can Enter

The *attack surface* is the collection of assets, interfaces, and interaction points through which an actor can access, send data to, request operations from, or impact a system. Each entry point can create an opportunity for unauthorized access, data exposure, configuration changes, service disruption, or lateral movement to other components.

The attack surface is more than just open network ports. It includes login pages, APIs, file upload features, administrative accounts, service identities, cloud permissions, partner connections, deployment pipelines, software libraries, and legacy resources that remain reachable. An entry point may sit directly on the Internet or be reachable only after an account, workstation, or intermediary service is compromised.

In security design, defining the attack surface helps answer three practical questions: what does the system have, who or which component can reach them, and from an entry point, which assets or data can be reached. With those answers, development and operations teams can prioritize hardening in the right places, test within authorized scope, and recognize when the surface changes.

## Distinguishing Related Concepts

The terms below are related but describe different parts of a security problem:

| Concept | Meaning | Example |
|---|---|---|
| Asset | A valuable component to protect or keep operational | Payment API, customer database, cloud account, source code repository |
| Entry point | An interface or mechanism allowing an actor to interact with an asset | Login endpoint, webhook, VPN gateway, cloud admin console |
| Attack vector | How an actor leverages an entry point or condition to carry out an attack | Abusing a stolen login session, sending invalid data through an API |
| Vulnerability | A weakness in design, code, configuration, or operations that can be exploited | API missing per-record authorization checks, service using an outdated library version |
| Attack path | A sequence of steps connecting multiple entry points, permissions, and components to reach a target | Compromised vendor account → deployment pipeline → application runtime → customer data |
| Attack surface | The full scope of assets and interaction points that can be impacted | The collection of applications, APIs, identities, infrastructure, integrations, and pipelines of a service |

An entry point is not necessarily a vulnerability. For instance, a login endpoint is a valid and necessary entry point; it becomes high-risk if authentication, login attempt rate limiting, session management, or account recovery workflows have weaknesses. Conversely, a vulnerability in a component unreachable via any path in the threat model may carry a different priority than a similar vulnerability in a public service.

## Areas That Form the Attack Surface

A modern system typically spans multiple layers. Inventorying only servers and IP addresses will miss logical interfaces, identities, and deployment paths that can lead to the same asset.

| Area | Common entry points | What to inventory |
|---|---|---|
| Web and mobile applications | Login, registration, password reset, file upload, search, data import/export, admin features, WebSocket connections | Business flows, accepted data types, input validation, authorization, session management, application versions |
| APIs and integrations | REST, GraphQL, internal APIs, webhooks, OAuth callbacks, partner endpoints | Paths and methods, authentication mechanisms, token scopes, object-level permissions, rate limits, webhook signature verification |
| Identity and access | User accounts, admin accounts, service accounts, SSO, OAuth/OIDC, SCIM, VPN, access keys | Owners, account lifecycle, MFA, granted permissions, credential lifetimes, revocation and recovery workflows |
| Cloud and runtime platforms | Load balancers, virtual machines, containers, Kubernetes API, storage repositories, databases, management consoles, secrets management services | Public resources, IAM policies, network configurations, workload permissions, encryption, backup and logging configurations |
| Network | DNS, IP addresses, service ports, ingress/egress, VPN, bastion, management networks, inter-zone connections | Routable scope, firewall rules, network segmentation, administrative protocols, and outbound connection paths |
| Software supply chain | Source code repositories, CI/CD runners, package registries, container images, build systems, third-party vendors and tools | Write and approval rights, artifact provenance, dependencies, pipeline secrets, signatures, and update processes |
| Operations and support | Support portals, observability tools, device management systems, contractor accounts, incident handling interfaces | Operational roles, remote access rights, viewed or exported data, how actions are logged and approved |

Entry points can be categorized by reachability:

- **External:** accessible from the Internet, such as public websites, partner APIs, VPN gateways, or DNS pointing to services.
- **Internal:** accessible only from authorized networks, devices, or identities. "Internal" does not mean safe; a compromised workstation or internal account can expose these entry points.
- **Partner and third-party:** reached through inter-organizational connections, vendor accounts, SaaS applications, webhooks, or shared software components.
- **Administrative and deployment:** typically hold broad authority to impact configuration, source code, or runtime environments, and therefore must be treated as a critical part of the attack surface.

## Attack Surface, Data Flows, and Trust Boundaries

An entry point only shows where an interaction begins. To understand impact, you need to trace data and permissions from that point to downstream components.

A **data flow** describes where data originates, which components it traverses, where it is processed or stored, and to whom it is sent. A **trust boundary** is where data, identities, or permissions cross into a domain with a different trust level, such as from a customer's browser into an API, from an application service to a payment provider, or from a build pipeline into the production environment.

The conceptual diagram below illustrates a SaaS application. Arrows represent interaction or data flows; boxes represent domains to examine for permissions and trust levels.

```mermaid
flowchart LR
    U[Internet Users] --> EDGE[WAF / Load balancer]
    EDGE --> WEB[Web application]
    EDGE --> API[Public API]
    IDP[Identity provider] <--> WEB
    IDP <--> API
    WEB --> SVC[Business service]
    API --> SVC
    SVC --> DB[(Database)]
    SVC <--> PAY[Payment partner]
    DEV[Source repo and CI/CD] --> DEPLOY[Deployment environment]
    DEPLOY --> WEB
    DEPLOY --> API
```

When reading the diagram, ask questions at each boundary:

1. Which actor can send requests or data across this boundary?
2. Which identity is verified, and which permissions are checked before the operation executes?
3. What sensitive data passes through, is persisted, or is forwarded?
4. Does the receiving component validate format, size, sender origin, and business context?
5. If this component is compromised, which downstream assets can it access?

For example, a payment webhook may be a partner entry point. Verifying sender origin and signature checks message authenticity; checking transaction ID, status, and idempotency prevents erroneous business processing. Next, permissions of the webhook processing service must be constrained so an incident at this entry point does not automatically permit reading all data or modifying system configuration.

## How to Map the Attack Surface

Mapping should start from the service scope and be updated as architecture evolves. You can follow this process:

### 1. Define Scope and Protection Objectives

Specify which systems are in scope, which environments are examined (development, staging, production), network zones, cloud accounts, DNS domains, SaaS applications, vendors, and responsible teams. Identify critical data or operations needing protection, such as customer data, transactions, credentials, API availability, and software deployment capabilities.

Scope must be specific enough for the team to inventory and test. If a component is managed by a third party, record the dependency and current visibility; do not assume the organization's testing authorization covers vendor infrastructure.

### 2. Inventory Assets

Collect assets from multiple sources suited to the system: service catalogs, cloud configurations, DNS and certificates, routers or firewalls, API gateways, identity systems, source code repositories, pipelines, registries, observability tools, and vendor lists.

Each record should minimally contain these fields:

| Field | Question to answer |
|---|---|
| Asset name and type | Which application, API, account, workload, data store, or tool is this? |
| Owner | Which team or individual is accountable? |
| Environment and location | Where does the asset reside, and which environment does it belong to? |
| Reachability | Public, internal, partner-only, or admin-only? |
| Data and criticality | What data does the asset process, and what is the impact if confidentiality, integrity, or availability is lost? |
| Identities and permissions | Which accounts or services can access it, and with what permissions? |
| Dependencies | Which components does the asset call or receive data from? |
| Status | Active, temporary, pending retirement, or unowned? |

Cross-referencing multiple sources helps uncover forgotten assets, still-public test resources, orphaned service accounts, and legacy domains or endpoints still active.

### 3. Enumerate Entry Points per Asset

For each application or service, list the interfaces an actor can interact with. Do not merely write the product name. Record endpoints, login flows, features, protocols, user groups, token types, required permissions, and access restrictions.

For example, an API may have customer-facing endpoints, admin endpoints, webhooks, and internal APIs. They might run on the same platform yet have different reachability, data, and authorization requirements. Separating them into distinct entry points makes permission checking and prioritization more accurate.

### 4. Map Data Flows and Trust Boundaries

Connect entry points to processing services, data stores, identity systems, and third parties. Mark where data crosses boundaries, where privileges are elevated or transformed, and where one component can invoke another. For critical flows, note sensitive data, protocols, authentication mechanisms, and processing purposes.

### 5. Identify Plausible Attack Paths

Look for chains linking entry points to valuable targets. For example:

- A compromised user account could access a data export feature if business authorization is insufficiently checked.
- An overly scoped service account key could grant access to more cloud resources than needed.
- Write access to a source repository or pipeline could affect artifacts deployed to production.
- A vendor support account could open a path into operational tools if remote access permissions are unrestricted.

These are hypotheses for evaluation and controlled testing, not conclusions that the system definitely has vulnerabilities. Verify each link: reachability, authentication, authorization, configuration, controls, and detection capability.

### 6. Verify and Maintain the Map

Reconcile the map against actual configurations and asset owners. Record data sources, inspection timestamps, verification status, and remaining unknowns. Automate change detection where possible, while still requiring accountable people to confirm assets, purposes, and criticality.

## Example: Mapping a SaaS Service

Suppose an order management service has a web interface, a mobile app API, login via an identity provider, a cloud database, a payment integration, and a CI/CD pipeline.

| Asset | Entry points | Related permissions or data | Priority questions |
|---|---|---|---|
| Web interface | Login, password reset, invoice download | User sessions, order data | Is MFA enabled for privileged accounts? Are sessions revoked on logout or account lock? |
| Order API | Endpoints to read, create, and update orders | User tokens, customer data | Does every operation check permissions on the specific order? |
| Payment integration | Partner webhook | Transaction status, order ID | Are messages verified and safely idempotent? |
| Cloud | Console, IAM, workloads, and data stores | Admin privileges, service keys, stored data | Which resources are public? Do workload roles follow least privilege? |
| CI/CD | Code repo, runners, registry, and deployment step | Source code, secrets, production artifacts | Who can change the pipeline and approve deployments? Are artifacts traceable? |

From this table, the team can trace access paths. For instance, the API accepts tokens from the identity provider, checks permissions, and calls the order service to read the database. Meanwhile, the pipeline has permission to deploy the API to the cloud. These two paths have different targets and controls: the API path focuses on authentication, authorization, and data; the deployment path focuses on repository permissions, secrets, build approvals, and workload privileges.

## Prioritizing Attack Surface Reduction

Not every entry point carries the same risk. Prioritization should be based on reachability, asset criticality, data sensitivity, privileges reachable via the entry point, weakness of existing controls, and incident detection capability.

Cases that typically warrant early review include:

- Administrative interfaces or sensitive services reachable from the Internet.
- Login, account recovery, token issuance, and session management flows.
- APIs processing sensitive data or performing high-impact operations.
- Service identities, access keys, and cloud roles with broad permissions.
- Code repositories, runners, registries, and pipelines capable of affecting production.
- Public resources, legacy services, unowned endpoints, or unused integrations.

To reduce risk, layered measures can be applied:

1. **Remove unnecessary entry points:** retire legacy services, delete unused endpoints and accounts, revoke obsolete keys, close administrative ports that do not need public exposure.
2. **Restrict reachability:** place services behind appropriate gateways, restrict access sources, segment networks, and separate administrative planes from user flows.
3. **Protect identities:** enable MFA for critical accounts, use dedicated workload identities, constrain token scopes and lifetimes, review permissions periodically, and revoke permissions when no longer needed.
4. **Control data and operations:** authenticate every request, enforce server-side authorization per resource and action, verify webhooks, validate input data, and apply appropriate size or rate limits.
5. **Harden cloud and networks:** use secure configurations, least privilege, encryption, centralized secrets management, explicit ingress/egress rules, and logging for administrative actions.
6. **Protect the supply chain:** restrict write and approval rights, vet dependencies, protect runners and secrets, verify artifact provenance, and sign and verify artifacts before deployment.
7. **Increase detection capability:** log authentication and privileged operations, monitor configuration and permission changes, alert on anomalous access, and ensure logs can be correlated during investigations.

Reducing the attack surface does not mean deleting every interface. A product needs APIs and integrations to function. The goal is to keep only entry points with clear business justification, assigned owners, commensurate controls, and observability.

## Testing the Attack Surface Within Authorized Scope

Testing should be grounded in the map and approved scope. Before executing, clearly define assets, environments, time windows, test origins, permitted activities, load limits, and incident response contacts. For partner or third-party services, confirm corresponding testing authorization.

A testing cycle may include:

- Confirming whether actual assets and entry points match the catalog.
- Checking authentication, authorization, network configuration, and reachability per defined role.
- Reviewing legacy endpoints, unowned accounts, excess permissions, and public cloud resources.
- Checking sensitive data flows, logs, alerts, and permission revocation capability.
- Recording evidence, impact severity, safe reproduction conditions, remediation owner, and target due date.

Test results should clearly distinguish verified findings, hypotheses needing further investigation, and scope limitations. A "no findings" result reflects only the assets, point in time, and techniques actually tested.

## Tracking Changes to the Attack Surface

The attack surface evolves alongside the product and operational environment. A release can add endpoints; a DNS change can expose a service to the Internet; a new IAM role can expand permissions; a new vendor can create a data connection; a new pipeline can add a deployment path.

Changes that should be tracked include:

- Domains, certificates, IP addresses, ports, and endpoints appearing or disappearing.
- Cloud resources created, moved across regions, switched to public status, or altered in IAM policies.
- User accounts, service accounts, OAuth apps, and special privileges granted or revoked.
- New APIs, webhooks, partner integrations, and data flows.
- Changes to source repositories, runners, dependencies, images, and deployment permissions.
- Unowned assets, resources persisting longer than expected, or services no longer in use.

Every significant change should be linked to an approver, owner, purpose, timestamp, and controls. When a new entry point is added, update the map and reassess paths to critical data or privileges. When an entry point is removed, verify that associated DNS, keys, accounts, permissions, and resources have also been revoked.

Useful metrics for tracking trends include the number of unowned assets, unconfirmed public endpoints, privileged accounts without MFA, overly broad permissions, unaddressed legacy resources, and mean time from change detection to evaluation. Metrics must be tied to clear objectives and scope; reducing entry point counts does not automatically prove a system is safer if remaining entry points still retain overly broad permissions.

## Common Misconceptions

- **Scanning network ports alone constitutes a complete inventory.** This can miss logical APIs, identity permissions, SaaS apps, pipelines, webhooks, and interfaces reachable only after authentication.
- **Internal services are not part of the attack surface.** An internal service can still be reached after another device, account, or workload is compromised.
- **Having authentication means being secure.** Authentication answers "who is accessing"; authorization must still answer "what are they allowed to do on which resource."
- **Assets without known vulnerabilities do not need management.** Assets can still be misconfigured, over-privileged, or serve as stepping stones to other components.
- **A one-time map is sufficient.** The surface changes with source code, configurations, identities, vendors, and runtime environments; stale catalogs create a false sense of security.
- **All entry points share the same priority.** Reachability, permissions, data, impact, and existing controls must be weighed to allocate resources appropriately.

## Self-Check

1. Is a legitimate login endpoint inherently a vulnerability? Why or why not?
2. Why should an internal-network-only API still be included in the attack surface map?
3. When a webhook receives messages from a partner, which trust boundaries and controls should be examined?
4. Why can write access to a CI/CD pipeline create a path to the production environment?
5. Which changes in DNS, IAM, cloud, or integrations should trigger a re-evaluation of the map?

## Conclusion

The attack surface is the picture of assets and every point where an actor can interact with a system. This picture is valuable only when entry points are connected to identities, permissions, data flows, trust boundaries, and paths to critical assets. A sound process starts with clear scope, builds an owned inventory, verifies entry points, prioritizes by risk, removes unnecessary permissions and interfaces, and updates continuously as the system changes.
