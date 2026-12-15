# Building a REST API Inventory

## Learning Objectives

After this lesson, you can:

- Explain why REST APIs are a critical part of an application's attack surface.
- Define scope, data sources, and controlled discovery methods for REST APIs.
- Normalize APIs by host, version, resource, path, method, and operation.
- Document authentication, authorization, inputs, outputs, sensitive data, and dependencies.
- Distinguish active APIs, legacy APIs, hidden endpoints, duplicate endpoints, and unverified endpoints.
- Design an inventory with owners, evidence, lifecycle status, exposure levels, and confidence levels.
- Use the inventory to prioritize testing, uncover gaps, and manage API changes.

## 1. Context: Why Do We Need a REST API Inventory?

REST APIs allow applications, services, and partners to exchange data via resources and HTTP methods. A single product may have public APIs for customers, internal APIs between microservices, administrative APIs, APIs for mobile clients, and vendor integration APIs. These endpoints may be deployed across multiple hosts, gateways, versions, and environments.

If an organization only inventories websites or domains, it lacks a complete picture of the operations the system performs. An API can read profiles, change order states, create transactions, upload files, grant permissions, send webhooks, or access backend data. Every operation is an interaction point that must be understood in terms of identity, permissions, data, and dependencies.

A **REST API inventory** is a structured catalog of APIs owned or authorized for management by the organization, including endpoints, methods, purposes, owners, environments, authentication, authorization, data, dependencies, exposure, status, and verification evidence.

In module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, a REST API inventory supports:

- Identifying the application's actual entry points and interaction surface.
- Classifying public, partner, internal, and management APIs.
- Finding undocumented endpoints, old versions, and orphaned APIs without owners.
- Linking operations to data, identities, services, and trust boundaries.
- Prioritizing testing by exposure, privileges, data sensitivity, and business impact.
- Tracking new or modified APIs after every release.

An inventory has value when it can answer which endpoints exist, who is responsible, who can invoke them, what data passes through, and what evidence proves that information.

## 2. REST APIs and Components to Inventory

REST (Representational State Transfer) is an architectural style using resources, representations, and the HTTP protocol. In practice, many APIs are called REST even when they only adopt part of the REST constraints. When building an inventory, focus on the HTTP interface and actual behavior rather than product labels alone.

### 2.1 API, Resource, Endpoint, and Operation

- **API:** an interface allowing a client or service to interact with a system.
- **Resource:** an object or collection of objects managed by the API, such as customer, order, invoice, or payment.
- **Endpoint:** the address and path used to access a resource or function.
- **HTTP method:** the requested action on an endpoint, such as GET, POST, PUT, PATCH, or DELETE.
- **Operation:** a specific combination of host, path, method, version, and business behavior.

One path may support multiple methods with different permissions and impacts. For example, GET /orders/{orderId} reads an order, PATCH /orders/{orderId} updates certain fields, while DELETE /orders/{orderId} may cancel or delete an order according to policy. The inventory must separate each operation for accurate assessment.

### 2.2 API Identification Fields

| Component | Example | Question to Document |
|---|---|---|
| Scheme/host | https://api.example.test | Does the host belong to the organization and scope? |
| Base path | /v1 | Where is the API version specified? |
| Resource path | /orders/{orderId} | How are resources and identifiers represented? |
| Method | GET, POST, PATCH | What action does the operation perform? |
| Content type | application/json | What representations does the API accept and return? |
| Authentication | OAuth access token | How is the caller authenticated? |
| Authorization | order:read, tenant ownership | Which resources is the caller allowed to act on? |
| Schema | Request/response fields | What data do inputs and outputs contain? |
| Dependency | Order service, database | Where does the API call or send data? |
| Exposure | Public, partner, internal | Which network zones or principals can access it? |

## 3. Defining Inventory Scope

Before collecting data, agree on which APIs the inventory should cover and how far collection authorization extends.

### 3.1 Scope Classification

- **Public API:** exposed to external users or applications.
- **Partner API:** intended solely for integrated partners or providers.
- **Internal API:** serves communication between internal services or applications.
- **Management API:** used for platform administration, configuration, operations, or control.
- **Mobile/backend API:** used by mobile apps or desktop clients.
- **Legacy API:** older versions still maintained or having consumers not yet migrated.
- **Third-party API:** API operated by a vendor; document dependencies and contractual terms.

