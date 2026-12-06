# Maintaining API Compatibility Across Clients, Gateways, and Services

In a continuously released system, clients, API gateways, and backend services are rarely upgraded at the exact same moment. Legacy mobile apps can remain in use by users for weeks; gateways may be updated ahead of backends; a new service may call another service that is still running a previous version. Therefore, every API change must be evaluated by whether old and new components can continue communicating correctly during the transition period.

This lesson belongs to the **Version Compatibility** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module that compares Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. It focuses on the API contract between clients, gateways, and services; how to change requests and responses safely; versioning and negotiation strategies; contract testing; deprecation; multi-version routing; and practicing API releases without forcing every component to upgrade simultaneously.

## 1. Why Must We Maintain API Compatibility?

An API is a contract between a caller (consumer) and a provider. The contract includes paths, methods, headers, request/response schemas, status codes, errors, authentication, limits, and business semantics. Changing one part of the contract can break clients even while the server application remains healthy.

For example, `checkout-web:v1` sends `POST /orders` with the field `shipping_address`. Backend `v2` renames the field to `delivery_address` and removes the old field. If the web client has not loaded the new build yet, old requests can be rejected. Similarly, if the backend adds a new enum value that an old client cannot handle, the client may crash when parsing the response.

Components have different release cadences:

- **Client:** web browser, mobile app, desktop app, partner integration, or IoT device. Some clients upgrade slowly or cannot be forced to update.
- **API gateway:** receives requests, handles authentication, rate limiting, routing, observability, and sometimes protocol/format translation.
- **Service provider:** executes business logic, reads/writes data, and calls internal services.
- **Internal service consumer:** calls another service's API; typically deployed independently.

```text
Web / Mobile / Partner client
             |
             | API contract v1 or v2
             v
        API Gateway
     auth / routing / policy
             |
       +-----+------+
       |            |
       v            v
   Service v1   Service v2
       |            |
       +-----+------+
             |
       Database / Events
```

During rollout, a request may travel from an old client through a new gateway to a new service; or from a new client through an old gateway to an old service. Therefore, do not test each version in isolation alone. Identify the version combinations that can coexist and ensure those combinations are compatible.

## 2. Distinguishing Backward Compatibility and Forward Compatibility

These two concepts describe two different directions of verification:

- **Backward compatibility:** a new provider continues to serve old consumers.
- **Forward compatibility:** a new consumer can work with an old provider or old data, or handle extensions it does not yet recognize.

In practice, clearly state which direction and which component you are referring to. For example, a new server accepting requests from an old mobile app tests backward compatibility at the provider. A new mobile app calling an old server tests forward compatibility at the client.

| Consumer | Provider | Compatibility Question |
| --- | --- | --- |
| Old client | New gateway | Does the gateway preserve the endpoints, auth, and semantics the old client relies on? |
| New client | Old gateway | Does the old gateway forward the headers, paths, and media types the new client needs? |
| New gateway | Old service | Does the gateway call the exact contract the old service supports? |
| Old gateway | New service | Does the new service continue accepting old requests and preserving old responses? |
| New Service A | Old Service B | Does A use the API/version that old B provides? |
| Old Service A | New Service B | Does B continue serving old consumer A? |

A change can be compatible in one direction while breaking the other. For instance, adding an optional response field may not cause a new server to reject old requests, yet an old client with a strict parser can still fail on unknown fields. Inspect actual consumer implementations rather than inferring from JSON schema alone.

## 3. Which API Changes Are Usually Safe and Which Commonly Break?

There is no "adding a field is always safe" rule that holds for all clients. However, the following table serves as a starting point for review.

