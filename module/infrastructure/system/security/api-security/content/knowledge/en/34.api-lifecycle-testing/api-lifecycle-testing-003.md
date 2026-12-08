# Contract, schema, and negative tests

An API is a contract between a provider and consumers such as web apps, mobile apps, internal services, partners, or webhook receivers. The contract describes endpoints, methods, requests/responses, errors, authentication, limits, and business semantics that clients can rely on. If the contract is unclear or untested, both sides may interpret it differently: a client sends a field the server does not support, the server changes a data type, an endpoint accidentally returns extra sensitive information, or an unauthorized request still creates side effects.

**Contract testing** verifies that the provider and consumers adhere to the agreed contract. **Schema testing** verifies the structure and data types of requests/responses. **Negative testing** verifies that the API properly rejects requests that are invalid, unauthenticated, insufficiently authorized, or violate limits. In API security, negative tests are especially important: a success test proves an allowed flow works; rejection tests prove unauthorized flows cannot perform actions or read data.

With `SECURITY_API_SECURITY`, the contract must encompass authentication, function and object authorization, tenant boundaries, field-level access, validation, error semantics, resource limits, and side effects. Testing must follow endpoints, data objects, and business flows, rather than merely confirming the server returns `200 OK`.

## 1. What does an API contract include?

An API contract is not just a list of URLs. It describes what clients may send, what the server may return, and the conditions that must be satisfied.

| Component | Content to define | Example |
|---|---|---|
| Route and method | Path, HTTP method, path/query parameters | `PATCH /v1/orders/{orderId}` |
| Request schema | Field, type, required, format, limits | `status`, `note`, `If-Match` |
| Response schema | Returned fields, nullability, format | `id`, `status`, `updatedAt` |
| Error contract | Status, public code, error body | `403 ACCESS_DENIED`, `409 STATE_CONFLICT` |
| Authentication | Credentials and token profile | Bearer JWT, API key, mTLS |
| Authorization | Scope, role, object, and tenant policy | `orders:update` on an order belonging to the tenant |
| Field access | Which fields can be read/written by actor | `total` read-only, `internalNote` admin-only |
| Business semantics | State transitions, idempotency, side effects | Cannot cancel an already shipped order |
| Resource limits | Body size, page size, quota, timeout | `pageSize <= 100` |
| Versioning | API/schema version and compatibility | `/v1`, `/v2`, `schemaVersion` |
| Operational behavior | Retry, pagination, caching, async status | `Retry-After`, cursor, operation ID |

The contract must also describe security behavior. For example, two requests with the same schema—one from a user in tenant A and one from tenant B—may receive different outcomes due to object authorization. That cannot be fully expressed with JSON Schema alone; supplemental contract behavior and security tests are required.

### 1.1. The contract is the boundary between components

Consumers can be frontends, mobile apps, partner integrations, or other services. Providers can change implementations, databases, or frameworks, but must maintain the committed contract or manage breaking changes via versioning/deprecation. Conversely, consumers should not rely on internal fields, JSON key ordering, stack traces, or undocumented behavior.

A clear contract helps:

- Detect incompatible requests/responses before release.
- Clarify which endpoints require which credentials and permissions.
- Prevent accidentally adding sensitive fields to responses.
- Clarify `null`, missing field, default, and enum behavior.
- Keep error statuses/codes stable for clients.
- Generate automated tests for positive and negative scenarios.
- Detect changes that could break consumers or unexpectedly widen permissions.

## 2. OpenAPI and schemas as testable contract sources

OpenAPI describes HTTP APIs: paths, operations, parameters, request bodies, responses, security schemes, and schemas. JSON Schema describes JSON data structures, including types, required fields, formats, ranges, patterns, and object properties. OpenAPI can serve as the primary contract, with schemas reused for validation, code generation, documentation, and testing.

Abbreviated OpenAPI 3.x example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    patch:
      operationId: updateOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateOrderRequest'
      responses:
        '200':
          description: Order updated
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    UpdateOrderRequest:
      type: object
      additionalProperties: false
      required: [status]
      properties:
        status:
          type: string
          enum: [CONFIRMED, CANCELLED]
        note:
          type: [string, 'null']
          maxLength: 500
    OrderResponse:
      type: object
      required: [id, status, version]
      properties:
        id:
          type: string
        status:
          type: string
        version:
          type: integer
