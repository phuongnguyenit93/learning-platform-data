# HTTP method

A web endpoint is not defined by its URL alone. The same path can support multiple actions depending on the HTTP method sent by the client. For example, GET may read an order, POST may create a new order, PATCH may update partial information, and DELETE may request deletion of a resource. Therefore, when inventorying the web attack surface, record the combination of method, path, host, API version, identity, and corresponding permissions.

An **HTTP method** describes the client's intended action against the resource identified by the request target. The list of supported methods defines what actions an endpoint can perform and affects how browsers, proxies, caches, gateways, and applications process requests. A misconfigured, overly exposed, or inconsistently authorized method can introduce new entry points and attack paths.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, reviewing HTTP methods is part of endpoint inventorying and web attack surface assessment. The goal is to know which actions each route supports, how those actions require authentication and authorization, whether intermediary layers handle them consistently, and which methods must be disabled or restricted.

## 1. What is an HTTP method?

An HTTP method is a token in the request line or corresponding pseudo-header of the HTTP protocol that expresses the action a client wants to perform on a resource. In HTTP/1.1, a request typically looks like:

~~~~http
GET /api/v1/orders/123 HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~~

In this example, GET is the method, and `/api/v1/orders/123` is the request target. The server routes the request by method and target, then applies authentication, authorization, business logic, and returns a response.

The method is part of an endpoint's behavioral identity. Two requests to the same path using different methods can perform completely different operations and require different permissions. Consequently, an inventory listing only URLs without recording methods misses a critical portion of the attack surface.

### Key semantic properties

HTTP defines several semantic properties for methods:

- **Safe:** a method defined as read-only or not requesting a business-state change on the server. Side effects such as logging or updating access counters may still occur.
- **Idempotent:** sending the same request multiple times has the same intended effect on server state as sending it once. Individual call responses do not necessarily have to be identical.
- **Cacheable:** responses can be cached according to HTTP semantics and applicable cache directives. This does not mean every response for that method is cached.

Safe and idempotent are protocol semantics, not proof that an endpoint is implemented securely. A poorly written GET endpoint can still mutate data; an idempotent PUT endpoint can still allow overwriting resources if authorization is missing.

## 2. Common methods and security significance

| Method | Common purpose | Safe | Idempotent | Review points |
|---|---|---:|---:|---|
| GET | Retrieve a resource representation or data | Yes | Yes | Perform no business mutations; verify read permissions and returned data |
| HEAD | Same as GET but returns only response metadata, with no response body | Yes | Yes | Headers may leak size, status, cache, or metadata |
| POST | Submit data for processing, create a resource, or trigger an action | No | Not guaranteed | Authentication, authorization, duplicate protection, CSRF, validation, and rate limits |
| PUT | Create or replace resource state at the target URI | No | Yes | Write/overwrite permissions, object scope, validation, and concurrent updates |
| PATCH | Apply partial modifications to a resource | No | Not guaranteed | Field-level permissions, patch type, validation, and impact of repeated requests |
| DELETE | Request deletion of the identified resource | No | Yes | Delete permissions, business confirmation, dependency handling, and recovery |
| OPTIONS | Query supported communication options | Yes | Yes | Allow header responses, CORS preflight, and leaked configuration details |
| TRACE | Echo back the request for path diagnostics | Yes per HTTP semantics | Yes | Can leak headers or authentication info; usually should be disabled if unneeded |
| CONNECT | Request establishing a tunnel to a destination via a proxy | No | No | Can open a tunnel; enable only on proxies and for permitted destinations |

Some applications also use extended methods or methods defined by other protocols. WebDAV includes methods such as PROPFIND, PROPPATCH, MKCOL, COPY, MOVE, LOCK, and UNLOCK. If a service does not require WebDAV, these methods must not remain enabled unexpectedly. If needed, permissions and resource scopes must be controlled accordingly.

### GET and HEAD

GET is used to read a resource's representation. By HTTP semantics, GET is safe and idempotent. Systems should not use GET to perform operations such as deleting accounts, approving transactions, or changing configurations. If mutations are triggered via GET, browsers, crawlers, prefetchers, or caches may invoke the URL unintendedly on the user's behalf.

HEAD is similar to GET except the response carries no body. It is useful for checking metadata such as status, content type, content length, or cache headers. HEAD also requires proper authorization controls; it must not disclose metadata for resources the caller is unauthorized to know about.

### POST