| Change | Typical Risk Level | Conditions to Check |
| --- | --- | --- |
| Add optional response field | Usually low | Do clients ignore unknown fields or use a strict parser? Does it noticeably inflate payload size? |
| Add optional request field | Usually low for old providers if they ignore unknown fields | Does the gateway/schema validator reject undeclared fields? |
| Add new endpoint | Usually low | Are gateway, auth, rate limits, routing, and documentation updated? |
| Add enum value to response | Can be high | Do old clients have a fallback branch for unknown values? |
| Add enum value to request | Can be high | Will old providers reject the new value? |
| Rename or remove field | High | Requires a parallel phase, deprecation, and client migration |
| Change data type or format | High | Old/new parser types, precision, nullability, and serialization |
| Change field meaning while keeping the same name | Very high | Can cause silent business errors without triggering parse errors |
| Change HTTP status code or error structure | Medium to high | Do clients depend on the old status/error shape? |
| Make optional field required | High | Do old clients send that field? |
| Change pagination/sort/filter semantics | Can be high | Do clients rely on ordering, cursors, or page calculation? |
| Change auth scopes or token claims | High | Are existing tokens and old clients still accepted? |

The most dangerous issue is sometimes not a schema change but a semantic change. For example, an `amount` field previously measured in VND (đồng) is interpreted by the new version in minor units (cents); both sides still parse an integer, yet the business result is severely wrong. Contracts must specify units, bounds, timezones, rounding, null semantics, and business rules.

## 4. Designing Changes Additive-First, Destructive-Last

A practical rule is **expand the contract first, migrate consumers next, and remove the old contract last**. This is expand–migrate–contract applied at the API layer.

For example, to rename `shipping_address` to `delivery_address`:

### Phase 1 — Expand

The provider accepts both old and new fields. Responses can return both during the transition period if needed. If a client sends both, the contract must specify which field takes precedence and how to handle differing values.

```json
{
  "shipping_address": "12 Nguyen Hue, Ho Chi Minh City",
  "delivery_address": "12 Nguyen Hue, Ho Chi Minh City"
}
```

Avoid maintaining two independent value sources without a synchronization rule. The application should keep one canonical value in the domain model and serialize it into the supported field names.

### Phase 2 — Migrate

Release new clients that read `delivery_address`, while still falling back to `shipping_address` during the transition. The provider records telemetry to see how many consumers still send/read the old field.

### Phase 3 — Contract

Remove the old field only when:

- Supported clients have upgraded or reached end of support.
- Partner integrations have confirmed migration.
- Gateways and internal services no longer reference the old field.
- Metrics/logs show zero requests using the old field over a sufficiently long observation window.
- Deprecation notices, deadlines, and support options have been provided.

For mobile apps, un-updated users can linger for months. You may need to keep old APIs longer or enforce a clear minimum supported version policy. Never delete a field merely because the new client has been released.

## 5. Managing Request and Response Schemas

An API schema must specify not only field names and data types, but also requiredness, nullability, default values, bounds, enums, and semantics.

Example JSON response:

```json
{
  "order_id": "ord_123",
  "status": "confirmed",
  "total_amount": 250000,
  "currency": "VND",
  "estimated_delivery_at": "2026-12-02T09:00:00Z"
}
```

The contract must state whether `total_amount` is in minor units or display units, which standard `currency` follows, whether `estimated_delivery_at` can be null, and whether timestamps use UTC or a local offset. If new statuses are added, clients must handle unknown values with a safe fallback instead of assuming only known values exist.

### Schema Rules to Standardize

- Distinguish between a **missing** field and a field with value `null`; they can carry different meanings.
- Do not change integer types to floats or strings if old consumers do not support them.
- Explicitly mark extensible enums; clients should have an `unknown/default` branch.
- Define maximum lengths, patterns, ranges, and normalization rules.
- Document whether pagination cursors are stable across calls and bound to filters/sorts.
- Keep semantics of status codes, error codes, and retryability intact.
- Specify idempotency for write requests so retries do not create duplicate transactions.
- Define timeouts, rate limits, and maximum payload sizes.

### Example of Handling Extensible Enums

Clients should avoid assuming an enum contains only values known at build time:

```typescript
type OrderStatus = "pending" | "confirmed" | "cancelled";

function renderOrderStatus(status: string): string {
  switch (status) {
    case "pending":
      return "Đang xử lý";
    case "confirmed":
      return "Đã xác nhận";
    case "cancelled":
      return "Đã hủy";
    default:
      return "Trạng thái đơn hàng";
  }
}
```

The example uses `string` at the parsing boundary to allow fallback. Inside domain code, you can convert to a validated type while retaining the raw value for display or logging if needed. Never automatically treat an unknown status as `confirmed` or another success state.

