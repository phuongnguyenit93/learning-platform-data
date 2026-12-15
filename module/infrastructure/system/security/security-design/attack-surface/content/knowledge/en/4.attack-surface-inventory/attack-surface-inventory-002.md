# Service Inventory: Inventorying Services and Interaction Points

A **service inventory** is a structured catalog of the services an organization provides, operates, or depends on. A service may be a web application, API, business-processing backend, data platform, identity service, network component, cloud workload, or a vendor SaaS service. The service catalog helps answer key questions: which services exist, whom they serve, who is accountable, where they can be reached, what data they process, and which components they depend on.

In attack surface management, service inventorying connects fragmented technical assets into units with operational and security meaning. A service typically has many underlying resources such as load balancers, containers, databases, queues, roles, and secrets. Conversely, a shared resource may serve multiple services. Therefore, the service catalog must preserve the relationships between logical services, deployment resources, interfaces, identities, and data flows.

The goal of this lesson is to build a service catalog reliable enough to identify entry points, determine ownership, analyze attack paths, prioritize hardening, and track changes. The catalog must be updated continuously because services can be newly created, change endpoints, add integrations, transfer ownership, or be decommissioned.

## 1. How Is a Service an Inventory Unit?

A service is a technical or business capability with a relatively clear purpose and scope of responsibility. For example, "order processing" may include an order-intake API, pricing service, processing queue, database, and payment integration. These components work together to provide a capability to users or other services.

A service should not be equated with a single server, repository, or hostname. An application may be deployed across multiple workloads and regions; an API gateway may serve multiple services; a hostname may point through a CDN to multiple backends. Inventorying should identify the logical unit first, then link the relevant technical components and interaction points.

| Object | Role in Inventory | Examples |
|---|---|---|
| Service | Unit delivering a capability, with an owner and purpose | Order Processing, Identity Service |
| Application | Software or group of software implementing functionality | Web portal, mobile backend |
| Interface | How people or systems interact with the service | REST API, GraphQL, webhook, admin interface |
| Endpoint | Specific address or routing point of an interface | `api.example.com/v1/orders` |
| Deployment resource | Component running or supporting the service | Container, VM, database, queue, load balancer |
| Integration | Relationship exchanging data or commands with other systems | Payment provider, identity provider, SaaS connector |

The service catalog does not replace the cloud resource inventory, CMDB, application catalog, or SBOM. It links those sources from a service perspective so evaluators understand which components support a capability and which interaction points can impact it.

### 1.1. Scope of Services to Include in the Catalog

The scope should include internally developed services, shared platform services, and external services the system depends on. They can be grouped as follows:

- **User-facing services:** websites, mobile backends, customer portals, partner portals, and internal applications.
- **API and integration services:** REST, GraphQL, gRPC, webhooks, message brokers, event buses, and partner APIs.
- **Backend business services:** payment processing, order management, search, notifications, file processing, and reporting.
- **Platform services:** identity, DNS, logging, monitoring, secrets, configuration, storage, and shared databases.
- **Operations and release services:** CI/CD, artifact registries, configuration management, support tools, and administrative access.
- **Third-party services:** SaaS, payment gateways, email/SMS delivery, analytics, customer support, and identity verification services.

An internal-only service still needs to be inventoried if it processes critical data, holds privileged permissions, or can impact other services. The label "internal" describes intended scope; it does not prove that the entry point is reachable only by trusted parties.

## 2. Information to Record for Each Service

A service record should contain enough information for teams to understand its purpose, owner, criticality, and interaction surface. Not every field applies to every service, but missing data states should be made explicit.

| Information Group | Fields to Record | Questions to Answer |
|---|---|---|
| Identification | Service ID, name, description, version, or status | What service is this and what does it do? |
| Accountability | Owner team, technical owner, contact channel, business unit | Who handles changes and incidents? |
| Classification | Environment, criticality, tier, data processed | How far would an incident reach and what data is involved? |
| Reachability | Public/private, hostname, endpoint, port, protocol, network zone | Who or which systems can call the service? |
| Authentication and authorization | Authentication mechanism, workload identity, permission model | Who can call it and what actions are permitted? |
| Data flows | Source, destination, data types, storage, sharing | Which boundaries does data cross? |
| Dependencies | Calling services, called services, supporting resources | Where could an issue affect this service? |
| Operations | Repository, pipeline, deployment schedule, logging, monitoring | How is the service changed and observed? |
| Lifecycle | Created date, review date, retirement status | Is the information still accurate and is the service still needed? |

A stable identifier such as `service_id` should be used rather than relying solely on a display name. Names can change during rebranding or restructuring; stable identifiers link tickets, findings, diagrams, repositories, and resources over time.

