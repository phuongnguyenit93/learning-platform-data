# Drawing the Web App Attack Surface

## Learning Objectives

After this lesson, you can:

- Explain the attack surface of a web application and the purpose of an attack surface diagram.
- Identify scope, actors, assets, entry points, components, data stores, integrations, and trust boundaries.
- Gather information from architecture, DNS, gateways, API inventories, code, cloud, and telemetry.
- Draw architecture and data flow diagrams in sufficient detail for security review.
- Identify public endpoints, administrative interfaces, APIs, identity flows, uploads/downloads, and third-party dependencies.
- Map threats, controls, and attack paths onto each component or flow.
- Verify the diagram with evidence, mark assumptions, and update it as the system changes.

## 1. Context: Why Draw an Attack Surface?

A web application is rarely just a single web server. Users may access it via domains, CDNs, WAFs, load balancers, reverse proxies, or API gateways; the frontend calls multiple APIs; the backend uses identity providers, databases, caches, object storage, message brokers, and vendor services. The system also includes staging environments, administrative interfaces, health/metrics endpoints, CI/CD pipelines, and operational channels.

Looking only at web pages or a server list misses many entry points and data paths. An old API may still be used by mobile clients; a storage bucket may be directly accessible; a webhook may receive requests from a vendor; a service identity may access a database over an internal network path. These relationships determine the actual attack surface.

**Web app attack surface** is the set of interaction points, assets, services, identities, data flows, and trust boundaries through which users, systems, or external entities can affect the application. Drawing the attack surface is the process of modeling those components and relationships in a verifiable diagram.

In module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, the diagram helps to:

- Show which entry points the application exposes.
- Identify which actors send data to which components and data stores.
- Distinguish public, partner, application, data, and management zones.
- Identify trust boundaries and privilege transition points.
- Link vulnerability findings to assets and attack paths.
- Determine where controls, monitoring, and testing are needed.
- Discover components, endpoints, or dependencies without an owner.

The diagram is not proof that the system is secure. It is a model for asking questions, verifying against configuration/runtime evidence, and tracking changes.

## 2. Attack Surface and Related Concepts

### 2.1 Attack Surface

The attack surface consists of points where an actor can interact with the system or influence its state, data, and behavior. For a web app, those points may include:

- Domains, subdomains, IPs, ports, listeners, and TLS endpoints.
- Web pages, forms, routes, API endpoints, and HTTP methods.
- Authentication, sessions, tokens, password reset, and account recovery.
- Uploads, downloads, exports, imports, webhooks, and callbacks.
- Admin, debug, health, metrics, and management endpoints.
- Inter-microservice APIs and service identities.
- Databases, caches, object storage, queues, and search indexes.
- CI/CD, source repositories, package registries, and deployment interfaces.
- SaaS, analytics, payment, email/SMS, and external integrations.

### 2.2 Entry Point

An entry point is a point where an actor or another system initiates interaction with the application. Examples: HTTPS public ingress, API gateway, SSO callback, webhook endpoint, VPN, admin console, or service-to-service listener.

A single hostname does not necessarily correspond to a single entry point. One host may route multiple paths to multiple services; one API gateway may have multiple listeners or routes; one endpoint may be called from multiple trust zones.

### 2.3 Trust Boundary

A trust boundary is a boundary where data, requests, or privileges cross from a zone with one trust/policy level to another. Examples:

- Internet to public ingress.
- Browser to backend API.
- Partner network to integration gateway.
- Application service to database.
- Workload identity to cloud control plane.
- CI/CD runner to production deployment.
- SaaS vendor to webhook receiver.

At each boundary, identify who sends, who receives, what data crosses, how identity is verified, and which controls apply.

### 2.4 Data Flow and Attack Path

A data flow describes which components data or requests travel through. An attack path describes a sequence of steps an actor can leverage to achieve an objective, for example from a public API to a service identity and then to a database.

A good attack surface diagram shows both legitimate flows and points that can be abused. Do not assume a connection implies access rights; explicitly document authentication, authorization, and network policy.

## 3. Defining Scope Before Drawing

Before creating the diagram, agree on the scope to avoid missing assets or including the wrong ones in the model.

