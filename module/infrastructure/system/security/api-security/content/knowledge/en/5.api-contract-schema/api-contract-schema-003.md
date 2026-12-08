# Validate responses to prevent out-of-contract field exposure

An API contract describes the data an endpoint commits to exchanging with clients. For responses, the contract specifies which fields are allowed to appear, their data types, nested structures, and the conditions for each response variant. Validating responses against the contract helps detect internal or sensitive fields returned unintentionally.

This is part of API security per endpoint and data object. HTTPS protects data in transit; authentication identifies the caller; authorization determines which resources the caller may access. Those layers still do not guarantee that a response contains only the necessary data. An endpoint might properly verify permission to read an order yet accidentally serialize the entire entity, exposing internal notes, tenant identifiers, payment information, or operations-only attributes.

## 1. Why responses must be checked

Field exposure flaws commonly arise when an application's internal data structure is used directly as its public structure. For instance, a database entity may hold many attributes for internal business processing, while the client only needs a small subset of them.

| Internal data | Risk if exposed externally |
|---|---|
| `passwordHash`, `passwordResetToken`, `mfaSecret` | Assists account takeover or leaks authentication secrets. |
| `isAdmin`, `internalRole`, `permissionFlags` | Exposes authorization structure or internal state; clients might mistakenly treat it as trustworthy data. |
| `tenantId`, `ownerId`, `internalAccountId` | Discloses internal identifiers or cross-customer linkage information. |
| `riskScore`, `fraudReviewNote`, `moderationComment` | Reveals staff-only assessments or internal notes. |
| `createdByIp`, `debugInfo`, `stackTrace` | Exposes personal data, implementation details, or information aiding attacks. |
| `paymentProviderPayload`, `accessToken` | Leaks payment data or credentials for other services. |

Not every out-of-contract field is a secret. However, fields appearing outside the contract can still leak data, expand the attack surface, break client assumptions, or turn internal data into a public interface that is difficult to revoke. Therefore, the safe principle is to return only the fields that are necessary and permitted.

### 1.1. Common root causes

- Controllers return ORM entities or objects directly instead of a separate response model.
- Serializers automatically export all public properties or getters.
- Responses are constructed from `Map`, dynamic `Object`, or data merged from multiple sources without an allowlist.
- A new field is added to an internal model and automatically appears in JSON.
- Nested objects are serialized in full even though the endpoint only needs a few attributes.
- Role-, tenant-, or business-state-based rules fail to strip sensitive fields properly.
- Error handlers return stack traces, query strings, file paths, or debug info.

Checking resource access permission and checking which fields are allowed to appear are two different tasks. A user may be permitted to view an order without being permitted to view the fraud investigation notes on that order.

## 2. Designing response contracts with an allowlist

A good response schema clearly describes the endpoint's public structure. Each object should list the allowed properties, data types, and nested structures. With JSON Schema, `additionalProperties: false` can be used to reject undeclared properties. Without this rule, JSON Schema typically allows extra properties.

Example OpenAPI contract for an order response:

~~~yaml
paths:
  /orders/{orderId}:
    get:
      responses:
        '200':
          description: Permitted order information
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'

components:
  schemas:
    OrderResponse:
      type: object
      additionalProperties: false
      required:
        - id
        - status
        - total
        - items
      properties:
        id:
          type: string
        status:
          type: string
          enum: [PENDING, PAID, SHIPPED, CANCELLED]
        total:
          type: number
          minimum: 0
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItemResponse'
    OrderItemResponse:
      type: object
      additionalProperties: false
      required: [productName, quantity]
      properties:
        productName:
          type: string
        quantity:
          type: integer
          minimum: 1
~~~

This contract exposes only the order ID, status, total, and item list with product names and quantities. Fields such as `fraudReviewNote`, `paymentProviderPayload`, or `internalRiskScore` do not belong to the schema and must be caught if they appear in a response.

### 2.1. Rules to specify

When designing a schema, define:

- **Property list:** which fields are allowed to appear in the endpoint's response.
- **Data types:** string, integer, number, boolean, array, or object.
- **Required:** which fields must be present.
- **Nullable:** whether a field may hold a null value.
- **Limits:** string length, min/max numeric values, array item counts, and formats.
- **Nested objects:** dedicated schemas for each substructure; do not leave child objects open-ended unintentionally.
- **Response variants:** `oneOf`, `anyOf`, or discriminator cases must clearly constrain fields for each variant.
- **Headers and content types:** which public headers may appear and which media types are supported.

