# Web application entry point

A web application entry point is a point at which a request, data, or session can enter a web application and trigger processing. An entry point is typically a URL combined with an HTTP method, but it can also be a login callback, webhook, WebSocket channel, administrative interface, API, file upload point, or an internal endpoint called by another service.

In attack surface management, inventorying entry points helps an organization know where the application receives requests from, which functionality is exposed, what data can enter, which identities are accepted, and at which layer security controls are enforced. A list containing only domains or the home page misses many meaningful access paths, such as password change endpoints, administrative routes, legacy API versions, webhooks, and upload functionality.

An entry point must be understood across the entire request path. A request can pass through DNS, CDN, WAF, load balancer, API gateway, reverse proxy, middleware, router, controller, and downstream services. Each layer can alter the host, path, headers, identity, or routing behavior. Therefore, the inventory must link public entry points to actual internal routes and handling components while recording the data source, owner, and verification timestamp.

## 1. What is a web application entry point?

An entry point is an interface through which an external actor or another component can request the application to perform an action or ingest data. In a web application, an entry point is typically defined by a combination of attributes:

- **Host or domain:** the domain name, subdomain, or virtual host receiving the request.
- **Path or route:** the path mapped by the router to functionality, for example `/api/v1/orders/{orderId}`.
- **HTTP method:** GET, POST, PUT, PATCH, DELETE, or another supported method.
- **Protocol and content type:** HTTP/HTTPS, JSON, form data, multipart upload, or extended protocols.
- **Authentication mechanism:** anonymous, session cookie, bearer token, mutual TLS, or workload identity.
- **Access permissions:** actions and objects that the caller is permitted to use.
- **Processing context:** controller, handler, service, queue, or data resource affected.

For example, `https://shop.example.test/orders/123` may display an order page via GET; `POST /api/v1/orders` creates an order; `GET /api/v1/orders/{orderId}` reads an order by ID; and `POST /webhooks/payment` receives events from a payment gateway. These requests may go to the same service yet have different callers, permissions, data, and risks.

A web page should not be equated with a single entry point. One page can call multiple APIs; one route can support multiple methods; one API gateway can route multiple hosts or paths to different backends. Conversely, multiple URLs can simply be aliases or route rewrites pointing to the same handler. The inventory needs to record detail at a granular enough level to evaluate each behavior and access permission.

## 2. Common entry point categories

A web application has many types of interfaces. When building an inventory, categorize them so that functionality rarely seen in normal user flows is not overlooked.

| Category | Examples | Key security questions |
|---|---|---|
| Web pages and UI routes | Home page, search, profile, cart, checkout page | What input data exists and what content is rendered per user? |
| Forms and user actions | Registration, login, email change, profile update | Where are authentication, CSRF, input validation, and authorization checks performed? |
| REST/HTTP APIs | `/api/v1/orders`, `/api/users/{id}` | Which callers are allowed, which methods are supported, and how are object-level permissions checked? |
| GraphQL | `/graphql` with query, mutation, and subscription | Which operations are permitted, what depth/cost limits apply, and how is authorization handled in resolvers? |
| Webhooks | Payment, shipping, CRM, or CI/CD events | How are signatures, timestamps, replay protection, and source verification implemented? |
| Authentication callbacks | OAuth/OIDC redirect URI, SAML ACS endpoint | Are `state`, nonce, signatures, and session binding verified? |
| File upload and download | Avatars, documents, reports, exports | How are file type, size, storage, access permissions, and content processing controlled? |
| Real-time connections | WebSocket, Server-Sent Events | Are identity and permissions checked at channel open and on every message? |
| Administrative interfaces | Admin console, support portal, internal dashboard | Who has access, is privileged access required, and are operations logged? |
| Operational endpoints | Health, readiness, metrics, debug, diagnostics | Does it leak internal information or allow administrative actions? |
| Machine-to-machine integrations | Service callbacks, partner APIs, gRPC or gRPC-Web | How are workload identities, permissions, and caller limits managed? |
| Static assets | JavaScript bundles, source maps, public config files | Do they inadvertently contain secrets, internal endpoints, or sensitive metadata? |