### 3.1 Application Scope

Document:

- Application name, service owner, and business owner.
- Domains, subdomains, hostnames, API hosts, and environments.
- Production, staging, development, test, and disaster recovery.
- Cloud accounts, subscriptions, projects, regions, clusters, or network zones.
- Frontend, backend, APIs, admin, workers, and scheduled jobs.
- Data stores, file storage, backups, and messaging infrastructure.
- Identity providers, SSO, service identities, and privileged accounts.
- Vendors, SaaS, payment, email, analytics, and partner integrations.

### 3.2 In Scope and Out of Scope

Clearly mark which components are approved for review and which are shown only as dependencies. For example, a web app calling a payment provider may need the provider and data flow drawn, while directly testing the provider may be outside granted authorization.

Do not expand scope simply because a hostname, IP, or dependency is discovered while drawing. Record the relationship, owner, and questions to verify; any active testing must comply with authorization.

### 3.3 Diagram Objective

Choose a specific objective:

- External attack surface: entry points from the Internet and partners.
- Internal attack surface: services, ports, and flows between zones.
- Identity attack surface: users, roles, tokens, service identities, and permissions.
- Data attack surface: sources, storage locations, processing locations, and data sharing destinations.
- Management/operations surface: admin, CI/CD, monitoring, and control plane.
- End-to-end application surface: combining the layers above for a business workflow.

A diagram set may have multiple views. Do not cram every detail into one figure and make relationships unreadable.

## 4. Gathering Information to Build the Diagram

Combine documentation, configuration, and runtime evidence. Do not rely solely on an outdated architecture diagram.

### 4.1 Architecture Documentation and Service Catalog

Collect architecture diagrams, deployment diagrams, API specifications, data flow diagrams, service catalogs, owners, criticality, RTO/RPO, and dependencies. Record versions, update timestamps, and confirmers.

### 4.2 DNS, Certificates, and Edge Configuration

Cross-check domains/subdomains, A/AAAA/CNAME records, certificate SANs, CDN, WAF, load balancers, reverse proxies, and API gateways. Identify listeners, routing rules, TLS termination, and backend targets.

### 4.3 Cloud and Network Configuration

Collect resource inventories, VPCs/VNets, subnets, routes, firewalls, security groups, network ACLs, private endpoints, NAT, peering, ingress, and egress policies. Identify public IPs, private IPs, IPv6, and administrative paths.

### 4.4 Application/API Inventory

Use route lists, OpenAPI, gateway routes, browser traffic, and authorized application logs to identify paths, methods, versions, auth requirements, inputs/outputs, and consumers. Separate public, internal, admin, and legacy endpoints.

### 4.5 Identity and Secrets

Identify identity providers, OAuth/OIDC flows, SAML, session stores, MFA, roles, groups, service accounts, workload identities, secret managers, API keys, and certificates. Document permission relationships at enough detail to understand access paths.

### 4.6 Data Stores and Data Flows

Cross-check databases, caches, object storage, file shares, queues, search, backups, and analytics. Document data types, classification, encryption, retention, replication, and consumers.

### 4.7 Runtime Telemetry

Access logs, traces, flow logs, WAF logs, service mesh, DNS resolvers, and audit events can confirm actual connections. Note observation window limits and mask sensitive data.

## 5. Identifying Actors and Assets

### 5.1 Actors

Actors are users or systems interacting with the application:

- Anonymous visitor.
- Customer or end user.
- Support/operator.
- Administrator.
- Partner application.
- Mobile/desktop client.
- Internal service or background worker.
- Vendor/SaaS integration.
- CI/CD automation identity.

Each actor has different goals, credentials, privileges, and network zones. Do not merge all authenticated actors into one group if they have different roles or tenants.

### 5.2 Assets

Asset groups to represent:

- Business applications and microservices.
- Domains, APIs, listeners, and network endpoints.
- Identities, roles, tokens, and secrets.
- Databases, buckets, queues, and file stores.
- Containers, VMs, clusters, functions, and managed services.
- Repositories, artifacts, build runners, and deployment targets.
- Certificates, DNS zones, and cloud control plane.