### 3.2 Defining Boundaries

Explicitly state:

1. Domains, hostnames, IPs, API gateways, and load balancers in scope.
2. Relevant accounts, projects, subscriptions, clusters, or environments.
3. API versions and service owners.
4. Internal consumers, external clients, and partners.
5. Third-party, SaaS, or vendor assets not authorized for testing.
6. Operations with side effects that must be excluded or performed only in test environments.

Do not automatically bring vendor APIs into testing scope simply because they appear in application configuration. For external APIs, record the name, host, purpose, exchanged data, and internal owner; any active interaction must comply with granted permissions and provider terms.

## 4. Data Sources for REST API Discovery

A solid inventory is built from multiple sources. Each source has different coverage and limitations.

### 4.1 API Specifications

OpenAPI/Swagger typically describes servers, paths, methods, parameters, request bodies, responses, schemas, security schemes, and tags. This is a good source to understand intended design and establish a baseline.

However, specs may omit new endpoints, retain deleted old routes, or differ from runtime. Record the version, update timestamp, and owning repository. Do not treat every documented operation as active.

### 4.2 API Gateways and Reverse Proxies

Gateway configuration can provide hostnames, routes, methods, backend services, authentication policies, quotas, rate limits, and transformations. Access logs help identify used operations and observed frequency.

Logs may miss direct-to-service traffic, internal traffic, or requests handled at another layer. Clearly record which gateway was observed and the data timeframe.

### 4.3 Application Code and Route Configuration

Route registrations, controllers, routers, middleware, and schemas in source code can indicate implemented endpoints. Cross-check branches/releases against what is actually running. Code may contain undeployed routes or disabled feature flags.

### 4.4 Browsers, Mobile Clients, and Integrations

Walkthroughs using test accounts can uncover APIs that users actually invoke. Mobile apps, desktop clients, webhooks, and service integrations may use endpoints absent from the web frontend.

Only analyze clients and hosts within authorized scope. Do not send requests to vendor endpoints or endpoints without confirmed scope.

### 4.5 DNS, Certificates, and Service Catalogs

DNS and certificates help identify hosts/API domains; the service catalog provides owners, purposes, criticality, and dependencies. These sources help link hosts to services, though they do not by themselves prove an endpoint is active.

### 4.6 Runtime Telemetry

Access logs, tracing, WAF logs, service mesh telemetry, and application metrics help verify actual operations. Control access, mask sensitive data, and define the observation window.

### 4.7 Cloud and Container Configuration

Load balancers, ingress, API gateways, service meshes, Kubernetes Services, and deployment manifests can show how APIs are exposed and backends routed. Compare declarative configuration against runtime state to detect drift.

## 5. REST API Inventory Workflow

1. **Define scope:** list hosts, services, environments, accounts, versions, and exceptions.
2. **Collect sources:** gather specs, route code, gateway configurations, logs, service catalogs, and authorized client traffic.
3. **Normalize:** standardize hosts, base paths, versions, path templates, methods, and content types.
4. **Separate operations:** each method/path/version combination gets its own record if behavior or policy differs.
5. **Describe purpose:** identify resource, business action, consumers, and owner.
6. **Classify access:** record authentication, roles, scopes, tenant, and object-level authorization.
7. **Classify data:** record inputs, outputs, data classification, and downstream destinations.
8. **Map dependencies:** identify related gateways, services, databases, queues, storage, and vendors.
9. **Verify runtime:** check endpoints in approved environments and timeframes.
10. **Mark lifecycle:** active, deprecated, inactive candidate, unknown, or out of scope.
11. **Assess exposure and risk:** prioritize public APIs, high privileges, sensitive data, and operations with side effects.
12. **Store evidence and owner:** record source, timestamp, confidence, and responsible owner.
13. **Reconcile periodically:** update the inventory after releases, gateway changes, migrations, and decommissions.

~~~mermaid
flowchart TD
    A[Scope and owner] --> B[Spec / Code / Gateway / Client / Logs]
    B --> C[Normalize host, version, path, method]
    C --> D[Separate operations and attach resource]
    D --> E[AuthN, AuthZ, and data classification]
    E --> F[Dependencies and exposure]
    F --> G[Runtime verification]
    G --> H[Inventory with evidence and lifecycle]
    H --> I[Review, prioritize, and track drift]
