# Entry point inventory

## Lesson objectives

An application can be accessed through websites, APIs, administrative portals, webhooks, queues, cloud services, file upload flows, or partner integrations. Some entry points are designed and documented; others emerge when deploying new features, enabling testing services, or modifying infrastructure configurations. Without a reliable entry point inventory, security teams struggle to scope testing and easily miss less visible access paths.

After completing this lesson, learners can:

- Explain entry points and distinguish them from assets or system components.
- Collect entry points from source code, configurations, cloud, networks, and runtime observation.
- Standardize information on protocols, authentication, data, trust boundaries, and owners.
- Compare the expected catalog against active entry points, prioritize verification, and maintain the inventory across its lifecycle.

## 1. What is an entry point?

An **entry point** is an interface or mechanism through which users, external systems, or outside data can send requests, commands, or data into a component. Entry points can exist at the network, application, identity, integration, or cloud platform layer.

Common examples:

- Websites, login pages, forms, and web application endpoints.
- REST, GraphQL, gRPC APIs, internal APIs, and partner APIs.
- Administrative ports, SSH, RDP, VPN, bastions, and cloud control consoles.
- Webhooks, callback URLs, event buses, message queues, and event-receiving jobs.
- File upload flows, data imports, email processing, SFTP, and shared directories.
- Public buckets, database endpoints, serverless function URLs, and managed service ports.
- Federated authentication flows, OAuth redirect URIs, SSO assertion endpoints, and identity integrations.

A single asset can have multiple entry points. An application server may serve public HTTPS, internal APIs, health check endpoints, and an administrative channel. Conversely, one logical entry point can traverse multiple physical components: API gateway, load balancer, service mesh, and then the target service.

An entry point is not synonymous with a vulnerability. It is a location that must be understood and controlled because data or privileges from a different trust domain enter the system there. Every entry point needs an owner, purpose, access scope, and appropriate verification method.

## 2. Classifying entry points across the attack surface

| Category | Examples | Key security questions |
|---|---|---|
| Users and browsers | Websites, logins, forms, uploads, mobile backends | Where can it be accessed from? Where are authentication and authorization enforced? How is input validated? |
| APIs and services | REST, GraphQL, gRPC, service endpoints | Which routes and methods are open? Are there legacy APIs or undocumented routes? Are permissions checked per object? |
| Administration and operations | SSH, RDP, admin consoles, bastions, monitoring endpoints | Who can access them? Are source restrictions, MFA, logging, and provisioning workflows enforced? |
| System integrations | Webhooks, callbacks, OAuth, SSO, partner APIs | Who can send events? How are signatures, audiences, state, and token permissions verified? |
| Data and files | Uploads, imports, email gateways, SFTP, object storage | What data types are accepted? Are content inspection, size limits, access controls, and isolation enforced? |
| Events and background tasks | Queues, topics, event buses, scheduled jobs, serverless triggers | Who can publish events? Are payloads authenticated and validated? What privileges do tasks run with? |
| Cloud and network infrastructure | Public IPs, load balancers, database endpoints, VPNs, private links | Is it reachable from the Internet or other networks? Which network rules and routes allow that path? |

Classification helps the organization select data sources and testing approaches. An HTTPS endpoint needs review of routes, methods, authentication, and input validation; a queue needs review of publish/consume permissions, payloads, workload identity, and message replay resistance.

## 3. Data sources for building an inventory

No single source contains every entry point. Consolidate information from design, source code, deployment configurations, and actual runtime state.

### 3.1. Documentation and design

Collect architecture diagrams, data flow diagrams, API documentation, integration contracts, service catalogs, and change requests. OpenAPI, AsyncAPI, or equivalent documentation can provide expected routes, methods, schemas, and authentication mechanisms. Documentation identifies approved entry points, though it may lag behind the running system.

### 3.2. Source code and application configuration

Review route registrations, controllers, middleware, routers, reverse proxy configs, API gateways, webhook handlers, upload handlers, and feature-flag configurations. Look for dynamically generated routes, plugin routes, and endpoints enabled only in one environment. Cross-check against documentation to uncover unpublished routes or stale docs.

### 3.3. Infrastructure and control plane

Collect DNS records, load balancer listeners, ingresses, firewall rules, security groups, public IPs, API gateways, service mesh routes, cloud endpoints, function URLs, bucket policies, and database access configurations. This source shows which points are reachable according to infrastructure configuration.

