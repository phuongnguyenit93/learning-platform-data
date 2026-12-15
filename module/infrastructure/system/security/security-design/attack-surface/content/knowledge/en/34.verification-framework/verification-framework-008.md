# Request and response mapping

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Verification framework** chapter. It guides how to map requests and responses of an API or service interface to identify incoming data, processed data, returned information, and security controls requiring verification. Clear mapping uncovers unvalidated input fields, permissions inferred from client data, excessive sensitive information returned, and discrepancies between API contracts and actual behavior.

## 1. What is request and response mapping?

**Request mapping** describes how a request travels from the client through intermediate layers to the handling service: endpoint, method, path parameters, query, headers, cookies, body, identity, permissions, and how data is transformed at each step.

**Response mapping** describes the data and state the system returns: HTTP status, headers, body, data fields, error details, cache behavior, and how results pass back through gateways or clients.

Mapping applies to REST, GraphQL, gRPC, WebSockets, webhooks, and message-based APIs. For asynchronous flows, a request may enqueue a message or job, while the response consists of acceptance status, callbacks, or completion events.

The security goal of mapping is to answer:

- Who can send the request and where is identity verified?
- Which fields are client-controlled and which come from trusted sources?
- Which trust boundaries and services does the data traverse?
- Which permissions are checked against which resources and actions?
- What data does the response contain, for which principal, and where can it be cached?
- Do errors or abnormal states leak internal information?
- What evidence proves actual requests and responses comply with the approved contract?

## 2. Why is complete mapping necessary?

An endpoint may be protected at the gateway layer yet still harbor flaws in the service or response serializer. Inspecting only URLs and methods can cause reviewers to miss hidden body fields, trusted headers, data returned by downstream services, or sensitive information written to logs.

| Mapping omission | Risks that can arise |
|---|---|
| Failing to classify the source of each field | Clients can tamper with `userId`, `tenantId`, `role`, or business state |
| Failing to describe authorization | Unauthorized access to another user's objects or functions |
| Failing to trace fields across intermediate services | Data gets altered, loses validation, or crosses into the wrong tenant |
| Failing to inventory response fields | Exposure of personal data, tokens, internal IDs, or unneeded attributes |
| Failing to specify errors and status codes | Exposure of stack traces, table names, deployment details, or account states |
| Neglecting caching and headers | Private responses may be stored or shared unintentionally |
| Failing to reconcile contract with runtime | Actual schema differs from documentation, creating untested code paths |

Mapping also defines testing scope. Each field, state, and transformation path can be linked to security requirements, test cases, and verification evidence.

## 3. Defining API scope and evidence sources

Before mapping, identify the service, API version, environment, owner, and client types. Gather appropriate sources:

- OpenAPI/Swagger, GraphQL schemas, Protocol Buffers, or API contracts.
- Routes and configurations of API gateways, reverse proxies, ingresses, and WAFs.
- DTOs, request validators, controllers, middleware, serializers, and handlers.
- Authorization policies, roles/scopes, tenant mappings, and service identities.
- Logs, traces, telemetry, and sanitized request/response samples.
- Partner agreements, webhook specifications, and message schemas.
- Integration tests, contract tests, security tests, and runtime results.

Do not treat API documentation as the sole proof of actual behavior. Reconcile contracts with code and runtime observations. If contract and runtime diverge, document the discrepancy and determine versions, consumers, and impact before making changes.

## 4. Modeling the request and response path

Requests typically traverse multiple layers before reaching data; responses travel back in reverse and can be transformed at each layer. The following diagram illustrates an order creation API:

```mermaid
flowchart LR
    C[Browser / Mobile client]
    G[API gateway / WAF]
    A[Order API]
    Z[Authentication and authorization]
    B[Business service]
    D[(Order database)]
    C -->|HTTP request| G --> A --> Z --> B --> D
    D --> B -->|Domain result| A -->|Response mapping| G --> C
```