Static assets are generally not business-logic routes, yet they remain part of the web surface that requires review. They can reveal application structure, API paths, environment names, or build information. Do not place secrets in client-side bundles because anything sent to the browser can be viewed by users.

## 3. Viewing entry points along the request path

A request can pass through many components before reaching a handler. The diagram below illustrates a common path:

```mermaid
flowchart LR
    C[Browser or API client] --> D[DNS]
    D --> E[CDN / WAF]
    E --> L[Load Balancer]
    L --> G[API Gateway / Reverse Proxy]
    G --> M[Middleware: session, auth, validation]
    M --> R[Router / Controller]
    R --> S[Application Service]
    S --> DB[(Database)]
    S --> Q[Queue / External Service]
```

Each layer has different responsibilities:

- DNS and CDN determine where requests are routed, and may terminate TLS or cache content.
- WAF and gateway can filter requests, enforce rate limits, authenticate, or route traffic.
- Load balancers and reverse proxies forward requests and may rewrite hosts/paths or add headers.
- Middleware handles sessions, authentication, CSRF checks, validation, and logging before invoking the handler.
- Router/controller maps the method and path to specific functionality.
- Service layer executes business rules and accesses databases, queues, or external services.

Do not assume that an edge control protects every path to the backend. If the backend can be accessed directly via another address or route, requests can bypass the WAF or gateway. Conversely, a route declared in the application may not be reachable from the Internet due to gateway or firewall restrictions. Both the intended path and the actual path must be identified.

## 4. Designing an inventory for web entry points

An entry point record should be detailed enough for security teams to answer who can call it, what the functionality does, what data is affected, and where controls reside. Use route templates instead of storing a URL with dynamic values such as `/orders/12345`.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identifier | Entry point ID, application ID, service ID | Link to application assets |
| Address | Host/domain, base path, route template, API version | Identify the entry point |
| Request | HTTP method, content type, protocol, relevant headers | Define invocation shape |
| Functionality | Business purpose, handler/controller, operation name | Understand the action performed |
| Caller | Public user, authenticated user, partner, service identity | Identify which actors or systems can call it |
| Authentication | Anonymous, session, OAuth/OIDC, API key, mTLS | Define how identity is verified |
| Authorization | Role, scope, tenant, object-level policy | Identify where permissions are checked |
| Data | Input fields, output category, data classification | Assess inbound and outbound data |
| Exposure | Internet, partner, internal, admin-only, restricted | Understand reachability scope |
| Controls | CSRF, validation, rate limit, WAF, logging | Record protective measures |
| Dependencies | Backend service, database, queue, third party | Track data paths and impact |
| Ownership | Business owner, technical owner, operations contact | Assign review and remediation |
| Status | Active, deprecated, retired, exception | Manage lifecycle |
| Evidence | Source, observed_at, review date, change reference | Traceability and freshness assessment |

Example record for an order-creation API:

```yaml
entry_point_id: orders-api-create-v1
application: commerce-web
service: orders-api
host: api.example.test
route: /api/v1/orders
method: POST
protocol: HTTPS
content_type:
  - application/json
purpose: Create a customer order
caller:
  type: authenticated_customer
authentication: oauth2_access_token
authorization:
  policy: customer_can_create_own_order
  checks: [tenant_context, product_access, purchase_limits]
input_data:
  classification: confidential
  categories: [cart_items, shipping_address]
exposure: internet
controls:
  - schema_validation
  - rate_limit
  - audit_event
dependencies:
  - orders-service
  - orders-database
owner: commerce-platform
lifecycle_status: active
```

The values in the example are illustrative only. An actual schema must standardize field names, enums, IDs, and references to the service catalog. Do not store real tokens, cookies, passwords, or customer data in the inventory.

## 5. Collecting entry points from multiple sources

No single source always contains every web entry point. Combine source code, deployment configurations, API documentation, gateways, and runtime data.

