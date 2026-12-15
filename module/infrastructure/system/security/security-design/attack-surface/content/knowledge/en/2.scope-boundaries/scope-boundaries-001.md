# System boundary

When assessing the security of an application, the first question is not just what vulnerabilities the application has. It is necessary to determine exactly which system is being reviewed, which components belong to the system, where data flows, who can interact with it, and where protection responsibilities lie. If the scope is unclear, the security team may miss APIs, administrative accounts, cloud services, vendors, or critical data flows.

**System boundary** is the scope that defines which components, assets, functions, data, identities, and activities are considered part of the system being designed or assessed. The boundary also defines which external entities interact with the system and the points where data, permissions, or responsibilities cross.

In security design and attack surface management, the system boundary is the foundation for building an inventory, mapping data flows, identifying trust boundaries, assigning owners, defining testing scope, and assessing risk. The boundary must reflect the actual architecture and operations, not just deployment diagrams or a list of servers.

## 1. Why is it necessary to define the system boundary?

A modern system often consists of web applications, APIs, mobile clients, databases, object storage, cloud accounts, identity providers, CI/CD pipelines, monitoring, third-party services, and operators. Components may reside in different networks, cloud accounts, or organizations while participating together in a single business function.

If only one server or one repository is treated as the entire system, it is easy to overlook:

- API gateways and secondary endpoints.
- Authentication, federation, and session management services.
- Cloud accounts, control planes, and workload identities.
- Databases, caches, queues, object storage, and backups.
- Administrative, monitoring, and operations support tools.
- Build pipelines, artifact registries, and release systems.
- SaaS providers or partners receiving data.
- Data flows across tenants or across environments.

Defining the boundary helps answer essential questions:

1. Which system is being protected and what is its business objective?
2. Which assets, data, and components are in scope?
3. Which components are out of scope but can affect safety and security?
4. Who and which systems can send data or commands in?
5. Which boundaries do data and permissions cross?
6. Who owns, operates, and is responsible for each part?
7. What changes can expand or shift the boundary?

## 2. Concepts to distinguish

System boundary is related to trust boundary, network boundary, deployment boundary, and the scope of an assessment. They may partially overlap, but they are not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| System boundary | Scope of the entire system under review | An ordering platform consisting of web, API, database, and delivery service |
| Trust boundary | Point where data, identity, or permissions cross from one trust domain to another | An API receiving a token from an identity provider |
| Network boundary | Network segmentation boundary or connectivity zone | Public subnet, private subnet, and partner network |
| Deployment boundary | Deployment and administration scope of an environment | A cloud account or Kubernetes cluster |
| Data boundary | Scope of storing, processing, and sharing a dataset | Customer data within a tenant |
| Administrative boundary | Boundary of administrative permissions and operational responsibilities | Platform team manages the cloud account; product team manages the API |
| Assessment scope | Portion permitted to be tested or assessed in a specific activity | An approved set of hostnames and APIs |

A system can have multiple internal trust boundaries. For example, a web frontend and a backend API belong to the same product yet still represent two domains with different permissions and trust levels. Conversely, an external service may lie outside the system boundary while still being a dependency with major impact on the system's security.

### 2.1. System boundary is not just a network perimeter

The system boundary does not stop at a firewall or VPC. Identities, administrative permissions, data, pipelines, and vendors can create access paths that cross network boundaries.

For example, a CI runner resides outside the production VPC but has permission to deploy workloads into the cluster. Even though it is not in a production subnet, the runner still belongs to the trust chain capable of changing the production system and must be included in the analysis.

### 2.2. In-scope, out-of-scope, and dependency

- **In-scope:** a component or activity included directly in the design, control, or assessment scope.
- **Out-of-scope:** a component not directly assessed in the current activity.
- **Dependency:** an external component that the system relies on or exchanges data, identities, commands, or results with.

