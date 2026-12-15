# REST endpoint

REST APIs are typically organized around resources such as users, orders, invoices, profiles, or devices. Clients access resources through URIs and use HTTP methods to read or modify state. Each combination of host, path, method, API version, and access permissions creates an interaction surface that must be inventoried.

A **REST endpoint** is an HTTP endpoint that clients use to interact with a service's resource or function following REST design principles. An endpoint is typically described by its hostname, path, method, parameters, request/response schemas, and security mechanisms. One route can support multiple methods; each method has its own behavior, data, and permission requirements.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying REST endpoints helps identify which APIs are exposed, who can call them, which resources and attributes can be accessed, which downstream services are called, and which controls protect that flow. The goal is to uncover missed entry points, excessive permissions, exposed data, and connection paths that could amplify impact if an endpoint is abused.

## 1. What is a REST endpoint?

REST (Representational State Transfer) is an architectural style that uses resources, representations, and a uniform interface to build distributed systems. Over HTTP, resources are typically identified by URIs; clients use methods to express actions and exchange representations, commonly JSON.

Example:

~~~~http
GET /api/v1/orders/ord-1042 HTTP/1.1
Host: api.shop.example.test
Accept: application/json
Authorization: Bearer <access-token>
~~~~

The request above accesses the order resource with identifier `ord-1042`. The hostname identifies the service; the path identifies the resource; the GET method expresses a read intent; the Accept header specifies the representation type the client expects; Authorization carries authentication credentials.

An endpoint must be understood in its full context:

- **Host/base URL:** where the API is served, such as a public, internal, or partner hostname.
- **Path:** the route identifying the resource or collection.
- **Method:** the supported HTTP action.
- **Version:** the API or compatibility contract version.
- **Parameters:** path, query, header, and body parameters.
- **Request/response schema:** structure, data types, limits, and fields that may appear.
- **Authentication:** how the client or user is identified.
- **Authorization:** resources, actions, and attributes the identity is allowed to use.
- **Dependencies:** gateways, services, queues, databases, and providers called during processing.

Recording only a URL in an inventory is insufficient. The same URI can have GET and DELETE with vastly different impacts; the same method can return different data depending on identity, tenant, or resource state.

## 2. Organizing endpoints by resource

REST design typically uses nouns to name resources and represent relationships between them. Example:

| Sample URI | Resource | Common Purpose |
|---|---|---|
| /api/v1/users | User collection | List or create users according to permissions |
| /api/v1/users/{userId} | A single user | Read, update, or delete a specific user |
| /api/v1/orders | Order collection | Search, list, or create orders |
| /api/v1/orders/{orderId} | A single order | Read or modify an order based on state |
| /api/v1/orders/{orderId}/items | Line items of an order | Access components belonging to the order |
| /api/v1/invoices/{invoiceId} | Invoice | Read an invoice according to permissions and data scope |

A path parameter like `{orderId}` is a resource identifier, not proof that the caller has permission to access that resource. The server must check permissions on the requested object after authenticating the identity.

### Collections and resources

A collection is a set of resources, typically used for searching or creating new entries. A resource is a specific object. Permission on a collection does not automatically imply permission on every resource inside that collection.

For example, a user may be permitted to `GET /orders` to view their own orders. The server must apply a server-side permission filter so that results only contain orders belonging to the authorized account or tenant. If the client passes an arbitrary `userId` or `tenantId` in the query, the server must not trust that value as authorization proof.

### Sub-resources and business actions

Sub-resources represent relationships between resources, such as `/orders/{orderId}/items`. Some business actions do not naturally fit pure CRUD operations, such as refunds, approvals, or resending invoices. They can be modeled as explicit resources or action endpoints, provided their permissions, state transitions, and impact are accurately described.

Avoid creating generic action endpoints with overly broad permissions, such as a route that accepts an arbitrary operation name and executes it on a resource. Every critical operation needs a clearly defined contract, permissions, and business preconditions.

## 3. Components of a REST endpoint

A useful inventory needs to capture more than method and path:

| Component | Questions to Answer |
|---|---|
| Host and base path | Which hostname does the endpoint reside on, and in which environment? |
| Path and resource | Which resource is identified? |
| Method | Does the endpoint read, create, replace, update, or delete? |
| Path parameter | Which IDs are passed in the URI and how does the server verify permissions? |
| Query parameter | Are filtering, sorting, pagination, or data expansion supported? |
| Header | Are there version, content type, correlation ID, conditional request, or authentication headers? |
| Request body | Which fields can the client send, and what are the size and format limits? |
| Response | Which fields and status codes are returned, and is the data sensitive? |
| Authentication | Is the client identified by session, token, mTLS, or another mechanism? |
| Authorization | How are permissions checked by function, object, tenant, and attribute? |
| Dependencies | Which services, queues, databases, or providers does the endpoint call? |
| Controls | What validation, rate limiting, logging, gateway policies, and monitoring are applied? |

### Path, query, and header parameters

Path parameters typically select a specific resource, e.g., `/users/{userId}`. Query parameters typically control how results are searched or represented, e.g., `?status=pending&page=2`. Headers may carry authentication information, content negotiation, caching, or tracing.

Each parameter must be validated for data type, length, allowed values, normalization, and combined effects. In particular, parameters selecting a tenant, user, role, or state must never be trusted merely because the client is logged in.

### Request body and response schemas

The request body needs a clear schema: required fields, data types, size limits, enums, formats, and cross-field relationships. Response schemas also need to be restricted so they do not inadvertently return internal attributes such as password hashes, secrets, tokens, admin flags, or metadata not intended for the client.

Allow only the fields the function needs to receive or return. Do not automatically bind the entire JSON request into an internal object if doing so allows clients to modify sensitive fields.

## 4. HTTP methods and endpoint behavior

REST APIs use HTTP methods to express actions. Common methods include:

| Method | Common Usage | Points to Control |
|---|---|---|
| GET | Read a resource or collection | Read permissions, tenant filtering, returned data, and caching |
| HEAD | Retrieve metadata similar to GET | Do not leak metadata of unauthorized resources |
| POST | Create a resource or submit a processing request | Authentication, creation permissions, validation, duplicate prevention, and rate limits |
| PUT | Replace resource state | Write permissions, replacement scope, and data validation |
| PATCH | Partially update a resource | Field-level permissions and supported patch formats |
| DELETE | Delete or request deletion of a resource | Delete permissions, business state, dependencies, and auditing |
| OPTIONS | Advertise communication options or handle CORS preflight | Allow/CORS configuration and disclosed information |

The method is part of the endpoint's identity. `GET /users/{id}` and `DELETE /users/{id}` do not share the same permissions. An API specification might declare a method while the actual gateway or backend has a different configuration; all layers must be reconciled.

Do not use GET or HEAD to perform business state changes. Creation, modification, or deletion operations require appropriate methods and safeguards. For POST requests that may be retried after timeouts, design idempotency for critical transactions.

## 5. API authentication

Authentication identifies the client or user calling the API. Common models include:

- **Session/cookie:** commonly used with web applications; requires session management, cookie flags, and CSRF protection.
- **Bearer token:** client sends an access token in the Authorization header; server verifies signature or introspection, issuer, audience, expiration, and scopes.
- **API key:** identifies an application or integration; requires scoped permissions, secure storage, and rotation. A standalone API key should not be treated as privileged user authentication.
- **Mutual TLS (mTLS):** both parties authenticate certificates during the TLS handshake, commonly used between services or partners.
- **Workload identity:** an identity issued to a workload to call other services, usually platform-bound and short-lived.

Do not place tokens, API keys, or secrets in URL query strings because URLs can appear in logs, browser history, analytics, or referrers. Prefer headers or mechanisms supported by the protocol and platform.

### Token verification

For JWTs or similar tokens, thoroughly verify required attributes such as signature, issuer, audience, expiration, not-before, and allowed algorithms. Do not trust client-supplied claims unless validated by a trusted issuer.

A valid token only proves a certain identity or set of grants. It does not automatically grant access to every object or operation. Authorization must be enforced separately at the endpoint and on specific resources.

## 6. Authorization: function, object, and property