```

This is an illustrative example and needs full schemas, error responses, scopes, content negotiation, and the real system's security policies added. OpenAPI security schemes describe how credentials are supplied, but do not automatically describe full object-level authorization or tenant ownership. Those conditions must be expressed via operation descriptions, extension/policy metadata if the organization has conventions, and executable tests.

### 2.1. Schemas must clearly define required, optional, and nullable

These three states are distinct:

- **Required:** the field must be present.
- **Optional:** the field may be omitted.
- **Nullable:** the field may be present with the value `null`.

In JSON Schema/OpenAPI 3.1, nullable can be expressed using union types, e.g., `type: [string, 'null']`. In OpenAPI 3.0, declarations commonly use `nullable: true`. Pick the right version and syntax; do not mix semantics between versions.

For PATCH, the contract must state clearly whether an omitted field means keep unchanged while `null` means delete or is invalid. Without definition, client and server easily handle them differently, leading to data loss or accidental field deletion.

### 2.2. Schema limits are part of resource protection

Define `minLength`, `maxLength`, `minimum`, `maximum`, `maxItems`, `maxProperties`, patterns, and nested depth limits where appropriate. For pagination, limit `pageSize`; for batches, limit item counts; for uploads, limit file size; for GraphQL, limit depth/complexity. Schema validation does not replace timeouts or runtime resource limits, but blocks many oversized inputs right at the API boundary.

### 2.3. Unknown fields and mass assignment

If a DTO accepts arbitrary fields and binds directly to an entity, a client can send internal fields such as `tenantId`, `ownerId`, `role`, `isAdmin`, `approvedAt`, or `balance`. Use an allowlist request DTO containing only fields the client is allowed to update. You can reject unknown fields (`additionalProperties: false`) if the contract requires strict schemas; if extensibility is allowed, sensitive fields must still be intentionally ignored or rejected.

Do not rely on clients hiding fields or omitting fields from forms. Negative tests must send forbidden fields directly and verify they do not change data.

## 3. Contract testing on provider and consumer sides

There are two complementary perspectives:

- **Provider contract test:** verifies that the actual API server complies with the published contract.
- **Consumer-driven contract test:** consumers describe the requests/responses they depend on; the provider runs verification to ensure changes do not break registered consumers.

A workflow may include:

1. The consumer defines required interactions without describing the full implementation.
2. Contracts are versioned and stored in a repository or contract broker.
3. The provider runs verification against its implementation/build candidate.
4. CI checks whether the provider satisfies the interactions of supported consumers.
5. The release pipeline verifies compatibility with deployed and upcoming versions.

Contract tests catch mismatches before production, but do not replace integration or security tests. A contract may confirm `GET /orders/123` returns `200` for a fixture without checking whether a user from another tenant can read that order. Tests by principal, tenant, and object must be added.

### 3.1. Consumer contracts should focus on used behavior

Do not record every response field if a consumer does not use it; overly detailed contracts make it hard for the provider to evolve implementations. Conversely, fields/semantics the consumer actually relies on must be tested. For example:

- Mobile app uses `order.id`, `order.status`, and `ETag`.
- Billing service relies on `paymentId`, `amount`, and idempotency semantics.
- Webhook consumer depends on event ID, timestamp, and signature headers.
- Admin portal needs the `ACCESS_DENIED` error code to show a permission-request flow.

Contracts must explicitly record security-critical behavior even if consumers cannot verify it with schemas alone. Specific security expectations can be kept in the provider's test suite.

### 3.2. Provider verification must use real implementations at the appropriate level

Mocking every dependency in provider contract tests can keep tests green even when the controller, filter chain, or actual serialization is broken. Use a test slice or application context sufficient to run routing, security filters, validation, exception mapping, and serialization. External dependencies can be replaced with controlled stubs, but the authentication/authorization logic under test must be real.

### 3.3. Contract compatibility when changing schemas

| Change | Compatibility | What to test |
|---|---|---|
| Add optional response field | Usually additive, though strict clients may fail | Consumer parsers and unknown field behavior |
| Remove response field | Breaking for consumers using the field | Contract references and usage telemetry |
| Add optional request field | Usually additive if default is safe | Old/new server and default semantics |
| Add required request field | Breaking | Consumer migration and validation errors |
| Change type or format | Usually breaking | Generated SDKs, parsers, and boundary values |
| Add enum value | Can break strict enum clients | Unknown enum handling |
| Remove enum value | Breaking | Consumer switch/logic |
| Change null/default semantics | Can alter behavior while schema stays valid | Missing/null/empty tests |
| Add required scope | Breaking on security contract | Token claims and authorization tests |
| Remove sensitive field | May require breaking change for security | Data exposure regression and migration |

Do not conclude compatibility from schema diffs alone. Review authentication, permissions, status codes, retry behavior, rate limits, and side effects as well.

## 4. Positive tests and negative tests

Positive tests verify that valid, authorized, and properly state-aligned requests are processed. Negative tests verify that requests violating one or more conditions are safely rejected.

| Test type | Question | Example |
|---|---|---|
| Positive | Can a valid caller perform a granted action? | User A updates order A in tenant A |
| Authentication negative | Are requests without credentials or with invalid credentials rejected? | Missing, expired, invalid signature, wrong audience |
| Function authorization negative | Is a user missing permission rejected? | `orders:read` calls refund |
| Object authorization negative | Is a user with function permission blocked on out-of-scope objects? | Tenant A reads tenant B's order |
| Field authorization negative | Can the client write/read out-of-scope fields? | Sending `ownerId`, `role`, `internalNote` |
| Validation negative | Are schema-invalid or out-of-bounds inputs rejected? | Unknown enum, overly long string, excessive page size |
| Business negative | Are invalid state transitions blocked? | Cancelling an already shipped order |
| Abuse negative | Are costly or repetitive requests limited? | Overly large batch, quota exhausted |
| Protocol negative | Are wrong content types/headers/methods rejected properly? | `text/plain` when only JSON is accepted |

A suite containing only positive paths easily misses BOLA/IDOR, mass assignment, privilege escalation, replay, or resource exhaustion. For each sensitive operation, define at least one valid case and rejection cases representing its trust boundaries.

## 5. Negative test matrix for authentication

Testing authentication is not just "no token gives 401". Credentials/tokens must be verified against the exact profile.

| Scenario | Expected outcome |
|---|---|
| No credentials | `401` or challenge per contract; no side effects |
| Malformed bearer token | Rejected; no fallback to another identity |
| Invalid JWT signature | Rejected |
| `alg=none` or algorithm outside allowlist | Rejected |
| Untrusted issuer | Rejected |
| Audience not meant for this API | Rejected |
| Expired token | Rejected per clock-skew policy |
| Token not yet valid | Rejected |
| Non-existent Key ID or revoked key | Rejected or handled per key rotation policy |
| Opaque token introspection timeout | Do not default token to valid |
| Disabled/rotated API key | Old credential rejected after effective timestamp |
| mTLS certificate wrong SAN/expired/revoked | Handshake or application authentication rejected |
| Valid token but disallowed principal type | Rejected per endpoint contract |

Tests must verify both response and side effects. For example, an invalid token does not merely return `401`; it must also not create jobs, write outbox events, update data, or call downstream providers.

## 6. Negative test matrix for function and object authorization

Authorization must be tested at both function and object levels. A user holding `orders:read` permission still must not read every order in the system.

### 6.1. Function-level authorization

- Anonymous calls an endpoint requiring login.
- Regular user calls an admin endpoint.
- Service account calls an action outside its audience/scope.
- Read-only role calls create/update/delete.
- User with `orders:read` calls `orders:refund`.
- Role has been revoked, yet old token/cache remains active.

The expected outcome is deny per contract (`403` or appropriate response masking), no side effects, and an audit event per policy.

### 6.2. Object-level authorization

Prepare at least two tenants and multiple actors:

```text
Tenant A: user A1, user A2, order A-100
Tenant B: user B1, order B-200
Platform: operator P1 with limited support permissions
```

Test cases:

- User A1 reads/updates order A-100 per granted permissions: allow.
- User A1 changes ID to B-200: deny or `404` per policy.
- User A1 sends `tenantId=B` in body/query/header: server does not change tenant scope to that value.
- User A1 calls bulk/export endpoint with a list containing both A-100 and B-200: does not return or process cross-tenant objects.
- User A1 accesses nested resources of B-200 such as `/orders/B-200/attachments`: deny.
- User A1 uses search/filter endpoints to find tenant B objects: no results leaked.
- Operator P1 only accesses data per support grant, ticket, time window, and audit policy.

Do not only test `GET /{id}`. Check lists, search, exports, batches, nested resources, download URLs, GraphQL resolvers, and background jobs. An endpoint might hide an object on the detail route while leaking it through aggregate counts or exports.

### 6.3. Property-level authorization

Prepare different roles and verify fields:

- Regular user cannot update `ownerId`, `tenantId`, `role`, `isAdmin`, `approvedAt`, or `balance`.
- User does not receive `internalRiskScore`, secret references, or private metadata in responses.
- Read-only fields cannot be changed via PATCH/PUT.
- Sensitive fields are returned only to appropriate roles/permissions.
- Disallowed fields are not silently ignored if the contract requires rejection.

Assert both the response JSON and database state to catch cases where the API omits a field from the response while still saving the client-submitted field.

## 7. Negative tests for schema and validation

Schema tests must check data types, formats, boundaries, and nested structures.

| Group | Test input | Expected outcome |
|---|---|---|
| Required | Missing required field | `400/422` per contract |
| Type | String instead of integer/object | Rejected, no unsafe coercion |
| Nullability | `null` in non-nullable field | Rejected |
| Length | String exceeding `maxLength` | Rejected before expensive processing |
| Numeric boundary | Negative/excessively large value | Rejected per range |
| Enum | Value outside enum | Rejected or unknown handled per contract |
| Format | Malformed UUID/date/email/URI | Rejected or explicitly normalized |
| Unknown field | Sending `isAdmin`, `tenantId`, internal fields | Rejected or ignored per contract, never bound without authorization |
| Nested object | Overly deep nesting or too many properties | Depth/count limited |
| Array/batch | Too many elements or duplicate items | Rejected/limited per contract |
| Content type | `text/plain`, XML, or unsupported media type | `415 Unsupported Media Type` |
| Body size | Payload exceeds limit | `413 Content Too Large` |
| Encoding | Invalid UTF-8 or malformed JSON | Safely rejected |

### 7.1. Boundary-value testing

For each limit, test these points:

- Value just below the limit.
- Value equal to the limit.
- Value just above the limit.
- Empty, `null`, negative, zero, or very large values depending on data type.

For example, `pageSize` max 100: test 99, 100, 101, 0, -1, string `"100"`, and very large values. Do not test only a single out-of-bounds value.

### 7.2. Parser differential

Components like gateways, frameworks, JSON parsers, and downstream services may interpret requests differently. Test duplicate JSON keys, content-length mismatches, conflicting transfer encodings, encoded path separators, Unicode normalization, and repeated headers if the stack can encounter them. The goal is to detect cases where the gateway inspects one value while the application processes another.

Only run anomalous protocol tests in controlled test environments, with resource limits and matched to the capabilities of the proxy/framework in use.

## 8. Negative tests for business rules and state transitions

A request with a valid schema and caller permission can still be invalid under business state. The API must check transitions server-side and test edge states.

Example order lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED
    CONFIRMED --> PROCESSING
    PROCESSING --> SHIPPED
    DRAFT --> CANCELLED
    CONFIRMED --> CANCELLED
    SHIPPED --> DELIVERED
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Negative tests can include:

- Cancelling an order already `SHIPPED` or `DELIVERED` if the contract disallows it.
- Confirming an order already `CANCELLED`.
- Refunding a payment not yet captured or already fully refunded.
- Modifying an issued invoice when the workflow requires a credit note.
- Sending the same command twice with different operation IDs to verify business invariants still block duplicates if the business allows only one execution.
- Updating based on a stale version/ETag to test optimistic concurrency (`409` or `412`).
- Performing an action after an object is locked, tenant is suspended, or consent is revoked.

Negative tests must verify the database is unchanged, outbox emits no wrong events, downstream is not called, and audit logs the right decision. Status code alone is insufficient proof that the request was completely blocked.

## 9. Negative tests for resource consumption and API abuse

APIs can be abused even with schema-valid requests. Testing must verify limits on quantity, complexity, and cost are enforced.

| Surface | Negative test | Expected outcome |
|---|---|---|
| Pagination | `pageSize` above maximum or fake cursor | Rejected/limited; no unbounded query |
| Batch | Item count above limit | Rejected before ambiguous partial processing |
| Search | Overly complex filters, sorts, or joins | Complexity/timeout limits enforced |
| GraphQL | Excessive query depth/alias/complexity | Blocked before expensive resolvers |
| Upload | Oversized file or unsupported MIME | `413/415`; no lingering partial files |
| Export | Too many concurrent jobs for the same tenant | Concurrency/quota enforced |
| Rate limit | Requests exceeding per-key/per-tenant budget | `429` per contract, appropriate `Retry-After` |
| Retry | Client retries continuously after timeout/429 | Backoff, idempotency, and retry budget prevent storms |
| Async queue | Enqueueing exceeds queue budget | Rejected or clear backpressure status returned |
| SSRF | URL pointing to private/link-local or internal redirect | Fetch opens no connection to forbidden destinations |

Resource abuse tests must not generate uncontrolled load against production. Use test environments, bounded request counts, synthetic data, and canaries to measure limits without impacting real systems.

## 10. Contract for error responses

Error responses are part of the contract and must be verified like success responses. Each error should have a stable status, public code, format, and semantics.

Abbreviated Problem Details example:

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_FAILED",
  "traceId": "01J...",
  "errors": [
    {
      "field": "pageSize",
      "code": "OUT_OF_RANGE"
    }
  ]
}
```