Attach asset IDs or canonical names from the inventory if available. If unverified, label as unknown and record the source to check.

## 6. Drawing Web App Architecture Layers

A diagram can be organized into layers from outside to inside:

1. Actors and clients.
2. DNS, Internet edge, CDN, WAF, and load balancers.
3. Reverse proxies, ingress, and API gateways.
4. Frontend/web application.
5. Backend/API and business services.
6. Identity, session, and authorization services.
7. Data stores and messaging infrastructure.
8. External/vendor integrations.
9. Management, monitoring, and CI/CD.

Not every application has all of these layers. Only represent components with evidence or mark assumptions.

~~~mermaid
flowchart TB
    U[Customer / Browser / Mobile] --> DNS[Public DNS]
    DNS --> EDGE[CDN / WAF / Load Balancer]
    EDGE --> GW[Ingress / API Gateway]
    GW --> WEB[Web Frontend]
    GW --> API[Application API]
    WEB --> API
    API --> IDP[Identity Provider]
    API --> DB[(Application Database)]
    API --> OBJ[(Object Storage)]
    API --> MQ[Message Broker]
    MQ --> WORKER[Background Worker]
    WORKER --> VENDOR[Email / Payment Vendor]
    OPS[Admin / Operations] --> MGMT[Management Gateway]
    MGMT --> API
    CI[CI/CD Pipeline] --> DEPLOY[Deployment Platform]
    DEPLOY --> WEB
    DEPLOY --> API
~~~

The diagram above is a general example. When building a real diagram, replace nodes with verified assets, and clearly record environments, owners, and trust boundaries. If the frontend is served directly via CDN or the backend has multiple gateways, represent the actual routing.

## 7. Identifying Entry Points and Interfaces

For each entry point, record:

- Hostname, IP, port, and protocol.
- Public, partner, internal, or management exposure.
- Listeners and routing rules.
- Authentication and authorization.
- Rate limits, WAF, API policies, and TLS.
- Consumers and business functions.
- Owner, environment, and lifecycle status.

Commonly missed entry points:

- Old API versions or routes not shown in menus.
- Admin/debug/health/metrics endpoints.
- Upload/import/export endpoints.
- Webhooks and callbacks.
- SSO redirect URIs and identity federation endpoints.
- WebSockets or real-time protocols.
- IPv6 listeners and UDP/QUIC endpoints.
- Direct backend access bypassing the gateway.
- Service-to-service listeners in private networks.

### Sample Entry Point Table

| ID | Entry point | Actor | Exposure | Function | Controls to verify |
|---|---|---|---|---|---|
| EP-01 | HTTPS public website | Visitor/customer | Public | Frontend | TLS, WAF, session, input validation |
| EP-02 | REST API gateway | Web/mobile client | Public | Business API | OAuth, authorization, rate limit |
| EP-03 | SSO callback | Identity provider | Public | Authentication callback | State/nonce, redirect validation |
| EP-04 | Admin portal | Operator | Management | Administration | MFA, privileged access, source restriction |
| EP-05 | Webhook receiver | Vendor | Partner | Event ingestion | Signature, replay protection, schema validation |
| EP-06 | Internal service listener | Backend workload | Internal | Service-to-service | Workload identity, mTLS, network policy |

The table is an illustrative example. Do not assign exposure solely from the endpoint name; verify DNS, routing, firewalls, and network paths.

## 8. Drawing Data Flows and Trust Boundaries

A data flow diagram should show:

- Source and destination.
- Initiating actor or process.
- Protocol and direction.
- Data type and classification.
- Identity or credential used.
- Trust boundaries crossed.
- Authentication, authorization, encryption, validation, and logging controls.

### 8.1 Web Request Flow

Example flow of a customer viewing an order:

1. Browser resolves the hostname via DNS.
2. Request passes through CDN/WAF and load balancer.
3. API gateway validates the token or forwards the request to identity validation.
4. Order API identifies the principal and tenant.
5. Service checks object ownership.
6. Service reads the database and returns filtered data.
7. An audit event is logged and a trace ID is returned to the client.