### 3.4. Runtime observation

Use access logs, API gateway logs, service mesh telemetry, network flows, WAFs, DNS resolvers, and authentication logs to confirm active entry points. Runtime observation can uncover poorly documented endpoints, but does not prove every endpoint has been invoked. An entry point with zero traffic during the observation period may still exist and must be verified via configuration.

### 3.5. Asset inventories and change systems

Connect the inventory to the CMDB, cloud asset inventory, change management system, CI/CD, and service catalog. Resource creation, modification, and deletion events show when an entry point appeared and who is accountable. When multiple sources exist, store source provenance and update timestamps for each record.

## 4. Fields to record

An inventory record needs enough information to identify the entry point, understand risk, and assign verification. Depending on system scale, start with these fields:

| Field | Information to record |
|---|---|
| Identifier | Stable ID or unique key for the entry point |
| Name and description | Service name, endpoint, or interface; business function |
| Target asset | Application, API, workload, account, or service receiving requests |
| Location and environment | Domain, IP, region, account, project, production/staging/development |
| Protocol and interface | HTTP method/path, gRPC service, port/protocol, queue/topic, or trigger type |
| Reachability | Public, private, internal, partner, VPN, or source-restricted |
| Authentication and authorization | Anonymous, user session, mTLS, API key, OAuth, workload identity, and permission scope |
| Input data | Data types, sources, formats, sensitivity, and size limits |
| Trust boundary | Sending domain, receiving domain, and where data is authenticated or validated |
| Owner | Technical team, operator, and incident contact |
| Status | Approved, active, testing, deprecated, or unverified |
| Evidence | Documentation, commits, configurations, logs, and most recent verification timestamp |

Do not store secrets, tokens, passwords, or real user data in the inventory. Record only the authentication mechanism type, reference identifiers, and links to protected repositories where needed.

## 5. Workflow for building and verifying the inventory

### Step 1: Define scope

Finalize in-scope systems, domains, cloud accounts, environments, networks, services, and third parties. Explicitly record excluded scope and approvers. If active testing or discovery is performed, it must comply with authorized scope and methods.

### Step 2: Collect expected entry points

Pull lists from architecture diagrams, API docs, source code, IaC configs, gateways, ingresses, load balancers, and change systems. Normalize different names pointing to the same entry point, while keeping entries separate if methods, permissions, or environments differ.

### Step 3: Collect observed entry points

Cross-reference DNS, network configurations, cloud asset inventories, access logs, and telemetry. Record configurationally reachable entry points, entry points with observed traffic, and entry points existing only in source code. These three states carry different meanings.

### Step 4: Normalize and link

Link each entry point to its target asset, owner, data flows, identities, and the change that created it. Normalize hostnames, routes, ports, protocols, environments, and cloud IDs to prevent double-counting or omissions.

### Step 5: Verify reality

Compare approved entry points against running configurations. Verify routes, listeners, policies, authentication requirements, authorization, and behavior from authorized vantage points. Use passive checks or scoped test cases to confirm; do not automatically send impactful payloads to out-of-scope systems.

### Step 6: Classify discrepancies and remediate

Classify entry points into:

- **Known and approved:** has owner, purpose, controls, and appropriate evidence.
- **Known but needs improvement:** validly exists yet lacks authentication, access restrictions, logging, or documentation.
- **Unidentified or unapproved:** endpoint, listener, route, or integration lacking an owner or clear operational reason.
- **Inactive:** stale configuration or documentation that needs confirmation and safe removal.

Unapproved entry points must be escalated to the service owner and security team for evaluation. If they introduce high risk, restrict access or pause them according to organizational change and response procedures.

### Step 7: Update and maintain

Tie the inventory to service creation, API change, cloud deployment, and application release workflows. When domains, routes, listeners, permissions, or integrations change, update records and re-verify. Set review cycles by risk level and automatically alert when an entry point lacks an owner or is overdue for verification.

## 6. Reconciling and detecting missed entry points

Comparing multiple perspectives uncovers discrepancies:

| Comparison | Can detect |
|---|---|
| API docs vs. routes in source code | Internal routes, legacy routes, or undocumented methods |
| Source code vs. gateway and ingress | Written routes not yet deployed, or open listeners with no remaining corresponding handler |
| IaC vs. cloud control plane | Manual changes, configuration drift, public IPs, or out-of-pipeline rules |
| DNS vs. certificates and load balancers | Legacy hostnames, ownerless subdomains, or endpoints still routed |
| Service catalog vs. runtime logs | Services receiving requests without an owner or record |
| Identities and policies vs. flow diagrams | Accounts or integrations able to call resources outside declared purposes |