Out-of-scope does not mean irrelevant or risk-free. An identity provider, DNS provider, or SaaS outside direct testing scope can still be a critical dependency. Its impact, owner, assumptions, and assurance evidence must be clearly documented.

## 3. Defining the system under review

Before drawing the boundary, describe the system of interest in business and technical terms.

A good description should include:

- System name and business purpose.
- Users, organizations, or workloads served.
- Primary functions and critical data.
- Deployment environments: development, staging, production, or other environments.
- Platforms, cloud accounts, and operating organizations.
- Key interfaces and integrations.
- Business owner, technical owner, and security accountable person.
- Known assumptions or limitations.

Scope should not be defined solely by project name. A single product name can encompass multiple applications, tenants, environments, and operations teams.

### 3.1. Choosing the level of analysis

The boundary can be defined at multiple levels:

| Level | Scope | When to use |
|---|---|---|
| Whole product | Clients, APIs, data, cloud, identity, and operations | End-to-end threat modeling or attack surface management |
| A subsystem | For example, payment service or reporting service | Design, architecture changes, or deep-dive assessment |
| A workload | A service, function, job, or cluster | Reviewing permissions, networking, configuration, and runtime |
| A data flow | Data from source to storage or recipient | Privacy assessment, data classification, or integration review |
| A testing activity | Approved hosts, endpoints, tenants, and accounts | Scoped security testing |

Each level must indicate its relationship to the larger level so dependencies or permission assumptions are not missed.

## 4. Components to consider within the system boundary

A complete boundary must consider many types of assets, not just compute.

### 4.1. Application components

- Web frontend and mobile application.
- Backend services, APIs, and microservices.
- API gateway, reverse proxy, and load balancer.
- Workers, schedulers, serverless functions, and batch jobs.
- Libraries, plugins, modules, and runtimes.
- Admin consoles, support tools, and internal dashboards.

### 4.2. Infrastructure and platform

- Cloud accounts, subscriptions, projects, and organizations.
- Virtual machines, containers, Kubernetes clusters, and serverless platforms.
- VPCs, subnets, firewalls, security groups, routes, and private endpoints.
- DNS, CDN, WAF, certificates, and load balancers.
- Databases, caches, message brokers, and object storage.
- Backups, disaster recovery, and long-term archival systems.

### 4.3. Identities and permissions

- End users and user groups.
- Administrative accounts and support accounts.
- Service accounts, workload identities, and machine identities.
- Identity providers, federation, and directories.
- API keys, certificates, tokens, and secrets.
- Roles, permissions, policies, scopes, and tenant memberships.

### 4.4. Data

- Input data and system-generated data.
- Personal, financial, authentication, or sensitive data.
- Database records, files, objects, events, and messages.
- Logs, telemetry, crash dumps, and audit trails.
- Backups, replicas, caches, exports, and analytics data.
- Data sent to partners or vendors.

### 4.5. Supply chain and operations

- Source repositories and branch protections.
- Build runners, CI/CD pipelines, and deployment agents.
- Package registries, container registries, and artifact stores.
- Signing keys, release credentials, and provenance.
- Monitoring, alerting, ticketing, and incident response.
- Cloud providers, SaaS, managed services, and integration partners.
- Change, approval, and production support processes.

An asset should be placed in the inventory if it stores data, processes data, can alter system behavior, grants permissions, or affects availability.

## 5. Identifying external entities and interaction points

An external entity is a person, organization, application, or service outside the system boundary that interacts with it.

Examples:

- Customers, employees, and administrators.
- Partners or vendors.
- External identity providers.
- Payment gateways or shipping services.
- Email, SMS, or push notification providers.
- Cloud control planes and managed services.
- Analytics, telemetry, or customer support systems.

For each external entity, record:

- Identity and owner.
- Purpose of connection.
- Protocol, endpoint, and connection direction.
- Types of data or permissions exchanged.
- Authentication and authorization mechanisms.
- Frequency, conditions, and timing of connection.
- Responsibility limits between both parties.
- How to revoke trust or decommission the integration.