Authorization determines which actions an authenticated identity is allowed to perform on which resources. For REST APIs, check at least three layers:

### 6.1. Function-level authorization

Check whether the caller is allowed to use the function or operation. For example, only support staff may view administrative screens; only finance roles may create refund requests.

Do not rely on an endpoint being hard to guess, hidden from the UI, or absent from public documentation to protect a function. The server must verify permissions on every request.

### 6.2. Object-level authorization

Check whether the caller has permission on the exact identified object. This is critical for paths like `/orders/{orderId}` or `/documents/{documentId}`.

If user A swaps the ID in a request to access user B's order, the server must reject it even though A's token is valid. Missing this check is commonly known as Broken Object Level Authorization (BOLA), previously often associated with IDOR.

Do not rely on unguessable IDs as a substitute for access controls. UUIDs or long IDs reduce guessability, but they still do not prove the caller is authorized.

### 6.3. Property-level authorization

Check which attributes of a resource the caller is permitted to read or modify. A user may be permitted to update a shipping address but not modify `role`, `ownerId`, `balance`, `isAdmin`, or `paymentStatus`.

Risks can arise when:

- The API returns the entire internal object instead of a restricted response DTO.
- The server automatically binds every field in the request body.
- Clients can send extra fields not displayed in the user interface.
- One endpoint shares the same schema for both regular users and administrators.

Define read and write field allowlists by role, function, and resource state. Enforce property-level permissions on the server before persisting or returning data.

### Sample permission matrix

| Role | Read Orders | Create Order | Edit Address | Refund |
|---|---|---|---|---|
| Customer | Own orders | Permitted per business rules | Own orders while in allowed state | No |
| Support | Within ticket scope | No, or via separate workflow | Per task and approval | No |
| Finance | Within business scope | No | No | Within limits and approval |
| Service identity | Only data needed for workload | Per assigned flow | Only granted fields | Only when explicitly designed |

This matrix is only an example. Actual permissions must reflect business logic, separation of duties, and organizational data policies.

## 7. Input and output validation

REST endpoints regularly receive data from clients or external systems. Data must be treated as untrusted until validated and verified.

### Input

- Validate schema, types, lengths, formats, and allowed value sets.
- Limit request body size, element counts, JSON depth, and file sizes.
- Normalize data before comparison or use.
- Validate cross-field relationships and business state.
- Use parameterized queries when accessing databases.
- Never concatenate client data directly into commands, file paths, or system queries.
- Safely handle client-provided URLs to prevent the endpoint from acting as a proxy to unauthorized destinations.

### Output

- Return only the fields required by the caller.
- Apply tenant and permission filtering before serializing the response.
- Do not return secrets, tokens, passwords, authentication hashes, or internal configurations.
- Use consistent status codes and error responses without exposing stack traces.
- Control caching for private data and responses containing sensitive information.
- Ensure logs do not store sensitive request/response bodies unless specifically needed with proper controls.

### Content-Type and parsers

Accept only the Content-Type required by the endpoint. Verify that actual data matches the declared format; do not rely solely on filenames or client-sent headers. Configure parsers safely, enforce size limits, and avoid enabling unnecessary processing features.

For JSON, limit nesting depth and element counts. For XML or formats supporting external references, disable unnecessary features that could lead to unintended file or network resource access. For uploads, validate file type and content, store separately, and apply appropriate scanning workflows.

## 8. Querying, pagination, filtering, and sorting

Collection endpoints often support filtering, sorting, and pagination. While useful, these capabilities can expand data access and system load.

Items to review:

- Enforce a default page size and a maximum page size.
- Allow filter fields and sort keys only from an allowlist.
- Verify permissions before applying filters to avoid querying another tenant's data.
- Never let clients pass raw column names or query expressions directly to the database.
- Limit query complexity, number of filters, expanded fields, and processing time.
- Use cursors or stable pagination for large collections where appropriate.
- Avoid responses that inadvertently leak total record counts or the existence of unauthorized resources.

For example, `GET /api/v1/orders?tenantId=other-tenant` must never return another tenant's data simply because the client passed a syntactically valid tenant ID. Data scope must be determined from the authenticated identity and permissions.

