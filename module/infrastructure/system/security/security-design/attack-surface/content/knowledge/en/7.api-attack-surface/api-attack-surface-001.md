# API inventory: inventorying application programming interfaces

An **API inventory** is a structured catalog of the application programming interfaces that an organization provides, consumes, or depends on. The catalog records which system an API belongs to, which address and protocol it is accessed over, which operations it exposes, who is responsible for it, which identities are permitted to call it, what data is exchanged, and which versions remain supported.

In attack surface management, APIs are direct entry points to business logic and data. APIs may be public to customers, dedicated to partners, internal-only, or called by mobile apps, frontends, workloads, and pipelines. An endpoint that does not appear on a website can still be called directly. An old API can continue operating after the user interface has moved to a new version. If an organization only inventories websites and servers, it may miss these entry points.

An API inventory must answer: which APIs the organization has; which operations each API comprises; who can call them; which data and resources are affected; where each API is deployed; and who is responsible for maintaining or retiring it. A good catalog helps detect APIs with unclear owners, public test endpoints, outdated versions, overly broad permissions, and third-party integrations that are no longer needed.

## What does an API inventory include?

An API inventory should not be treated merely as a list of URLs. One API can have many routes, methods, operations, schemas, and authentication mechanisms. Each operation can read or modify a different type of resource.

| Component | Content | Example |
|---|---|---|
| API product or service | Group of APIs serving a product or business domain | Customer API, Order API, Identity API |
| API host and base path | Hostname, port, base URL, and root path | api.example.com/v1 |
| Endpoint / route | Path receiving requests | /orders/{orderId} |
| Operation | Combination of method or action on an endpoint | GET order, PATCH order, cancel order |
| Protocol and API style | How clients communicate | REST/HTTP, GraphQL, gRPC, SOAP, WebSocket |
| Version | Contract or API version currently provided | v1, v2, schema version |
| Authentication | How the caller is verified | OAuth 2.0, OIDC session, API key, mTLS |
| Authorization | Permissions required to call an operation and access resources | Scope orders.read, permission on tenant's order |
| Request/response schema | Input, output, and error data | JSON schema, GraphQL type, Protocol Buffers |
| Backend and dependencies | Services, databases, or providers called | Order service, payment provider |
| Owner and lifecycle | Responsible team, status, and support deadline | API Platform team, active, deprecated |

One endpoint can have multiple operations. For example, the `/orders/{orderId}` path may support GET to read, PATCH to update, and DELETE to delete or cancel. Each operation has different permissions, data, impact, and controls. Therefore, the inventory should record at the operation level when permissions or behaviors differ.

## Classifying APIs by protocol and usage

Different API types have distinct discovery methods and controls.

| API Type | Characteristics | What to Inventory |
|---|---|---|
| REST / HTTP | Resources are accessed via paths and HTTP methods | Host, route, method, query/path parameters, request/response, status, and auth |
| GraphQL | Clients send queries or mutations to an endpoint, usually a shared route | Schema, query, mutation, field, resolver, object/field-level permissions, and complexity limits |
| gRPC | Invokes methods on a service over HTTP/2, usually using Protocol Buffers | Service, RPC method, message type, reflection, interceptor, mTLS, and method permissions |
| SOAP | Exchanges XML messages, usually described with WSDL | Service, operation, binding, schema, endpoint, and authentication policy |
| WebSocket | Long-lived, bidirectional connection after a handshake step | URL, handshake, origin, connection-time authentication, message types, and per-message permissions |
| Webhook | One system sends HTTP requests to another system's endpoint when an event occurs | Sender source, signature, secret reference, event types, retries, replay protection, and destination |
| Internal and service-to-service APIs | Communication between workloads or services | Caller identity, service discovery, network path, workload permissions, and data |
| Asynchronous / event-driven APIs | Communication via a message broker or event channel | Topic, queue, producer, consumer, schema, publish/subscribe permissions, and retention |

Not every interface has the form of a REST URL. GraphQL can bundle many functions into a single endpoint; gRPC identifies operations by service and method; WebSocket exchanges multiple message types over one connection; webhooks are endpoints receiving requests from external systems. The inventory must accurately describe the interface and actual behavior of each type.