POST is typically used to submit data for resource processing, create objects, or trigger actions. POST is not guaranteed idempotent under general semantics. Clients may retry requests after timeouts and accidentally create duplicate transactions if the application lacks deduplication controls.

For critical actions such as payments, refunds, order creation, or sending invitations, determine how retries are handled, such as idempotency keys, unique transaction IDs, or pre-execution state checks.

### PUT and PATCH

PUT typically replaces the state of a resource at the target URI or creates it there if the design permits. Repeating an identical PUT request has the same intended effect, yet write permissions and replacement scope still require control.

PATCH applies partial changes. Idempotency semantics of PATCH depend on the patch type and implementation; do not assume every PATCH is safe to retry. Inspect every modifiable field, per-field permissions, and the ability to update sensitive attributes such as role, owner, payment status, or access rights.

### DELETE

DELETE requests removal of the relationship or resource at the target URI. The method is defined as idempotent, although responses may differ between the first and subsequent calls. Repeating the request must not cause additional unintended side effects.

Reviewing DELETE requires checking deletion permissions, owner or tenant verification, effects on dependent resources, data retention policies, and recoverability. Never rely on a UI permission check in place of server-side checks.

### OPTIONS, TRACE, and CONNECT

OPTIONS lets clients query communication options supported by a resource or server. The response may include an Allow header. OPTIONS is also used by browsers in CORS preflight requests to ask whether the server accepts a cross-origin request with the intended method and headers.

TRACE is a diagnostic method that can echo back request details. Without a clear operational need, disable TRACE to reduce the risk of exposing headers or sensitive information.

CONNECT is used to establish a tunnel through a proxy, typically for TLS connections to a destination. Only proxies with that role should support CONNECT, with policies restricting destination, port, and identity. A typical web application should never accidentally handle CONNECT as a public feature.

## 3. Why methods are part of the attack surface

Each method can change the capabilities an endpoint exposes:

- A route intended only for reading data may inadvertently permit PUT or DELETE.
- An administrative method may be enabled upstream even when the gateway publishes only GET.
- A PATCH method may allow modifying sensitive fields hidden from the UI.
- A GET endpoint may mutate state, creating CSRF risk or unintended crawler activation.
- An extended method may be enabled by a module or framework while absent from the inventory.
- Proxies, WAFs, gateways, and backends may interpret methods differently, creating control or routing gaps.

Reviewing methods identifies the actual operational surface rather than just paths. This is essential for scoping tests, assessing permissions, designing WAF policies, and verifying post-release changes.

## 4. Building an HTTP method inventory

For each endpoint, record supported methods at each layer and their status. Suggested fields:

| Field | Content |
|---|---|
| Endpoint ID | Endpoint identifier |
| Host and path | Hostname, base path, route, and API version |
| Method | GET, POST, PUT, PATCH, DELETE, OPTIONS, or extended method |
| Function | Business action or protocol purpose |
| Status | Enabled, disabled, blocked, unsupported, or unknown |
| Exposure | Internet-facing, partner-facing, internal, or management |
| Authentication | Anonymous, session, token, mutual TLS, or other mechanism |
| Authorization | Roles, tenants, objects, and modifiable fields |
| Data | Request body, response data, and data classification |
| Idempotency | Retry handling and deduplication keys if applicable |
| CSRF/CORS | CSRF defenses and applicable cross-origin policy |
| Processing layers | CDN, WAF, API gateway, reverse proxy, application server, and upstream |
| Evidence | OpenAPI, route configs, logs, test results, and verification timestamp |
| Owner | Technical team and business owner |

Distinguish between:

- **Declared methods:** methods declared in API specifications, framework routes, or design docs.
- **Allowed methods at edge:** methods permitted by the CDN, WAF, gateway, or reverse proxy.
- **Accepted methods at application:** methods actually processed by the application and upstream.
- **Observed methods:** methods appearing in logs or telemetry over a given timeframe.

These lists can diverge. A method absent from logs is not necessarily unsupported; a method blocked by the gateway may still be accepted upstream if a direct access path exists.

### Example inventory

| Endpoint | Method | Action | Permissions to verify |
|---|---|---|---|
| /api/v1/orders | GET | List user orders | Read only orders belonging to current tenant and account |
| /api/v1/orders | POST | Create order | Create order in current tenant; duplicate request protection |
| /api/v1/orders/{id} | GET | View order details | Verify object access permission |
| /api/v1/orders/{id} | PATCH | Partial update | Allow only business-approved fields |
| /api/v1/orders/{id} | DELETE | Cancel or delete order per policy | Cancellation rights, order status, and audit log |
| /api/v1/admin/users | POST | Create admin user | Privileged role, approval, and action logging |