Do not return rejected values, tokens, SQL, stack traces, filesystem paths, internal class names, or raw upstream bodies. Error field paths should be public contract names, not necessarily internal entity properties.

### 10.1. Test error mapping

- Authentication failures map properly to `401` and required challenges.
- Authorization denies map properly to `403` or `404` per information-hiding policy.
- Validation failures map properly to `400/422` per contract.
- State conflicts map appropriately to `409` or `412`.
- Rate/quota limits map to `429` and `Retry-After` if applicable.
- Oversized payloads map to `413`.
- Unsupported media types map to `415`.
- Unavailable dependency/security decisions are never disguised as allow or validation success.

Tests should verify the error body conforms to schema and contains no sensitive data. If the server returns multiple error codes, clients must handle unknown codes per the contract instead of crashing or falling back to a less-protected path.

### 10.2. Information hiding and enumeration

If the API uses `404` to hide cross-tenant objects, tests for a non-existent object and an existing-but-unauthorized object must have equivalent public behavior per policy. Do not let messages, response sizes, or headers leak object existence. Internal details may still be written to controlled audit/logs.

## 11. Test side effects: do not only assert status codes

A strong negative test must prove the request was rejected before causing side effects. For example, send a refund request from a user lacking permission and assert:

- Response is deny per contract.
- Payment state did not change.
- No refund record was created.
- No outbox event requesting refund was written.
- Simulated payment provider was not called.
- No email or notification was sent.
- Audit recorded the appropriate actor, tenant, action, and reason.