## Distinguishing API inventory, API specification, and API gateway

These three components are often used together, but they do not replace one another:

| Component | Role | Limitations |
|---|---|---|
| API inventory | Governance catalog of all APIs, operations, owners, exposure levels, data, permissions, and lifecycle | Needs aggregation and reconciliation across multiple sources |
| API specification | Technical contract description, such as OpenAPI, GraphQL schema, Protobuf, or WSDL | May be outdated, miss internal endpoints, or differ from runtime state |
| API gateway | Point for managing traffic, authentication, routing, quotas, and logs for APIs passing through the gateway | Does not necessarily observe every internal API, direct endpoint, or traffic bypassing the gateway |

An OpenAPI file may fully describe an API's contract, but it does not indicate who the business owner is, whether the API is still used, whether the data is sensitive, or whether the API is deployed outside the gateway. Conversely, a gateway can record actual traffic, yet fail to capture operations that were not invoked during the observation window.

The inventory should link to specifications and gateway configurations, while also recording the source, timestamp, and verification status of each piece of information.

## Why are APIs a critical part of the attack surface?

APIs often perform direct operations on resources and data. A flaw in an API can affect many users or integrated systems without requiring access to a web interface.

Scenarios that typically require review:

- **Uninventoried APIs:** endpoints created independently by a development team, test APIs, or internal APIs unexpectedly exposed publicly.
- **Shadow APIs:** active APIs that do not appear in the official catalog or governance process.
- **Zombie APIs:** old versions or endpoints that remain active after the product has migrated to a new API.
- **Insufficient object-level authorization:** callers can access records belonging to another user or tenant by changing an ID.
- **Insufficient function-level authorization:** users can invoke administrative operations even though the UI does not display those functions.
- **Excessive data exposure:** responses return more fields than necessary or contain internal data.
- **Weak authentication or long-lived credentials:** shared API keys, overly broad token scopes, or secrets with unclear owners.
- **Inadequate resource limits:** large queries, unbounded pagination, batch operations, or complex GraphQL queries causing resource consumption.
- **Unverified webhooks:** forged or replayed requests can trigger business processing.
- **Over-privileged third-party APIs:** integrations can read or modify data beyond their original purpose.

An API can be properly designed and still be a critical asset requiring protection. Discovering an API does not equate to discovering a vulnerability; permissions, data, configuration, accessibility, and business purpose must be verified.

## Data sources for API discovery

No single source reflects all APIs across an entire organization. Combine declarative sources, configuration sources, and observational sources to find both expected APIs and active APIs.

| Source | Collectible Data | Limitations to Note |
|---|---|---|
| API catalog / developer portal | Published APIs, descriptions, owners, and documentation | May miss internal APIs or APIs created outside the process |
| OpenAPI / Swagger | Host, path, method, parameter, schema, security scheme | Specifications may be outdated or not match runtime |
| GraphQL schema | Types, queries, mutations, fields, and relationships | Does not guarantee every field is deployed or show who has permissions |
| Protobuf / gRPC definition | Services, RPC methods, and messages | May exclude internal services or have reflection disabled |
| WSDL / SOAP contract | SOAP services and operations | Needs reconciliation against active endpoints |
| API gateway / ingress | Routes, upstreams, policies, auth, and traffic | May miss traffic going directly to backends |
| Source code and repositories | Routes, controllers, routers, resolvers, handlers, and middleware | Code may not be deployed yet; needs linking to builds and environments |
| Service mesh / service discovery | Service-to-service communication and workloads | Observation scope depends on platform and configuration |
| DNS, TLS, and cloud inventory | Hostnames, load balancers, API endpoints, and target resources | Does not fully show operations and permissions |
| Logs and telemetry | Actual requests, callers, methods, statuses, latency, and errors | Only reflects the observation window; may miss rare traffic |
| Client applications | Endpoints called by frontends, mobile apps, or SDKs | May contain old endpoints or different environments |
| Partner and vendor records | Integrated APIs, permissions, exchanged data, and points of contact | Needs reconciliation against current technical configurations |