## 6. Choosing an API Versioning Strategy

Versioning allows multiple contracts to coexist when changes cannot remain compatible. Not every change requires incrementing the major version; adding endpoints or optional fields can often ship within the same version if contract policy permits.

| Versioning Approach | Example | Pros | Trade-offs |
| --- | --- | --- | --- |
| URI/path | `/api/v1/orders`, `/api/v2/orders` | Visible, easy to route, log, and cache by path | Can duplicate routes; clients must change URLs |
| Header | `X-API-Version: 2` | Stable URLs, version is request metadata | Harder to observe if logs omit headers; caches must vary properly |
| Media type / content negotiation | `Accept: application/vnd.example.order-v2+json` | Version bound to representation | More complex for clients, gateways, and tooling |
| Query parameter | `/orders?api-version=2` | Easy to test and compatible with some platforms | Caches, signatures, and routing require careful handling |
| Capability-based endpoint | `/orders` with response/feature negotiation | Avoids duplicating API versions for small changes | Requires clear capability and fallback design |

Pick one consistent convention for public and internal APIs. Avoid mixing multiple versioning mechanisms without clear precedence. If a request has both path `/v1` and header `X-API-Version: 2`, the gateway should reject it or enforce a defined precedence rule rather than letting each service interpret it differently.

### When Is a New Version Needed?

A new major version is typically considered when a change breaks the contract and old behavior cannot reasonably be preserved—such as removing required fields, changing semantics, or altering the authentication model. For additive changes, you can keep the current version and release under the published compatibility policy.

The version in the URL is not the service's image or release version. `API v1` may be served by multiple internal releases; a single release `checkout-api:v2.8.1` can serve both `/api/v1` and `/api/v2` contracts simultaneously.

## 7. Client Capabilities and Negotiation

Clients do not always need to send an explicit version. For some APIs, the gateway/provider can infer capabilities from path, media type, headers, or client version. What matters is that negotiation determines the actual supported contract.

Example request:

```http
GET /api/v2/orders/ord_123 HTTP/1.1
Host: api.example.com
Accept: application/json
X-Client-Version: 5.4.0
X-API-Capabilities: order-delivery-window,refund-reason
Authorization: Bearer <access-token>
```

`X-Client-Version` describes the client build; `X-API-Capabilities` is an example custom internal/public header defined by the system to exchange capabilities. It is not a standard HTTP header. Never trust self-declared client capabilities for authorization; use them only to choose an already authenticated and supported representation or behavior.

A simpler approach is for the server to return capability metadata or version in the response:

```json
{
  "api_version": "v2",
  "capabilities": [
    "order-delivery-window",
    "refund-reason"
  ]
}
```

The client uses a capability only when the server confirms support. When a capability is absent, the client falls back per the contract. Avoid requiring every client to send a long list of capabilities if the API can preserve compatibility by adding optional fields.

## 8. Role of the API Gateway in Version Compatibility

The gateway is a good place to enforce shared policies, but it should not become a layer that hides all business differences.

A gateway can:

- Route paths/headers/media types to backends supporting the corresponding version.
- Validate tokens, scopes, and client identities, and apply rate limits by client/version.
- Perform basic schema validation and reject invalid requests.
- Emit telemetry by API version, client version, backend release, and route.
- Inject or normalize correlation IDs, trace context, and deprecation metadata headers.
- Apply simple adapters between old/new formats when mappings are unambiguous and tested.
- Maintain old routes during the deprecation window and coordinate controlled shutdown.

A gateway should not:

- Guess the business meaning of fields or auto-fill values that alter outcomes.
- Perform lossy data type conversions without explicit rules.
- Turn service errors into success responses to mask issues.
- Drop idempotency, authorization, trace headers, or required metadata.
- Maintain too many adapters indefinitely until no one knows which contract is canonical.

If an adapter is needed, give it a name, version, owner, and expiration date. Prefer keeping a canonical domain model in the service; the gateway should only handle translation at the communication boundary.

## 9. Routing Multiple API Versions to Multiple Backends

A gateway can route `/api/v1` to an old-compatible backend and `/api/v2` to a new backend. Both routes can also point to the same service release if that service supports both contracts in parallel.