~~~mermaid
sequenceDiagram
    participant C as Customer Browser
    participant E as CDN/WAF/Gateway
    participant I as Identity Provider
    participant A as Order API
    participant D as Orders DB
    C->>E: HTTPS request + access token
    E->>A: Forward request
    A->>I: Validate token / claims
    I-->>A: Principal and claims
    A->>A: Check tenant and object authorization
    A->>D: Read permitted order
    D-->>A: Order data
    A-->>E: Filtered response
    E-->>C: HTTPS response
~~~

### 8.2 Sensitive Data Flows

For PII, payment data, credentials, or files:

- Identify where data is created, read, processed, stored, transmitted, and deleted.
- Record encryption in transit and at rest.
- Identify who has permission to read, modify, export, or share.
- Check whether logs accidentally capture payloads or secrets.
- Identify backups, replicas, analytics, and vendor copies.
- Record retention and deletion lifecycle.

### 8.3 Trust Boundaries

Clearly mark boundaries on the diagram, for example:

- Internet / public zone.
- Edge / DMZ.
- Application zone.
- Data zone.
- Management zone.
- Partner/vendor boundary.
- Cloud account/project boundary.
- CI/CD to production boundary.

At each boundary, state the enforced controls. For example, from the public zone to the application zone there are WAF, gateway authentication, and rate limits; from the application zone to the data zone there are network policies, workload identities, and database authorization.

## 9. Identity and Privilege Flows

Web apps involve multiple types of identities. The diagram should distinguish:

- Human user identity.
- Sessions and access tokens.
- Administrator/privileged identity.
- Service accounts and workload identities.
- CI/CD automation identity.
- Vendor integration identity.

For each identity, record:

- Issuer and authentication mechanism.
- Roles, scopes, audience, and tenant.
- Token lifetime and revocation mechanism.
- Where secrets/keys are stored and issued.
- Which services trust that identity.
- Permissions to APIs, databases, storage, or the control plane.

A user token may only call an API, while the API service identity holds broad permissions to databases or cloud storage. This is a critical privilege transition point in an attack path. Do not draw just a single arrow "API accesses DB"; record the identity and permissions in between.

## 10. Identifying Dependencies and Third-Party Integrations

Dependencies can create new trust boundaries:

- Payment gateways.
- Email/SMS providers.
- Identity/social login providers.
- Analytics, tag managers, and advertising scripts.
- CDN, WAF, and managed hosting.
- Object storage or document processing services.
- Partner APIs, webhooks, and data exchanges.
- Package registries, source hosting, and CI/CD services.

For each dependency, record the provider, internal owner, data sent/received, authentication, network direction, contract/scope, and fallback plan when the vendor is unavailable.

Do not draw a vendor as a default-trusted internal component. Mark the external boundary and controls such as TLS, token scope, signature validation, allowlists, data minimization, and auditing.

## 11. Drawing Attack Paths on the Diagram

An attack path is a sequence of steps an actor could traverse to achieve an objective. Each path should indicate:

1. Starting actor or point.
2. Entry point.
3. Weakness or exploitation precondition.
4. Identity/privilege obtained.
5. Trust boundaries crossed.
6. Target asset or data store.
7. Potential impact.
8. Controls preventing or detecting each step.

### Attack Path Example

A public API with an object authorization flaw can create a path:

~~~mermaid
flowchart LR
    A[External customer] --> B[Public API]
    B --> C[Missing object authorization]
    C --> D[Order Service identity]
    D --> E[(Orders Database)]
    E --> F[Other tenant data]
~~~

This is an illustrative scenario. In an actual assessment, verify service permissions, database policies, tenant isolation, and test evidence. Do not infer that an authorization bug necessarily grants access to the entire database.

### Distinguishing Legitimate Paths from Risky Paths

A connection may be required for business functionality yet still require controls. For example, an API must read the database; risk arises when a caller can make the API read out-of-scope objects or when the service identity is overly permissive.

The diagram should show:

- Legitimate flows and intended controls.
- Verified weaknesses or bypasses.
- Target assets and sensitivity levels.
- Blast radius if the path succeeds.

## 12. Applying STRIDE to Review the Diagram