Passive sources such as API specs, gateway configurations, repositories, and logs are usually suitable starting points. Active testing must be limited to approved endpoints, environments, and accounts.

## Designing an API inventory record

A record should be detailed enough to answer what the API does, who can call it, what data passes through it, and who is responsible for it.

| Field | Information to Record |
|---|---|
| API ID | Stable identifier in the inventory |
| API / service name | Product or business domain name |
| API type | REST, GraphQL, gRPC, SOAP, WebSocket, webhook, or async |
| Host / base URL | Hostname, port, base path, and environment |
| Endpoint / operation | Path and method, GraphQL operation/field, gRPC method, or event |
| Version | Contract version, route version, or schema version |
| Exposure | Public, partner, internal, management, or restricted |
| Owner | Business team, technical team, and operations point of contact |
| Consumer / caller | Frontend, mobile app, partner, service account, or workload |
| Authentication | OAuth/OIDC, API key, mTLS, session, workload identity, or other mechanism |
| Authorization | Roles, scopes, policies, object/tenant rules, and per-operation permissions |
| Data classification | Input/output data types, sensitivity levels, and processing purposes |
| Request/response contract | Schema, content type, parameters, responses, and error model |
| Backend / dependency | Services, databases, queues, storage, or providers called |
| Rate limit / quota | Limits by caller, operation, or resource |
| Logging / monitoring | Audit events, metrics, traces, and alerts |
| Lifecycle status | Proposed, active, deprecated, sunset, or retired |
| Source / evidence | Specification, gateway, code, logs, owner confirmation |
| Last verified | Most recent verification time and confidence level |

Not every API type uses all the same fields. For webhooks, record the sender source, event types, and signature verification mechanism. For GraphQL, record queries/mutations and field- or resolver-level permissions. For gRPC, record services/methods and message schemas. Maintain a common set of fields for searching, then supplement with fields specific to each API type.

### Distinguishing API, endpoint, and operation

- **API** is an interface or group of contracts serving a business or technical purpose.
- **Endpoint** is the address or route where clients send requests.
- **Operation** is a specific action performed on an endpoint or service.

For example, an Order API might provide the endpoint `/orders/{orderId}` with a GET operation to read and a PATCH operation to update. GET may only return order details; PATCH may change the status or shipping address. The two operations require separate evaluation of permissions, validation, auditing, and impact.

With GraphQL, a single `/graphql` endpoint can serve many queries and mutations. Therefore, simply counting endpoints underestimates the number of functions. The schema, key operations, resolvers, and field/object-level authorization rules must be recorded.

## Process for building and maintaining an API inventory

### 1. Define the scope

Clearly record the products, organizations, environments, cloud accounts, domains, networks, partners, and protocol types in scope. Identify public, partner, internal, management, and third-party-managed APIs. Document out-of-scope assets along with the rationale and the person responsible for confirmation.

Do not extrapolate testing authorization from a shared hostname or IP. An API accessed via a CDN or vendor platform may reside on multi-tenant infrastructure; ownership and scope must be verified before active testing.

### 2. Collect from specifications and configurations

Gather OpenAPI files, GraphQL schemas, Protobuf definitions, WSDLs, gateway routes, ingress rules, service mesh configurations, and source routes. Record the version, environment, source, and update date. Reconcile specification files with deployment configurations to determine which contracts are actually in use.

### 3. Collect from traffic and clients

Use logs, tracing, API analytics, frontends, mobile apps, and SDKs to discover APIs being called. Collect only necessary metadata such as route, method, caller, status, timestamp, and environment; avoid copying tokens or payloads containing sensitive data into the inventory.

Actual traffic helps uncover endpoints missing from specs. However, an endpoint not appearing in logs does not mean it does not exist; it may only be called seasonally, by background jobs, or in rare scenarios.

### 4. Normalize and merge

Normalize hostnames, base paths, methods, versions, API types, environments, and service identifiers. Link sources by API ID, service ID, gateway route, repository, and backend. Preserve the origin and timestamp of each field.