~~~

## 6. Normalizing API Identifiers

Without identification rules, the same operation may appear as multiple records or distinct APIs may be mistakenly merged.

### 6.1 Suggested Identification Key

An operation identifier can be based on:

- API/service ID.
- Environment.
- Host or gateway identity.
- API version.
- HTTP method.
- Path template.

Example logical key:

~~~text
orders-api | production | api.example.test | v1 | GET | /orders/{orderId}
~~~

Do not use concrete values like a specific order ID or customer ID as the endpoint identifier. Path templates group requests to the same route without storing business data.

### 6.2 Normalizing Paths and Parameters

- Standardize slashes, casing, and path representation according to system conventions.
- Replace dynamic identifier values with placeholders, e.g., /customers/{customerId}.
- Preserve the method because the same path can perform different actions.
- Document query parameters by name, type, required/optional, and purpose.
- Do not store token values, sessions, emails, or personal data in the inventory.
- Record versions in URLs, headers, or gateway mappings.
- Distinguish redirect endpoints, aliases, and canonical routes.

### 6.3 API Versions

Versions may appear in paths (/v1), headers, media types, or gateway configurations. Clearly document how versions are selected, release dates, support status, and planned retirement dates.

Old API versions may still be used by mobile clients, partners, or batch jobs. Before marking deprecated or removing, verify consumers, traffic, owner, and migration plans.

## 7. Documenting HTTP Methods and Business Impact

| Method | Common Semantics | Inventory Focus |
|---|---|---|
| GET | Read resource representation. | Returned data, filtering, pagination, and authorization. |
| POST | Create resource or perform action. | Side effects, idempotency, validation, and creation permissions. |
| PUT | Replace resource representation. | Scope of replaced fields and update permissions. |
| PATCH | Partially update a resource. | Field-level authorization and mass assignment. |
| DELETE | Delete or mark resource as deleted. | Recoverability, cascading effects, and deletion permissions. |
| HEAD | Fetch metadata similar to GET, without response body. | Exposed metadata and access policy. |
| OPTIONS | Advertise supported methods or capabilities per config. | CORS and permitted methods. |

The method alone does not determine risk level. GET can expose sensitive data; POST can create transactions; PATCH can alter administrative fields; DELETE can impact multiple records via cascade. The inventory must document business behavior and side effects, not just the method name.

## 8. Authentication and Authorization

### 8.1 Authentication

Document how the API identifies callers:

- Anonymous/public access.
- Session cookie.
- OAuth 2.0 or OpenID Connect access token.
- API key.
- Mutual TLS.
- Service identity or workload identity.
- Custom system authentication mechanism.

For tokens, document token type, issuer, audience, scopes, expiry, and revocation mechanism at a descriptive level. Do not put token values or secrets in the inventory.

### 8.2 Authorization

Document permissions enforced at each level:

- **Function-level:** is the caller allowed to perform the function?
- **Object-level:** is the caller allowed to act on the specific resource?
- **Field-level:** is the caller allowed to read or modify individual fields?
- **Tenant-level:** is the caller restricted to their own tenant?
- **Property/state-level:** is the operation valid for the resource's current state?

An authenticated API can still lack authorization. For example, a logged-in user might change orderId in the path to view someone else's order if the server only validates the token without checking ownership.

### 8.3 Permission Matrix

| Operation | Anonymous | Customer | Support | Admin |
|---|---|---|---|---|
| GET /products | Yes | Yes | Yes | Yes |
| GET /orders/{orderId} | No | Own orders | Per policy | Per policy |
| POST /orders | No | Yes | Per workflow | Yes |
| PATCH /orders/{orderId} | No | Allowed fields | Per policy | Per policy |
| GET /admin/audit-events | No | No | Restricted | Yes |

This is an illustrative example. Owners must confirm the actual matrix, including service-to-service and support access cases. Do not assume admin can read all data or support can cross all tenant boundaries.

## 9. Inventorying Inputs, Outputs, and Data Classification

Each operation should record the types of data entering and leaving:

| Location | Information to Describe | Risks to Consider |
|---|---|---|
| Path parameter | Resource ID, tenant ID, slug. | IDOR/BOLA, tenant confusion, enumeration. |
| Query parameter | Search, filter, sort, pagination. | Injection, excessive data exposure, resource exhaustion. |
| Header | Authorization, tenant context, trace ID. | Trusting client-controlled headers, token leakage. |
| Cookie | Session and preferences. | Session theft, CSRF, misconfigured scope. |
| Request body | JSON/XML/form and fields. | Validation, mass assignment, business rule bypass. |
| File | Upload/import and metadata. | File parsing, malware, storage exposure. |
| Response body | PII, financial, internal metadata. | Excessive data exposure, cross-tenant disclosure. |
| Error response | Error codes, stack traces, internal details. | Information disclosure. |

Classify data according to organizational policy, e.g., public, internal, confidential, restricted, or equivalent levels. Record data types and processing purposes; do not copy real payloads unless required.

Pay special attention to APIs returning more fields than the UI displays. A client hiding a field does not mean the server protected that field.

## 10. Identifying Dependencies and Trust Boundaries

A REST API is often an intermediary layer between clients and other services. Document:

- API gateways or reverse proxies.
- Identity providers and token validation services.
- Application services and service identities.
- Databases, caches, search indexes, and object storage.
- Message brokers, event buses, and background workers.
- Webhooks, callbacks, and vendor APIs.
- Logging, monitoring, and analytics.

For each relationship, record source, destination, protocol, identity, data type, purpose, and trust boundary. Identify where tokens are validated, permissions checked, inputs validated, data encrypted, and audits logged.

~~~mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> A[REST API]
    A --> I[Identity Provider]
    A --> O[Order Service]
    O --> D[(Orders DB)]
    O --> P[Payment Service]
    O --> Q[Message Broker]
    Q --> W[Notification Worker]
    W --> V[Email/SMS Provider]
~~~

The diagram is a reference model. When building an actual inventory, verify each connection using API specs, configurations, service catalogs, traces, or runtime evidence. Do not infer access rights solely from an architecture diagram.

## 11. Case Study: Inventorying an Order Management REST API

### 11.1 Context

An enterprise has an order management application for customers and support staff. The frontend calls a REST API via an API gateway. The backend consists of Order Service, Customer Service, Payment Service, and Notification Worker.

Information provided by the owner:

- Public API: api.shop.example.test.
- Internal admin API: admin-api.shop.internal.
- Current API version: v1.
- Environments: production and staging.
- Consumers: web frontend, mobile app, support console, and internal jobs.
- Data: customer profiles, shipping addresses, orders, transactions, and audit events.
- Test accounts: two test customers and one test support user in staging.

Inventory scope covers the two APIs managed by the enterprise. The payment provider and email/SMS provider are recorded only as dependencies; their endpoints are not directly tested.

### 11.2 Collecting Sources

The team performs:

1. Pulls the OpenAPI spec from the owner-confirmed repository.
2. Pulls route mappings and gateway configurations for staging.
3. Uses test customer accounts to walk through browsing products, placing orders, and viewing status.
4. Uses the test support account to walk through lookup and policy-permitted updates.
5. Cross-checks staging access logs within the test window.
6. Maps operations to services, databases, and providers via the service catalog.
7. Records differences between spec, route code, and runtime.

Do not send requests to production in this exercise; all active checks occur in staging under approved scope.

### 11.3 Sample Operation Catalog

| ID | Method and Path | Purpose | AuthN/AuthZ | Core Data | Owner/Service |
|---|---|---|---|---|---|
| API-001 | GET /v1/products | Product listing | Public; public data | Product metadata | Catalog Service |
| API-002 | GET /v1/products/{productId} | Product details | Public; public data | Product detail | Catalog Service |
| API-003 | POST /v1/orders | Create order | Customer token; customer context | Address, items, order | Order Service |
| API-004 | GET /v1/orders | List caller's orders | Customer token; tenant/owner filter | Order summary | Order Service |
| API-005 | GET /v1/orders/{orderId} | View an order | Customer token; object ownership | Order detail | Order Service |
| API-006 | PATCH /v1/orders/{orderId} | Update allowed info | Customer token; state/field policy | Address, notes | Order Service |
| API-007 | POST /v1/orders/{orderId}/cancel | Cancel order | Customer token; state policy | Order state | Order Service |
| API-008 | GET /v1/orders/{orderId}/invoice | Download invoice | Customer token; ownership | Invoice file | Document Service |
| API-009 | GET /v1/support/orders/{orderId} | Support lookup | Support token; case assignment | Order and customer metadata | Support API |
| API-010 | GET /v1/admin/audit-events | View audit events | Admin role; privileged scope | Audit metadata | Admin API |