`required` only requires a property to be present; it does not automatically mean the property cannot be null. Nullable rules must match the OpenAPI/JSON Schema version used by the project. Likewise, `additionalProperties: false` must be applied to each nested object that needs to be closed; closing only the outer object does not automatically close inner objects.

### 2.2. Be careful with composed and extensible schemas

When using `allOf`, `oneOf`, `anyOf`, or schema inheritance, understand the project's JSON Schema dialect and OpenAPI version. Placing `additionalProperties: false` inside one branch of `allOf` can cause properties declared in another branch to be treated as unknown properties. With OpenAPI 3.1 and its matching JSON Schema version, `unevaluatedProperties: false` may be more appropriate for certain composed structures; verify support in your validator. Do not copy a closed schema configuration without testing it against valid responses.

Closed schemas help catch out-of-contract fields, though they also affect compatibility strategies. If an API needs to expand, update the contract intentionally, assess existing clients, and manage versions per policy. Do not leave every object open just to avoid errors when adding fields; doing so removes the signal that catches unexpected data exposure.

## 3. Separating response models from internal entities

The most important defense is to never serialize persistence objects or domain entities directly into public responses. Create dedicated response DTOs (Data Transfer Objects) for each endpoint or group of endpoints sharing a contract. A DTO acts as an application-layer allowlist: only declared and explicitly mapped fields can leave the boundary.

Unsafe example:

~~~java
@GetMapping("/orders/{id}")
public OrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

If the serializer inspects getters on `OrderEntity`, attributes added later can automatically appear in JSON. The output also depends on annotations and serializer settings, making control based solely on entity structure fragile.

Example using a response DTO:

~~~java
public record OrderResponse(
    String id,
    String status,
    BigDecimal total,
    List<OrderItemResponse> items
) {}

public record OrderItemResponse(
    String productName,
    int quantity
) {}

@GetMapping("/orders/{id}")
public OrderResponse getOrder(@PathVariable String id) {
    OrderEntity order = orderService.getVisibleOrder(id);

    List<OrderItemResponse> items = order.getItems().stream()
        .map(item -> new OrderItemResponse(
            item.getProductName(),
            item.getQuantity()
        ))
        .toList();

    return new OrderResponse(
        order.getPublicId(),
        order.getPublicStatus(),
        order.getTotal(),
        items
    );
}
~~~

This example illustrates explicit mapping. `getVisibleOrder` must perform or invoke appropriate ownership/tenant checks; DTOs do not replace authorization. Mappers must also avoid copying an entire entity or using automatic reflection such as "every field with a matching name gets exposed" without a clear allowlist.

### 3.1. Why not rely solely on field-hiding annotations

Annotations like `@JsonIgnore`, `@JsonView`, or visibility configurations can be helpful, but they should not serve as the sole boundary between internal and public data:

- A new field might be added without the protective annotation.
- Another endpoint might use a different view or serializer and accidentally export the field.
- Global configuration changes can alter serialization behavior across many endpoints.
- Derived getters or ORM relationships can produce unexpected extra data.
- Annotations on an entity can affect internal flows that legitimately need those fields.

Dedicated DTOs with explicit mapping establish a boundary that is much easier to review. Serializer annotations should supplement the contract, not replace contract design and response testing.

### 3.2. Controlling dynamic objects and nested data

Types such as `Map<String, Object>`, `JsonNode`, `Object`, or arbitrary extension fields weaken property control. If business needs truly require dynamic fields, define a dedicated namespace or schema for the extension section, constraining value types, sizes, and key names. Never pass a raw object from an internal service or database directly into a response.

For collections and nested objects, verify recursively. A response might match the outer schema while `customer`, `payment`, or `metadata` contains sensitive fields. Every element in an array must also conform to the item schema.

## 4. Field-level authorization

A contract describes the response shape; authorization decides whether a specific caller is permitted to view each piece of data. Both mechanisms must work together.

For example, an endpoint might return order information to:

- The customer who owns the order: order ID, status, total, and permitted shipping address.
- Support staff: additional information needed to handle inquiries.
- Fraud investigators: selected risk signals according to approved permissions and purpose.

Do not return all fields and expect the client to hide fields the user is not allowed to see. Once data is sent to a browser or client app, it is outside the trust boundary even if the UI does not display it.