Do not label a party a "trusted partner" and skip controls. A contractually trusted partner can still send malformed data, expose credentials, or suffer a system compromise.

## 6. Trust boundaries and data flows

A trust boundary appears whenever data or permissions cross a domain with a different policy, owner, or trust level. This point can be an API call, token exchange, database connection, file transfer, message queue, or administrative operation.

### 6.1. Examples of trust boundaries

- An Internet client entering a public API.
- A frontend calling a backend service.
- A backend accessing a database.
- A workload in one cloud account receiving permissions from another account.
- An application accepting identities from an IdP.
- A pipeline deploying artifacts into production.
- A system sending data to SaaS or a partner.
- An operator accessing the control plane.

Each boundary must specify the data crossing it, sender, receiver, authentication method, granted permissions, and controls at the transition point.

### 6.2. Data flow diagram

A data flow diagram helps visualize entry points, processing locations, data stores, and data recipients. A basic diagram may include:

~~~mermaid
flowchart LR
  user["Users / partners"] --> edge["DNS / CDN / WAF / API Gateway"]
  edge --> app["Web and API services"]
  app --> identity["Identity Provider"]
  app --> db["Database"]
  app --> storage["Object storage"]
  app --> queue["Message broker"]
  queue --> worker["Background workers"]
  worker --> storage
  app --> vendor["Third-party services"]
  pipeline["CI/CD and artifact registry"] --> app
  operator["Administrators"] --> control["Cloud control plane"]
  control --> app
~~~

A diagram is only valuable when it reflects actual flows. Clearly document data transmission direction, protocol, identity type, and trust boundaries; do not merely connect component boxes.

### 6.3. Information to record for each flow

| Field | Question |
|---|---|
| Source | Who or which system sends the data? |
| Destination | Which component receives and consumes the data? |
| Direction | One-way or two-way? |
| Data | What is the data type and classification level? |
| Protocol | HTTPS, gRPC, SQL, message, file transfer, or another protocol? |
| Identity | How is the sender authenticated? |
| Authorization | What permissions allow this flow? |
| Validation | Where is the data validated? |
| Encryption | How is the data protected in transit and at rest? |
| Logging | Where are events logged and is sensitive data masked? |
| Owner | Who is responsible for the flow and both ends of the connection? |

## 7. Data boundaries and tenant boundaries

The system boundary must show which data belongs to the system, which data is shared, and which data falls under another organization's responsibility.

### 7.1. Data classification

Classify by sensitivity level and impact if data is disclosed, altered, or lost. For example:

- Public: data permitted for public release.
- Internal: data for internal use.
- Confidential: business or customer data requiring restricted access.
- Restricted: especially sensitive data, credentials, or security keys.

Classification level names may vary across organizations. Link classification levels to storage, access, encryption, logging, sharing, and retention requirements.

### 7.2. Tenant boundary

In a multi-tenant system, tenants may share applications, databases, clusters, or storage. Logical boundaries between tenants must be represented even when physical infrastructure is shared.

Points to determine:

- From which source is the tenant identified?
- Where are membership and permissions checked?
- Is data separated by schema, row-level policy, partition, bucket, or another mechanism?
- Do cache keys, object keys, and messages carry tenant context?
- Do backups, exports, and support tools preserve isolation?
- Under what circumstances can administrators access tenant data?
- Is there a process to delete or export data when a tenant offboards?

Do not treat a client-supplied tenant ID as proof of authorization. The backend must verify tenant context from authenticated identity and membership.

### 7.3. Copies and derived data

Data can leave the primary store through caches, logs, replicas, backups, exports, analytics, and support bundles. These copies remain within the scope of data protection responsibility or must be recorded as dependencies.

When defining data boundaries, trace the lifecycle from collection through processing, sharing, storage, backup, and deletion.

## 8. Identity and administrative boundaries