## 9. Versioning, errors, and API contracts

API versioning helps manage compatibility across changes. Versions can be expressed in paths, headers, or other mechanisms. The inventory should record the version and how long legacy endpoints remain active.

When adding a version:

- Determine whether behavior, schemas, methods, and permissions change.
- Do not assume a new version inherits all controls from the old version.
- Track deprecated endpoints and remaining active consumers.
- Maintain a retirement plan, notifications, and dependency checks.
- Verify that old routes cannot act as a bypass around newer controls.

### Error handling

Error responses should be helpful enough for clients without disclosing internal details. Do not return stack traces, SQL queries, system paths, tokens, secrets, or infrastructure layout. Use stable error codes and correlation/request IDs so operations teams can look up server-side logs.

Common status codes:

| Status | Common Meaning | Points to Note |
|---|---|---|
| 200 OK | Request succeeded | Response must still comply with permissions and schema |
| 201 Created | Resource created successfully | Location and representation must not leak unauthorized data |
| 202 Accepted | Asynchronous processing request accepted | Track job status and result-reading permissions |
| 204 No Content | Success, no response body | Do not send a body outside the contract |
| 400 Bad Request | Invalid request | Do not disclose parser or internal details |
| 401 Unauthorized | Missing or invalid credentials | Distinguish from authorization failures by design |
| 403 Forbidden | Request understood but operation not permitted | Consider not disclosing whether the resource exists |
| 404 Not Found | Resource not found or existence hidden | Maintain consistency to prevent data enumeration |
| 405 Method Not Allowed | Method not supported for the resource | Allow header should reflect actual policy |
| 409 Conflict | State or condition conflict | Do not leak data belonging to another object |
| 413 Content Too Large | Request body exceeds limit | Enforce limits at both gateway and application |
| 415 Unsupported Media Type | Unsupported Content-Type | Accept only required formats |
| 429 Too Many Requests | Request limit exceeded | May include Retry-After per policy |
| 500 Internal Server Error | Server processing error | Do not expose stack trace details to the client |

## 10. Rate limiting, quotas, and idempotency

REST APIs can be abused via high request volumes, resource-intensive requests, or repeated operations. Rate limits and quotas must be designed based on risk and endpoint type.

- Limit by identity, tenant, API key, or appropriate source.
- Use dedicated limits for login, search, export, OTP delivery, transaction creation, and resource-heavy endpoints.
- Combine rate limits with time-based quotas, concurrency limits, and request size limits.
- Return `429` with appropriate retry guidance.
- Monitor abnormal traffic patterns and tune limits around legitimate behavior.
- Do not rely solely on IP addresses, as many users may share NAT or attackers may rotate sources.

For critical POST operations, use an idempotency key. The server should store the mapping between key, caller, endpoint, and processing result for an appropriate duration. The same key must not be used to execute a different transaction or access another caller's result.

## 11. Linking endpoints to gateways, services, and data

REST endpoints typically sit behind a CDN, WAF, API gateway, or reverse proxy. Requests may then traverse multiple services, queues, and data stores. To understand the attack surface, trace the path from caller to resource and follow outbound connections as well.

For each endpoint, determine:

1. Is the caller a user, application, partner, or workload?
2. Which DNS, CDN, WAF, gateway, or proxy does the request pass through?
3. Does the gateway perform authentication, method restrictions, rate limiting, or header transformations?
4. Which backend processes it and on which host/workload?
5. What permissions does the service identity hold?
6. Which data is read, written, or sent to other services?
7. Which trust boundaries are crossed?
8. Which logs and traces allow correlating the request across components?