The table is an illustrative inventory, not an endpoint list from a real system. When applying this, replace with evidence-backed data from the in-scope application.

### 11.4 Detailed Description of One Operation

Example API-005:

| Field | Sample Value |
|---|---|
| Operation ID | API-005 |
| Service | Order Service |
| Environment | Staging |
| Host | api-staging.shop.example.test |
| Method/path | GET /v1/orders/{orderId} |
| Purpose | Return order details |
| Consumer | Web frontend, mobile app |
| Authentication | OAuth access token |
| Authorization | Customer reads only own orders; support per case assignment |
| Input | orderId in path |
| Output | Order summary, line items, status, and masked address per policy |
| Data classification | Confidential |
| Dependency | Order DB, Customer Service |
| Exposure | Public via API gateway |
| Logging | Request ID, principal ID, result code; access token not logged |
| Owner | Order Service team |
| Evidence | OpenAPI spec, gateway route, staging test request, and access log |
| Lifecycle | Active |
| Confidence | Confirmed |

### 11.5 Verifying Authorization with Synthetic Data

The owner creates two test customers A and B, each with a synthetic order. In staging:

1. Customer A logs in and reads A's order; the request must succeed.
2. Customer A attempts to read B's test order per the approved test case; the server must deny or not disclose data.
3. The test support user reads only orders assigned in case assignment.
4. Check that responses contain no internal fields or other tenants' data.
5. Record request IDs, status codes, and sanitized results.

Do not enumerate random IDs, do not access real orders, and do not expand into production. The goal is to verify policy on the two provided test resources.

## 12. Designing a REST API Inventory Schema

A consistent schema enables automated reconciliation and querying. Example field groups:

| Group | Suggested Fields |
|---|---|
| Identity | api_id, operation_id, service_id, owner_team |
| Location | host, base_path, version, environment, gateway |
| Operation | method, path_template, operation_name, purpose |
| Access | exposure, authn_type, issuer, audience, scopes, roles |
| Authorization | function_policy, object_policy, field_policy, tenant_policy |
| Data | input_fields, output_fields, classification, retention |
| Dependency | upstream, downstream, datastore, vendor, identity_provider |
| Control | tls, rate_limit, validation, audit, monitoring |
| Lifecycle | status, first_seen, last_seen, deprecated_at, review_date |
| Evidence | source, observed_at, request_id, spec_version, confidence |

Do not place secrets, tokens, passwords, private keys, or personal data payloads into the inventory. Store references to a controlled evidence repository rather than copying sensitive content.

### Lifecycle States

- **Active:** confirmed by owner with current runtime or deployment evidence.
- **Documented:** present in documentation but not yet verified in runtime.
- **Deprecated:** scheduled or announced for retirement, still requires consumer checks.
- **Inactive candidate:** no activity observed within the observation window.
- **Unknown:** owner, purpose, or status not yet determined.
- **Removed:** evidence shows removal from routes, gateway, and runtime.
- **Out of scope:** confirmed outside management or testing scope.

Do not move an API to Removed simply because there were no requests for a period. Scheduled jobs, infrequent consumers, or partners may still depend on the endpoint.

## 13. Assessing Exposure and Prioritization

The inventory should help determine which APIs to review first. A prioritization model may consider:

- Exposure: public, partner, internal, or management.
- Authentication: anonymous, token, mutual TLS, or service identity.
- Privilege: user, support, admin, or workload privileges.
- Data classification: public, internal, confidential, or restricted.
- Operation impact: read, create, update, delete, transfer, or privileged action.
- Blast radius: single user, single tenant, multi-tenant, or control plane.
- Dependency: downstream services, databases, storage, and vendors.
- Evidence: level of certainty about status and access conditions.

### Reference Prioritization Matrix

| API Condition | Review Direction |
|---|---|
| Public, unauthenticated, returns sensitive data | High priority; verify data exposure and rate limits. |
| Public, authenticated, operates on objects/tenants | Prioritize BOLA/authorization testing. |
| Admin API with configuration modification privileges | High priority; verify exposure, identity, and auditing. |
| Internal API using broad service identity | Review least privilege and network trust boundaries. |
| Legacy API still public | Identify consumers, support, deprecation roadmap, and policy parity. |
| Vendor API | Record dependencies, data, and contracts; test only when authorized. |

