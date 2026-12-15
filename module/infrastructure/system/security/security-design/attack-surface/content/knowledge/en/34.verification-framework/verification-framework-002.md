# Application enumeration

## Learning objectives

After completing this lesson, you can:

- Explain the objectives and boundaries of application enumeration in attack surface verification.
- Inventory hosts, virtual hosts, pages, routes, APIs, methods, parameters, and application functions.
- Combine data from browsers, testing proxies, API documentation, JavaScript, DNS, certificates, and authorized configurations.
- Identify authentication, session, authorization, upload, download, webhook, and administrative flows.
- Distinguish active endpoints, legacy endpoints, hidden endpoints, duplicate endpoints, and unverified endpoints.
- Connect endpoints to owners, services, data, identities, dependencies, and trust boundaries.
- Collect traceable evidence, assess gaps, and safely maintain the inventory.

## 1. What is application enumeration?

Application enumeration is the structured process of discovering and cataloging the components an application exposes or uses. Scope may include domains, subdomains, virtual hosts, pages, routes, API endpoints, HTTP methods, parameters, forms, functions, authentication flows, administrative interfaces, static files, WebSockets, webhooks, and dependent services.

The goal is to answer what interaction points the application has, who uses them, what types of data they accept, what permissions they require, and what components they connect to. Enumeration results help build an application surface map for design review, scoped testing, vulnerability management, and change tracking.

Within the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, application enumeration connects the asset inventory with entry points, data flows, trust boundaries, and attack paths. An application may have multiple hosts, multiple API versions, legacy endpoints, routes appearing only in JavaScript, or undocumented administrative functions. Inspecting only the homepage can miss most of the interactive surface.

Enumeration does not mean exploitation. It is a structural collection and verification activity within authorized scope. Every active request must comply with authorization, Rules of Engagement, rate limits, and data handling rules.

## 2. What questions does enumeration answer?

- Which domains, subdomains, hosts, and environments expose the application?
- Which pages, routes, API versions, and methods exist?
- Which paths, queries, headers, cookies, bodies, files, or messages does an endpoint accept data through?
- Which functions require login, specific roles, tenant context, or service identity?
- Are there admin, debug, health, metrics, export, or legacy endpoints?
- Which APIs, databases, object storage, identity providers, or vendors does the application call?
- Which endpoints and trust boundaries do sensitive data flows traverse?
- Which endpoints are deprecated, duplicated, ownerless, or undocumented?
- Does the inventory contain sufficient evidence, timestamps, and confidence levels for testing?

Good output is not merely a list of URLs. Each entry needs context so others understand its function, access scope, data, owner, and relationships with other assets.

## 3. Defining scope and testing conditions

Before enumeration, confirm:

1. Application owner and approver.
2. In-scope domains, hosts, APIs, environments, tenants, and accounts.
3. Whether third-party components, CDNs, SaaS, identity providers, and vendor APIs are permitted for interaction.
4. Out-of-scope list and endpoints that must not be called.
5. Test accounts, roles, synthetic data, and authentication conditions.
6. Testing window, request rate, concurrency, and volume limits.
7. Rules for uploads, exports, webhooks, email, SMS, payments, and actions with side effects.
8. Communication channels, stop criteria, and procedures for reporting out-of-scope discoveries.

A domain appearing in a certificate, redirect, or JavaScript does not automatically belong to authorized scope. If third-party hosts or APIs are observed, record the relationship and request confirmation before sending active requests.

Do not use real user accounts or customer data to probe functionality. Prefer test accounts with synthetic data and isolated tenants.

## 4. Layers to enumerate

| Layer | Components to record | Value for the attack surface |
|---|---|---|
| Domain/host | Domain, subdomain, virtual host, alias, environment. | Identifies entry points and ownership scope. |
| Web content | Page, route, form, static asset, redirect. | Finds user functions and data flows. |
| API | Base path, version, endpoint, method, schema. | Identifies machine-to-machine interfaces and access permissions. |
| Input | Path/query parameter, header, cookie, body, file. | Identifies untrusted data and validation boundaries. |
| Identity | Login, session, token, role, tenant, service identity. | Identifies access conditions and privilege transitions. |
| Workflow | Business action, multi-step flow, state transition. | Uncovers business logic and dependent steps. |
| Integration | Webhook, callback, OAuth, vendor API, message. | Identifies trust boundaries and external dependencies. |
| Operations | Admin, debug, health, metrics, export, support. | Discovers sensitive or forgotten interfaces. |
| Client-side | JavaScript bundle, source map, public config. | Finds client-side routes, feature flags, and API references. |