~~~~mermaid
flowchart LR
    C["Client / partner"] --> W["CDN / WAF"]
    W --> G["API Gateway"]
    G --> R["REST endpoint"]
    R --> S["Application service"]
    S --> I["Service identity"]
    I --> D["Database"]
    I --> Q["Queue / worker"]
    Q --> O["Object storage"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class C external
    class W,G,R,S,I,D,Q,O internal
~~~~

This diagram illustrates a common flow. In a real system, replace it with verified components and relationships. Do not assume the gateway is the only layer capable of reaching the backend; check whether internal paths or upstream addresses allow bypassing policy.

## 12. Building a REST endpoint inventory

An endpoint record may contain these fields:

| Field | Example Content |
|---|---|
| Endpoint ID | API-ORD-014 |
| Service | Order API |
| Environment | Production |
| Base URL/path | https://api.example.test/api/v1/orders/{orderId} |
| Method | GET |
| Resource/action | Read order details |
| Exposure | Internet-facing via API gateway |
| Authentication | Access token |
| Authorization | Order owner or scoped support role |
| Input | Path parameter orderId |
| Output | Permitted order fields |
| Data classification | Transaction data and customer information |
| Dependencies | Order service, database |
| Controls | Object-level authorization, schema validation, rate limit, audit |
| Owner | Order Platform team |
| Evidence | OpenAPI, gateway config, test record, and timestamp |
| Lifecycle | Active, deprecated, or retired |

### Discovery sources

- OpenAPI/Swagger and API catalogs for routes, methods, schemas, and security schemes.
- Source code/framework routing to discover declared routes.
- API gateways, WAFs, reverse proxies, and service meshes to inspect routes and actual traffic.
- Cloud inventory and network configurations to link endpoints to load balancers, hosts, and workloads.
- IAM, SSO, and secrets management to understand identities and permissions.
- Application logs, traces, and audit logs to verify activity.
- Integration documentation and tenant configurations to identify partner APIs.

Reconcile declared endpoints with runtime endpoints. Routes in OpenAPI may not yet be deployed; routes appearing at runtime may not be documented. Both cases require clear status and ownership.

## 13. Controlled REST endpoint review and testing

Before testing, define the authorized hostnames, routes, methods, environments, test sources, accounts, and test data. For vendor endpoints, ensure appropriate scope and authorization. Do not expand into out-of-scope systems or tenants.

Common steps:

1. Reconcile routes and methods against the API specification.
2. Test authentication using provisioned test accounts.
3. Test function-level authorization by role.
4. Test object-level authorization using in-scope test objects.
5. Test property-level authorization for sensitive fields.
6. Test schema validation, Content-Type handling, size limits, and error handling.
7. Verify pagination, filtering, sorting, and resource limits.
8. Test rate limits and idempotency in an appropriate environment.
9. Check logs, traces, and audit events to confirm requests are handled properly.
10. Record evidence, limitations, and remediation status.

Example read request to an authorized test endpoint:

~~~~bash
curl --request GET \
  --header "Accept: application/json" \
  --header "Authorization: Bearer <test-access-token>" \
  "https://api.test.example.test/api/v1/orders/ord-test-1042"
~~~~

Use only hostnames, tokens, and test resource identifiers provisioned for the test environment. Do not put real tokens into shell history, documentation, or shared logs.

For data-modifying operations such as POST, PUT, PATCH, or DELETE, use staging or test environments with mock data. Do not send mutating requests to production merely to verify whether an endpoint responds.

## 14. Common REST API flaws and risk mitigation

| Scenario | Risk | Mitigation |
|---|---|---|
| Missing object-level authorization | Users access other users' data | Enforce per-object authorization on the server |
| Weak function-level authorization | Regular users invoke administrative functions | Enforce role and permission checks per operation |
| Mass assignment | Clients modify internal fields like role or owner | Use DTOs and write-field allowlists |
| Excessive data exposure | Responses return too many attributes | Use response schemas tailored by role and purpose |
| Token missing audience/issuer/expiry checks | Tokens accepted in the wrong context | Verify all required claims and signature |
| Unbounded filtering/pagination | Data exposure or resource exhaustion | Enforce permissions, allowlists, and size limits |
| Inadequate rate limits | Brute force, scraping, or logic DoS | Limit by identity, tenant, and resource cost |
| Detailed error responses | Stack trace, query, or config disclosure | Use generic errors and correlation IDs |
| Legacy APIs still active | Bypass around newer controls | Track versions, deprecate, and shut down old endpoints |
| Policy mismatch between gateway and backend | Access to unexpected upstreams or methods | Synchronize policies and block direct access paths |
| URLs containing tokens or secrets | Secrets appear in logs and history | Use headers or appropriate authentication mechanisms |
| SSRF via client-supplied URLs | Server calls internal resources or unintended targets | Allowlist targets, control DNS/redirects, and restrict egress |

Not every anomaly is a confirmed vulnerability. Reproduce within authorized scope and establish preconditions, impact, data involved, and evidence before classifying.

## 15. Managing API lifecycle and changes

REST endpoints must be tracked from design through retirement:

| Phase | Actions Required |
|---|---|
| Design | Define resources, methods, schemas, authentication, authorization, and data |
| Review | Evaluate new routes, permissions, sensitive fields, rate limits, and dependencies |
| Deployment | Update API catalog, gateway routes, owner, and inventory |
| Operations | Monitor requests, errors, permissions, traffic, and configuration changes |
| Change | Assess schemas, methods, versions, permissions, and client compatibility |
| Deprecation | Identify active consumers, notify them, and set retirement deadlines |
| Retirement | Disable routes, revoke credentials, and verify no access paths remain |

Tie inventory updates to pull requests, API design reviews, CI/CD, and change management. Any change introducing new methods, data fields, scopes, or hostnames must be evaluated before production release.

When retiring an API, check gateway routes, backends, DNS, certificates, API keys, OAuth clients, webhooks, and integration docs. Mark an endpoint as retired only after verifying it is no longer served and associated permissions or secrets have been revoked.

## 16. Applied example: reviewing an Orders API

An e-commerce system has REST APIs for customers, support, and finance. The old inventory only listed `/api/v1/orders` labeled as "Order API". During a deep review, the team broke it down by method and resource:

| Endpoint | Caller | Action | Controls to Verify |
|---|---|---|---|
| GET /api/v1/orders | Customer | List orders | Server-side owner/tenant filtering, page size |
| POST /api/v1/orders | Customer | Create order | Price/product validation, idempotency |
| GET /api/v1/orders/{id} | Customer, support | View order | Object-level authorization |
| PATCH /api/v1/orders/{id} | Customer | Edit address | Field allowlist, order state |
| POST /api/v1/orders/{id}/refunds | Finance | Create refund request | Role, limits, approval, audit |

When reconciling OpenAPI against the backend, the team discovered the GET response returned an internal `riskScore` field and PATCH accepted `paymentStatus` even though business rules prohibit customers from editing it. They also found that a `customerId` filter could be passed by the client without being bound to the authenticated identity.

The team updated the response DTO to strip internal fields, restricted PATCH fields, enforced server-side owner filtering, and checked permissions per order. Testing was conducted in staging using test accounts and mock data. After remediation, the team verified users could not read others' orders, could not alter payment status, and responses contained only permitted data. The inventory recorded each endpoint, permissions, owner, evidence, and verification date.

This example demonstrates that inventorying at the path level is too coarse. Analyzing by resource, method, object, property, and caller reveals the exact actions an API exposes.

## 17. Self-check list

Before concluding a REST endpoint review, verify:

1. Does the inventory record host, path, method, version, and environment for each endpoint?
2. Are resources, collections, sub-resources, and business actions clearly described?
3. Are path, query, header, request body, and response schemas restricted?
4. Does authentication validate issuer, audience, expiration, and identity source?
5. Are function-level, object-level, and property-level authorization enforced on the server?
6. Is returned data scoped by caller, tenant, and purpose?
7. Are pagination, filtering, sorting, request size, and rate limits bounded?
8. Do the gateway, proxy, and backend share the same understanding of routes, methods, and policies?
9. Is the endpoint linked to hosts, workloads, identities, data, and dependencies?
10. Do old API versions, test endpoints, and unused routes have clear lifecycle states?
11. Does testing have appropriate scope, accounts, data, and evidence?
12. Do API changes have an owner, review, change record, and inventory update?

If any item cannot be answered, record the endpoint, missing fields, sources to verify, and responsible owner. A useful REST endpoint inventory must show who can perform which actions on which resources, where data flows, and what controls limit impact if an endpoint is abused.