Identities often cross multiple components and organizations. Distinguish between user identities, service identities, workload identities, and administrative privileges.

### 8.1. User identity

Record authentication sources, user groups, MFA methods, provisioning/deprovisioning processes, and access permissions. For federation, identify issuer, audience, subject mapping, claims, and IdP responsibilities.

### 8.2. Workload identity

One service may call another service using a service account, managed identity, certificate, or short-lived token. Record:

- Which workload is issued the identity.
- Who has permission to create or modify that identity.
- Trusted issuers and audiences.
- Allowed scopes, roles, and resources.
- How credentials are issued, rotated, and revoked.

### 8.3. Administrative boundary

Administrative permissions for cloud, clusters, identity providers, source repositories, and CI/CD can alter configuration or grant privileges across the entire system. These accounts and tools must be included in the analysis even when they do not serve end users.

A system boundary diagram should indicate:

- Who can modify production.
- Who can modify policies or secrets.
- Who can publish artifacts.
- Who can create or issue workload identities.
- Who can access data directly.
- Who approves and who executes sensitive changes.

## 9. Deployment boundaries and cloud infrastructure

A product may run across multiple accounts, subscriptions, projects, regions, or clusters. These boundaries are often tied to administrative privileges, network policies, encryption keys, and operational responsibilities.

### 9.1. Cloud accounts and organizations

Explicitly document which accounts/projects are in scope, who owns them, which environments are deployed, and what cross-account relationships exist. A role in a management account may access multiple environments and should be analyzed as a privileged access path.

### 9.2. Network boundary

Record:

- Public and private endpoints.
- VPC/VNet, subnets, and routes.
- Firewalls, security groups, and network policies.
- VPNs, peering, private links, and partner connections.
- Egress, proxies, DNS, and service discovery.
- Ingress controllers, gateways, and load balancers.

Network segmentation reduces lateral movement, but does not replace application-level authentication and authorization.

### 9.3. Control plane and data plane

The data plane handles requests and business data. The control plane manages configuration, resources, policies, identities, and deployments. A system can protect its data plane well yet still be compromised if the control plane or pipeline is breached.

Therefore, the system boundary must include administrative paths that can modify:

- Workloads and networking.
- Secrets and encryption keys.
- IAM policies and role assignments.
- Artifacts, images, and deployments.
- Backups and recovery.

## 10. Vendors and shared responsibility

An external dependency may provide compute, identity, database, messaging, payment, analytics, or support. The system boundary must describe what the organization controls and what the vendor is responsible for.

### 10.1. Shared responsibility

The responsibility model depends on the service and contract. For example:

- The cloud provider may manage physical infrastructure.
- The customer is typically responsible for IAM, network, data, and workload configuration.
- With a managed database, the provider may operate the engine while the customer still manages permissions, data, backup policies, and connectivity.
- With SaaS, the provider manages the application while the customer remains responsible for accounts, sharing configurations, authorization, and ingested data.

Do not assume the vendor is responsible for every layer just because a service is called managed or SaaS.

### 10.2. Evaluating dependencies

For each dependency, record:

- Service and provider.
- Shared data or permissions.
- Authentication and encryption methods.
- Data processing/storage location if required.
- SLA, availability, and outage plans.
- Incident notification process.
- Support or subprocessor access rights.
- How to revoke credentials and terminate integration.
- Assurance evidence, assessments, and internal owner.

If an external component cannot be assessed directly, explicitly document assumptions, alternative evidence, and residual risk.

## 11. Defining in-scope and out-of-scope

The scope must be clear enough for engineering, security, operations, and testers to share a common understanding.

### 11.1. Criteria for inclusion in scope

A component typically needs to be in direct scope if it:

- Processes or stores data belonging to the system.
- Provides functions or endpoints to users.
- Authenticates identities or grants permissions.
- Can modify configuration or code running in production.
- Issues credentials or manages keys.
- Controls networking or data transmission paths.
- Can affect availability or integrity.
- Builds, stores, or distributes deployed artifacts.