## 5. Collecting from multiple sources

No single method guarantees complete application enumeration. Combine passive sources, documentation, configurations, and bounded active interaction.

### 5.1 Documentation and service catalog

Collect application architecture, domains, API specifications, OpenAPI, AsyncAPI, data flow diagrams, integration lists, owners, environments, and release versions. Verify update timestamps and usage status of documentation; outdated documentation may omit new endpoints or still list removed routes.

### 5.2 DNS and certificate inventory

Cross-reference DNS zones, subdomains, CNAMEs, certificates, and approved hostnames. These sources help discover hosts and service names but do not prove an endpoint is active or which application owns it. Record source, observation timestamp, and verification status.

### 5.3 Browsers and legitimate usage flows

Use test accounts to walk through permitted functions. Record URLs, methods, request/response metadata, redirects, forms, login states, and roles. Browser developer tools or a testing proxy can help observe requests triggered by UI actions.

A legitimate user flow often uncovers endpoints not visible from visiting the homepage alone, such as search, upload, report downloads, profile updates, session management, or background API calls.

### 5.4 JavaScript and static assets

JavaScript bundles can contain client-side routes, API base paths, feature flags, function names, schemas, and public configurations. Source maps can aid understanding of client code if published. Only analyze content provided or fetched from in-scope hosts.

Do not treat a URL string in a bundle as an active endpoint. Mark the discovery source and verify status via documentation or valid in-scope requests.

### 5.5 API specifications and schemas

OpenAPI, Swagger, GraphQL schemas, AsyncAPI, or internal docs may list routes, methods, inputs, responses, and security schemes. Compare documentation against actual requests to spot undocumented endpoints or stale specs.

Do not automatically invoke every operation in a spec. Some operations may create transactions, send notifications, delete data, or affect systems beyond testing scope.

### 5.6 Logs and telemetry

Access logs, API gateway logs, WAF logs, tracing, and application telemetry can show which endpoints are actually used. Collect according to granted permissions, minimize personal data, and avoid copying unnecessary sensitive payloads.

Logs reflect activity within the observation window. An endpoint absent from logs does not mean it does not exist; it may be rarely used or reside in another environment.

## 6. Mapping hosts and application entry points

For each host, record:

- Hostname/FQDN, IP, or resource ID if permitted to store.
- Domain owner, DNS record, certificate, and environment.
- Exposed application or service.
- Public, partner, internal, or management exposure.
- Fronting CDN, WAF, reverse proxy, load balancer, or API gateway.
- Redirect chain and destination host.
- Authentication scheme and associated identity provider.
- Technical owner, business owner, and lifecycle status.

### Virtual hosts and routing

A single IP address or load balancer can serve multiple virtual hosts. A single host can route to multiple applications by path or header. Therefore, the inventory must distinguish:

- Public hostname.
- Listener and frontend port.
- Routing rules by hostname/path/header.
- Backend service or target group.
- Application version and environment.

Do not merge multiple applications merely because they share an IP or wildcard certificate. Verify routing and ownership for each application.

## 7. Enumerating pages, routes, and functions

### 7.1 Pages and routes

Record paths observed in navigation, links, forms, and responses. Distinguish:

- Public routes and login-required routes.
- Role-based or tenant-based routes.
- Administrative, support, and operational routes.
- Routes used only in special workflows.
- Legacy routes or older API versions.
- Redirect, alias, or deprecated routes.

Paths may contain IDs, slugs, tenants, states, or resource codes. Record data types and purpose without collecting unnecessary sensitive values.

### 7.2 Functions and business workflows

A single page can provide multiple functions, and each function can have multiple endpoints. For example, order management may include:

1. Search orders.
2. View details.
3. Update address.
4. Cancel order.
5. Download invoice.
6. Submit refund request.

Each action may have different state, role, and data conditions. Document workflows and transitions to avoid treating similar endpoints as the same function.

### 7.3 Hidden and rarely used endpoints

Endpoints may not appear in menus yet still be invoked by clients, mobile apps, integrations, or administrative workflows. Discovery sources include:

- JavaScript bundles and client configurations.
- API specifications and integration documents.
- Links, form actions, redirects, and response headers.
- Authorized access logs and tracing.
- Release notes, migration notes, and service catalogs.
- Older API versions still maintained.

An endpoint without UI links does not prove it is abandoned or unreachable. Verify its owner, status, and access permissions.

## 8. Enumerating API endpoints

For each API, record:

- Base URL, version, and service owner.
- Path, HTTP method, and content type.
- Authentication mechanism and token scope/audience.
- Authorization requirements at function, object, field, and tenant levels.
- Path parameters, query parameters, headers, cookies, and request bodies.
- Response schema, status codes, and error behavior.
- Pagination, filtering, sorting, batch, upload, and export behavior.
- Rate limits, quotas, and idempotency if applicable.
- Dependencies, downstream services, and data classification.

### 8.1 HTTP methods and semantics

Record the actual methods such as GET, POST, PUT, PATCH, DELETE, or extended methods. Do not infer permissions solely from the method. A GET endpoint can still expose sensitive data; a POST may only perform a query; a DELETE may carry major side-effect actions.

Verify behavior using test accounts and test resources. Do not invoke state-changing methods if prohibited by the RoE.

### 8.2 Parameters and input sources

Classify inputs by location:

| Input source | Example | Verification questions |
|---|---|---|
| Path | /orders/{orderId} | Is the ID checked for ownership and tenant? |
| Query | ?page=...&sort=... | Are there bounds, validation, and query controls? |
| Header | Authorization, tenant context, custom header | Are values verified from a trusted source? |
| Cookie | Session, preference, CSRF token | Are cookie flags, scope, and lifecycle appropriate? |
| Body | JSON, XML, form data | Are schema, types, sizes, and business rules validated? |
| File | Upload, import, attachment | Are size limits, file types, storage, and scanning enforced? |
| Message | Webhook, queue event | Are source authentication, replay protection, and schema checks enforced? |

Do not store real tokens or cookies in the inventory. Record field names, data types, and purposes; redact or remove sensitive values.

### 8.3 API versioning

Record versions in URLs, headers, or gateway configurations. Check whether older versions are still routed, have consumers, have owners, and have deprecation plans. A version absent from current documentation may still be in use by mobile clients or partners.

## 9. Authentication, sessions, and authorization

Enumeration needs to describe how an endpoint establishes identity and checks permissions:

- Public/anonymous, authenticated user, service-to-service, or administrator.
- OAuth/OIDC, SAML, session cookies, API keys, mutual TLS, or custom mechanisms.
- Token issuer, audience, scope, expiry, and revocation mechanism.
- Session creation, renewal, logout, timeout, and cookie attributes.
- Roles, groups, tenants, object ownership, and policy conditions.
- Permissions of backend workload identities or service accounts.

Distinguish authentication (identifying who is calling) from authorization (determining what the caller is permitted to do). An endpoint may require login yet still lack object-level or tenant-level permission checks.

### Access matrix

| Function | Anonymous | User | Support | Admin |
|---|---|---|---|---|
| View public content | Possibly | Yes | Yes | Yes |
| View own profile | No | Yes | Per policy | Per policy |
| View another tenant's profile | No | No | Only when granted | Per policy |
| Change system configuration | No | No | Limited | Yes |

The table is an example for the organization to populate according to actual policy. Do not assume support or admin roles are allowed to read all data; verify least privilege and auditing.

## 10. Enumerating special flows

### 10.1 Upload and import

Record endpoint, method, content type, size limits, file types, destination storage, retention period, and downstream processing steps. Determine whether files are sent to queues, parsers, antivirus scanners, or approval workflows. Do not upload files with harmful payloads; use approved harmless fixtures.