STRIDE categorizes threats into six groups. Use it to ask questions across each component and data flow:

| Category | Web App Question | Example |
|---|---|---|
| Spoofing | Can an actor impersonate a user, service, or webhook sender? | Weak token validation, webhook without signature verification. |
| Tampering | Can data or configuration be modified without authorization? | Mass assignment, replaced CI/CD artifact. |
| Repudiation | Can an action be denied due to missing audit trails? | Admin change without actor or request ID logged. |
| Information disclosure | Can data be exposed via APIs, logs, storage, or errors? | BOLA, public bucket, verbose errors. |
| Denial of service | Can an endpoint or dependency have its resources exhausted? | Unbounded query, large upload, queue flood. |
| Elevation of privilege | Can an actor gain higher privileges? | Broken function-level authorization, overly broad service role. |

STRIDE helps generate a threat list for review, but does not automatically confirm vulnerabilities. Each threat must be evaluated by architecture, preconditions, controls, and evidence.

## 13. Attaching Controls to the Diagram

Do not draw only components and connections. Attach controls where they are enforced:

| Location | Controls That May Be Needed |
|---|---|
| DNS/Domain | Registrar MFA/lock, DNSSEC, DNS change monitoring, dangling record review. |
| CDN/WAF/Edge | TLS, WAF policy, rate limiting, DDoS protection, origin restriction. |
| API Gateway | Authentication, token validation, schema validation, quotas, route policies. |
| Application | Server-side authorization, input validation, output filtering, secure sessions. |
| Service-to-service | Workload identity, mTLS, least privilege, network policies. |
| Database | Private network, database roles, encryption, auditing, and backups. |
| Object storage | Block public access, signed URL policies, encryption, lifecycle rules. |
| CI/CD | Branch protection, reviews, secret scanning, artifact signing, deployment approvals. |
| Monitoring | Centralized logs, alerts, traces, auditing, and incident response. |

Controls must align with objectives and scope. For example, a WAF does not replace application-level authorization; a private subnet does not automatically protect against a compromised service identity; encryption at rest does not stop a principal who has read permission on the data.

## 14. Case Study: Drawing the Attack Surface for an E-Commerce Web App

### 14.1 Context

An enterprise operates an e-commerce web app consisting of:

- Public website for customers.
- Mobile app calling the same REST API.
- Admin portal for support staff.
- API gateway and backend microservices.
- Identity provider for customers and workforce.
- Orders database, customer database, and object storage.
- Payment provider, email/SMS provider, and analytics vendor.
- CI/CD pipeline deploying frontend and backend to the cloud.

The goal is to draw the attack surface to review public exposure, authorization, data flows, dependencies, and management access.

### 14.2 Identifying Actors and Assets

| Actor | Goal | Identity |
|---|---|---|
| Anonymous visitor | Browse products and public content | Unauthenticated |
| Customer | Place orders, view orders, and manage profile | Customer identity/token |
| Support agent | Look up and process requests | Workforce identity, support role |
| Administrator | Manage configurations and users | Privileged identity, MFA |
| Payment provider | Process payments | Vendor credential/signature |
| CI/CD runner | Build and deploy | Automation/workload identity |

Core assets: public domain, frontend, API gateway, Order Service, Customer Service, Payment Adapter, Identity Provider, databases, object storage, message broker, admin portal, cloud network, and deployment pipeline.

### 14.3 Sample Architecture Diagram