At each crossing, record received data, propagated identity, enforced policies, and returned data. A gateway may validate tokens or enforce rate limits, yet the service must still check resource-level permissions and business validity. Responses must be filtered at the data-owning layer or an appropriate serializer; never rely on the client to hide sensitive fields.

A mapping should describe at least four layers:

1. **External contract:** requests/responses visible to clients or partners.
2. **Edge mapping:** headers, paths, routes, authentication, rate limits, and transformations at the gateway.
3. **Service mapping:** DTOs, validation, principal, authorization, domain operations, and response serializers.
4. **Downstream mapping:** queries, messages, service calls, stored data, and emitted events.

## 5. Creating the request mapping

### Endpoint and protocol details

Record endpoint, method, version, content type, authentication scheme, audience, timeout, size limits, and relevant headers. Identify whether the route is public or internal, permitted calling sources, and still-active versions.

### Path, query, headers, and cookies

Each parameter needs type, value domain, requirement status, data source, and usage. Closely inspect values that can influence permissions or routing:

- `userId`, `accountId`, `tenantId`, `ownerId`, and resource identifiers.
- `role`, `scope`, `isAdmin`, `approved`, or client-supplied claims.
- Headers such as `X-Forwarded-For`, `X-Forwarded-Host`, `Host`, `Origin`, and correlation IDs.
- Session cookies, CSRF tokens, and authorization tokens.
- URLs, callback targets, or hostnames used for outbound requests.

Trust only headers generated by trusted proxies configured to strip or overwrite client-supplied values. Never use an arbitrary header as proof of identity or permissions.

### Request body

For each field, record type, length, format, value range, validation rules, sensitivity, and whether the client is permitted to supply it. Distinguish:

- **Client-controlled:** data sent by the client, which must be treated as untrusted.
- **Server-derived:** data the server retrieves from the principal, database, or authoritative configuration.
- **Server-generated:** IDs, timestamps, statuses, or values generated by the server.
- **Trusted integration data:** data from partners or other services, still requiring source, schema, and permission verification.

Do not accept privileged fields such as `role`, `ownerId`, `tenantId`, `price`, or `status` from clients when business logic requires the server to determine them. Use DTOs/allowlists to accept only needed fields; avoid mass assignment from request objects directly into entities.

## 6. Creating the response mapping

Response mapping must specify status codes, content types, headers, body schemas, and return conditions. For each field, identify its source, sensitivity level, principals allowed to view it, and reason for returning it.

Check these data groups:

- Public IDs, internal IDs, tenant IDs, and links to resources.
- Personal, contact, financial, profile, or business data.
- Permissions, roles, verification status, and security metadata.
- Tokens, session identifiers, secrets, API keys, and authentication data.
- Stack traces, SQL errors, file paths, internal hostnames, versions, and debug metadata.
- Information belonging to other tenants, other objects, or admin-only fields.

Responses should contain only data needed for the request's purpose. Hiding fields in the UI does not protect data if the API still returns them to the client. Use dedicated response DTOs per principal type or function; avoid serializing entire database entities.

### Status codes and error mapping

Clearly specify status codes for each condition: success, invalid request, unauthenticated, unauthorized, not found, state conflict, rate limited, and server error. Error payloads should suffice for client handling without disclosing internal details.

Avoid overly granular error messages that reveal account existence, verification states, or another object's data when doing so creates risk. Internal logs may capture greater detail but must enforce access controls and strip secrets.

### Headers and cache behavior

Review `Cache-Control`, `Vary`, `ETag`, `Location`, `Set-Cookie`, CORS, and security headers. Responses containing personal or account-specific data generally require appropriate cache policies, such as `private` or `no-store` as needed. Inspect CDN, reverse proxy, and browser caches to prevent one user's response from being served to another user.

## 7. Request/response mapping table

Abbreviated mapping example for a profile lookup endpoint:

| Component | Request mapping | Controls to verify | Response mapping |
|---|---|---|---|
| Endpoint | `GET /v1/profile/{profileId}` | Correct versioned route with no uncontrolled legacy routes | `200` when authorized |
| Credential | `Authorization: Bearer ...` | Signature, issuer, audience, expiry, and scope | Do not echo back the access token |
| `profileId` | Client-supplied path parameter | Check permissions on the specific profile | May return required public ID |
| `tenantId` | Not accepted from query/body if server derives from principal | Bind profile to principal's tenant | Do not expose internal tenant unless needed |
| `includePrivate` | Query flag if supported by function | Only authorized roles may request private fields | Response DTO varies by permission |
| Error | Malformed request or insufficient permissions | Do not bypass authorization on error paths | Stable error schema without stack traces |
| Cache | Request may traverse CDN/proxy | No cross-user caching | Cache headers suited for private data |

A detailed mapping table should also include field ID, data type, required/optional, source of truth, transformation, validation rule, authorization rule, data classification, downstream destination, and test reference.

## 8. Tracing fields across transformation layers

A field may change name or meaning as it passes through gateways, services, databases, and response serializers. Build field lineage to see which fields are preserved, recomputed, dropped, or derived.

For example, `profileId` from the URL looks up a record. The server retrieves `tenantId` from the principal and queries using both conditions. Client-supplied `tenantId` must never override the principal's tenant. When building the response, the serializer selects an approved field set and strips internal fields.

Mapping can be documented as follows:

| Field | Source | Transformation / processing | Target or output | Constraint |
|---|---|---|---|---|
| `profileId` | Path parameter | Parse and validate format | Query profile | Object-level authorization |
| `principalId` | Verified token/session | Resolve principal | Policy and audit | Never take from body |
| `tenantId` | Server-side identity context | Resolve tenant membership | Query scope | Do not trust client-declared tenant |
| `displayName` | Request body | Normalize and validate | Profile record | Valid length and characters |
| `accountStatus` | Database/domain state | Server-controlled transition | Response DTO | Client cannot self-update |
| `internalNotes` | Database | Excluded from public DTO | Not output to client | Accessible only to internal roles via dedicated API |

For data passed via queues or events, record schema version, producer identity, consumer, and message validation. An internal message can still be stale, duplicated, or emitted by an over-privileged producer.

## 9. Weaknesses to look for when reviewing mappings

### Broken object/function authorization

Swapping IDs in paths or bodies can allow access to another user's objects. Calling administrative routes directly can bypass hidden UI buttons. Verify server-side authorization by principal, resource, tenant, and action.

### Mass assignment and trust confusion

Request bodies may contain unpublished fields such as `isAdmin`, `ownerId`, or `verified`. If a service binds bodies directly to entities, clients can alter states or privileges. Use schema allowlists and explicit mapping.

### Injection and parser ambiguity

Path, query, header, and body data may flow into SQL, templates, shells, parsers, or URL fetchers. Validation must be context-aware; parameterized queries and output encoding remain essential. If proxies and backends interpret requests differently, inspect path normalization, content length, transfer encoding, and parser limits.

### SSRF and outbound mapping

If a request contains a URL or hostname causing the server to make an outbound request, document how scheme, host, DNS resolution, redirects, ports, and IP addresses are validated. Block internal network and metadata endpoint access per policy; never trust a URL solely because the field passes format checks.

### Sensitive data exposure

Responses may return excess emails, phone numbers, tokens, internal IDs, or administrative fields. Inspect serializers, error paths, exports, pagination, and responses across different roles.

### Cache, CORS, and sessions

Verify private responses are not publicly cached, CORS permits only necessary origins, cookies carry proper attributes, and cookie-authenticated actions enforce CSRF protections where needed.

## 10. Example: mapping an order creation endpoint

A client sends a request to create an order with product IDs, quantities, and a shipping address. The server must verify the principal, ordering permissions, product availability, inventory, pricing, and promotion policies. The client does not decide the total amount or payment status.

Illustrative request:

```http
POST /v1/orders
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7c9f...e21a

{
  "items": [
    {"productId": "prd-104", "quantity": 2}
  ],
  "shippingAddressId": "addr-28"
}
```

Server-side mapping:

1. Verify token and obtain `principalId`, `tenantId` from the identity context.
2. Check permissions to create orders and use the shipping address.
3. Validate `productId`, `quantity`, and item count limits.
4. Retrieve prices, taxes, promotions, and stock from authoritative data sources.
5. Compute total amount server-side, create the order inside a transaction, and enforce idempotency.
6. Return a response DTO containing only necessary fields.

Illustrative response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Cache-Control: no-store
Location: /v1/orders/ord-572

{
  "orderId": "ord-572",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 450000,
  "createdAt": "2026-11-28T14:00:00Z"
}
```

The response does not return database keys, payment secrets, internal risk scores, or other tenants' data. The total amount is computed server-side and reconciled against the order record. `201 Created` only confirms order creation; it does not mean payment is complete.

## 11. Building test cases from mappings

Every mapping row should yield one or more test cases. Test valid data, invalid data, different principals, and permission-scoped responses.

Basic scenarios:

1. Missing credentials, expired tokens, wrong audience, or wrong scope; the endpoint must reject per contract.
2. Swapping `profileId`, `orderId`, or `tenantId`; access outside the principal's scope must be denied.
3. Adding privileged fields such as `role`, `ownerId`, `price`, or `status`; the server must ignore or reject them per schema.
4. Sending wrong data types, oversized strings, negative numbers, duplicate fields, or unsupported content types.
5. Inspecting status codes and error bodies; no stack traces, SQL details, secrets, or unintended account enumeration.
6. Comparing responses across user, tenant, and admin; only permitted fields should appear.
7. Sending concurrent requests or retries with an idempotency key; no duplicate side effects should occur.
8. Testing pagination, filtering, sorting, and exports to prevent out-of-scope record leakage.
9. Checking cache, CORS, cookies, redirects, and security headers on both success and error responses.
10. Checking mapping across gateways and downstream services to spot altered field semantics or bypassed controls.

When testing, use authorized test data, record correlation IDs, and avoid saving real tokens or personal data in evidence. Reconcile results against actual responses and data states in authoritative sources.

## 12. Evidence and maintaining mappings

Mappings must be managed alongside the API lifecycle. Each version should have an owner, review date, contract version, test references, and deployment status. When adding fields, changing methods, altering authentication, adding downstream calls, or modifying response schemas, conduct a security impact review.

Evidence may include:

- Approved API contracts and schema versions.
- Request/response mapping tables with data sources and classifications.
- Authorization policies and object/function/tenant test results.
- Sanitized request/response samples.
- Traces or logs with correlation IDs and timestamps.
- Test reports, findings, remediation, and retest evidence.
- Change records when contracts or routes change.

Do not include secrets, bearer tokens, session cookies, or unnecessary personal data in mappings. Use synthetic or redacted values when sharing documents. Restrict read access to mappings because endpoint diagrams, headers, and downstream services can disclose internal structure.

## 13. Request and response mapping checklist

- [ ] Endpoint, method, version, content type, and authentication scheme are recorded.
- [ ] Path, query, header, cookie, and body fields have clear data sources.
- [ ] Client-controlled, server-derived, and server-generated fields are distinguished.
- [ ] Authentication and authorization are verified at the proper service and resource.
- [ ] Privileged fields are not directly bound from clients.
- [ ] Request mapping traces transformations across gateway, service, and downstream.
- [ ] Response fields have sources, data classifications, and permitted principals.
- [ ] Status codes, error schemas, headers, and cache behavior are described.
- [ ] Secrets, tokens, stack traces, or out-of-purpose data are not returned.
- [ ] Pagination, filtering, exports, webhooks, and async flows are examined.
- [ ] Test cases cover input validation, authorization, response minimization, and replay.
- [ ] Contracts, runtime, evidence, and owners are synchronized when the API changes.

## Conclusion

Request and response mapping clarifies data, identities, permissions, and states traversing every layer of an API. By recording each field's source, tracing transformations across trust boundaries, verifying authorization where resources are used, and constraining responses to purpose, development teams can catch access control and data leakage flaws early. Maintaining mappings alongside contracts and test evidence makes security verification repeatable as APIs evolve.
