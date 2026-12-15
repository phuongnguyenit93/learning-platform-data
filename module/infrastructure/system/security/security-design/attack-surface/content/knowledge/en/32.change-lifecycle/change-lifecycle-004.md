# New endpoint review: assessing security before bringing a new endpoint into operation

New endpoint review is the process of evaluating a new or significantly modified API/service access point before the endpoint is released. An endpoint can be a REST route, GraphQL field, gRPC method, webhook receiver, WebSocket channel, file upload/download, admin interface, event consumer, or cloud function trigger. Each endpoint adds a way for clients, users, workloads, or external systems to interact with the application, which can expand the attack surface and create new requirements for identity, authorization, input validation, data handling, logging, and lifecycle.

An endpoint may be protected at the API gateway yet still lack authorization in the service; it may require login yet allow users to access another tenant's objects; it may display only a few fields in the UI while the API response contains the entire entity; or it may work properly in tests yet become public via ingress after deployment. The review must trace the entire path from where the endpoint is declared to where requests are processed and data is returned.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, endpoints must be reviewed by owner, purpose, exposure, protocol, method, authentication, authorization, input/output schema, data classification, dependencies, abuse controls, and evidence. The goal is for a new endpoint to have a clear business purpose, be open only to appropriate callers, process only necessary data, enforce resource limits, be observable, and have a versioning/deprecation plan.

## 1. What is an endpoint and why review it?

An endpoint is a communication point that a client or another system can call to request data, perform an action, or send an event. An endpoint is not just a URL. It includes protocol, method, route, message type, identity, schema, permissions, and processing behavior.

Examples:

- REST: GET /v1/orders/{id}, POST /v1/orders.
- GraphQL: field query.customer, mutation.updateProfile.
- gRPC: OrderService.GetOrder or BillingService.CreateCharge.
- Webhook: endpoint receiving events from a payment provider.
- WebSocket: channel receiving commands or streaming data.
- File API: uploading documents or downloading reports.
- Admin API: changing feature flags, roles, or configurations.
- Event consumer: subscription receiving messages from a broker.
- Cloud function: triggered via HTTP, queue, or storage event.

An endpoint review must determine what the new endpoint changes:

- Does it add new callers or trust boundaries?
- Does it add accessed or transmitted data?
- Does it add new permissions or side effects?
- Does it change public/private exposure?
- Can it create unbounded load, cost, or side effects?
- Can old routes or old policies be bypassed?
- Does it affect tenants, audits, retention, or compliance?

## 2. Scope of an endpoint review

An endpoint must be reviewed across multiple layers:

1. **Contract:** method, path, schema, status codes, and behavior.
2. **Exposure:** public, private, internal, partner, or management.
3. **Authentication:** how does the caller prove its identity?
4. **Authorization:** what is the caller permitted to do on specific resources?
5. **Input handling:** how is input parsed, validated, and normalized?
6. **Output/data handling:** which fields are returned, stored, logged, or forwarded?
7. **Business logic:** state transitions, approvals, idempotency, and side effects.
8. **Abuse resistance:** rate limits, quotas, pagination, timeouts, and resource limits.
9. **Dependencies:** services, databases, queues, file stores, and third parties.
10. **Operations:** auditing, metrics, alerts, versioning, rollback, and deprecation.

Do not review only the API specification. Reconcile the specification with code, security middleware, gateway/ingress, and runtime configuration.

## 3. Endpoint types and security characteristics

| Endpoint type | Risks to review |
|---|---|
| Public read API | Enumeration, excessive data exposure, scraping, caching |
| Authenticated user API | BOLA/IDOR, field authorization, tenant isolation |
| Admin/management API | Privilege escalation, destructive actions, auditing |
| Webhook receiver | Signature validation, replay, source identity, idempotency |
| GraphQL | Field authorization, query complexity, alias/batch abuse |
| gRPC | Service identity, method authorization, message size |
| WebSocket | Handshake auth, origin, message authorization, long-lived session |
| File upload | Content validation, storage isolation, malware scanning |
| File download | Object authorization, signed URL expiry, content disclosure |
| Event consumer | Producer trust, schema, replay, poison messages |
| Internal service API | Workload identity, direct routes, confused deputy |
| Cloud function trigger | Trigger policy, execution role, event source trust |