| Source | Can discover | Limitations to note |
|---|---|---|
| Routers and controllers in source code | Routes, methods, handlers, middleware, parameters | May contain undeployed routes or lack runtime configuration |
| OpenAPI/Swagger | API paths, methods, schemas, security schemes | Documentation may be outdated or omit internal endpoints |
| GraphQL schema | Queries, mutations, subscriptions, types, and resolvers | A single URL can serve many different operations |
| API gateway/ingress/reverse proxy | Public hosts, routes, rewrites, auth policies, backend mappings | May miss routes accessed directly on the backend |
| CDN/WAF and access logs | Actual requests, hosts, paths, methods, statuses, sources | Only sees traffic passing through the collection point within log retention |
| Frontend bundles and browser network | APIs called from the browser, routes, and callbacks | Does not show all machine-to-machine or administrative APIs |
| Identity provider | Login, redirect URIs, logout, SSO, and callbacks | Must be correlated with actual applications and routes |
| IaC and deployment manifests | Domains, listeners, ingress, environments, and policies | Desired configuration may differ from running state |
| Service catalog/CMDB | Owners, purpose, classification, and dependencies | Often lacks full route and method detail |
| Webhook/partner registry | Callbacks, partners, events, and secret references | Integrations may exist outside the application management flow |

### Combining static discovery and runtime evidence

Static analysis helps find routes declared in routers, controllers, annotations, framework configs, and OpenAPI. Runtime evidence indicates which routes are actually deployed and receiving requests. Either source can be incomplete on its own.

A route in source code may not be deployed in production; an old endpoint may still exist in the gateway after its code was deleted; an internal route may only be called by scheduled jobs and never appear in browser traffic. Reconciling sources helps detect orphaned routes, undocumented endpoints, and drift between configuration and runtime.

Access logs should not be treated as a complete list. Rarely used endpoints, endpoints only active during recovery workflows, or endpoints called by a single partner may not appear during a short observation window. Record the time window and scope of log data when assessing coverage.

## 6. Normalizing routes, methods, and API versions

To keep the inventory comparable, normalize how routes are represented. For example, `/api/v1/orders/1001` and `/api/v1/orders/1002` are typically the same route template `/api/v1/orders/{orderId}`. Do not store every concrete ID as a separate entry point.

Normalization rules should be consistent:

- Record the hostname or virtual host alongside the route; the same path on two different domains may have different exposure and ownership.
- Store HTTP methods separately; GET and DELETE on the same path are two distinct behaviors.
- Use template parameters for dynamic paths, such as `{userId}`, `{orderId}`, or `{fileId}`.
- Distinguish query parameters from path parameters and record important fields according to the schema.
- Record the API version and support status; a v1 route may still exist after v2 is released.
- Normalize trailing slashes, case sensitivity, and URL encoding according to how the router actually processes them.
- Record route rewrites at the gateway and the internal route received by the backend.
- For multi-purpose routes, record separate operations or handlers if permissions and data differ.

An endpoint can support multiple content types. For example, `POST /files` may accept `multipart/form-data`, while `POST /api/v1/orders` accepts JSON. Content type affects how parsers handle data and which input controls are required.

## 7. Classifying exposure and callers

An entry point should not be classified solely by whether it has a public hostname. Identify who can send requests and from which zones.

| Exposure level | Examples | What to verify |
|---|---|---|
| Internet-facing | Website, public API, OAuth callback | Are authentication when required, authorization, rate limiting, and appropriate data protection in place? |
| Partner-facing | Partner webhooks or APIs | Are callers verified with credentials/signatures and scoped per partner? |
| Internal | APIs intended only for internal networks or workloads | Can the backend be accessed directly outside the gateway? Are workload identities verified? |
| Administrative | Admin console, support tools, diagnostics | Are privileged access controls, MFA, auditing, and separation of duties enforced? |
| Restricted | Endpoints used only in specific workflows or environments | Can they be invoked via another path or from unintended environments? |

Distinguish human callers from machine-to-machine callers. An internal API still requires workload authentication and authorization; network location does not prove identity. For partners, know which organization owns the credentials, what permissions they grant, their expiration, and how they are revoked.

## 8. Authentication, sessions, and account flows

Identity-related entry points typically have high impact because they create, maintain, or modify access privileges. The inventory should capture the entire flow rather than only the login route.

Routes and actions to review include:

- Registration, login, logout, and email verification.
- Account recovery, password reset, and credential changes.
- MFA setup, modification, and recovery.
- OAuth/OIDC authorization, token, callback, and revocation.
- SAML assertion consumer service (ACS) and Single Logout.
- Account linking, user invitations, role changes, and ownership transfers.
- Creation of API keys, personal access tokens, or integration credentials.
- Administrative login, customer support access, and break-glass accounts.

For each flow, record the authentication state before and after the request, where the session or token is created, which permissions change, and which events are logged. In particular, account recovery endpoints can become a path to bypass standard login controls if identity verification procedures are weak.

If the application uses cookies to maintain sessions, evaluate `Secure`, `HttpOnly`, and `SameSite` attributes, lifetime, and session rotation mechanisms. For state-changing operations sent by browsers using cookies, evaluate CSRF protection. For OAuth/OIDC, verify redirect URIs, `state`, nonce, and how callbacks are bound to the initiating session. CORS does not replace authentication or authorization.

## 9. Input data and processing behavior

An entry point can receive data through multiple locations. The inventory should describe input categories so security teams know which data requires validation, limits, and context-specific controls.

| Data location | Examples | Controls to review |
|---|---|---|
| Path parameter | `/users/{userId}` | Format validation and authorization on the exact object |
| Query parameter | `?sort=createdAt&limit=20` | Value allowlists, count limits, and encoding handling |
| Request body | JSON, XML, form-urlencoded | Schema validation, size limits, and business-logic checks |
| Header | Authorization, Content-Type, custom headers | Token verification, parsers, trusted proxies, and client-controlled headers |
| Cookie | Session ID, preferences | Cookie flags, session lifecycle, and CSRF |
| File upload | Images, PDF, CSV, archives | Size limits, content type, filename handling, storage, and malware scanning |
| Webhook payload | Partner events | Signatures, timestamps, replay protection, schema, and idempotency |
| Realtime message | WebSocket JSON events | Channel authentication, per-message authorization, size and rate limits |

Do not record input data alone. Know what data the handler can return, where it writes, which actions it triggers, and which external services it calls. For example, an upload endpoint may store an object in storage and enqueue a processing message; this path introduces additional trust boundaries and dependencies.

### Upload and download

For uploads, record the route, method, content type, size limits, accepted file types, naming scheme, storage location, access permissions, and post-upload processing steps. Do not rely solely on filename extensions or client-supplied MIME types. Files must be processed in an appropriate isolated area and must not be executed automatically.

For downloads, determine which files a user can retrieve, how permissions are checked by owner/tenant, whether URLs are publicly shareable or time-limited, and whether responses contain sensitive data. Export endpoints can generate large files or contain more records than a typical view request.

## 10. APIs, GraphQL, and real-time interfaces

APIs may lack a corresponding UI page yet remain critical entry points. Inventory routes, methods, operations, schemas, auth requirements, rate limits, and dependencies.

For REST APIs, record path templates, methods, versions, request/response schemas, and resource-level controls. Check administrative routes or legacy versions still deployed. Do not assume gateway authentication guarantees that handlers always enforce object-level permissions.

For GraphQL, a single endpoint such as `/graphql` can expose many queries, mutations, and subscriptions. URL-level inventory is insufficient; link the schema, critical operations, resolvers, permissions, depth/complexity limits, pagination, and introspection policy. A valid query can combine many fields and generate heavy load if proper limits are absent.

For WebSockets, inventory the handshake URL, origin policy, connection authentication mechanism, channel permissions, and per-message validation rules. Do not verify the user only at connection open and assume all subsequent messages remain valid; permissions can change during a session's lifetime.

For Server-Sent Events (SSE), record the stream endpoint, connection lifetime, authentication, emitted data, and how streams are closed/revoked when a session expires. For gRPC-Web or similar protocols, record the service/method and the proxy translation layer.

## 11. Webhooks and third-party integrations

Webhooks are entry points where an external system sends events to the application. They are typically invoked automatically, can run outside business hours, and are rarely observed in browser traffic.

A webhook inventory should include:

- Partner name and sending system.
- Host, route, method, and content type.
- Accepted event types.
- Authentication mechanism, signature, timestamp, and secret reference management.
- Replay protection, idempotency, and duplicate event handling.
- Rate limits, payload size limits, and timeouts.
- Services, queues, or business workflows triggered.
- Owners on both sides, integration expiration, and revocation procedures.