Do not let a single numerical score replace analysis. Combine exposure, exploitability, data, business impact, and existing controls.

## 14. Detecting Gaps and Anomalous APIs

Signals requiring investigation:

- Runtime endpoint absent from OpenAPI or the service catalog.
- Endpoint in spec that no longer exists or points to the wrong backend.
- Old API version still routed by the gateway.
- Admin/debug endpoint exposed through a public gateway.
- Operation with method or schema differing from documentation.
- Endpoint with no owner or changed owner.
- API returning more fields than needed for the business purpose.
- API accepting tenant ID from the client without server-side permission checks.
- API calling downstream services using an overly broad service identity.
- New API appearing after deployment without a change record.

Classify before acting: valid change, outdated documentation, unregistered route, misconfiguration, legacy API, or suspicious change. Preserve evidence and escalate to the owner for verification; do not delete routes or block production traffic without following change procedures.

## 15. Managing Change and Drift

REST APIs evolve with releases, migrations, integrations, and business adjustments. The inventory needs event-driven updates and periodic reconciliation.

- Require API owners to update specs when adding or modifying operations.
- Check OpenAPI diffs in pull requests or pipelines.
- Compare gateway routes and deployment manifests against the inventory.
- Detect new hosts, versions, methods, or schemas.
- Track changes to authentication, scopes, roles, and authorization policies.
- Review deprecated APIs by consumers and traffic.
- Update data classifications when responses or workflows change.
- Record owner, timestamp, and reason for changes.
- Upon decommission, verify gateway, runtime, DNS, clients, and consumers have all been handled.

Automation can detect schema diffs, yet semantic review is still required. A new field may carry sensitive data; a scope change may widen privileges; a new endpoint may introduce new side effects or dependencies.

## 16. Testing Inventory Quality

| Test Case | Objective | Expected Outcome |
|---|---|---|
| Spec-to-runtime comparison | Compare operations in spec and runtime. | Discrepancies are classified and assigned an owner. |
| Runtime-to-inventory | Compare gateway routes/logs against inventory. | New or missing endpoints are detected. |
| Method separation | Same path with multiple methods. | Each operation has its own policy and record. |
| Version coverage | Check routed API versions. | Active/deprecated versions have owners and consumers. |
| AuthN coverage | Verify endpoints require proper identity. | Public and authenticated operations are clearly classified. |
| AuthZ matrix | Test roles/tenants using synthetic resources. | Positive and negative access follow policy. |
| Data classification | Review request/response schemas. | Sensitive fields are classified and protected. |
| Dependency mapping | Cross-check service traces and architecture. | Downstream targets and trust boundaries are recorded. |
| Owner coverage | Check records lacking an owner. | Process exists to assign owner and verification deadline. |
| Drift detection | Add a test route in staging. | Inventory pipeline detects and records evidence. |

Test cases must use approved environments, accounts, and data. Do not invoke operations with side effects in production merely to confirm the inventory.

## 17. Evidence and Reporting

Each operation should have traceable evidence:

- Source: OpenAPI, code, gateway, browser, logs, traces, or cloud config.
- Timestamp and environment.
- API host, version, method, and path template.
- Request ID or deployment/release ID.
- Owner and confirmer.
- Authentication/authorization requirements.
- Data classification and dependencies.
- Lifecycle status and confidence.
- Discrepancies, observation limits, and next actions.

Mask tokens, cookies, API keys, personal data, payment data, and secrets. If storing sample requests/responses is required, use test fixtures and strip unnecessary fields.

### Inventory Metrics

- API host coverage: ratio of in-scope hosts with inventory records.
- Operation coverage: ratio of verified operations against a reference set.
- Specification gap: count of runtime operations missing from spec.
- Documentation drift: count of differences between spec and runtime.
- Owner coverage: ratio of operations with a confirmed owner.
- AuthZ coverage: ratio of operations with a documented permission policy.
- Data classification coverage: ratio of operations with input/output classification.
- Lifecycle freshness: ratio of records reviewed within the SLA window.
- Unknown/legacy rate: ratio of operations with unknown owner or status.