### 2.1. Recording Interfaces and Endpoints

Each service may have multiple interfaces: user UI, public API, internal API, admin endpoint, webhook, file transfer port, queue-based communication, or control channel. Create records for each interface rather than recording only a generic hostname.

For APIs, useful details include base URL, path or route group, methods, version, protocol, data types, authentication requirements, authorization checks, and rate limits. For webhooks, record valid senders, signature or token verification mechanisms, replay protection, and duplicate event handling policies. For admin interfaces, specify allowed networks or identities and the access provisioning process.

It is not always necessary to store every route at the same level of detail. Routes can be grouped by API product or function, but sensitive routes such as administration, data export, permission changes, refunds, or file uploads must be identified individually to evaluate permissions and impact.

### 2.2. Recording Identities and Permissions

For each interface, determine who can invoke it: end users, employees, partners, service accounts, or workload identities. Record authentication mechanisms such as sessions, OAuth/OIDC, mutual TLS, signed requests, or service tokens. Then determine how permissions are checked at the function, object, and data levels.

A service having authentication does not mean every request is properly authorized. For example, an API may validate a token properly yet still allow a user to access another user's records if object-level authorization checks are missing. The catalog should state the mechanisms and permission scopes to verify, rather than simply marking "authentication enabled".

## 3. Discovery Sources and Building the Service Catalog

No single source fully reflects active services. Aggregate from declared sources, deployment sources, and runtime observations, while storing provenance and collection timestamps.

### 3.1. Governance and Architecture Sources

Initial sources can include application catalogs, CMDBs, service catalogs, architecture diagrams, API documentation, owner lists, SaaS procurement records, and vendor catalogs. These help identify business purpose, accountability, and known dependencies. However, documentation may be outdated or omit newer services.

### 3.2. Development and Deployment Sources

Repositories, deployment manifests, IaC, CI/CD pipelines, container registries, service meshes, Kubernetes service discovery, and API gateway configurations can show which services are built, deployed, or routed. This data helps connect service names to running workloads and versions.

One repository does not necessarily correspond to one service; one service may be built from multiple repositories. Similarly, one pipeline may deploy multiple services. Use metadata and deployment relationships for linking rather than inferring solely from repository names.

### 3.3. Network and Runtime Sources

DNS, certificate inventories, load balancers, CDNs, firewalls, API gateways, ingress controllers, service meshes, access logs, and telemetry can reveal endpoints in active use. These sources are especially useful for detecting legacy hostnames, undocumented endpoints, or unexpectedly exposed services.

Runtime observation may miss infrequently used services or event-driven services. Therefore, zero traffic over a period does not prove a service no longer exists. Cross-check against configurations, owners, and operational history before making decisions.

### 3.4. Identity and Third-Party Sources

IAM systems, SSO, OAuth application registries, service principal lists, secret managers, vendor management systems, and integration records help find services or connections with data access permissions. In particular, OAuth apps and tokens granted to SaaS tools can create access paths that traditional network diagrams do not show.

For third-party services, record the vendor name, internal owner, purpose, shared data types, integration permissions, authentication method, data processing locations if known, and how to revoke permissions. Contracts or procurement records can confirm a service was approved, but which integrations are actually active still requires verification.

### 3.5. Consolidation and Verification

During aggregation, normalize Service ID, name, owner, environment, and interface types. Use hostname, API identifier, deployment label, repository URL, or provider tenant ID as appropriate linking keys. Retain source and observation timestamps to resolve conflicting data.

A service newly discovered from runtime that is not yet in the catalog should be placed in a `pending-owner` or `pending-validation` state. The inventory team can trace DNS, certificates, pipelines, IAM, repositories, and tickets to locate an owner; the owner must confirm purpose and scope before the record is considered verified.

## 4. Modeling Relationships Between Services

A service rarely operates in isolation. It may receive requests from a frontend, authenticate via an identity provider, write data to a database, send events to a queue, and call an external vendor. These relationships form data and permission paths and indicate where an incident could propagate.

The following relationship types should be recorded:

- **Consumes:** the service calls or uses another service.
- **Provides to:** the service provides an API or data to another service.
- **Authenticates with:** which identity provider the service relies on.
- **Stores in:** which database, object storage, or data platform the service stores data in.
- **Publishes / subscribes:** which queue or event bus the service sends or receives events through.
- **Integrates with:** which vendor or partner system the service exchanges data with.
- **Deployed by:** which pipeline or platform deploys the service.
- **Owned by:** which team is accountable and which teams are dependents.

For example, an ordering flow can be represented as follows:

```mermaid
flowchart LR
    USER[Customer] --> WEB[Web storefront]
    WEB --> API[Order API]
    API --> IDP[Identity provider]
    API --> DB[(Orders database)]
    API --> QUEUE[Order event queue]
    QUEUE --> WORKER[Fulfillment worker]
    WORKER --> PAY[Payment provider]
    WORKER --> MSG[Notification service]
```

Diagrams should be annotated with protocols, data types, identities, and trust boundaries when applied to real systems. For instance, distinguish the user token sent to Order API from the workload identity the worker uses when calling the Payment provider. The two flows have different principals, permissions, and consequences.

### 4.1. Using Relationships to Identify Attack Paths

Suppose a public API service receives requests, uses a role with read permissions on order data, and sends events to a queue. If the API has an authorization flaw, data may be accessed without authorization. If the queue allows an inappropriate producer to inject forged events, downstream workers may perform unintended actions. Therefore, evaluating an API requires examining data access permissions, event publishing permissions, and consumer behavior.

When mapping an attack path, describe the starting point, intermediate services, interfaces, identities, data, trust boundaries, and target assets. Distinguish verified steps from assumptions needing testing. A dependency relationship by itself does not prove exploitability; risk arises from the combination of reachability, permissions, and weaknesses.

## 5. Classifying and Prioritizing Services

The catalog should help teams determine which services need review first. Classification can be based on business criticality, data type, reachability scope, privileges, and architectural role.

### 5.1. Criticality Levels

A simple model can divide services into tiers:

| Level | Reference Characteristics | Security Prioritization Approach |
|---|---|---|
| Critical | Supports core processes, processes sensitive data, or holds broad-impact permissions | Clear owner, strict change review, continuous monitoring, and scheduled testing |
| High | Significant impact on customers, data, or many other services | Full inventory of interfaces and permissions, dependency tracking, and prioritized remediation |
| Medium | Limited impact scope, defined controls, and identified dependencies | Periodic review, change verification, and risk tracking |
| Low | Low-criticality service, does not process sensitive data, and has limited scope | Maintain owner, inventory, and appropriate baseline |

Specific criteria must be agreed upon by the organization. An internal service with administrative permissions across multiple accounts may have high criticality even without a public endpoint. A public website serving only static content may have lower impact than a transaction management API.

### 5.2. Evaluating by Interaction Surface

For each service, examine:

- How many active interfaces and endpoints exist?
- Which interfaces are public, internal, administrative, or partner-facing?
- Are there distinct authentication and authorization mechanisms for each interaction type?
- Does the service process sensitive data or hold special privileges?
- Does it depend on shared services or external vendors?
- Are there legacy endpoints, unsupported versions, or unused integrations?
- Are logs, alerts, and an owner capable of handling findings in place?

Endpoint count should not be used as the sole risk metric. One administrative endpoint with broad permissions can matter more than hundreds of endpoints reading only public data. Combine reachability, permissions, data, criticality, and lateral propagation potential.

## 6. Maintaining the Service Inventory Across the Lifecycle

The service catalog must evolve alongside the system. Inventory updates should be integrated into service creation, releases, architectural changes, third-party procurement, and decommissioning.

A reference lifecycle includes:

1. **Registration:** when proposing a new service, issue a Service ID and define the owner, purpose, environment, and criticality.
2. **Design:** declare interfaces, data, identities, dependencies, and trust boundaries.
3. **Deployment:** link repositories, pipelines, runtime resources, endpoints, and actual configurations.
4. **Operations:** update changes and monitor exposure, permissions, dependencies, and alerts.
5. **Review:** owners periodically confirm that the service, endpoints, and integrations are still needed.
6. **Decommissioning:** revoke DNS, certificates, tokens, permissions, endpoints, secrets, and data per policy; update dependent services.

### 6.1. Handling Orphaned Endpoints and Services

Orphaned endpoints can appear when a service changes versions, switches vendors, or shuts down while DNS, certificates, API gateway routes, or firewall rules remain. These points can create domain takeover risks, misrouted backend access, or exposed legacy interfaces.

Before deleting an endpoint, verify traffic, owner, dependencies, and retention requirements. If an endpoint is no longer needed, revoke associated routes, DNS, certificates, tokens, and rules through change management. Record decommissioning evidence so the endpoint is not recreated unintentionally.

### 6.2. Detecting Service Changes

Changes that must be reflected in the catalog include:

- Adding or removing hostnames, endpoints, routes, or API versions.
- Changing public exposure scope, ingress, egress, or routing mechanisms.
- Changing authentication, permissions, OAuth applications, or workload identities.
- Adding new data, databases, queues, or vendors.
- Changing owner, repository, pipeline, or deployment platform.
- Changing criticality or lifecycle status.