### 10.2 Download and export

Determine file access permissions, link expiration, URL signing mechanisms, tenant scope, and audit events. Exports can create copies of data outside the primary system; record format, storage location, and retention.

### 10.3 Webhooks and callbacks

Record publisher, consumer, target endpoint, signature verification mechanism, timestamps, replay protection, retries, and error handling. Determine whether the endpoint calls outbound or receives callbacks from vendors.

### 10.4 WebSockets and real-time protocols

Record handshake path, origin policy, authentication, channel/topic authorization, session expiry, and disconnect handling. Subscribe or publish permissions must be evaluated per user, tenant, and resource.

### 10.5 GraphQL and unified APIs

Record endpoint, schema, queries/mutations/subscriptions, authentication, authorization, and depth/complexity limits. A single endpoint can expose many different objects and operations; map operations rather than recording only the URL.

### 10.6 Health, metrics, debug, and admin

Determine whether operational endpoints disclose versions, dependencies, internal hostnames, stack traces, configurations, or sensitive metrics. Record access scope and owner. Public health endpoints may be needed for load balancers, but should return minimal data.

## 11. Identifying dependencies and data flows

Each endpoint may call downstream services or send data to third parties. Connect relationships:

- API gateway to application service.
- Application service to database, cache, object storage, and message broker.
- Identity provider to application and API.
- Webhook to vendor or partner.
- Frontend to CDN, analytics, tag manager, and third-party scripts.
- CI/CD or configuration service to runtime.

For each flow, record source, destination, protocol, identity, data type, purpose, and trust boundary. Identify where data is validated, filtered, encrypted, logged, and stored.

~~~mermaid
flowchart LR
    U[User / Browser] --> W[Web frontend]
    W --> G[API gateway]
    G --> A[Application API]
    A --> I[Identity provider]
    A --> D[(Database)]
    A --> O[(Object storage)]
    A --> Q[Message broker]
    Q --> V[Vendor webhook]
~~~

The diagram only illustrates possible relationships. When mapping in practice, verify each connection, identity, and data flow using configurations or runtime evidence.

## 12. Standardizing and managing the endpoint inventory

An endpoint record should follow a consistent schema:

| Field | Meaning |
|---|---|
| Endpoint ID | Stable internal identifier. |
| Application/Service | Application and service owning the endpoint. |
| Host/Environment | Hostname, environment, and exposure. |
| Path/Route | Path or operation name. |
| Method/Protocol | HTTP method, GraphQL operation, WebSocket, or other protocol. |
| Authentication | Identity mechanism and requirements. |
| Authorization | Role, scope, tenant, and object-level policy. |
| Input/Output | Input types, schemas, and returned data. |
| Data classification | Sensitivity level and data types. |
| Owner | Technical owner and business owner. |
| Dependency | Downstream service, vendor, or storage. |
| Lifecycle | Active, deprecated, inactive, unknown. |
| Evidence | Source, timestamp, request ID, or reference documentation. |
| Confidence | Confirmed, likely, potential, or unverified. |

### Normalizing routes

- Normalize hostnames, schemes, ports, and paths according to organizational rules.
- Distinguish path templates from specific ID values.
- Keep methods and content types separate; the same path with different methods may be different operations.
- Record version and environment.
- Strip sensitive query values; retain parameter names and data types.
- Merge duplicate records only when evidence shows the same endpoint and same semantics.
- Preserve history when an endpoint changes owner, route, or status.

Do not merge endpoints merely because they share the same path on two different hosts or environments. Do not merge operations with different methods if policies and behaviors differ.

## 13. Verifying completeness and confidence

Compare multiple sources to identify gaps:

1. API spec versus requests observed from user flows.
2. Frontend routes versus backend endpoints.
3. DNS/certificate inventory versus hosts in the service catalog.
4. Endpoint inventory versus access logs and API gateway logs.
5. Release notes and deployment manifests versus running versions.
6. Role lists in policy versus behavior of test accounts.
7. Integration documents versus active webhooks and consumers.

Label endpoints as:

- **Confirmed active:** evidence of activity within the observation period.
- **Documented:** present in spec/documentation but not yet runtime-verified.
- **Deprecated:** announced for retirement or replacement, but consumers must be verified.
- **Inactive candidate:** no activity observed within the observation window.
- **Unknown:** owner, purpose, or status unclear.
- **Out of scope:** confirmed outside the assessment scope.

Do not delete an endpoint solely because no traffic was seen over a short period. It may only be invoked on a schedule, during month-end closing, or during rare events.

## 14. Controlled enumeration testing

Active enumeration must remain within scope and avoid side effects:

- Walk legitimate UI flows with test accounts.
- Capture requests generated from approved actions.
- Read authorized API specifications and schemas.
- Check endpoints using lightweight requests, safe methods, and synthetic data.
- Verify authorization using owner-provided test roles/tenants.
- Limit pagination, object counts, rate, and duration.
- Avoid calling functions that send email/SMS, process payments, delete, publish, or alter real state.
- Stop if responses contain real data outside test accounts or out-of-scope hosts.

If an endpoint must be verified that only supports state-changing methods, document the limitation and request the owner to provide a test environment or fixture. Never perform actions that alter production data on your own.

## 15. Practical example: enumerating an order management application

An application has a frontend at orders.example.test and an API behind a gateway. The owner provides test accounts A and B, each with synthetic orders.

Workflow:

1. Confirm hostname, environment, owner, gateway, and API service are in scope.
2. Log in with account A, recording permitted pages and functions.
3. Observe requests generated when searching, viewing details, and downloading test invoices.
4. Normalize routes into path templates, recording methods, inputs, response schemas, and auth context.
5. Repeat with other granted roles to determine how functions change by permission.
6. Cross-check observed endpoints against the OpenAPI spec and routes in frontend bundles.
7. Note older API versions or undocumented endpoints for owner verification.
8. Connect endpoints to databases, object storage, identity provider, and export workflows.
9. Test object permissions using A and B's synthetic orders; stop if real data appears.
10. Output an inventory with evidence, timestamps, owners, and verification statuses.

The result does more than tell how many URLs exist. It shows which functions process order data, who is permitted to call them, which endpoints generate files, which APIs depend on identity, and where data is stored.

## 16. Detecting and handling anomalous endpoints

A newly discovered or unclear endpoint should be classified as:

- Endpoint added by a valid release.
- Internal or admin endpoint accidentally exposed.
- Legacy endpoint not yet decommissioned.
- Debug or test endpoint still active.
- External vendor or integration endpoint.
- Ownerless or undocumented endpoint.
- Endpoint appearing due to misconfiguration, out-of-process deployment, or suspicious change.

For each case, save evidence and verify owner, purpose, exposure, data classification, and dependencies. If signs of public exposure or improper data access exist, notify the owner and handle per the incident/change process. Do not unilaterally delete routes or shut down services without understanding impact.

## 17. Evidence and enumeration reporting

Each finding should include:

- Asset/application ID and owner.
- Host, environment, exposure, and observation timestamp.
- Route/path template, method, or operation.
- Discovery source: UI, spec, bundle, log, DNS, or configuration.
- Authentication, authorization, and required role/tenant.
- Input/output types and data classification.
- Dependencies, downstream services, and trust boundaries.
- Lifecycle status and confidence level.
- Testing limitations, exceptions, and questions for owner verification.

Redact tokens, cookies, session IDs, personal data, and transaction data. Evidence should be stored in an access-controlled repository; widely distributed reports should contain only minimal sanitized information.

### Inventory quality metrics

- Host coverage: percentage of in-scope hosts mapped.
- Route coverage: percentage of verified routes compared to the reference set.
- API documentation gap: observed endpoints missing from the spec.
- Owner coverage: percentage of endpoints with a confirmed owner.
- Authentication/authorization coverage: percentage of endpoints with documented access requirements.
- Freshness: percentage of records updated within the target timeframe.
- Unknown/deprecated rate: percentage of endpoints with unclear status or awaiting decommissioning.

Every metric must state scope, reference source, timestamp, and limitations. High coverage in the frontend does not prove backend APIs or integrations have been fully enumerated.