For async APIs, check both the queue/outbox and downstream workers afterward. A request might return `403` at the gateway while still having enqueued a job before authorization ran; side-effect tests catch this ordering bug.

For timeouts, the outcome may be ambiguous: the server committed while the response was lost. Tests must use operation IDs/idempotency keys to verify retries do not repeat side effects and operation status reflects the actual outcome.

## 12. Test data and tenant isolation

Security tests need fixtures reflecting real trust boundaries. Creating only one user and one tenant makes cross-tenant bugs hard to detect.

A useful fixture:

| Principal | Tenant | Role/permission | Object |
|---|---|---|---|
| `user-a1` | Tenant A | Reader | Order A-1 |
| `user-a2` | Tenant A | Editor | Order A-2 |
| `user-b1` | Tenant B | Reader | Order B-1 |
| `admin-a` | Tenant A | Tenant admin | Orders A |
| `service-x` | Scoped service | `orders:read` | Only granted resources |
| `operator-p` | Platform | Limited support grant | Objects per ticket/time window |

The test matrix should include same-tenant allowed, same-tenant insufficient permission, cross-tenant deny, object missing, revoked permission, expired delegation, and support access outside grant. Using hard-to-guess IDs does not replace authorization; test both UUIDs and sequential IDs if the API supports them.