### 11.2. Out-of-scope criteria

A component may be excluded from a specific activity if:

- It does not belong to the system under review.
- It has no identified interaction path or significant impact.
- It is managed under a separate assessment program.
- Testing authority or scope is not granted in the current activity.
- Risk is addressed through independent assurance evidence.

The reason for exclusion must be documented. If an out-of-scope component can impact the system, it must still appear in the dependency diagram or risk register.

### 11.3. Testing scope must be approved separately

The system boundary describes the system and dependencies. The assessment scope describes which activities are permitted. Do not infer that every asset inside the system boundary is permitted to be scanned or penetration tested at all times.

A testing scope must clearly define:

- Permitted hostnames, IPs, APIs, applications, and environments.
- Test tenants, accounts, and test data.
- Testing windows and methods.
- Restricted or prohibited activities.
- Third-party systems not permitted to be tested.
- Contacts and stop procedures if unintended impact occurs.

## 12. Building a system boundary diagram

A useful diagram must show:

1. System of interest and subsystems.
2. External entities and dependencies.
3. Trust boundaries and network/deployment boundaries.
4. Data flows and protocols.
5. Identity providers and administrative privileges.
6. Data stores and copy storage locations.
7. CI/CD, artifacts, and control plane.
8. Owners or primary operations teams.

### 12.1. Sample context diagram

~~~mermaid
flowchart TB
  customer["Customers"] -->|HTTPS| edge["Public edge"]
  partner["Partners"] -->|API integration| edge
  subgraph system["System boundary: Order platform"]
    edge --> web["Web / API"]
    web --> auth["Identity and session"]
    web --> order["Order service"]
    order --> db[("Order database")]
    order --> queue["Message broker"]
    queue --> worker["Background worker"]
    worker --> storage[("Object storage")]
    admin["Operations / admin"] --> control["Control plane"]
    pipeline["CI/CD"] --> control
    control --> web
  end
  idp["External identity provider"] -->|Federation| auth
  payment["Payment provider"] <-->|Payment API| order
  notify["Email/SMS provider"] <-->|Notification| worker
~~~

The sample diagram shows the identity provider, payment provider, and notification provider outside the system boundary, yet they are dependencies with trust relationships and data flows. CI/CD and the control plane are within the analysis scope because they can alter workloads.

### 12.2. Do not make diagrams overly detailed from the start

Start with the main components and flows. Then expand areas containing sensitive data, elevated privileges, or complex connections. Multiple leveled diagrams can be maintained:

- Context diagram: the system and external entities.
- Container/service diagram: internal applications and services.
- Deployment diagram: cloud accounts, networks, clusters, and workloads.
- Data flow diagram: sources, processing, stores, and data recipients.
- Identity/access diagram: issuers, subjects, roles, and administrative paths.

Each diagram should have a version, update date, owner, and link to the corresponding inventory.

## 13. Process for defining the system boundary

### Step 1: Gather objectives and system description

Talk with business and technical owners to understand functions, data, users, environments, and key integrations.

### Step 2: List assets and components

Compile a list of applications, APIs, workloads, data stores, identities, networks, cloud accounts, pipelines, and administrative tools. Cross-check against actual configurations and telemetry where possible.

### Step 3: Identify external entities and dependencies

List users, partners, IdPs, SaaS providers, cloud services, and systems receiving data. Document owners and connection purposes.

### Step 4: Map data flows and permissions

Determine where data flows from and to, protocols, identities, permissions, and read/write operations. Mark every trust boundary crossing.

### Step 5: Classify in-scope, out-of-scope, and dependency

Record rationale, owner, assumptions, evidence, and residual risk for each component.

### Step 6: Identify trust boundaries

Mark where data or permissions cross into a different trust domain. For each boundary, define authentication, authorization, validation, encryption, and logging.

### Step 7: Validate with owners