Do not merge two APIs merely because they share the same path or name. They may belong to different tenants, environments, versions, or systems. When data conflicts, record a pending-verification status and use the authoritative source for each attribute.

### 5. Assign owner, consumer, and purpose

Every API must have a responsible technical team and a business point of contact. Record which applications, partners, or workloads call the API; the purpose; the types of data exchanged; relevant contracts or agreements; and incident contacts.

APIs without an owner or with unclear consumers must be placed on a verification list. Do not delete an API simply because it cannot be identified; a scheduled job or valid partner may still depend on it.

### 6. Document authentication, authorization, and data

Determine how callers are identified, who issues tokens or certificates, which scopes/roles are required, and how the backend checks permissions. Record input data, output data, sensitive data types, backends, and data flows across trust boundaries.

Specifically check object-level and tenant-level permissions. An API may authenticate the caller properly yet still allow reading the wrong record if it relies solely on a client-supplied ID.

### 7. Assess status and lifecycle

Classify APIs as active, proposed, deprecated, pending sunset, or retired. Record supported versions, retirement deadlines, remaining dependent consumers, and migration paths. Check whether old endpoints are still exposed by routes, DNS, gateways, or backends.

### 8. Continuously verify and update

Reconcile the inventory with runtime configurations, logs, owners, and consumers. Update it when adding endpoints, changing schemas, modifying permissions, onboarding partners, migrating backends, or retiring versions. Periodically report unowned APIs, APIs missing from specs, old active APIs, and APIs handling sensitive data without adequate controls.

## API and asset relationship diagram

APIs connect clients, identities, services, and data. These relationships should be modeled to understand request paths and the impact if a component is compromised.

~~~mermaid
flowchart LR
    WEB[Web frontend] --> GW[API gateway]
    MOBILE[Mobile app] --> GW
    PARTNER[Partner system] -->|Webhook / API| GW
    GW --> AUTH[Identity / policy check]
    AUTH --> ORDER[Order API]
    AUTH --> USER[Customer API]
    ORDER --> DB[(Order database)]
    USER --> PII[(Customer data)]
    ORDER --> PAY[Payment provider]
    INTERNAL[Internal workload] -->|Service identity| GW
    GW --> LOG[API logs / traces]
~~~

For each relationship, record the source, destination, caller identity, protocol, permissions, data, evidence source, and verification timestamp. For example, the relationship where a Partner system calls the Order API should show the partner identity, scopes, permitted endpoints, exchanged data, and request verification mechanism.

## Example: inventory for an Order API

An e-commerce platform has APIs serving a website, mobile app, and shipping partners. The Order API supports reading orders, updating shipping addresses, and canceling orders.

| API / operation | Caller | Required Permissions | Data / Impact | Questions to Verify |
|---|---|---|---|---|
| GET /orders | Web, mobile | orders.read | Caller's list of orders | Does the backend filter by customer and tenant? |
| GET /orders/{orderId} | Web, mobile | orders.read + permission on order | Order details and address | Is caller ownership or delegation for the order checked? |
| PATCH /orders/{orderId} | Web, mobile | orders.update + business conditions | Modifies order details | Are editable fields and valid states restricted? |
| POST /orders/{orderId}/cancel | Web, mobile | orders.cancel | Cancels order; may impact payment and shipping | Are state checks, replay/idempotency protection, and auditing enforced? |
| POST /partner/shipping-events | Shipping partner | Partner identity and event permissions | Updates shipping status | Are signature, sender source, and replay protection verified? |

An inventory does not just list paths. It links each operation to callers, permissions, data, business impact, and backends. When an API not present in the specification is discovered, the team can verify whether it is a valid endpoint, a legacy endpoint, or an out-of-process API.

## Security controls to reflect in the inventory

### Authentication and credentials

Specify whether the API uses OAuth/OIDC, mTLS, API keys, sessions, or workload identity. For tokens, record issuer, audience, scopes, lifetime, and revocation mechanism. For API keys or certificates, record the owner, storage location, scope, and rotation schedule; do not store secret values in the inventory.

Prefer distinct identities per consumer and credentials with appropriate scopes and lifetimes. Avoid using a shared API key across multiple applications or partners because it hinders traceability and individual revocation.