Do not rely on source IP address as the sole authentication mechanism if the provider can change infrastructure. Webhook signatures must be verified against the exact payload according to the provider's documentation; timestamps and replay protection help limit re-submission of valid events. Do not record webhook secrets directly in the inventory.

For outbound APIs calling providers, the provider's endpoint is not an inbound entry point of the application, yet it remains part of the integration surface and data flow. Link outbound relationships to the triggering route or job to understand what data is sent out and what permissions the integration credential carries.

## 12. Trust boundaries and data flows

A trust boundary appears when a request crosses from one control domain or trust level to another. In a web application, boundaries may exist between the Internet and CDN, CDN and origin, gateway and backend, user and tenant, application and database, or organization and partner.

For each entry point, determine:

- Who creates the request and where identity is verified?
- Which headers or metadata are added by proxies, and which can be spoofed by clients?
- Which layers does data traverse and where is it transformed?
- Are permissions checked at the gateway, middleware, handler, or service layer?
- Which databases, object storage, queues, or third parties receive written data?
- Do logs capture sufficient context for traceability while avoiding tokens, cookies, or sensitive payloads?

Example of a file upload flow:

```mermaid
flowchart LR
    U[Authenticated user] --> W[Web upload endpoint]
    W --> V[Validation and authorization]
    V --> S[(Object Storage quarantine)]
    S --> Q[Scan/processing queue]
    Q --> P[File processing service]
    P --> C[(Approved file storage)]
    C --> D[Download endpoint]
    D --> U
    V --> A[Audit event]
```

In this flow, the upload endpoint must check whether the user is authorized to submit files to the correct tenant or profile. Unchecked files can be stored in a quarantine area; the processing service requires least privilege and file-type restrictions; the download endpoint must re-check permissions when a user requests the file. Checking permissions only at upload time is insufficient because permissions may change before download.

## 13. Assessing controls at each entry point

No single control protects every route. Evaluate based on the behavior and data of each entry point.

| Control | Review questions |
|---|---|
| Authentication | Does the endpoint require authentication? Is the mechanism appropriate for the caller type? |
| Authorization | Are action-, object-, and tenant-level permissions enforced server-side? |
| Input validation | Are paths, queries, headers, bodies, and files validated against schemas and limits? |
| CSRF | With session cookies, do state-changing operations have appropriate CSRF protection? |
| CORS | Which origins are allowed to read responses? Does the configuration match needs and credential mode? |
| Rate limiting | Are limits enforced per caller, IP, token, route, or resource to prevent abuse? |
| Session/token | Do tokens have appropriate scopes, audiences, expirations, and revocation mechanisms? |
| Error handling | Do responses leak stack traces, queries, internal paths, or sensitive data? |
| Logging/audit | Are caller, route, action, outcome, and correlation ID logged without storing secrets? |
| Dependency protection | Do backends, queues, and third parties have their own authentication and permission boundaries? |
| Security headers | Are headers such as CSP, HSTS, frame protection, and content type applied appropriately? |

CORS is a browser policy that determines whether a web page at another origin can read responses; it is not a caller authentication mechanism and does not replace authorization. A WAF can block certain request patterns but does not replace in-application permission checks. An API gateway can validate tokens, yet the handler must still verify whether the caller is authorized for the specific object.

## 14. Prioritizing risks by function and impact

Not every entry point carries the same level of risk. Prioritize based on exposure, functionality, identity, data, privileges, and consequences of abuse.

| Factor | Assessment questions |
|---|---|
| Exposure | Internet, partner, internal, or admin-only? Is there a direct access path to the backend? |
| Authentication | Is anonymous access allowed? Are recovery or callback flows weaker than primary login? |
| Authorization | Can it access another user's or tenant's data or perform privileged actions? |
| Input | Does it accept files, URLs, complex queries, or large payloads? |
| Data | Does it process personal, financial, credential, or sensitive business data? |
| Privilege | Does the handler have administrative, write, publish, or cross-system invocation privileges? |
| Dependency | Does the request trigger queues, jobs, cloud APIs, or third-party integrations? |
| Abuse potential | Can it be used for account enumeration, spam, cost generation, or resource exhaustion? |
| Monitoring | Are there audit events, alerts, and an owner to receive anomaly notifications? |
| Business criticality | Does the endpoint affect payments, authentication, operations, or recovery? |