Do not use production PII or secrets in fixtures. Generate synthetic data, short-lived test tokens, and CI-dedicated credentials. Clean up data after tests so fixtures do not linger out of scope.

## 13. Contract testing with Spring Boot

One approach is to test endpoints through `MockMvc` or `WebTestClient` with the actual security filter chain, validation, and exception mapping. The example below illustrates testing an unauthenticated request:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderContractSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void updateOrderRequiresAuthentication() throws Exception {
        mvc.perform(patch("/v1/orders/{id}", "order-a-1")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"status":"CONFIRMED"}
                    """))
            .andExpect(status().isUnauthorized());

        // Also assert that no order update/outbox event was created.
    }
}
```

Test object authorization with an authenticated principal belonging to another tenant:

```java
@Test
@WithMockUser(username = "user-a1", authorities = "orders:read")
void cannotReadOrderFromAnotherTenant() throws Exception {
    mvc.perform(get("/v1/orders/{id}", "order-b-1"))
        .andExpect(status().isNotFound()); // if the API masks cross-tenant objects
}
```

The `@WithMockUser` example only illustrates principal/authorities in tests; it does not prove JWT signature, issuer, audience, or claim mapping work. Real token tests must create JWTs signed by a test key and pass through the resource server filter. Similarly, status `404` depends on the API's information-hiding policy; if the contract uses `403`, test according to the published contract.

### 13.1. Schema/contract tests in CI

CI can run:

1. OpenAPI lint to detect operations missing response/security metadata.
2. Schema validation for request/response fixtures.
3. Provider contract verification.
4. Consumer-driven contract verification for supported clients.
5. Negative security tests through the filter chain and service layer.
6. Compatibility diff between the current contract and the previous release.

Do not merely check whether the OpenAPI file parses. Verify that the contract matches the implementation and that sensitive endpoints do not declare `security: []` or miss error responses due to copy-paste errors.

## 14. Fuzzing and property-based testing

Example-based tests check selected inputs. Fuzzing and property-based testing generate many inputs or operation sequences to uncover edge cases the test author did not anticipate.

You can fuzz:

- JSON parsers, nested objects, duplicate keys, and Unicode.
- Path/query parameters, percent encoding, and identifier formats.
- String lengths, number ranges, array sizes, and enums.
- Repeated headers, oversized headers, and content negotiation.
- Filter/sort expressions and query complexity.
- State transition sequences and request concurrency.
- JWT claim combinations in the test verifier.
- Idempotency keys, replay events, and version ordering.

Property-based tests should check invariants rather than just a specific response. For example:

- No request from tenant A reads or modifies a tenant B object.
- No server-managed field changes from a regular user's request DTO.
- Aggregate version never decreases after any valid event sequence.
- The same operation ID does not create multiple side effects.
- Requests exceeding maximum body/page/batch do not trigger expensive processing.
- Callers without permission do not create records, events, or downstream calls.

Fuzz tests need time limits, memory limits, and seeds to reproduce failures. When a failure is discovered, save the minimized input as a regression fixture. Do not run unbounded fuzzing on production.

## 15. Compatibility and version lifecycle testing

Contracts evolve over time. Each release must know which changes are additive, breaking, or security-mandated.

### 15.1. Check for breaking changes

Compare the current OpenAPI/schema against the released version. Detect:

- Removing/changing routes or methods.
- Removing response fields or changing types/formats.
- Adding required request fields.
- Changing enum/default/null semantics.
- Changing error status/codes or response media types.
- Changing security schemes, issuer/audience, scopes, or permissions.
- Reducing limits or changing pagination/retry semantics.

Schema diff tools do not understand all behavior, so manual review and consumer contract verification are required. A change may be flagged as technically breaking yet need immediate execution due to a vulnerability; in that case, prepare a migration/incident plan rather than keeping a security flaw.

### 15.2. Parallel testing of old and new versions

During deprecation, test both v1 and v2:

- V1 clients still receive the old contract within the published scope.
- V2 clients receive the new schema/semantics.
- Both versions enforce current authentication, object authorization, tenant isolation, and data protection.
- No fallback route causes v2 to deny while v1 allows the same action against policy.
- Sensitive fields that were removed do not reappear in the old version.
- Sunset endpoints are explicitly rejected after the end-of-support date.

Do not leave a security bypass in an old version just because clients have not migrated yet. When urgent revocation is needed, tests must verify old credentials/endpoints are disabled at the policy deadline.

### 15.3. Consumer inventory

Maintain consumer ID, owner, version, environment, and active contract. Telemetry can show which clients are calling endpoints, but do not log tokens or API key secrets for identification. For integrations running on long schedules, test and confirm across real cycles rather than concluding usage has ended from just a few days without traffic.

## 16. Test pyramid for API contracts and security

Not every case requires an end-to-end test. Use multiple test layers with clear goals:

```text
             /\
            /  \       End-to-end / deployed smoke
           /----\      Gateway, TLS, identity, routing, real flow
          /      \
         /--------\    Integration / provider contract
        /          \   Filter chain, DB, queue, serialization
       /------------\
      /              \  Unit / schema / policy tests
     /________________\ DTO, validator, decision rules, invariants
```

| Layer | Goal | Example |
|---|---|---|
| Unit | Small, fast rules and many cases | Validators, permission mapping, state transitions |
| Schema/contract | Requests/responses match contract | OpenAPI schemas, error bodies, consumer interactions |
| Integration | Components work together properly | Spring Security filters, repository tenant scope, transaction/outbox |
| End-to-end | Behavior through gateway and deployment | TLS, auth, CORS, rate limits, routes, and downstream |
| Deployed smoke | Verify post-release configuration | Anonymous denied, cross-tenant denied, health and error contracts |

Unit tests do not prove security filters are wired properly. Integration tests do not always catch wrong proxy/gateway rewrites. Too many end-to-end tests are slow and hard to diagnose. Pick the layer suited to the failure mode.

## 17. Anti-patterns in contract and security testing

| Anti-pattern | Why insufficient | How to improve |
|---|---|---|
| Only testing `200 OK` | Fails to test permissions and negative paths | Have an allow/deny matrix by actor/object |
| Only testing through the UI | Client validation can be bypassed | Call the API directly in tests |
| Mocking authorization to always allow | Does not test real policy | Use the real policy engine or an appropriate test slice |
| Using a single tenant | Does not detect cross-tenant access | Multi-tenant and multi-object fixtures |
| Asserting status without checking DB | Request may return an error after creating side effects | Assert DB, outbox, queue, and provider stubs |
| Using production tokens/PII | Leaks credentials/data | Separate test identities and synthetic data |
| Only validating the OpenAPI file | Spec can drift from implementation | Provider verification and runtime tests |
| Only testing the controller | Bypasses gateway, filter chain, or workers | Test entry points and key end-to-end flows |
| Ignoring old versions | Legacy routes can become bypasses | Security regression across all supported versions |
| Non-deterministic tests | Flakiness causes teams to ignore failures | Controlled clocks/test data/network stubs |
| Negative tests only checking response body | May miss events/downstream calls | Assert zero side effects |
| Unbounded fuzzing | Can overload CI/test environments | Time/memory budgets and reproducible seeds |

### 17.1. Avoid mocking the security boundary under test

If the goal is to test JWT validation, do not mock `JwtDecoder` to always return a valid principal. If the goal is object authorization, do not mock the repository to always return an object belonging to the current tenant. You can mock external identity providers or partner APIs, but trust decisions of the service under test must run for real at the appropriate level.

### 17.2. Test clocks, key rotation, and caches

Token expiry, signature key rotation, permission revocation, and idempotency retention depend on time. Use controllable clocks/test keys/test caches to verify exact moments before, during, and after validity windows. Avoid long sleeps that make tests slow and flaky.

## 18. CI/CD pipeline and release gates

Contract and negative tests should run across multiple stages:

1. **Pull request:** OpenAPI lint, schema validation, unit tests, and core security negative tests.
2. **Build candidate:** provider contract verification, consumer-driven contracts, integration tests, and schema compatibility diffs.
3. **Pre-release:** tests through gateway/staging, token profiles, tenant isolation, rate limits, error responses, and async side effects.
4. **Canary:** smoke tests with dedicated test identities, observing error rates, deny rates, and side effects.
5. **Post-deploy:** verify new endpoints, security filters, config, version routing, and audit.
6. **Scheduled regression:** rerun high-risk security scenarios and check drift between contract and runtime.

Release gates should block when:

- Sensitive endpoints lack authentication declarations or have unintended default-allow policies.
- Consumer contracts are broken without a version/migration plan.
- Cross-tenant/object authorization tests fail.
- Sensitive fields appear in unauthorized responses.
- Negative tests create side effects despite rejected responses.
- Error responses leak tokens, secrets, SQL, or stack traces.
- Important rate/resource limits are bypassed.
- Security regressions appear in still-supported older versions.

Do not turn every schema diff into an absolute release blocker. Classify by severity, consumer impact, and security impact; exceptions require an owner, rationale, expiration, and approval per process.

## 19. Actionable test result reporting

A test failure should report:

- Contract/operation ID and API version.
- Principal, role, tenant, and object fixture (without secrets).
- Redacted request shape.
- Expected status/error code and actual outcome.
- Observed side effects: database rows, outbox events, queue messages, downstream calls.
- Correlation/trace ID of the test run.
- Build/commit/schema version.

Do not put bearer tokens, API keys, passwords, or real PII into test reports. If a failure could disclose cross-tenant data, classify by security severity and restrict access to CI artifacts.

## 20. Contract, schema, and negative testing review checklist

- [ ] Every endpoint has a contract for route/method, request/response, errors, and version.
- [ ] Authentication schemes and token requirements are clearly documented.
- [ ] Function, object, tenant, and field authorization have dedicated tests.
- [ ] Schemas define required/optional/null, type, format, enum, and boundaries.
- [ ] Unknown fields and mass assignment are controlled.
- [ ] Body, batch, pagination, query complexity, and file size have limits.
- [ ] Error responses are stable, do not leak implementation details, and do not create enumeration oracles.
- [ ] Consumer/provider contract verification runs in CI.
- [ ] Negative tests cover anonymous, invalid token, wrong scope, cross-tenant, and field access.
- [ ] Business state transitions, concurrency, and idempotency are tested.
- [ ] Tests verify zero side effects when requests are denied or fail validation.
- [ ] REST, GraphQL, batch, webhook, async consumers, and admin entry points have appropriate security coverage.
- [ ] SSRF, retries, quotas, and resource abuse are tested on relevant endpoints.
- [ ] Schema/version compatibility is tested against supported consumers.
- [ ] Tests use synthetic data, test credentials, and do not log secrets.
- [ ] Appropriate unit, contract, integration, end-to-end, and deployed smoke tests exist.
- [ ] Fuzz/property tests have bounds, seeds, and regression fixtures.
- [ ] CI release gates block security regressions and have an audited exception process.

The contract describes what the provider commits to; schemas check data structure; negative tests prove requests outside permitted conditions are rejected. When these three layers are combined with tests for authentication, object/field authorization, business invariants, and side effects, APIs can evolve over their lifecycle while maintaining compatibility and security boundaries. The quality of a test suite lies not in the number of `200` responses, but in proof that valid flows work and invalid flows cannot read data or mutate state without authorization.