Example Gateway API `HTTPRoute`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api
  namespace: commerce
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api/v1/orders
      backendRefs:
        - name: orders-v1
          port: 8080
    - matches:
        - path:
            type: PathPrefix
            value: /api/v2/orders
      backendRefs:
        - name: orders-v2
          port: 8080
```

This configuration is illustrative. The Gateway, listener, controller, and both Services must exist; the controller must support the declared Gateway API version and rules. Verify that the route status is accepted, backends are healthy, and real requests reach the intended service.

If routing by header rather than path, log the version header in access logs and ensure cache keys differentiate representations. With HTTP caching, when responses vary by headers such as `Accept` or `X-API-Version`, configure `Vary` properly; otherwise a cache may serve one version's response to a client of another version.

### Avoid Routing Solely by Client Version When Unnecessary

Client version is useful for observability or policy enforcement, but do not assume every instance of a client build supports the exact same contract. A mobile app may keep the same app version while toggling capabilities via remote config; a web client can update as soon as the page reloads. Prioritize actual API contracts/capabilities and published support policies.

## 10. Compatibility Between Gateways and Internal Services

The gateway is not the only boundary. Internal services also have independent consumers and providers. For example, `checkout-api` calls `pricing-service`; when pricing changes its response, checkout can break even though the public API did not change.

Apply the same principles to internal APIs:

- Identify consumer/provider owners and the caller list.
- Make additive changes first and remove old fields only after consumers have migrated.
- Never assume internal services can be deployed simultaneously.
- Maintain contract tests between service consumers and providers.
- Define timeouts, retries, circuit breakers, and idempotency based on semantics.
- Version event/message schemas when communicating over queues or streams.
- Track requests by service release and contract version.

For service-to-service traffic, an `X-API-Version` header does not replace service identity, mTLS, or authorization. Do not allow a consumer to select a backend version it is not authorized to use.

## 11. Keeping API Errors and Semantics Stable

Clients often rely on status codes and error bodies to decide whether to show a message, retry, or prompt the user to re-authenticate. Changing errors can break clients even when success responses stay identical.

Example error format:

```json
{
  "type": "https://api.example.com/errors/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "detail": "The requested quantity is not available.",
  "request_id": "req_abc123"
}
```

This is a Problem Details–style error example extended with `code` and `request_id`. The contract must keep machine-readable error codes stable; `detail` wording may change and should not be used by clients for conditional logic.

Several rules:

- Use status codes consistent with HTTP semantics and the API contract.
- Provide stable error codes for programmatic client handling instead of parsing human-readable messages.
- Distinguish retryable errors from non-retryable errors.
- Do not retry write requests without idempotency or safety guarantees.
- Do not arbitrarily change `401` to `403` or vice versa if clients behave differently for those statuses.
- Preserve correlation/request IDs for investigation.
- Never return stack traces, SQL, secrets, or internal details in error bodies.

## 12. Contract Testing and Version Matrix Verification

Provider unit tests may pass while real clients still fail due to parsers, headers, gateway policies, or serialization differences. Contract testing verifies that both sides agree on requests, responses, and semantics.

Useful test types:

| Test | Content | What It Catches |
| --- | --- | --- |
| Schema validation | Requests/responses conform to OpenAPI/JSON Schema/Protobuf contract | Missing fields, wrong types, invalid enums or formats |
| Consumer-driven contract | Consumer describes required interactions; provider verifies compliance | New provider breaks existing client/service needs |
| Provider compatibility | New provider tested against contracts of supported consumers | Backend changes break old clients |
| Consumer compatibility | New client tested against old responses/providers | Client assumes new fields or capabilities are always present |
| Gateway integration | Routes, auth, headers, transforms, and caching | Gateway drops or alters contract elements |
| End-to-end workflow | Complete real user journeys across multiple services | Semantic mismatches across components |
| Rollback test | Revert to old version after new version has processed data | Data or events are no longer compatible |

### Version Matrix to Test

You do not necessarily have to run every conceivable combination. Select combinations based on your rollout window and support policy:

| Client | Gateway | Service | Result to Verify |
| --- | --- | --- | --- |
| Old | Old | Old | Current baseline |
| Old | New | New | Old clients still work when backend upgrades |
| New | New | Old | New clients fall back when service has not upgraded yet |
| Old | New | Old | New gateway does not break old contract |
| New | Old | New | Old gateway forwards new requests/headers properly |
| Old partner | New | New | External integrations remain supported |

Tests should cover missing/null fields, unknown enums, old tokens, pagination, retries, timeouts, large request bodies, and dependency errors. For mobile clients, retain at least the versions still covered by the actual support policy.

## 13. Consumer-Driven Contracts and OpenAPI

OpenAPI helps describe endpoints, schemas, authentication, and responses. However, an OpenAPI file is valuable only when kept up to date and enforced in pipelines. Consumer-driven contracts add the client's perspective: which interactions consumers actually rely on and whether the provider still satisfies them.

Example condensed OpenAPI snippet:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 2.0.0
paths:
  /api/v2/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Order not found
components:
  schemas:
    Order:
      type: object
      required: [order_id, status, total_amount]
      properties:
        order_id:
          type: string
        status:
          type: string
        total_amount:
          type: integer
        delivery_window:
          type: [string, "null"]
```