Entry points that typically warrant early review include login and password reset, admin consoles, upload, export, webhooks, permission-changing endpoints, ID-based data access APIs, debug/diagnostics, and legacy routes without an owner. A properly designed public endpoint can be acceptable; an internal endpoint with broad privileges and no identity controls can still pose high risk.

## 15. Scoped entry point verification

Verification should rely on documentation, configurations, and approved safe testing. The objective is to confirm route existence, expected behavior, callers, and controls; do not expand scope into exploitation or accessing real data.

A verification plan should record:

- Host, route, method, environment, and owner.
- Permitted test accounts, roles, and tenants.
- Endpoints or test data to be used.
- Sample requests, content types, headers, and response metadata to retain.
- Rate limits, request counts, schedule window, and stop conditions.
- Excluded actions such as deleting data, submitting real payments, or modifying production permissions.
- Contacts and escalation procedures when results differ from expectations.

Verification steps may include:

1. Cross-check routes across routers, OpenAPI, gateways, and the service catalog.
2. Call health endpoints or safe read requests using test accounts.
3. Verify responses, redirects, authentication requirements, and security headers.
4. Use approved roles to verify permissions within test data scope.
5. Check whether logs/audit events accurately record caller, route, and action.
6. Compare results against expected configurations and document discrepancies.
7. After remediation, repeat appropriate checks and update the inventory.

Do not use other people's real accounts, do not test credentials in bulk, do not download real data beyond approved needs, and do not send destructive payloads. If signs of unauthorized access are observed, stop at the minimum evidence required and hand off to the owner per security procedures.

## 16. Lifecycle management and route changes

Entry points change with every release. A new route may be added to the backend without updating documentation; a gateway may retain old routes; an OAuth callback may remain after an integration is retired; a test endpoint may reach production.

Changes to track:

- Addition or removal of hosts, subdomains, routes, methods, and API versions.
- Changes to authentication, authorization, roles, scopes, or session policies.
- Changes to CORS, CSRF, rate limits, WAF rules, or gateway policies.
- Addition of webhooks, callback URIs, partners, or third-party integrations.
- Changes to upload/download, file storage, exports, and data retention.
- Changes to GraphQL schemas, WebSocket channels, SSE streams, or API operations.
- Changes to backend mappings, middleware, route rewrites, and network exposure.
- Deprecated routes, unowned endpoints, or expiring exceptions.

For APIs and routes managed as code, include changes in pull requests and update OpenAPI/service catalogs simultaneously. Automated checks can compare declared routes against API specs and gateway policies. For manually configured endpoints, collect audit events from gateways, identity providers, and cloud platforms.

When retiring a route, verify that no callers, callbacks, legacy clients, or scheduled jobs still depend on it. Revoke related credentials, remove the route from the gateway, update DNS or redirects if needed, and retain change history per policy. Do not mark a route retired merely because it did not appear in short-term access logs.

## 17. Web entry point management metrics

Metrics should reflect whether the inventory is complete and supports risk remediation.

| Metric | Meaning |
|---|---|
| Percentage of production routes with an owner | Measures clarity of accountability |
| Percentage of API routes with documentation or schema | Measures interface specification coverage |
| Number of endpoints without exposure classification | Identifies entry points with unclear reachability |
| Number of publicly exposed admin or debug routes | Tracks privileged surface |
| Number of unauthenticated endpoints processing sensitive data | Identifies unauthorized access risk |
| Percentage of routes with verified authorization | Measures permission control coverage |
| Number of webhooks/callbacks without owner or review date | Tracks orphaned integrations |
| Number of deprecated routes still receiving requests | Identifies legacy APIs still in use |
| Time from new route appearance to inventory coverage | Measures update latency |
| Time to remediate improperly exposed entry points | Measures attack surface reduction effectiveness |

Each metric needs a clear scope, denominator, data source, and cadence. Do not aim to reduce route counts at all costs; applications need interfaces to operate. The goal is for every critical entry point to have a defined purpose, owner, exposure, and appropriate controls.