### Operation-level and object-level authorization

Verify permissions for every operation, object, and tenant. Do not rely on the fact that an endpoint requires login. The API must check whether the caller has permission for the exact resource and action. Permissions should be enforced in the backend or a trusted policy layer, independent of the client.

### Validation and schemas

Document input schemas, data types, size limits, formats, required fields, and business rules. Validate input data on the server; do not trust data simply because the client validated it. Responses should only contain fields necessary for the consumer.

### Rate limiting and resource controls

Define quotas by consumer, user, IP, operation, or resource. For GraphQL, consider limits on depth, complexity, aliases, batching, and pagination. For search or export endpoints, apply appropriate size and processing-time limits.

### Webhooks and message integrity

Record the sender source, signature or certificate verification mechanism, timestamp, nonce/event ID, retry policy, and duplicate-processing prevention. Do not rely solely on source IP addresses if the platform provides reliable cryptographic verification. Verify business state before applying events.

### Logging and monitoring

Track caller, operation, outcome, timestamp, request ID, authentication/authorization failures, quotas, and data-modifying actions. Avoid logging tokens, API keys, passwords, or verbatim sensitive payloads. Logs need enough context for traceability while complying with data protection policies.

### Transport and network exposure

Record TLS, mTLS if applicable, public/private exposure, ingress/egress, gateways, allowlists, and inter-zone connections. Internal APIs still require authentication and authorization; residing on a private network does not itself prove the caller is trustworthy.

## Shadow APIs, zombie APIs, and version management

A **Shadow API** is an API currently in use or deployed that is not yet managed in the official inventory. It can appear when product teams create endpoints independently, a service deploys directly without passing through a gateway, or documentation is not updated.

A **Zombie API** is an old API or version that remains active after it is no longer intended for use. This API may lack newer controls, use old schemas, or continue returning data to outdated clients.

To manage them:

1. Reconcile API specifications with gateways, ingress, source code, and runtime logs.
2. Identify which APIs are active but missing from the catalog.
3. Identify old versions that no longer have valid consumers yet remain routed.
4. Contact owners and consumers to verify dependencies, migration deadlines, and impact.
5. Set a clear deprecation/sunset schedule, notify consumers, and track migration.
6. After retirement, revoke credentials, routes, DNS, policies, and related resources; verify the endpoint is no longer served.

Do not delete an API simply because logs show no requests over a short period. Consumers may run on long cycles, operate only on specific events, or reside with partners. Always verify with the owner before decommissioning.

## Prioritizing API risks

When an inventory contains many APIs, prioritize by exposure, permissions, data, and impact:

- Public or partner-facing APIs handling sensitive data.
- Operations capable of modifying permissions, payments, transaction states, or configurations.
- Administrative APIs, credential-issuing APIs, or deployment APIs.
- APIs with cross-tenant access or access to multiple resource types.
- Legacy APIs, shadow APIs, zombie APIs, or unowned APIs.
- Webhooks capable of triggering business jobs that lack source verification or replay protection.
- GraphQL or search APIs capable of generating resource-intensive queries.
- APIs with broad token scopes, shared credentials, or missing caller restrictions.

Evaluate accessibility, data sensitivity, effective permissions, business criticality, current controls, and evidence confidence. An internal API can carry high risk if the calling workload has broad privileges or if the API can alter critical data.

| Priority Level | Indicative Signs | Action |
|---|---|---|
| Critical | API shows signs of abuse or data leakage; operation can cause major impact | Activate incident response, restrict access, and preserve evidence |
| High | Public/partner API handling sensitive data, broad permissions, or missing critical controls | Assign owner, verify permissions, and schedule priority remediation |
| Medium | API has gaps in schema, quota, logging, or lifecycle, but limited impact scope | Place in a time-bound improvement plan |
| Low | API has clear purpose, restricted permissions, appropriate controls, and monitoring | Maintain monitoring and periodic reviews |

These levels are a reference framework. Organizations must define their own criteria, remediation SLAs, and individuals authorized to accept risk.

## Testing APIs within authorized scope