An internal endpoint can still be called by a compromised workload. Do not use the "internal" label to skip authentication, authorization, or input validation.

## 4. Endpoint inventory and ownership

Before reviewing, record the endpoint in the inventory.

| Field | Content |
|---|---|
| Endpoint ID | Unique identifier |
| Service/API | Service or API name |
| Method/protocol | HTTP method, GraphQL operation, gRPC method, or event type |
| Path/route | URL/path or channel |
| Owner | Team and technical owner |
| Business purpose | Use case and consumers |
| Exposure | Public, private, internal, partner, admin |
| Environment | Development, staging, production |
| Authentication | Session, OAuth/OIDC, mTLS, workload identity, or signature |
| Authorization | Role, scope, object, field, tenant, and business rules |
| Input schema | Fields, types, sizes, enums, and validation |
| Output schema | Returned fields and data classification |
| Side effects | Database write, queue, email, payment, file, or config |
| Dependencies | Downstream services, data stores, and third parties |
| Abuse controls | Rate, quota, timeout, pagination, and concurrency |
| Audit/monitoring | Events, metrics, request ID, and alerts |
| Lifecycle | Version, rollout, deprecation, and removal |
| Evidence | API spec, code, tests, policy, and runtime route |

Endpoints without an owner or business purpose must be clarified before opening exposure.

## 5. Detecting new endpoints and route changes

Endpoints can be created in many places:

- Controllers/routers in source code.
- GraphQL schemas and resolvers.
- gRPC service definitions and server registrations.
- API gateway routes or reverse proxy configs.
- Ingress/Gateway API and service mesh.
- Webhook configurations in third-party consoles.
- Cloud function triggers or event subscriptions.
- Plugins, modules, or frameworks that auto-register routes.
- Admin/debug endpoints from dependencies.

### 5.1. Diff-based review

Compare before and after versions:

- New routes or new methods.
- Existing routes changing exposure or authentication.
- Fields added to requests/responses.
- Added resolvers or nested relationships.
- Changes to middleware/filter chains.
- Added dependencies or downstream calls.
- Changes to ports, ingress, gateways, or DNS.
- Changes to roles/scopes or service accounts.

Do not look only for new files. A one-line change in route config or a security matcher can make an existing endpoint public.

### 5.2. Route shadowing and normalization

Review cases of:

- Duplicate or near-duplicate routes.
- Method overrides or fallback routes.
- Path normalization differences between proxy and application.
- Case sensitivity and trailing slashes.
- Encoded path separators or double decoding.
- Wildcard routes accidentally covering admin paths.
- API version prefixes or rewrite rules.