## 18. Common mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Browsing only the homepage | Misses deep routes, APIs, and workflows. | Use test accounts to walk functions and cross-check specs/logs. |
| Treating every found URL as an active endpoint | May be an old string, example, or nonexistent route. | Record discovery source and verification status separately. |
| Relying solely on API specifications | Specs may be incomplete or outdated. | Compare with runtime and authorized telemetry. |
| Relying solely on crawlers | Fails to understand roles, sessions, business workflows, and side effects. | Combine controlled interaction with manual review. |
| Merging routes with the same path | Methods, hosts, versions, or tenants may differ. | Normalize by host, method, version, and semantics. |
| Ignoring administrative endpoints | May expose configuration, data, or high privileges. | Review admin, debug, health, metrics, and support endpoints. |
| Storing tokens in the inventory | The inventory becomes a credential leak vector. | Store only auth types and field names; redact secret values. |
| Calling every operation in the spec | May create transactions or delete data. | Classify side effects and call only permitted operations. |
| Deleting endpoints with zero traffic | Rarely used endpoints may still support critical workflows. | Verify owner, history, and dependencies before decommissioning. |

## 19. Application enumeration checklist

- [ ] Scope, owner, environment, and out-of-scope items are confirmed.
- [ ] Hosts, domains, virtual hosts, redirects, and gateways are mapped.
- [ ] Pages, routes, functions, and workflows are documented.
- [ ] API base paths, versions, methods, operations, and schemas are normalized.
- [ ] Inputs are classified by path, query, header, cookie, body, file, and message.
- [ ] Authentication, sessions, roles, tenants, and authorization are described.
- [ ] Admin, debug, health, metrics, export, and legacy endpoints are reviewed.
- [ ] Upload, download, webhook, callback, WebSocket, and GraphQL flows are examined where applicable.
- [ ] JavaScript, API specs, DNS, certificates, and telemetry are used as cross-reference sources.
- [ ] Dependencies, data flows, and trust boundaries are recorded.
- [ ] Endpoints have owners, lifecycle status, evidence, timestamps, and confidence levels.
- [ ] Tokens, cookies, and sensitive data are removed or redacted in evidence.
- [ ] Active requests comply with scope, rate limits, and stop criteria.
- [ ] New, unknown, and deprecated endpoints have a verification process with owners.

## 20. Self-check

**Scenario 1:** The OpenAPI spec lists only 20 endpoints, but the browser proxy captures 27 routes/APIs during the test flow. Can you conclude the remaining 7 endpoints are unauthorized?

**Suggested answer:** No. They may be internal endpoints, frontend routes, older versions, or valid integrations. Record the discovery source and verify owner, method, environment, and purpose; then update the spec or classify exceptions.

**Scenario 2:** A JavaScript bundle contains a URL pointing to a vendor host. Can you send enumeration requests to that host?

**Suggested answer:** Not if the host has not been confirmed in scope. Record the dependency and escalate to the owner to verify testing authorization with the vendor. Interact only when proper authorization exists.

**Scenario 3:** An admin endpoint has had no traffic for 90 days. Can it be deleted immediately?

**Suggested answer:** Not yet. Verify owner, history, rare workflows, dependencies, environment, and decommissioning plans. Zero traffic in logs over one observation window does not prove the endpoint is no longer needed.

**Applied exercise:** Select a staging application managed by your organization. Using a test account, map hosts, pages, routes, APIs, methods, inputs, roles, and workflows. Cross-reference browser traffic with the API spec and client-side assets. Record at least 15 endpoints or operations, noting discovery source, owner, data classification, dependency, status, and confidence. Choose three endpoints to design safe authorization tests using synthetic data; specify scope, request limits, and stop criteria.

## Conclusion

Application enumeration builds a verifiable map of what an application exposes, accepts, and performs. Combine legitimate usage flows, API specifications, client assets, DNS, configurations, and telemetry; record host, route, method, input, identity, owner, and dependencies. An inventory with timestamps, evidence, and verification statuses helps uncover missed endpoints, administrative functions, legacy APIs, and undocumented trust boundaries. Enumeration must always stay within scope, minimize collected data, and become part of the application change-tracking workflow.