This example only illustrates describing an endpoint and a nullable optional field. Real APIs must also document currency/units, enums, formats, error responses, security schemes, pagination, rate limits, and business semantics. Do not rely on `info.version` to replace individual schema versions when multiple contracts are served concurrently.

A pipeline can:

1. Lint and validate OpenAPI/schemas.
2. Diff the new contract against the released contract to detect breaking changes.
3. Run consumer-driven contract tests for supported consumers.
4. Run provider tests with sample data and requests.
5. Deploy to staging and run integration tests through the gateway.
6. Allow promotion only when critical contracts pass.

## 14. Deprecation and Sunsetting Old APIs

When retiring an old API version or field, execute a planned deprecation. Deprecation means announcing that an API/field is no longer recommended and is scheduled for removal; sunset is the planned date when service stops.

A deprecation process should include:

1. Identifying affected endpoints/fields/clients and the reason for change.
2. Publishing the replacement API, migration guide, and support deadline.
3. Measuring requests by client/API version to see who still uses it.
4. Directly notifying key partners/tenants per support procedures.
5. Optionally adding deprecation/sunset response headers when aligned with policy and platform.
6. Monitoring usage and errors as clients migrate.
7. Decommissioning the old API once the deadline passes and critical consumers have been handled.

Illustrative response headers:

```http
Deprecation: @1798761600
Sunset: Tue, 31 Mar 2027 00:00:00 GMT
Link: <https://developer.example.com/migrations/orders-v1-to-v2>; rel="deprecation"
```

The date values in the example merely illustrate a point in time; in implementation, follow current header syntax and policy standards. Headers do not replace proactive outreach, migration documentation, or consumer tracking.

For clients that cannot be forced to update, you may need to keep old versions longer, restrict new features, or enforce a minimum supported client version with clear notice and roadmap. Blocking old clients must be weighed against user impact and service commitments.

## 15. Observing API Compatibility in Production

To know whether an old contract is still in use, telemetry must distinguish API version, client version, gateway release, and backend release.

Useful metrics and logs:

- Request count by API version, route, method, and client type.
- 4xx/5xx rates, timeouts, and schema errors by version.
- Count of requests still sending old fields or missing new fields.
- Rate of clients sending unrecognized enums or capabilities.
- Request latency and response size by version.
- Retry rate, idempotency conflicts, and auth/token errors.
- Which consumers/services are still calling old endpoints.
- Timestamp of the last request from each client/version.

Avoid placing user IDs, emails, access tokens, or full URLs containing sensitive data into metric labels. Use pseudonymous IDs, sampling, and controlled logging for investigations. Label cardinality such as `client_version` must be bounded appropriately.

When monitoring deprecation, do not look only at total requests. A partner with low request volume may still depend on the old API for a critical business flow. Combine usage telemetry with a consumer owner inventory and migration sign-offs.

## 16. Compatible API Release Process

A reference workflow for API changes:

1. **Inventory:** list clients, gateways, services, and partners using the current contract.
2. **Classify:** classify changes as additive or breaking; assess backward/forward compatibility.
3. **Design:** choose versioning, schema, fallbacks, deprecation, and support window.
4. **Test:** run schema diffs, contract tests, compatibility matrix, and end-to-end workflows.
5. **Expand provider:** deploy providers/gateways capable of serving both old and new contracts.
6. **Migrate consumers:** upgrade clients/services in waves; observe usage and errors by version.
7. **Promote:** expand traffic or capabilities when gates pass.
8. **Deprecate:** announce and discourage use of the old contract after consumers migrate.
9. **Contract:** remove old routes/fields after the support window closes and sign-off is obtained.

With Rolling Update, new providers may run alongside old providers; keep contracts compatible across replicas and schemas. With Blue-Green, Green must support existing clients immediately upon receiving traffic. With Canary, both stable and candidate must understand requests/responses the router may send them. In multi-region setups, regions may update at different times, so contracts must tolerate version skew over longer windows.

## 17. Practice Exercise: Upgrading Orders API from v1 to v2

**Context:** an e-commerce system has a web client, mobile client, API gateway, and `orders-service`. API v1 uses `shipping_address`; the team wants to add `delivery_address` and a new endpoint to display delivery time windows. Legacy mobile clients may go un-updated for weeks.

### Part A — Build Inventory and Compatibility Matrix

1. List web/mobile/partner clients, gateways, and service consumers.
2. Record the API version and fields/statuses used by each consumer.
3. Identify old/new combinations that can exist during rollout.
4. Classify the new field as optional; identify which changes would be breaking.

### Part B — Expand Provider

1. Update `orders-service` to accept both `shipping_address` and `delivery_address`.
2. Define the precedence rule if a request includes both fields and how to handle differing values.
3. Return responses with the new field per compatibility policy; retain the old field during transition.
4. Update the gateway to forward fields/headers and record telemetry by API/client version.
5. Run contract tests against old clients and old service consumers.

### Part C — Migrate Consumers

1. Release the new web client reading `delivery_address` with fallback when the field is absent.
2. Release the new mobile client on schedule; keep supporting old versions per policy.
3. Update partner/service consumers and monitor requests still using the old field.
4. Verify the new endpoint through the gateway, auth, rate limiting, caching, and error handling.

### Part D — Deprecate and Contract

1. Publish the deprecation deadline and migration guide.
2. Monitor usage of the old field/endpoint over a sufficiently long window.
3. Confirm key consumers have migrated or have a support plan.
4. Remove the old field only after the support deadline passes and approval is granted.
5. Check rollback: can the old service read data created by new clients/providers?

### Results Record Sheet

| Item | Evidence to Retain |
| --- | --- |
| Consumer inventory | Clients, partners, gateway, and service owners |
| Contract | OpenAPI/schema version, request/response, and error semantics |
| Compatibility matrix | Tested old/new client/gateway/service combinations |
| Change classification | Additive/breaking, backward/forward compatibility |
| Versioning | URI/header/media type/capability and precedence rules |
| Gateway | Routes, auth, transforms, cache/Vary, and telemetry |
| Contract tests | Schema diff, consumer/provider tests, and E2E results |
| Deprecation | Notices, deadlines, remaining usage, and consumer sign-offs |
| Rollback | Data compatibility and time to revert to the old contract |

## 18. Exercise Completion Criteria

Learners complete the lesson when they can:

1. Explain why clients, gateways, and services can run different versions concurrently.
2. Distinguish backward compatibility and forward compatibility with respect to consumer and provider.
3. Identify additive and breaking API changes in requests, responses, enums, errors, and semantics.
4. Apply expand–migrate–contract to change a field without forcing all clients to update simultaneously.
5. Choose an API versioning strategy and clear negotiation rules.
6. Define the role and limits of a gateway in routing, validation, transformation, and observability.
7. Design contract tests and a version matrix for clients, gateways, and services.
8. Plan deprecation/sunset based on actual usage and support policies.
9. Release and roll back an API without losing data compatibility or breaking supported consumers.

Maintaining API compatibility means managing a contract across multiple release cadences. When providers expand first, consumers migrate in a controlled manner, gateways route transparently, and old contracts are retired only with usage evidence, components can upgrade independently while keeping the whole system operational.