Gateways and backends must interpret paths/methods consistently. A policy protecting /admin/* may be insufficient if a proxy rewrites or a router normalizes paths differently.

## 6. Exposure and network paths

Determine where the endpoint is published:

- Internet/public load balancer.
- Private load balancer or private endpoint.
- API gateway/reverse proxy.
- Kubernetes Ingress/Gateway/Service.
- Service mesh internal route.
- VPN/bastion/admin network.
- Direct backend/host port.
- Third-party callback route.

Check:

- Is there a direct access path bypassing the gateway?
- Is there IPv4 and IPv6 exposure?
- Are there DNS aliases or alternate hostnames?
- Is a staging/dev route mistakenly pointed to production?
- Are management or debug ports published?
- Do firewalls/security groups restrict source and destination?
- Is TLS/mTLS enforced on every required hop?

A private network does not replace authentication. A public endpoint is not inherently insecure if designed properly, but it requires a matching threat model and controls.

## 7. Authentication: verifying the caller

The endpoint must define the caller type:

- Anonymous/public user.
- Authenticated end user.
- Partner/client application.
- Internal service/workload.
- Operator/admin.
- Webhook provider or event producer.

Choose mechanisms by caller:

- Session cookie for browser/BFF.
- OAuth/OIDC access token for APIs.
- mTLS or workload identity for service-to-service.
- Signature verification for webhooks.
- Short-lived signed URL for file access when appropriate.
- Strong authentication/MFA for management actions.

Verify issuer, audience, expiry, signature, token type, scope, client identity, and authentication context per protocol. Do not accept an ID token as an access token. Do not trust client-sent identity headers unless verified by a trusted proxy that strips forged headers.

### 7.1. Anonymous endpoints

If an endpoint allows anonymous access:

- Document the business justification.
- Limit to public data.
- Do not return internal information or objects that can infer identities.
- Apply rate limiting and abuse detection.
- Inspect cache/CDN and CORS behavior.
- Do not allow anonymous callers to trigger sensitive side effects.

### 7.2. Service identity

Service endpoints need separate identities per workload. Do not use shared API keys or a single admin credential across multiple services. Restrict audience, scope, lifetime, and network paths.

## 8. Authorization by function, object, field, and tenant

Authentication only verifies the caller. Authorization determines which actions the caller is permitted to perform on which resources.

Check:

- Function/endpoint permission.
- Object/record ownership.
- Field/property read/write permission.
- Tenant/organization boundary.
- Relationships, assignments, and purpose.
- Workflow state and separation of duties.
- Downstream authorization when a service calls another service.

For example, a user allowed to call GET /orders/{id} does not mean the user can view every order. The server must check that the order belongs to a valid user/tenant. Responses must return only fields the user is authorized to view.

### 8.1. Read and write

Do not infer write permissions from read permissions. POST, PUT, PATCH, and DELETE require separate policies. Use input DTO allowlists; do not directly bind request bodies to entities containing role, tenant, owner, status, or approval fields.

### 8.2. Nested resources

If an endpoint returns nested customer, payment, attachment, or admin metadata, check child objects and fields separately. Access to a parent does not automatically grant access to every child object.

## 9. Input validation and schema

All input from clients, partners, or message producers must be treated as untrusted.

Review:

- Required/optional fields.
- Type, format, range, and length.
- Enum/allowlist.
- Unknown field behavior.
- Nested object depth and collection size.
- Unicode, normalization, and canonicalization.
- Numeric overflow, precision, and date/time zones.
- File size, content type, and file signature.
- Path, URL, hostname, and redirect target.
- Request body size and parser limits.

Validation must be performed server-side. Client-side validation only aids user experience and is not a security boundary.

### 9.1. Injection and unsafe interpretation

Check whether the endpoint uses input to construct:

- SQL/NoSQL queries.
- Shell/process arguments.
- Templates/expressions.
- LDAP/filter queries.
- File paths or archive extractions.
- URLs/network requests.
- HTML/JavaScript output.
- Deserialization or dynamic class loading.

Use parameterized queries, safe APIs, allowlists, and context-appropriate output encoding. Never construct queries or commands by concatenating input strings.

### 9.2. SSRF and callback URLs

Endpoints accepting URLs, webhook destinations, import sources, or image URLs must enforce:

- Scheme and hostname allowlists.
- DNS resolution and IP range checks.
- Redirect handling.
- Private/link-local/metadata address blocking.
- Egress policies.
- Timeouts, response size, and content type limits.
- Rebinding and DNS changes during the request.

Do not allow an endpoint to fetch arbitrary URLs from callers if the use case does not require it.

## 10. Output, data minimization, and response handling

Endpoints should return only data required for the use case:

- Use response DTO/projection allowlists.
- Apply field-level authorization.
- Mask/omit/tokenize sensitive fields.
- Do not return stack traces, internal hostnames, or debug details.
- Limit error detail and distinguish internal/public errors.
- Check pagination, sorting, filtering, and aggregation.
- Set Cache-Control appropriately for personal data.
- Do not place private responses in shared caches.

Review error responses, headers, redirects, metadata, file names, and content dispositions as well.

## 11. Abuse resistance: rate, quota, and resource limits

Endpoints can be abused even when authentication and authorization are correct.

Controls:

- Rate limits by principal, client, tenant, and IP as appropriate.
- Quotas by business operation.
- Request/body size limits.
- Pagination and maximum page sizes.
- Query complexity/depth for GraphQL.
- Timeouts and concurrency limits.
- Upload/download size and bandwidth limits.
- Throttling for expensive operations.
- Idempotency keys for operations creating side effects.
- Circuit breakers and bounded retries.

Do not rely solely on IP rate limits because multiple users may share NAT or attackers may distribute sources. For sensitive endpoints, prefer identity-aware quotas.

## 12. CSRF, CORS, and browser behavior

If an endpoint uses cookies/sessions:

- Protect state-changing requests with CSRF tokens or appropriate mechanisms.
- Cookies have Secure, HttpOnly, and appropriate SameSite attributes.
- Do not use GET for state-changing operations.
- Verify Origin/Referer where appropriate.

CORS controls whether a browser allows JavaScript to read responses from another origin; CORS is not authentication or authorization and does not prevent all forms of CSRF.

If an endpoint serves browsers:

- Allowlist specific origins.
- Do not reflect arbitrary Origins when sending credentials.
- Restrict methods/headers.
- Do not enable wildcard credentials.
- Check preflight and caching behavior.

## 13. Webhooks, callbacks, and event endpoints

Webhook receivers must verify the sender and prevent replay:

- Signature/HMAC or asymmetric signature per provider contract.
- Key rotation and secret storage.
- Timestamp tolerance and replay protection.
- Event ID/idempotency.
- Schema validation and versioning.
- Payload size limits.
- Source identity/network controls if supported by the provider.
- Retry and duplicate delivery behavior.
- Do not trust user/tenant fields merely because they are in a signed payload; still verify business mappings.

Callback endpoints need state/nonce or correlation tokens per protocol. Do not accept arbitrary redirect or callback URLs.

## 14. File upload and download endpoints

### 14.1. Upload

- Limit size, file count, and concurrent requests.
- Check extension, MIME, and file signature.
- Do not trust client-supplied filenames or paths.
- Store outside the web root or in separate object storage.
- Scan for malware and handle untrusted files safely.
- Limit archive expansion and decompression bombs.
- Do not immediately execute or render uploaded files.
- Check object and tenant permissions before storing.

### 14.2. Download

- Check permissions per object/file.
- Signed URLs have short expiry and specific scope.
- Do not use predictable paths as authorization.
- Check Content-Disposition and content type.
- Do not cache sensitive files in CDNs/shared caches.
- Audit downloads and bulk exports.

## 15. GraphQL, gRPC, and WebSocket

### 15.1. GraphQL

- Authorization at field resolvers, including nested fields.
- Limit depth, complexity, aliases, and batch size.
- Inspect fragments and subscriptions.
- Do not rely on schema introspection to protect fields.
- Enforce tenant/object policies in resolvers/data access.

### 15.2. gRPC

- Verify service identity and mTLS when appropriate.
- Authorization by method and resource.
- Limit message size, deadline, and concurrency.
- Check whether reflection services are exposed.
- Validate protobuf semantic constraints and nested collections.
- Do not trust client-declared metadata/headers as identity.

### 15.3. WebSocket

- Authentication at handshake and refresh/re-auth per session lifecycle.
- Check Origin.
- Authorization for each message/action, not just when opening the socket.
- Limit frame size, message rate, and connection count.
- Handle session revocation and user disabling on open connections.
- Do not broadcast data to incorrect tenants/channels.

## 16. Business logic and side effects

Endpoints must clearly describe state transitions:

- Create, modify, cancel, approve, refund, transfer, or publish.
- Idempotency and duplicate requests.
- Optimistic locking/versioning.
- Transaction boundaries and partial failures.
- Separation of duties.
- Approvals and step-up authentication.
- Replay and time-of-check/time-of-use.

An endpoint returning 403 after enqueuing a job or writing partial data still causes side effects. Check authorization before side effects and ensure transactions/compensation per contract.

## 17. Downstream dependencies and confused deputy

An endpoint may use a service identity stronger than the caller's to access databases, storage, or providers. This creates a confused deputy path if the service does not preserve actor, tenant, and purpose.

Check:

- Which downstreams are called?
- What permissions does the service identity hold?
- Are tokens forwarded or exchanged?
- Are audiences and scopes restricted?
- Is the original user/actor preserved in audits?
- Can a direct backend call bypass the gateway?
- Can input control the target resource or URL?
- Do timeouts/retries cause duplicate side effects?

Grant service identities only necessary permissions and verify authorization where resources are accessed.

## 18. Logging, auditing, and monitoring

New endpoints must log metadata sufficient for investigation:

- Endpoint ID, method/operation, and version.
- Principal, client/workload, and tenant.
- Resource reference and action.
- Allow/deny, policy version, and safe reason code.
- Request ID, trace ID, timestamp, and source.
- Latency, response status, payload size, and quota.
- Downstream service and side effect reference.

Do not log Authorization headers, cookies, tokens, secrets, passwords, full PII, or raw payloads. Use redaction and structured logging.

Create alerts for:

- Abnormal spikes in 401/403 responses.
- Enumeration or repeated access denied events.
- Abnormal request rates/sizes.
- Large exports/downloads.
- Admin endpoints called from new sources.
- Route/exposure changes outside change windows.
- Sudden spikes in validation errors or schema probing.

## 19. API versioning, rollout, and deprecation

New endpoints need a clear lifecycle:

- API version and compatibility policy.
- Feature flag or staged rollout when appropriate.
- Canary/limited audience.
- Rollback path.
- Consumer inventory.
- Deprecation notice and sunset date.
- Monitoring adoption and error rates.
- Removal plan for old routes, permissions, and credentials.

When changing routes or schemas, review legacy consumers, un-upgraded mobile clients, partner integrations, and background jobs.

## 20. Pre-release endpoint testing

The test plan should include:

- Positive/negative authentication.
- Authorization by role, object, field, and tenant.
- Input schema, boundary values, and malformed input.
- Rate, quota, timeout, pagination, and resource exhaustion.
- CSRF/CORS if browser cookies are used.
- SSRF/redirects if the endpoint accepts URLs.
- Webhook signature/replay if it is a callback.
- File validation if upload/download exists.
- Downstream identity, audience, and side effects.
- Logging redaction and auditing.
- Cache behavior and error responses.
- Direct backend bypass and network exposure.

Use test identities, tenants, and synthetic data. Do not test privilege escalation or download real customer data in production without an approved scope.

## 21. Practical example: new report export endpoint

A team adds POST /v2/reports/export for users to download order reports. The endpoint accepts a date range, tenant ID, and field list; the backend creates an async job, stores the file in object storage, and returns a download URL.

### 21.1. Risks to review

- Caller might submit another tenant ID.
- Field list might request email, phone, or internal notes.
- Overly broad date range might create resource-intensive jobs.
- Job runs with a service identity that has read access across multiple tenants.
- Event queue might contain the entire filter/payload.
- Download URL might be long-lived or not bound to the user/tenant.
- File might be cached or retained after permissions are revoked.

### 21.2. Control design

1. Derive tenant from authenticated context and check membership.
2. Allowlist fields by role and purpose.
3. Limit date range, record count, and concurrent exports.
4. Worker uses a separate identity querying within tenant scope.
5. Queue messages contain only job references and verified context.
6. Files are stored privately, encrypted, and governed by retention.
7. Download URLs are short-lived, scoped to the exact file and principal.
8. Audit job creator, downloader, field groups, and record count.
9. Revalidate permissions when the job executes if policies may change.
10. Delete files and revoke URLs per retention/incident policy.

## 22. Endpoint review record

| Field | Content |
|---|---|
| Review ID | Review identifier |
| Endpoint ID | Service, method, path, or operation |
| Owner | Responsible team |
| Purpose/consumer | Use case and callers |
| Exposure | Public/private/internal/partner/admin |
| Identity | Authentication mechanism and principal |
| Authorization | Function/object/field/tenant/workflow |
| Input/output | Schema, classification, and validation |
| Dependencies | Downstreams, databases, queues, third parties |
| Abuse controls | Rate, quota, timeout, size, idempotency |
| Data handling | Cache, log, retention, export, and deletion |
| Evidence | Spec, code, policy, test, and deployment config |
| Findings | Risk, severity, owner, and due date |
| Decision | Approve, approve with conditions, reject |
| Lifecycle | Version, rollout, rollback, and deprecation |

## 23. New endpoint review process

1. **Receive request:** purpose, owner, consumer, and business action.
2. **Read contract:** method, path, protocol, schema, and response.
3. **Verify exposure:** gateway, ingress, load balancer, direct routes, and environment.
4. **Review identity:** caller type, authentication, token/certificate, and audience.
5. **Review authorization:** function, object, field, tenant, and workflow.
6. **Review input/output:** schema, validation, data minimization, and error handling.
7. **Review abuse:** rate, quota, size, timeout, pagination, and idempotency.
8. **Review dependencies:** downstream identity, network, secrets, queues, and third parties.
9. **Review operations:** logging, alerts, metrics, versioning, rollback, and deprecation.
10. **Run test matrix:** positive/negative and abuse cases within scope.
11. **Record decision:** findings, conditions, owners, and evidence.
12. **Verify post-deploy:** runtime route, exposure, audit, and actual behavior.

## 24. Testing checklist

| Case | Expected outcome |
|---|---|
| Endpoint has owner and purpose | Record and consumers exist |
| Public route | Has business need and appropriate policy |
| Anonymous caller | Accesses only public data and approved functions |
| Token with wrong issuer/audience/expiry | Rejected |
| User accessing another tenant's object | Rejected |
| Disallowed field in request | Rejected or handled per clear contract |
| Response DTO | Does not expose fields outside allowlist |
| Nested object | Authorization checked separately |
| Malformed/oversized input | Rejected in a controlled manner |
| Query/URL input | Creates no injection or SSRF path |
| Cookie-authenticated mutation | CSRF protection works |
| CORS | Only approved origins |
| Webhook | Signature, timestamp, and replay checked |
| File upload/download | Size, content, object access, and retention controlled |
| Rate/complexity | Has quotas and resource limits |
| Downstream call | Workload identity, audience, and scope are accurate |
| Direct backend route | Does not bypass gateway policies |
| Logs/traces | Contain no tokens or secrets |
| Cache | Does not share private responses to wrong principals |
| Rollback/deprecation | Has owner, version, and plan |

## 25. Common mistakes

- **Reviewing only OpenAPI/GraphQL schemas:** misses gateways, middleware, and runtime routes.
- **Requiring only login:** fails to check object, field, and tenant.
- **Trusting client-side validation:** requests can be tampered with.
- **Serializing entities directly:** new fields can automatically leak.
- **Forwarding tokens to every downstream:** wrong audience and privilege coupling.
- **Treating internal endpoints as trusted:** internal workloads can still be compromised.
- **Using CORS instead of authorization:** CORS does not verify resource permissions.
- **Not checking side effects:** request is denied yet job/write already occurred.
- **Ignoring WebSocket/message consumers:** authorization checked only at handshake or subscribe time.
- **Not limiting expensive operations:** valid endpoints can still cause resource exhaustion.
- **Not reviewing cache and exports:** data leaves outside the main response path.
- **Not checking route bypasses:** backend can be called directly.
- **No owner/lifecycle:** old endpoints remain after consumers disappear.

## 26. Self-check

1. What components does an endpoint include beyond a URL?
2. Why does a new endpoint increase the attack surface?
3. How should exposure and direct backend routes be reviewed?
4. How do authentication and authorization differ?
5. Why must object, field, and tenant checks be enforced?
6. How should input schemas validate type, size, normalization, and unknown fields?
7. What different problems do CORS and CSRF address?
8. How do webhooks require signature verification, replay protection, and idempotency?
9. What specific review points apply to GraphQL, gRPC, and WebSockets?
10. How can confused deputy risks be detected in downstream calls?
11. How must export endpoints protect queues, files, and download URLs?
12. What must be verified after deploy beyond passing code tests?

Being able to answer these questions equips you to review an endpoint from contract to runtime, identify callers and trust boundaries, verify resource/field/tenant authorization, limit input and abuse, protect downstreams and data, and plan monitoring and deprecation. A new endpoint should enter operation only with a clear owner, purpose, policy, evidence, and lifecycle.