Before testing, confirm the list of hosts, base paths, versions, operations, accounts, roles, test data, load limits, and time windows. For partner or vendor APIs, obtain corresponding approvals. Do not use real out-of-scope credentials or attempt to access other users' data.

A verification cycle may include:

- Reconciling active endpoints and operations with the inventory and specifications.
- Verifying that unauthenticated requests or invalid tokens are rejected.
- Using test accounts and test objects to check function-level, object-level, and tenant-level permissions.
- Checking schemas, data types, extraneous fields, and whether responses return excessive data.
- Verifying rate limits, pagination, batch limits, and error handling.
- For webhooks, verifying signatures, timestamps, event IDs, and behavior on duplicate events.
- Checking whether logs record callers and actions without storing secrets or sensitive payloads.
- Recording results, evidence, untested scope, and remediation owners.

Use only in-scope methods and data. Do not perform fuzzing, heavy load testing, exploitation, or production data modifications without explicit separate approval.

## Maintaining the API inventory across changes

APIs change when functions are added, schemas change, backends migrate, consumers change, or versions are retired. The inventory should be updated when:

- A new API product, host, route, method, GraphQL field, gRPC method, or webhook is added.
- Authentication, scopes, roles, policies, or certificates change.
- Sensitive data is added, or response schemas or object permissions change.
- A new consumer, partner, or workload is added.
- Gateways, ingress, backends, cloud accounts, or network zones change.
- A version is marked deprecated, sunset, or retired.
- An endpoint is discovered in logs or runtime that is missing from the catalog.

The API inventory can be integrated into API design, pull requests, CI validation, API gateway registration, and release processes. Every change requires the owner to confirm contracts, permissions, data, consumers, and compatibility plans. Periodically reconcile specs, gateways, runtime, and the catalog to detect drift.

Useful metrics include the number of verified APIs and operations, percentage of APIs with owners, percentage of APIs with up-to-date specifications, number of APIs bypassing the gateway, number of shadow/zombie APIs, number of versions past support deadlines, number of APIs with unclassified sensitive data, and time to resolve unowned findings.

## Common misconceptions

- **An API inventory only needs to list URLs.** Operations, permissions, callers, data, backends, and lifecycle must be recorded.
- **OpenAPI is a complete inventory.** Specifications can be outdated or miss internal APIs, webhooks, GraphQL, and traffic bypassing the gateway.
- **APIs behind a firewall are safe.** Internal APIs still require authentication, authorization, validation, and monitoring.
- **Having a token means access to all objects is permitted.** A token verifies identity or describes permissions within a scope; the backend must still check permissions on specific resources.
- **One endpoint equals one function.** A REST endpoint can have multiple methods; GraphQL can have multiple operations on a single route.
- **No requests in logs means the API is unused.** Rare jobs, long schedules, or partner consumers may not appear within the observation window.
- **Old APIs stop automatically when the frontend switches versions.** Backends may continue serving old routes and credentials.
- **API keys can be shared if internal only.** Sharing makes traceability, permission scoping, and revocation difficult when one consumer is compromised.
- **API testing only needs to check status codes.** Permissions, data, business impact, schemas, quotas, and evidence must be examined.

## Self-check

1. Distinguish between an API, an endpoint, and an operation. Why is it necessary to inventory at the operation level?
2. Why are API specifications and API gateways insufficient to replace an inventory?
3. Which sources help detect active APIs that are missing from the catalog?
4. How do shadow APIs and zombie APIs differ?
5. What controls are needed for APIs receiving webhooks from partners?
6. Why do internal APIs still require authentication and object/tenant-level authorization?
7. What changes should trigger an API inventory update?

## Conclusion

An API inventory is a governance catalog of APIs, endpoints, and operations along with their owners, consumers, protocols, versions, permissions, data, and dependencies. To accurately reflect the attack surface, combine specifications, gateways, source code, logs, clients, and runtime configurations; then normalize, verify, classify exposure, and maintain the lifecycle. When every operation is linked to callers, permissions, and data, organizations can uncover shadow/zombie APIs, reduce excessive permissions, prioritize scoped testing, and control changes more effectively.