This is an illustrative example. Actual methods and permissions must come from the system's verified design, configurations, and observed behavior.

## 5. Authentication and authorization per method

Do not apply a blanket "authenticated endpoint" conclusion to an entire path when each method has different functionality and permissions. GET may let logged-in users read their own data, whereas DELETE may require higher privileges or specific state conditions.

For each method-and-route combination, verify:

1. Is anonymous access permitted? If so, how are data and actions bounded?
2. Is identity authenticated at the gateway, the application, or both?
3. How are permissions checked by role, tenant, object, and operation?
4. Are server-side permission checks enforced on every request, even when the UI does not show the corresponding button?
5. Are any properties editable via PATCH or PUT only by specific roles?
6. Does DELETE require state confirmation, approval, or dependency checks?
7. Does OPTIONS reveal sensitive information or functionality lists that should not be public?
8. Are administrative methods restricted by network source or stronger identity controls?

Permission checks must happen server-side. Hiding a Delete button in the UI does not stop users from sending a DELETE request directly. Similarly, an API specification or internal documentation is not a permission enforcement mechanism.

### Object- and field-level authorization

For multi-tenant APIs, verify object access permissions on every method. A user may be allowed to GET their own order but not GET another tenant's order; they may be allowed to PATCH a shipping address but not PATCH a refund amount or payment status.

A permission matrix helps reveal gaps:

| Role | GET | POST | PUT/PATCH | DELETE |
|---|---|---|---|---|
| User | Read owned resources | Create resources within own scope | Edit permitted fields | Cancel if business rules allow |
| Support staff | Read data per duty | Create support requests | Edit assigned fields | Do not delete business data unless granted |
| Business admin | Read within managed scope | Create per function | Edit per policy | Delete or cancel per approval |
| Service identity | Read only required resources | Create assigned events or resources | Edit only required attributes | Do not grant delete rights unless needed |

This matrix is a starting point for defining required permissions. Concrete permissions must reflect business logic, data, and the system's authorization model.

## 6. Method confusion across gateway, proxy, and backend

A request typically traverses multiple layers before reaching the application. Each layer may apply allowlists, route matching, authentication, or request transformations. If layers disagree, an attacker may find ways to have a method blocked at an outer layer yet accepted at an inner layer.

Scenarios to inspect:

- The gateway permits only GET and POST, yet the backend still accepts PUT, PATCH, or DELETE.
- The WAF inspects methods under rules differing from the routing framework.
- The proxy and application normalize methods or request targets differently.
- Method override via headers or query parameters causes the application to execute a different action than the method seen by the gateway.
- Wildcard or fallback route configurations inadvertently route unexpected methods to handlers.
- An older API version still accepts a method disabled in newer versions.

### Method override

Some frameworks or applications support headers such as `X-HTTP-Method-Override` or similar fields to express another method when clients or proxies have limitations. This mechanism can help in specialized environments, yet it creates a discrepancy between the method on the wire and the method executed by the application.

If method override is used:

- Enable it only where genuinely required.
- Accept it only from appropriately authenticated clients or channels.
- Restrict which methods can be overridden.
- Ensure the WAF, gateway, audit logs, and backend record the same effective action.
- Verify that an override cannot turn an allowed request into an unintended administrative or delete operation.

Without a clear requirement, disable override mechanisms to reduce complexity.

### Consistent enforcement

Maintain a canonical configuration source for each route's method list. Ensure allowlists are enforced at both the gateway and backend, with automated checks to detect discrepancies. Do not rely on a WAF alone to replace in-application authorization.

## 7. OPTIONS, CORS, and CSRF

OPTIONS plays a special role in browsers because CORS preflight requests typically use OPTIONS before non-simple cross-origin requests. The browser sends the origin, intended method, and intended headers; the server returns CORS response headers indicating whether the request is permitted from that origin.

Key points:

- CORS is a mechanism browsers use to control JavaScript reading cross-origin responses; CORS is not an API authentication or authorization mechanism.
- A successful preflight response does not mean the caller is authenticated or authorized to act on the resource.
- The server must still authenticate and authorize the actual request.
- Do not reflect every Origin unconditionally, especially when credentials are permitted.
- Allow only necessary methods and headers; avoid wildcards or overly broad settings when inappropriate.
- Do not treat OPTIONS returning a method list as a vulnerability by itself; evaluate disclosed information and actual method execution capability.