Two approaches are commonly used:

1. **Separate contracts/DTOs by use case or role:** suitable when user groups have clearly distinct field sets. Each response type has its own schema and tests.
2. **Policy-driven projection:** used when the field set varies by permission, tenant, or state. The server evaluates policy before building the response and populates only allowed fields in the DTO.

Do not take roles from the request body or query parameters to decide which fields to return. Permissions must come from the authenticated identity and server-side policy. If a field is allowed for staff but disallowed for customers, test both principals against the same resource.

In particular, sensitive fields may be disallowed in certain business states. For example, shipping tracking details might appear only after an order is confirmed; investigation info is visible only to authorized teams. These conditions must be captured in policies and tests, not only in static schemas.

## 5. Where to validate responses in the application

A typical processing flow:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Authentication]
    B --> C[Resource and function authorization]
    C --> D[Read required data]
    D --> E[Map to response DTO]
    E --> F[Serialize to JSON]
    F --> G[Validate contract/schema]
    G -->|Valid| H[Send response]
    G -->|Invalid| I[Block response and record security event]
~~~

Checks can be placed at multiple layers:

- **Compile-time or mapping review:** explicit DTOs prevent many unintended fields right from design.
- **Mapper unit tests:** verify mappers copy only allowed fields and handle all states properly.
- **Post-serialization response tests:** inspect the actual JSON produced by the serializer, since annotations and configurations can alter output compared to the DTO.
- **Contract tests/API tests:** send HTTP requests and validate responses against the published schema.
- **Runtime response validation:** for high-risk endpoints or data, validate the serialized payload before sending it out.

Runtime validation adds CPU overhead and may require buffering the response. Weigh payload size, latency, streaming, and risk level. For streaming responses or large files, buffer-based validators may be unsuitable; instead, design dedicated controls for the format and stream. Regardless of whether runtime validation is enabled, HTTP-layer tests must verify real responses.

If runtime validation fails, do not send the contract-violating payload to the client. Return a standardized server error containing no internal response data, and emit an event for investigation. Do not log the full payload, since the payload itself may contain sensitive data.

## 6. Building a test suite to detect out-of-contract fields

Tests must cover both valid responses and leak-prone cases. Do not only assert that expected fields are present; verify that disallowed fields are absent.

### 6.1. Test categories to include

| Category | Cases to verify |
|---|---|
| Out-of-contract fields | Response does not contain `passwordHash`, `internalNote`, `tenantSecret`, or other internal fields. |
| Nested objects | No extra fields inside customer, item, payment, metadata, or individual array items. |
| Role-based fields | Customers, support staff, and admins receive only fields permitted by their policies. |
| Tenant/object fields | A user in tenant A receives no attributes or linked data belonging to tenant B. |
| Null and missing fields | Required, nullable, and omit/null rules are enforced accurately. |
| Response variants | Each `oneOf` or discriminator branch contains only fields belonging to that variant. |
| Error responses | No leaked stack traces, SQL statements, tokens, internal paths, or debug context. |
| Headers and content types | No debug or internal headers outside the public contract. |
| API versions | Older version responses do not silently emit new fields outside their published schema. |

### 6.2. Example testing actual JSON

An API test can check both required fields and prohibited fields:

~~~java
@Test
void orderResponseContainsOnlyPublicFields() throws Exception {
    mockMvc.perform(get("/orders/order-123")
            .with(user("customer-a")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").exists())
        .andExpect(jsonPath("$.status").exists())
        .andExpect(jsonPath("$.total").exists())
        .andExpect(jsonPath("$.passwordHash").doesNotExist())
        .andExpect(jsonPath("$.fraudReviewNote").doesNotExist())
        .andExpect(jsonPath("$.paymentProviderPayload").doesNotExist())
        .andExpect(jsonPath("$.items[0].internalCost").doesNotExist());
}
~~~

This is a Spring MockMvc example; fixtures, principals, and paths should be adapted to the project. `doesNotExist` assertions are helpful for known sensitive fields, but they can miss a newly added unexpected field. Combine them with closed schema validation to reject any undeclared property.

### 6.3. Schema testing on serialized responses

With OpenAPI or JSON Schema contracts, a validator can check the actual body. Test flow:

1. Call the endpoint with a specific principal and test data.
2. Capture status code, content type, headers, and JSON body.
3. Select the schema matching the method, path, status code, and media type.
4. Validate the entire JSON payload, including nested objects and array items.
5. On failure, report the JSON path of the invalid property, e.g., `$.items[0].internalCost`.
6. Do not include sensitive property values in test logs or CI reports.

Include tests for `200`, `201`, `204`, and all defined error responses. A `204` response has no body; the validator must handle that rule rather than trying to parse empty JSON. For endpoints with multiple media types, each media type needs a corresponding contract and test.

### 6.4. Checking schema changes in CI

When a schema changes, CI should display diffs so reviewers spot new fields, removed fields, type changes, and changes to requiredness. Adding a field may be backward-compatible for some clients, yet still cause data exposure if that field was not meant to be public.

The review process should ask:

- Is the new field truly needed by clients?
- Does the field contain personal data, secrets, internal identifiers, or operational notes?
- Who is allowed to view this field? Does it vary by role, tenant, or state?
- Is the value sourced from trusted data and properly filtered?
- Have schemas, DTOs, tests, and API documentation been updated together?
- Are older-version clients affected?

## 7. Error handling and monitoring response contracts

A response validation failure indicates the application is about to send data that violates its contract. It may be caused by a faulty mapper, a serializer change, an outdated schema, or an internal field recently added to a model.

When a failure is detected:

- Block the invalid response before sending it to the client if controllable at runtime.
- Return a standardized generic error response without the invalid payload or internal details.
- Record the endpoint, API version, status code, schema version, and the JSON path of the error.
- Classify errors by violation type: extra property, missing required field, wrong type, invalid enum, or invalid structure.
- Do not log field values, tokens, personal data, or the entire response.
- Link the event to a release/commit to trace the change that caused the violation.

Metrics should focus on violation counts by endpoint, version, error type, and release. A sudden spike in the same error after deployment helps the team detect regressions. Logs and metrics must be restricted by access control, retention periods, and data protection policies regarding identifying data.

Do not silently strip unknown fields in all cases just to make a response appear valid. Automatic stripping can hide mapping bugs or leave clients with incomplete data without any signal. The right policy is to detect, block, or handle according to designed rules while alerting the API owner team.

## 8. Mistakes to avoid

- **Returning entities directly:** database schema changes can unintentionally change the public API.
- **Checking only required fields:** a response may contain all expected fields while still including extra sensitive data.
- **Hiding fields only in the UI:** data already sent to the client can still be read from the network or application memory.
- **Relying solely on `@JsonIgnore`:** annotations can be missed on new models or overridden by serializer configurations.
- **Closing only the outer schema:** extra fields can still appear in child objects or array elements.
- **Using unbounded dynamic objects:** `Map` or free-form JSON makes contracts hard to control and review.
- **Using one response for all roles:** sensitive fields may be returned to insufficiently privileged principals.
- **Believing schemas replace authorization:** a schema-valid response can still contain another user's or tenant's data.
- **Logging payloads on validation errors:** logs become an unintended store of sensitive data.
- **Ignoring error responses:** stack traces and debug info leak through error handlers more often than through success responses.

## 9. Checklist before publishing or changing an API

- [ ] Each endpoint has clear response schemas per method, status code, and media type.
- [ ] Public objects use a property allowlist; nested objects and array items also have schemas.
- [ ] Additional property rules are explicit, such as `additionalProperties: false` when a closed schema is needed.
- [ ] Response DTOs are separated from entities and internal storage models.
- [ ] Mappers place only permitted fields into responses.
- [ ] Sensitive fields are verified by role, tenant, owner, and business state.
- [ ] Tests check post-serialization JSON, not only pre-serialization DTOs.
- [ ] Tests detect extra properties, including nested properties and dynamic fields.
- [ ] Error responses contain no stack traces, tokens, SQL queries, or internal data.
- [ ] Headers and content types conform to the public contract.
- [ ] CI checks schema changes and runs contract tests before release.
- [ ] Runtime validation is considered for high-risk endpoints; failures do not leak payloads.
- [ ] Logs/metrics store no sensitive values and trace violations by endpoint, version, and release.

Validating responses against the contract turns the principle of "returning only necessary data" into a testable requirement. By combining allowlist schemas, explicit DTOs, field-level authorization, and tests on real JSON output, teams reduce the risk of internal changes accidentally becoming public API data.