Common discrepancies include forgotten test APIs, temporary administrative endpoints, ownerless webhooks, listeners opened during incident response and never closed, buckets with unintended sharing permissions, and older API versions still maintained.

Do not immediately delete a record solely because no traffic is observed. Confirm the endpoint has been removed from source code, gateways, DNS, infrastructure, and deployment configurations. For unused entry points, coordinate with owners to shut them down per process, check dependencies, and save closure evidence.

## 7. Prioritizing verification by risk

When the inventory is large, prioritize entry points having one or more of the following traits:

- Reachable publicly or from untrusted partner networks.
- Requiring no authentication, or using weak authentication and overly broad permissions.
- Accepting untrusted data, files, queries, or event messages.
- Having access to sensitive data, secrets, administrative functions, or core systems.
- Sitting on boundaries between the Internet and internal networks, between accounts, or between data classification levels.
- Lacking logs, lacking an owner, unverified for a long period, or recently modified.

Evaluate both abuse potential and impact. An internal endpoint may carry high risk if called by many workloads with read access to critical data. A public endpoint with strong authentication still requires inspection because the pool of actors able to send requests is large.

## 8. Example: detecting a legacy API still active

A development team publishes the `/v2/orders` API in current documentation. During review, the security team discovers the gateway still routes `/v1/orders/export`, even though this route does not appear in new docs. Logs show the legacy route still receives requests from a partner application. The endpoint uses tokens with broad read scopes and exports order data.

The review team executes these steps:

1. Look up the route in source code, gateway, change history, and integration catalog to identify the owner.
2. Inspect tokens, scopes, authorized partners, returned data, and usage logs.
3. Verify whether the partner still depends on the legacy route; check contracts and version migration plans.
4. If the route is no longer needed, coordinate revoking permissions, removing the route, and confirming no other access paths remain.
5. If it must remain during a transition period, restrict partners and scopes, add a sunset deadline, increase monitoring, and log an exception.
6. Re-check from the gateway and runtime logs after changes; update the inventory with the new status and evidence.

The example shows API documentation is only one source. Gateway state and runtime logs confirm the endpoint remains reachable and in use.

## 9. Sample inventory record

The following sample illustrates required fields for an API. Adapt field names to the asset management system or inventory tool in use.

```yaml
entry_point_id: EP-ORDERS-API-017
name: "Orders export API v1"
asset: "orders-service-prod"
environment: "production"
location: "api.example.internal"
interface:
  protocol: "HTTPS"
  method: "GET"
  path: "/v1/orders/export"
  gateway: "partner-api-gateway"
exposure: "partner"
authentication: "OAuth2 access token"
authorization_scope: "orders.export"
input_data: "order query parameters"
output_data: "order records"
trust_boundary: "partner integration to production service"
owner: "Orders platform team"
approval: "CHG-2026-0441"
status: "active; migration review"
last_verified: "2026-11-28"
evidence:
  - "gateway-route-config"
  - "api-access-log-review"
```

Do not include real tokens or order data in the record. Use reference IDs pointing to configurations, logs, or tickets with appropriate access controls.

## 10. Entry point inventory checklist

- [ ] Scope of systems, domains, accounts, environments, and third parties is defined.
- [ ] Entry points are collected from docs, source code, IaC, gateways, networks, cloud, and runtime.
- [ ] Each entry point has an identifier, target asset, protocol, location, and owner.
- [ ] Reachability, authentication, authorization, and input data are documented.
- [ ] Related trust boundaries and data flows are linked.
- [ ] Expected entry points are compared against actual configs and observed logs.
- [ ] Ownerless routes, listeners, webhooks, queues, and admin endpoints are investigated.
- [ ] Discrepancies have priority, assignee, deadline, and verification evidence.
- [ ] Retired entry points are safely removed across relevant configuration layers.
- [ ] Inventory is updated with changes and has a periodic review schedule.

## 11. Conclusion

An entry point inventory tells where a system can receive requests or data, through which interfaces, under which identities, and to which components. A reliable catalog must combine documentation, source code, infrastructure configurations, and runtime state; every record must have an owner and verification evidence. Regular reconciliation uncovers forgotten endpoints, unapproved routes, and changes that expand the attack surface.