Have application, cloud, identity, network, data, CI/CD, and vendor owners confirm boundaries, flows, and responsibilities.

### Step 8: Record baseline and review schedule

Store diagrams, inventory, assumptions, scope decisions, and review dates. Tie review triggers to architectural, vendor, data, or permission changes.

## 14. System boundary inventory

An inventory turns diagrams into a manageable list where responsibilities can be assigned.

### 14.1. Recommended fields

| Field | Purpose |
|---|---|
| Asset ID | Unique identifier |
| Name / type | Asset name and type |
| System / subsystem | Parent system or component |
| Boundary status | In-scope, out-of-scope, or dependency |
| Environment | Development, staging, production, or other |
| Location | Cloud account, region, network, or provider |
| Data classification | Data sensitivity level |
| Exposure | Public, partner, internal, or restricted |
| Interfaces | API, port, queue, file transfer, or admin channel |
| Identity / access | Principals, roles, issuers, and permissions |
| Trust boundary | Boundaries the asset interacts with |
| Owner | Responsible team |
| Dependency | Components the asset depends on |
| Criticality | Impact if confidentiality, integrity, or availability is lost |
| Evidence | Configuration, diagram, test, or contract |
| Last reviewed | Most recent verification date |

### 14.2. Abbreviated inventory example

| Asset | Boundary | Data/permissions | Owner | Notes |
|---|---|---|---|---|
| Public API gateway | In-scope | Customer requests, API routes | Platform team | Internet entry point |
| Order service | In-scope | Orders and payment status | Product team | Business backend |
| Order database | In-scope | Order data | Data team | Private network |
| Corporate IdP | Dependency | Identities and claims | Identity team | Trust via OIDC |
| Payment provider | Dependency | Required transaction details | Finance integration | Do not store card data unnecessarily |
| CI/CD runner | In-scope dependency | Artifacts and deploy permissions | DevOps team | Can modify production |
| Customer browser | External entity | Sessions and request data | Customer | Not operated by the organization |

Owner names and boundary statuses must be verified in practice. The sample table does not replace an inventory of the actual deployment environment.

## 15. Assessing risk at boundaries

Each boundary crossing can introduce different risks. Assessments should consider:

- **Confidentiality:** can data be read by unauthorized parties?
- **Integrity:** can data, configuration, or commands be altered?
- **Availability:** can external parties exhaust resources or disrupt the service?
- **Authenticity:** does the system properly verify the sender's identity?
- **Authorization:** are permissions restricted by action and resource?
- **Accountability:** can actions be traced to who performed them?
- **Privacy:** is personal data shared for the right purpose and scope?

### 15.1. Example of assessing a trust boundary

Suppose an API receives webhooks from a partner:

| Question | What to verify |
|---|---|
| Source | Which partner endpoint or system sends it? |
| Identity | Which signature, mTLS, or credential proves the source? |
| Integrity | Is the payload signed or integrity-verified? |
| Replay | Are there timestamps, nonces, or event IDs to prevent duplicate processing? |
| Authorization | Which event types is the partner permitted to send? |
| Validation | How are schema, size, and value ranges checked? |
| Data | Which sensitive data does the payload contain? |
| Monitoring | Are source, event ID, and processing outcome logged? |
| Failure | How are invalid requests or a compromised partner service handled? |

The key point is that controls must be placed both at the boundary and where data is consumed. A gateway verifying a signature does not eliminate the need for business authorization checks in the event-receiving service.

## 16. System boundary changes

The system boundary is not static. It can change when:

- Adding APIs, hostnames, applications, or environments.
- Moving workloads to a new cloud account or region.
- Adding a SaaS provider or partner.
- Changing identity providers or federation models.
- Opening network connections, private endpoints, or VPNs.
- Migrating databases or storage.
- Adding pipelines, runners, artifact registries, or deployment roles.
- Opening new administrative or support functions.
- Changing data types or processing purposes.
- Merging or splitting tenants.