Events from API gateways, DNS, cloud audit logs, service meshes, CI/CD, and IAM systems can detect changes. When a change does not match approved records, determine who executed it, its purpose, and its impact before updating the official status.

## 7. Example Service Inventory Record

The example below describes an order-processing service. Values are solely for illustrating record structure.

```yaml
service:
  id: SVC-ORDER-001
  name: Order API
  description: Receive and manage customer orders
  environment: production
  criticality: high
ownership:
  owner_team: commerce-platform
  technical_contact: commerce-oncall
  business_owner: order-operations
interfaces:
  - id: IF-ORDER-PUBLIC
    type: REST API
    endpoint: https://api.example.com/v1/orders
    exposure: public
    authentication: OIDC access token
    authorization: customer-and-order-level
    data: order-details
  - id: IF-ORDER-ADMIN
    type: Admin API
    endpoint: https://admin-api.example.com/orders
    exposure: restricted
    authentication: workforce-identity
    authorization: privileged-role
dependencies:
  consumes:
    - identity-provider
    - pricing-service
  stores_in:
    - orders-database
  publishes_to:
    - order-event-queue
integrations:
  - payment-provider
operations:
  repository: commerce/order-api
  deployment_pipeline: order-api-production
  logging: centralized-audit
lifecycle:
  state: active
  last_owner_review: "2026-11-28"
inventory:
  source: service-catalog-and-runtime-discovery
  validation_status: confirmed
```

From the record, evaluators can see the service has two interfaces with different access scopes. The public API uses user tokens and requires customer- and order-level authorization checks; the Admin API uses workforce identity and a privileged role. Dependencies indicate that the identity provider, pricing service, database, queue, and payment provider must be considered when analyzing attack paths.

Catalog information must be verified against running configurations. If `exposure: restricted` is declared while the actual route is reachable from the Internet, record the discrepancy and remediate it. Do not treat self-declared records from development teams as the sole proof of runtime state.

## 8. Automating and Measuring Inventory Quality

At scale, discovering endpoints, workloads, and deployment relationships can be automated and then merged into the service catalog. Automation should reduce discovery time and assist change comparison, while owners still confirm business purpose, criticality, and accountability.

An automation workflow can proceed as follows:

1. Collect services from catalogs, repositories, IaC, pipelines, API gateways, DNS, certificates, and runtime discovery.
2. Normalize identifiers, names, environments, owners, endpoints, and interface types.
3. Map services to deployment resources and dependent services.
4. Detect duplicate records, unowned endpoints, and unregistered runtime services.
5. Compare changes against confirmed states or change management records.
6. Send verification requests to owners and track deadlines.
7. Feed abnormal exposures or permissions into the risk management process.

Catalog quality can be tracked with:

- Percentage of critical services with confirmed owners.
- Percentage of critical endpoints with protocol, exposure, authentication mechanism, and owner.
- Percentage of services with documented dependencies and data flows.
- Count of runtime services missing from the catalog.
- Count of unowned endpoints or endpoints with zero traffic pending verification.
- Time from when a new endpoint appears to when it is recorded.
- Percentage of services reviewed by owners on schedule.
- Time to remediate out-of-process changes or high-risk findings.

Metrics require clear measurement scope and denominators. For example, the percentage of endpoints with owners is trustworthy only when endpoint discovery sources adequately cover the organization's networks, accounts, and gateways.

## 9. Service Inventory Checklist

- [ ] User-facing, API, backend, shared platform, and third-party services have been identified.
- [ ] Each service has a stable Service ID, description, environment, and lifecycle status.
- [ ] Owner team, technical contact, and business unit are recorded.
- [ ] Public, internal, administrative, and partner interfaces are listed separately.
- [ ] Endpoints specify protocol, reachability scope, authentication mechanism, and authorization checks.
- [ ] Data processed, sources, destinations, and trust boundaries are described.
- [ ] Relationships between services and deployment resources are linked.
- [ ] Dependent services, integrations, and workload identities are recorded.
- [ ] Repositories, pipelines, artifact sources, and monitoring systems are traceable.
- [ ] Catalog data is reconciled with runtime, DNS, API gateways, and IAM.
- [ ] Orphaned services or endpoints have a verifying owner and remediation plan.
- [ ] Changes to endpoints, permissions, integrations, and owners are updated across the lifecycle.
- [ ] Critical services are reviewed periodically with confirmation evidence.

## Conclusion

A service inventory describes the logical services an organization provides or depends on, along with their interfaces, endpoints, identities, data, owners, and relationships. Combining catalog, development, deployment, network, runtime, and IAM sources uncovers both known services and unexpected interaction points. When the catalog is verified and maintained across the lifecycle, teams can see data and permission paths, identify services needing prioritized hardening, and assign changes and findings to the right owners.