Each metric must state the denominator, scope, reference source, and timestamp. Do not report "100% API coverage" if only a single gateway or environment was reconciled.

## 18. Common Mistakes

| Mistake | Why It Is Dangerous | How to Improve |
|---|---|---|
| Using only OpenAPI for the inventory | Specs can be incomplete or outdated. | Cross-check code, gateways, clients, and runtime telemetry. |
| Recording paths without methods | The same path can have different behaviors and permissions. | Separate records by method and operation. |
| Omitting versions | Misses old APIs still in use. | Track versions, consumers, and lifecycle. |
| Recording only authentication | A valid token does not guarantee object/tenant permissions. | Record function, object, field, and tenant authorization. |
| Ignoring response data | APIs may return sensitive fields beyond actual needs. | Review schemas and data classifications bidirectionally. |
| Not mapping dependencies | Misses paths to databases, storage, or vendors. | Record upstream/downstream and trust boundaries. |
| Storing real tokens or payloads | The inventory becomes a leakage source. | Store only metadata and sanitized evidence. |
| Deleting low-traffic APIs | Scheduled consumers or partners may still rely on them. | Verify owner, consumers, logs, and deprecation plans. |
| Treating internal APIs as safe by default | Internal networks or service identities can be compromised. | Apply least privilege, segmentation, and workload identity. |

## 19. REST API Inventory Checklist

- [ ] Scope, hosts, environments, API versions, and owners are confirmed.
- [ ] Public, partner, internal, management, and third-party APIs are classified.
- [ ] Specs, code, gateways, clients, DNS, service catalogs, and telemetry are cross-checked.
- [ ] Each operation has a method, path template, version, and purpose.
- [ ] Inputs/outputs, schemas, content types, and data classifications are documented.
- [ ] Authentication, issuer, audience, scopes, and authorization policies are described.
- [ ] Object, field, tenant, and state-transition permissions are reviewed.
- [ ] Side effects, rate limits, quotas, idempotency, and exports are documented where applicable.
- [ ] Dependencies, data flows, identities, and trust boundaries are linked to operations.
- [ ] Endpoints have owners, lifecycle, evidence, timestamps, and confidence.
- [ ] Legacy, unknown, undocumented APIs, and new endpoints have verification workflows.
- [ ] Secrets, tokens, cookies, and sensitive data are not stored in the inventory.
- [ ] Runtime validation obeys scope, test accounts, and impact limits.
- [ ] Drift is tracked after releases, gateway changes, and decommissions.

## 20. Self-Check

**Scenario 1:** OpenAPI lists operation GET /v1/customers/{customerId}, but does not specify authorization. Can we assume any logged-in user can read it?

**Suggested Answer:** No. You must verify server-side object and tenant policies, consumer roles, and returned data. Authentication only identifies the caller; authorization decides which customers the caller may read.

**Scenario 2:** The gateway recorded no traffic to /v1/reports for 60 days. Can we remove the endpoint from the inventory?

**Suggested Answer:** Not yet. Verify owner, consumers, batch schedules, mobile clients, partners, and the observation window. You can mark it as an inactive candidate and schedule deprecation after confirming dependencies.

**Scenario 3:** A new endpoint appears in runtime but is missing from the spec. What should be done?

**Suggested Answer:** Record source and timestamp; identify host, method, owner, release, and exposure; cross-check change records. Classify it as a valid undocumented endpoint, out-of-process configuration, or suspicious change, then route to the owner for resolution.

**Applied Exercise:** Select a staging REST API managed by your organization. Collect the OpenAPI spec, gateway routes, and requests generated from two test accounts. Build an inventory of at least 12 operations with host, version, method, path, purpose, authN, authZ, input/output, data classification, dependencies, owner, lifecycle, and evidence. Highlight at least three gaps between spec and runtime; design authorization tests using synthetic resources, and propose how to track drift after releases.

## Conclusion

Building a REST API inventory turns scattered routes and operations into a manageable map of the application's surface. Combine specs, source code, gateways, client traffic, and runtime telemetry; separate each method/version; and document authentication, authorization, data, dependencies, owners, and status. An inventory backed by evidence and change history uncovers missed APIs, overly broad permissions, exposed data, legacy endpoints, and undocumented trust boundaries. Reviews must repeat across the API lifecycle and always stay within authorized scope.