~~~mermaid
flowchart TB
    subgraph External["External zone"]
        CUSTOMER[Customer / Mobile]
        SUPPORT[Support user]
        PAY[Payment Provider]
        MSG[Email/SMS Provider]
    end
    subgraph Edge["Public edge"]
        DNS[DNS]
        CDN[CDN / WAF]
        GW[API Gateway]
    end
    subgraph App["Application zone"]
        FE[Web Frontend]
        ADMIN[Admin Portal]
        ORDER[Order Service]
        CUST[Customer Service]
        ADAPTER[Payment Adapter]
        WORKER[Notification Worker]
    end
    subgraph Data["Data zone"]
        ODB[(Orders DB)]
        CDB[(Customer DB)]
        OBJ[(Invoice Storage)]
        QUEUE[Message Queue]
    end
    subgraph Identity["Identity zone"]
        IDP[Identity Provider]
        SECRETS[Secrets Manager]
    end
    CUSTOMER --> DNS --> CDN --> FE
    CUSTOMER --> CDN --> GW
    SUPPORT --> CDN --> ADMIN
    FE --> GW
    ADMIN --> GW
    GW --> IDP
    GW --> ORDER
    GW --> CUST
    ORDER --> ODB
    ORDER --> CDB
    ORDER --> ADAPTER
    ORDER --> OBJ
    ORDER --> QUEUE
    ADAPTER --> PAY
    QUEUE --> WORKER
    WORKER --> MSG
    ORDER --> SECRETS
    CUST --> CDB
~~~

The diagram above depicts a hypothetical architecture. In a real project, replace nodes and connections with verified configurations. Add owners, environments, ports/protocols, and controls at necessary boundaries.

### 14.4 Data Flows and Trust Boundaries

Key flows:

1. Customer browser/mobile reaches the public edge over HTTPS.
2. Gateway validates the token and routes requests to the backend.
3. Order Service checks order permissions and reads the database.
4. Order Service generates an invoice and stores it in object storage.
5. Payment Adapter sends minimal data to the payment provider.
6. Message worker sends notifications via the email/SMS provider.
7. Support user accesses the admin portal via workforce identity and privileged policy.
8. CI/CD deploys artifacts via automation identity to the application zone.

Main trust boundaries:

- Internet to public edge.
- Public edge to application zone.
- Customer identity to workforce identity.
- Application zone to data zone.
- Payment/email vendor boundary.
- CI/CD runner to production environment.
- Admin portal to management capabilities.

### 14.5 Threat and Control Review

| Threat/Finding to Review | Location on Diagram | Control/Evidence |
|---|---|---|
| BOLA on order API | Gateway → Order Service → Orders DB | Object authorization test with two test customers. |
| Public admin portal | Edge → Admin Portal | Source restriction, MFA, privileged access logs. |
| Token exposed in logs | Gateway/Application → Logging | Log redaction, secret scanning, and log tests. |
| Spoofed payment webhook | Payment Provider → Payment Adapter | Signature validation, timestamp, and replay protection. |
| Public invoice bucket | Order Service → Object Storage | Block public access, signed URLs, and access review. |
| Overly broad service identity | Backend → Database/Storage | Least privilege and workload identity review. |
| Abused CI/CD credentials | CI/CD → Deployment Platform | Short-lived identity, approvals, artifact signing, and auditing. |
| Vendor data over-sharing | Payment/Email integration | Data minimization, contract review, and egress monitoring. |

### 14.6 Verifying and Updating the Diagram

The review team:

1. Cross-checks domains and routes against DNS, gateway, and certificate inventories.
2. Cross-checks services and data stores against cloud inventory and deployment manifests.
3. Uses authorized traces/logs to confirm runtime connections.
4. Verifies identities and roles against IAM configuration.
5. Confirms data classifications with data owners.
6. Marks connections lacking evidence as assumed or unknown.
7. Reviews the diagram with application owners, network owners, data owners, and security reviewers.
8. Records version, verification date, approvers, and follow-up changes.

## 15. Presenting Diagrams for Easy Review

A good diagram should be readable and traceable:

- Use component names consistent with the asset/service inventory.
- Group components by trust zone or responsibility.
- Use directional arrows and protocol/data labels when needed.
- Distinguish data flows, control flows, and deployment relationships.
- Mark public entry points and management interfaces.
- Draw trust boundaries clearly.
- Mark external/vendor dependencies.
- Record the environment and diagram scope.
- Mark confirmed, assumed, and unknown states.
- Use IDs referencing findings or controls when needed.

Avoid too many colors or icons that make the diagram hard to read. You can split into views: context, container/component, data flow, identity, and attack path.

### Recommended Views