CSRF can occur when browsers automatically attach credentials such as cookies in requests to a site. If a state-changing operation is implemented with GET or another safe method, crawlers, prefetching, or user-opened links can trigger it unintentionally. State-changing operations require appropriate methods and corresponding CSRF defenses, such as CSRF tokens, SameSite cookies, and Origin/Referer checks as designed.

Do not rely solely on using POST to claim CSRF protection. POST can also be submitted from another site; evaluate cookies, tokens, CORS, and request-origin checks according to the application model.

## 8. Handling unsupported methods

Response status codes help clients understand how the server treats a method:

- **405 Method Not Allowed:** the server recognizes the method, but the resource does not support it. The response should provide an Allow header listing supported methods for the resource.
- **501 Not Implemented:** the server does not support or recognize the method capability required to fulfill the request.
- **404 Not Found:** the resource is not found or the application intentionally avoids disclosing resource existence. Do not use 404 as a blanket substitute for method handling if doing so hinders operations.

Responses should be consistent between gateway and backend and avoid leaking sensitive details. Do not return 200 for unsupported methods or silently execute a different action.

With 405, the Allow header helps clients know valid methods. However, that list must reflect published policy and must never substitute for permission controls.

## 9. Controlled HTTP method review

Before testing, confirm the hostname, path, environment, testing source, schedule window, and permitted methods. Check configurations and documentation first, then send read requests within approved scope.

### Inspection sources

| Source | Information it can provide |
|---|---|
| OpenAPI or API specification | Declared methods, schemas, security schemes, and operations |
| Framework route configuration | Methods bound to handlers and middleware |
| API gateway/WAF | Allowlists, route policies, method filtering, and CORS policies |
| Reverse proxy/web server | Location configurations, verb restrictions, and upstreams |
| Application logs | Invoked methods, statuses, and identity/request IDs where available |
| WAF/security logs | Blocked requests, sources, and triggered rules |
| Approved direct testing | Endpoint response behavior at a specific observation point |

### Example read requests

For an endpoint authorized for inspection, options can be queried using OPTIONS:

~~~~bash
curl -i -X OPTIONS https://service.example.test/api/v1/orders
~~~~

The response may contain an Allow header or CORS headers. The output only shows what the endpoint advertises at the observation point; it does not prove every listed method can succeed for every identity.

HEAD can be used to inspect endpoint metadata if supported:

~~~~bash
curl -I --max-time 5 https://service.example.test/api/v1/orders
~~~~

Do not send PUT, PATCH, or DELETE to production merely to probe whether a method works. Do not send state-changing POST transactions or data-modifying requests without an approved environment, test data, accounts, and scope. For impactful methods, verify via configuration first, then test in a designated test environment.

### Assessment steps

1. Compare methods in specifications with route configurations.
2. Compare allowlists across CDN, WAF, gateway, proxy, and backend.
3. Inspect OPTIONS and 405 responses using appropriate read requests.
4. Identify enabled method overrides, custom methods, and extension modules.
5. Verify authentication and authorization per method using assigned test accounts.
6. Verify safe methods do not cause business-state mutations.
7. Verify duplicate requests and idempotency in an appropriate environment.
8. Record discrepancies, owners, evidence, and remediation actions.

## 10. Configuration errors and risk mitigation

| Situation | Risk | Mitigation |
|---|---|---|
| PUT or DELETE enabled beyond need | Unexpected resource creation or deletion | Allowlist methods per route; disable unneeded methods at gateway and backend |
| GET mutates data | Crawlers, prefetching, or CSRF can trigger actions | Move actions to appropriate methods and add CSRF protection |
| PATCH permits editing any field | Role, owner, or sensitive state can be altered | Allowlist fields and check property-level permissions |
| State-changing POST without duplicate defense | Retries may create multiple transactions or orders | Idempotency keys, unique transaction IDs, and state checks |
| Backend accepts methods unpublished by gateway | Edge controls can be bypassed via alternative access paths | Synchronize allowlists and block unneeded direct access paths |
| Uncontrolled method override | Executed action differs from logged or filtered method | Disable if unneeded; if used, restrict and log the effective method |
| Publicly enabled TRACE | May echo unnecessary request details | Disable TRACE unless there is an approved operational need |
| CONNECT enabled on non-proxy web server | Could create unintended tunnels | Disable CONNECT on non-proxy layers; restrict targets and ports on proxies |
| Overly broad CORS origins and methods | Expands browser-initiated interaction surface | Allow only required origins, methods, headers, and credentials |
| Permissions checked only on frontend | Callers can send direct requests | Enforce server-side authentication and authorization per method |