### 16.1. Change impact review

Every significant change must answer:

1. Are there new assets or external entities?
2. Are there new trust boundaries or data flows?
3. Does data change classification or storage location?
4. Are there new identities, roles, or credentials?
5. Are additional administrative paths or deploy permissions added?
6. Do owners and responsibilities change?
7. What updates are needed for inventory, diagrams, and testing scope?
8. Is additional threat modeling or security review required?

### 16.2. Drift between diagrams and reality

Diagrams can quickly become outdated as teams deploy new endpoints, cloud resources, or integrations. Reconcile periodically against:

- Cloud asset inventory and configuration management.
- API gateway, DNS, certificate, and network configurations.
- Identity providers, IAM roles, and service accounts.
- CI/CD, artifact registries, and deployment history.
- Data catalogs, databases, storage, and backups.
- Connection logs, telemetry, and service discovery.

An approved diagram should not be treated as proof that the current system still matches that diagram.

## 17. Testing and verifying the system boundary

The goal is to confirm that the documented boundary matches actual architecture and behavior.

### 17.1. Verification matrix

| Item | Verification method | Expected result |
|---|---|---|
| Asset completeness | Reconcile diagrams with cloud, DNS, API, and workload inventories | No critical assets omitted |
| Public exposure | Review endpoints and network rules | Every public point has an owner and rationale |
| External dependency | Check integration configs and contracts | Dependencies have clear scope and responsibilities |
| Data flow | Cross-check logs, schemas, and actual flows | Data follows the documented paths |
| Trust boundary | Verify auth, authorization, and validation | Every boundary has appropriate controls |
| Identity | Review issuers, roles, service accounts, and credentials | Identities have owners and least privilege |
| Admin path | Check pipelines and control plane | Administrative paths are protected and audited |
| Tenant boundary | Test cross-tenant access | No disclosure or modification of another tenant's data |
| Data copies | Review caches, exports, logs, and backups | Copies have owners and policies |
| Scope accuracy | Confirm with owners and testers | In/out scope is clear and approved |

### 17.2. Evidence verification

Evidence may include:

- Architecture diagrams confirmed by owners.
- Cloud resource inventory and network configurations.
- Lists of APIs and endpoints.
- IAM role, federation, and service account mappings.
- Data flows, data classifications, and retention policies.
- Vendor and dependency lists.
- CI/CD permissions and deployment approvals.
- Trust boundary and tenant isolation test results.

Evidence needs a source, timestamp, and owner. Old screenshots or documents are insufficient if infrastructure has changed.

### 17.3. Testing scope and limits

Only execute tests against approved assets, accounts, and environments. When dependencies belong to vendors or partners, confirm testing authorization and operational limits before interacting directly with those systems.

## 18. Common mistakes

- **Equating system boundary with VPC:** misses identities, CI/CD, control planes, and vendors.
- **Listing only servers:** forgets APIs, data stores, tokens, secrets, and admin tools.
- **Failing to record dependencies:** fails to identify external risk sources.
- **Calling out-of-scope irrelevant:** overlooks components with major impact that are not directly tested.
- **Not drawing data flows:** misses where data leaves the system or crosses trust boundaries.
- **Ignoring tenant boundaries:** shared infrastructure lacks logical isolation controls.
- **Forgetting the control plane:** fails to protect pipelines, IAM, cloud admin, and artifacts.
- **Not assigning owners:** no one is accountable for updates or remediation.
- **Using outdated diagrams:** actual architecture has drifted from documentation.
- **Confusing system scope with test scope:** testing exceeds permitted boundaries.
- **Not documenting assumptions:** later readers do not know what was verified versus inferred.
- **Skipping reviews upon change:** new integrations or permission changes expand the attack surface while inventory stays stale.

## 19. System boundary definition checklist

When starting security design or assessment, check:

- [ ] System of interest, business objectives, and owners are identified.
- [ ] Scope describes applications, APIs, workloads, and environments.
- [ ] Cloud infrastructure, networking, DNS, storage, and databases are inventoried.
- [ ] User identities, workload identities, and administrative paths are included in analysis.
- [ ] CI/CD, artifacts, signing, and deployments are reviewed.
- [ ] External entities, vendors, and dependencies have owners and purposes.
- [ ] In-scope, out-of-scope, and dependencies are clearly distinguished.
- [ ] All entry points and primary data flows are represented.
- [ ] Trust boundaries, network boundaries, data boundaries, and admin boundaries are marked.
- [ ] Data has classification and copy storage locations.
- [ ] Tenant boundaries and cross-tenant controls are described.
- [ ] Each boundary has appropriate authentication, authorization, validation, and logging.
- [ ] Shared responsibility duties are defined.
- [ ] Diagrams have versions, update dates, and owners.
- [ ] Architecture changes have a process to update the inventory.
- [ ] Assessment scope is separately approved before testing.

## 20. Practical example: defining boundaries for an ordering platform

Suppose an ordering platform has a web frontend, backend API, database, object storage, identity provider, payment provider, and notification service.

### 20.1. Define the system of interest

The goal is to accept orders, process payments, store invoices, and notify customers of status. The system serves customers, support staff, and administrators.

### 20.2. Classify components

| Component | Classification | Rationale |
|---|---|---|
| Web frontend | In-scope | Customer interaction point |
| Public API gateway | In-scope | Internet entry point |
| Order service | In-scope | Processes business logic and data |
| Order database | In-scope | Stores order data |
| Object storage | In-scope | Stores invoices and files |
| Identity provider | Dependency | Authenticates users via federation |
| Payment provider | Dependency | Processes external transactions |
| Notification provider | Dependency | Sends emails or SMS |
| CI/CD runner | In-scope dependency | Has permission to deploy to production |
| Customer browser | External entity | Outside system administrative control |

### 20.3. Identify trust boundaries

- Internet to API gateway: request authentication, WAF, rate limiting, and validation.
- Gateway to order service: service identity, authorization, and network policy.
- Order service to database: dedicated credentials, least-privilege query permissions, and encrypted connections.
- Order service to payment provider: integration authentication, callback verification, and anti-replay protection.
- Identity provider to application: issuer, audience, signatures, claims, and session policies.
- CI/CD to production: restricted deploy permissions, approvals, and auditing.
- Application to notification provider: limited shared data and dedicated credentials.

### 20.4. Identify data and owners

Orders and customer information are classified according to data policy. Invoices are stored in object storage; logs retain only reference identifiers. The payment provider receives only the data needed for transactions. Each service, data store, and trust relationship has an owner recorded in the inventory.

### 20.5. Define testing scope

A testing activity might cover only public APIs and the staging environment with test tenants. The payment provider and external IdP are recorded as dependencies but are not directly tested without authorization. CI/CD and the control plane are still reviewed for configuration, permissions, and auditing under a separate plan.

This example shows that a system boundary is broader than a set of URLs. It includes assets, identities, data, administrative privileges, and dependencies needed for the system to operate.

## 21. Self-check

1. How does a system boundary differ from a trust boundary and a network boundary?
2. Why might a CI/CD runner outside the production VPC still belong in the analysis scope?
3. Under what circumstances can an out-of-scope component still be a critical dependency?
4. What information should be recorded for a data flow crossing a trust boundary?
5. Why do tenant boundaries remain critical when multiple customers share infrastructure?
6. How does shared responsibility vary across cloud or SaaS service types?
7. What changes should trigger a re-review of the system boundary?

The system boundary is a deliberate model of what an organization must protect, which components can affect the system, and the points where data or permissions cross. When boundaries are defined alongside inventories, data flows, trust relationships, owners, and testing scopes, teams can prioritize controls on the right entry points, dependencies, and administrative paths while updating the attack surface as the architecture evolves.