| View | Content | Question Answered |
|---|---|---|
| Context | Actors, application, external systems. | Who interacts with the app? |
| Component | Frontend, gateway, backend, data stores. | What components make up the app? |
| Network | Zones, subnets, firewalls, routes, and listeners. | Which connections are permitted? |
| Data flow | Source, destination, protocol, and data class. | Where does data go and which boundaries does it cross? |
| Identity | Users, roles, tokens, service identities. | Who is permitted to do what? |
| Attack path | Entry point, weakness, privilege, and target. | What exploitation paths can occur? |
| Control overlay | Preventive, detective, corrective controls. | Which controls protect each step? |

## 16. Evidence, Assumptions, and Confidence

Each key component or connection needs an evidence source:

- Architecture documents and owner confirmation.
- DNS, certificate, and gateway configuration.
- Cloud resource IDs, route tables, security groups, and firewall rules.
- API specs, source code routes, and deployment manifests.
- IAM policies, token configurations, and service identities.
- Database/storage policies and data classifications.
- Flow logs, tracing, access logs, and audit events.
- Test results with scope, timestamp, and request ID.

Classification:

- **Confirmed:** has direct evidence or owner confirmation backed by configuration/runtime.
- **Likely:** supported by multiple sources, though partially unverified.
- **Assumed:** assumed for modeling; requires owner verification.
- **Unknown:** insufficient information about component, flow, owner, or control.
- **Out of scope:** confirmed to be outside the scope of the current diagram.

Do not turn an assumed item into confirmed merely because the diagram was reviewed. Clearly record who must verify it and the deadline.

## 17. Attack Surface Diagram Quality Check

Review questions:

1. Are all domains, subdomains, and public entry points in scope included?
2. Are any API versions, admin, debug, health, metrics, or legacy endpoints missing?
3. Are frontend, gateway, backend, and data stores clearly distinguished?
4. Are trust boundaries clear with controls at each boundary?
5. Are identity/token flows and service privileges described?
6. Are data flows to vendors, SaaS, analytics, or payments captured?
7. Are there direct access paths bypassing the gateway or WAF?
8. Are IPv6, VPN, peering, bastion, or management paths included?
9. Are CI/CD, repositories, artifact registries, and deployment identities included?
10. Are backup, replication, logging, and monitoring components included?
11. Which components/connections lack an owner or evidence?
12. Does the diagram reflect the exact environment and point in time?

### Cross-Check Verification

| Verification Source | Check | Expected Outcome |
|---|---|---|
| DNS/certificate inventory | Hostnames and certificates | No in-scope domains/hosts missing. |
| API inventory | Routes, methods, versions, and consumers | Entry points/APIs are represented. |
| Cloud inventory | Resources, networks, and endpoints | Components and exposure match runtime. |
| IAM inventory | Principals, roles, and trust relationships | Identity flows and privileges are shown. |
| Data catalog | Data stores and classifications | Sensitive data flows are connected. |
| Access/flow logs | Actual connections | Key connections have evidence. |
| CI/CD configuration | Build, artifacts, and deploy | Supply chain paths are described. |

## 18. Change Management and Diagram Updates

The attack surface changes when:

- Adding domains, subdomains, APIs, or listeners.
- Changing CDN, WAF, gateways, load balancers, or network routes.
- Adding microservices, databases, queues, or storage.
- Changing identity providers, roles, token scopes, or service accounts.
- Integrating vendors or changing data sharing.
- Releasing new versions or retiring old APIs.
- Changing cloud accounts, regions, clusters, or deployment platforms.
- Changing CI/CD runners, artifact registries, or production approvals.

Integrate the diagram into the change process:

1. Require change requests to declare affected components/flows.
2. Update the diagram and asset inventory within the same release.
3. Review trust boundaries, identities, and data classifications.
4. Verify controls and monitoring on new connections.
5. Record owner, version, effective date, and evidence.
6. Re-review after decommission to remove components/flows that no longer exist.

Diagrams can be stored as source-controlled diagrams to review diffs. Do not keep only final exported images if change history needs to be tracked.

## 19. Common Mistakes