Unused methods should be disabled at both the edge and the application. Before disabling, however, verify client, integration, and operational tool dependencies to avoid breaking legitimate functionality.

## 11. Tracking changes and testing in the release pipeline

The method inventory must be updated when:

- Adding new routes or operations.
- Changing methods, schemas, or permissions of existing operations.
- Enabling WebDAV modules or administrative features.
- Changing gateways, WAFs, reverse proxies, or frameworks.
- Enabling or disabling method overrides.
- Updating CORS policies or cookie/session configurations.
- Adding API versions or retiring legacy versions.
- Changing idempotency or duplicate-request handling.

Maintain a per-route method baseline and diff it in CI/CD or API reviews. Any change opening PUT, DELETE, TRACE, or extended methods requires justification, an owner, and a permission review before deployment. If a method is removed, check dependent clients and integrations before closing it.

Automated checks can verify:

- Methods declared in specifications match deployed routes.
- Gateways and backends enforce compatible allowlists.
- Unneeded methods are rejected with appropriate responses.
- State-changing routes are not implemented using GET or HEAD.
- Privileged methods enforce appropriate authentication and authorization.
- CORS permits only required origins, methods, and headers.
- Method changes are captured in change records and the inventory.

Automated checks do not replace business-logic verification. Owners must confirm that methods permit the right actions on the right objects.

## 12. Applied example: reviewing an order management API

An e-commerce application has an orders API. The initial inventory records paths and generic descriptions without distinguishing methods. Upon review, the team identifies:

| Route and method | Intended action | Issues to verify |
|---|---|---|
| GET /api/v1/orders/{id} | Read order | Ownership and tenant checks |
| POST /api/v1/orders | Create order | Duplicate request protection and server-side price/product validation |
| PATCH /api/v1/orders/{id} | Update shipping address | Allow only valid fields and appropriate order states |
| DELETE /api/v1/orders/{id} | Cancel order per business rules | Permission, status, and refund policy checks |
| OPTIONS /api/v1/orders | Advertise communication options | Are CORS and Allow headers appropriate? |

The team reconciles OpenAPI with the gateway and backend. The gateway allows only GET and POST, yet the backend route still has a DELETE handler. The team confirms no legitimate client requires direct DELETE and updates the backend allowlist for consistency. They also discover PATCH allows modifying the `status` field even though the UI only permits editing the address. The business owner confirms `status` should only be updated by the payment workflow; the team narrows the PATCH schema and permissions.

Data-modifying tests are executed in staging using test accounts and test orders. The team confirms users cannot read another tenant's orders, PATCH cannot modify `status`, repeated POST requests do not create duplicate orders, and DELETE works only under approved cancellation conditions. The inventory is updated per method along with evidence and verification dates.

This example shows how method inventorying uncovers open backend handlers and overly broad field permissions even when URLs and high-level documentation initially appear accurate.

## 13. Self-check list

Before concluding an HTTP method review, check:

1. Does the inventory record individual methods per route and environment?
2. Have declared methods, edge-allowed methods, backend-accepted methods, and log-observed methods been distinguished?
3. Are safe, idempotent, and cacheable semantics properly understood for each method?
4. Do GET and HEAD avoid mutating business state?
5. Do PUT, PATCH, and DELETE enforce authentication, object-level authorization, and field restrictions?
6. Does POST handle duplicate requests for critical transactions?
7. Are OPTIONS, CORS, and CSRF evaluated in their proper roles?
8. Are TRACE, CONNECT, WebDAV, and extended methods disabled or restricted when unneeded?
9. Do the gateway, proxy, and backend handle methods consistently?
10. Is method override controlled or disabled when unneeded?
11. Is method testing kept within approved scope, environments, and test accounts?
12. Do method changes have owners, change records, evidence, and inventory updates?

If any item cannot be answered, record the route, method, source needing verification, and responsible owner. A useful HTTP method inventory accurately describes what actions an endpoint offers, who can perform them, and whether every system layer enforces the same policy.