## 18. Practical example: inventorying entry points of a commerce application

A commerce application has a website, mobile app APIs, payment integrations, and a customer support interface. Initially, the service catalog lists only `shop.example.test` and the home page. The security team reconciles routers, OpenAPI, gateways, the identity provider, the webhook registry, and access logs over a representative timeframe.

The team identifies key entry points:

| Entry point | Caller | Data/action | Controls to verify |
|---|---|---|---|
| `GET /products` | Public user | Read public catalog | Query validation, cache policy, rate limit |
| `POST /api/v1/orders` | Authenticated customer | Create order and shipping address | Token, tenant permissions, schema validation, audit |
| `GET /api/v1/orders/{id}` | Authenticated customer | Read order | Ownership check for the exact order ID |
| `POST /webhooks/payment` | Payment provider | Update payment status | Signature, timestamp, replay protection, idempotency |
| `POST /account/password-reset` | Public user | Initiate account recovery | Rate limit, single-use token, safe messaging |
| `POST /admin/reports/export` | Support/admin | Generate export file | MFA, role, data scope, audit, and download policy |
| `GET /internal/health` | Monitoring system | Operational status | Allow only monitoring sources, no internal details leaked |

Reconciliation shows that the export route is protected only by the `support` role, allowing some support accounts to export data broader than the tickets they handle. The team records this as an authorization issue requiring owner verification, adding object-scope checks and audit events. The payment webhook record is updated with signature and replay-protection details; the health endpoint is restricted to monitoring sources. The inventory then links each route to its service, owner, data, and dependencies so future reviews can detect changes.

## 19. Common mistakes

- **Inventorying only domains and home pages:** misses APIs, callbacks, webhooks, uploads, admin, and operational endpoints.
- **Relying solely on OpenAPI:** misses internal routes, legacy routes, callbacks, or undocumented endpoints.
- **Relying solely on access logs:** misses rarely used routes, recovery flows, or scheduled integrations.
- **Collapsing all methods into one route:** ignores differences between reading, creating, modifying, and deleting data.
- **Treating authentication as authorization:** authenticated users may still access objects or actions outside their permissions.
- **Treating CORS as access control:** CORS does not authenticate callers and does not replace authorization.
- **Assuming the gateway protects the backend:** misses direct access paths to origin or internal services.
- **Failing to inventory callbacks and webhooks:** misses machine-to-machine flows and integration credentials.
- **Ignoring debug, health, and admin routes:** auxiliary endpoints can expose sensitive details or high privileges.
- **Not tracking legacy routes:** deprecated APIs can still accept requests and process real data.
- **Storing raw requests/responses without controls:** can expose tokens, cookies, or customer data.

## 20. Web application entry point management checklist

- [ ] Application hosts, domains, subdomains, and environments are enumerated.
- [ ] Routes, methods, API versions, and gateway/backend route rewrites are collected.
- [ ] Web pages, forms, APIs, GraphQL, webhooks, callbacks, uploads, real-time, and admin interfaces are categorized.
- [ ] Each critical entry point has a purpose, caller, owner, and lifecycle status.
- [ ] Authentication and authorization are described separately.
- [ ] Input data, output data, and data classification are recorded.
- [ ] Trust boundaries and downstream dependencies behind each entry point are identified.
- [ ] CSRF, CORS, validation, rate limiting, session/token handling, and logging are reviewed in context.
- [ ] The backend cannot be accessed unexpectedly to bypass the gateway/WAF.
- [ ] Webhooks and callbacks have owners, verification mechanisms, and revocation procedures.
- [ ] Uploads/downloads have limits, object-level permissions, and storage controls.
- [ ] Admin, debug, health, and legacy API routes are reviewed for exposure.
- [ ] Entry point testing has clear scope, test accounts, and test data.
- [ ] Changes to routes, methods, policies, and dependencies are tracked.
- [ ] Retired routes are verified to have no remaining callers or associated credentials.

Effective web application entry point management requires viewing each route in the context of its callers, actions, data, and path to the backend. When the inventory is linked to owners, trust boundaries, controls, and change history, an organization can identify unmanaged interfaces, prioritize hardening critical functions, and keep its web surface aligned with actual needs.