| Mistake | Why It Is Dangerous | How to Improve |
|---|---|---|
| Drawing only frontend and web server | Misses APIs, identity, data stores, and integrations. | Draw end-to-end by components and data flows. |
| Not marking trust boundaries | Fails to show where data or privileges change trust level. | Mark zones and controls at boundaries. |
| Treating all internal components as trusted | Lateral movement can still occur. | Document identity, authorization, and network policy for service-to-service. |
| Omitting admin/management paths | Misses high-privilege paths. | Add admin portals, bastions, control plane, and CI/CD. |
| Ignoring vendor integrations | Misses data sharing and external trust. | Draw vendor boundaries, identities, and exchanged data. |
| Relying only on old documentation | Diagram does not reflect runtime. | Cross-check cloud, gateways, logs, and owners. |
| Not separating facts from assumptions | Reviewers may wrongly trust unverified connections. | Attach confidence, source, and verifier. |
| Overly detailed single-view diagram | Hard to read and hard to update. | Separate context, component, data flow, identity, and attack path views. |
| Not updating after releases | Diagram quickly becomes stale. | Integrate diagram review into change/release processes. |

## 20. Web App Attack Surface Drawing Checklist

- [ ] Scope, owners, environments, and diagram objectives are defined.
- [ ] Actors and clients are classified by identity and privileges.
- [ ] Domains, subdomains, public endpoints, and API gateways are represented.
- [ ] CDN, WAF, load balancers, reverse proxies, and ingress are properly connected.
- [ ] Frontend, backend, microservices, workers, and scheduled jobs are represented.
- [ ] Identity providers, sessions, tokens, roles, and service identities are described.
- [ ] Databases, caches, object storage, queues, backups, and analytics are represented.
- [ ] Vendors, partners, payment, email/SMS, and SaaS are marked with external boundaries.
- [ ] Network zones, routes, firewalls, IPv4/IPv6, and management paths are reviewed.
- [ ] Data flows include source, destination, protocol, identity, and data classification.
- [ ] Trust boundaries and boundary controls are marked.
- [ ] Attack paths include entry point, weakness, privilege, and target.
- [ ] CI/CD, repositories, artifact registries, and deployment identities are reviewed.
- [ ] Evidence, timestamps, owners, and confidence are attached to components/connections.
- [ ] Diagram is cross-checked against DNS, APIs, cloud, IAM, data catalog, and telemetry.
- [ ] Versioning, reviewers, and change/release update processes are in place.

## 21. Self-Check

**Scenario 1:** A diagram includes a browser, web server, and database, but lacks an API gateway, identity provider, or service identity. Is this diagram sufficient for an attack surface review?

**Suggested Answer:** No. You need to add the actual routing and authentication components, service identities, backend services, data flows, and trust boundaries. If evidence is missing, mark as unknown and assign an owner to verify.

**Scenario 2:** A backend service resides in a private subnet. Can the connection to the database be marked as trusted?

**Suggested Answer:** No. A private network only describes network placement. You must verify workload identity, database roles, network policies, TLS, authorization, and logging. A compromised workload can still abuse internal permissions.

**Scenario 3:** A vendor webhook sends events to a public API. What information must be represented?

**Suggested Answer:** Record the vendor actor, receiving endpoint, protocol, signature/authentication, timestamp/replay protection, schema validation, received data, downstream services, owner, and external trust boundary.

**Applied Exercise:** Select a staging web app managed by your organization. Gather domains, API inventory, deployment architecture, network/cloud config, IAM, and data catalog. Draw a context view, component view, and data flow view. Mark at least five entry points, four trust boundaries, three data stores, and two external integrations. Select two attack paths and describe assumed weaknesses, privilege transitions, target assets, and controls to verify. Attach evidence or confidence for each connection, then review with owners to log gaps requiring clarification. Only test systems within approved scope.

## Conclusion

Drawing a web app's attack surface turns architecture and interaction flows into a reviewable model. You must identify actors, assets, entry points, identities, data flows, trust boundaries, dependencies, and management paths; then link threats, attack paths, and controls to each component. Diagrams must be evidence-based, distinguish assumptions from verified facts, and be updated alongside changes/releases. When properly maintained, the diagram helps uncover missed entry points, understand blast radius, and prioritize testing as well as surface-reduction measures.
