# Rejecting unknown fields when required by contract

An API typically publishes clearly which fields clients are allowed to send in a request. If an endpoint's contract accepts only `displayName` and `phoneNumber`, a request adding `role`, `isAdmin`, or a misspelled field like `phoneNubmer` must be handled according to the API's schema policy. When the contract requires a closed object (closed schema), the server must reject undeclared fields rather than silently ignoring them or binding them to a broader model.

Rejecting unknown fields catches integration errors early, reduces mass assignment risk, and prevents different layers of the system from interpreting payloads differently. However, not every API should reject all extension properties: webhooks with open metadata, proxy APIs, or contracts designed to forward extensions may need to preserve unknown fields. The decision must be explicitly expressed in the contract, applied consistently, and tested.

In API Security, input validation is a defense layer at the trust boundary. It complements authentication, object/property authorization, and business checks; it does not replace those layers. A field accepted by the schema may still be disallowed for updates by a low-privilege caller.

After this lesson, readers will be able to:

- Distinguish unknown fields, fields with wrong types, and known fields that the caller is not allowed to modify.
- Decide when a contract needs a closed schema and must reject out-of-list fields.
- Describe unknown-field rules in JSON Schema/OpenAPI.
- Configure Jackson/Spring to detect undeclared fields.
- Handle nested objects, arrays, PATCH, and other input channels consistently.
- Write tests proving non-conforming requests cause no data changes or side effects.

## 1. What is an unknown field?

An unknown field is a property appearing in a request that is not part of the schema accepted by the endpoint. For example, the contract for `PATCH /api/me` specifies:

```json
{
  "displayName": "string",
  "phoneNumber": "string"
}
```

The following request contains a field outside the contract:

```json
{
  "displayName": "An Nguyen",
  "phoneNumber": "+84900000000",
  "isAdmin": true
}
```

If the API uses a closed schema, the server returns a validation error for `isAdmin` and does not update the profile. If the API uses an open schema, extra fields may be accepted, ignored, or stored in an extension area depending on the contract. Behavior should never depend accidentally on serializer configuration or how entities are declared.

### 1.1. Distinguishing three cases

| Case | Example | Question to address |
|---|---|---|
| Unknown field | `phoneNubmer` not in schema | Does the endpoint allow extension fields? If closed schema, reject |
| Known field with wrong type/value | `quantity: "many"` when integer expected | Are type and value domain valid? |
| Known field the caller cannot write | `role: "ADMIN"` in user model | Does the caller have permission to update this property? |

A field may exist in the domain model or response model yet not belong to the request DTO of the current endpoint. For instance, `role` is a user attribute, but `PATCH /api/me` only accepts name and phone number. From the request contract's perspective, `role` is unsupported on that endpoint and should be rejected under a closed schema.

If a field is declared in the request schema yet certain roles are forbidden from updating it, that is property authorization. The server must enforce permissions on that field rather than relying solely on schema membership.

## 2. Why reject unknown fields when required by contract?

### 2.1. Catch integration errors instead of silently ignoring them

Suppose a client sends `deliveryAdressId` due to a typo. If the server ignores unknown fields, the request may return success while creating an order without a delivery address. The client believes data was saved; downstream systems proceed with defaults or unintended state.

Rejecting unknown fields surfaces errors immediately at the API boundary, helping developers fix contracts or payloads before errors propagate into business logic.

### 2.2. Reduce mass assignment and over-posting risk

If a request is bound directly to an entity having more attributes than the public DTO, attacker-added fields can slip into the model:

```json
{
  "displayName": "An Nguyen",
  "role": "ADMIN",
  "tenantId": "TENANT-OTHER",
  "accountStatus": "ACTIVE"
}
```

Rejecting unknown fields is a helpful defense layer when those fields are outside the request contract. Still, the primary defenses remain using dedicated DTOs, allowlisting writable fields, and enforcing property authorization. If an entity or DTO is overly broad and privileged fields are legally declared on it, unknown-field rejection will not stop mass assignment.

### 2.3. Prevent layers from interpreting payloads differently

In multi-tier systems, the gateway, framework, service, and message consumers may interpret the same JSON differently. One layer drops a field, another keeps it, and another binds it into an entity. Such discrepancies can cause data control flaws or validation bypasses.

An explicit unknown-field contract keeps all layers aligned on which fields are allowed, which are rejected, and how errors are structured.

### 2.4. Do not turn unknown-field rejection into a rigid rule for every API

Some contracts intentionally require extensibility, such as:

- Webhook providers sending extra metadata that consumers must store verbatim.
- Proxy APIs forwarding payloads to a target system without owning the full schema.
- Objects with an `extensions` region designed for plugins or tenant customization.
- APIs serving multiple client versions where the contract permits optional extra fields.

In these cases, model extension regions explicitly, bound size and depth, and specify which fields are forwarded or stored. Do not leave the entire root object open just to support a few extensions.

## 3. Deciding between closed schema and open schema

Before implementation, the API team should determine the contract for each endpoint.

| Request type | Usually appropriate policy | Rationale |
|---|---|---|
| Profile update with fixed DTO | Closed schema | Only a fixed list of fields is supported |
| Order creation | Closed schema | Extra fields could affect price, owner, or status |
| Permission/admin changes | Closed schema and strict allowlist | High security impact |
| Webhooks with provider-defined open metadata | Closed core schema, bounded open metadata region | Preserves needed extensions while controlling the rest |
| Proxy/forward payloads | Follow target system contract, clearly bound opaque regions | Gateway should not reinterpret payloads it does not own |
| JSON Patch | Allow only valid operation structure and policy-approved paths | Invalid paths/operations must be rejected |

Do not choose an open schema merely to make the API "flexible." Every open field expands the surface requiring parsing, validation, storage, serialization, auditing, and authorization. If extensibility is needed, introduce a dedicated property like `metadata` or `extensions` with specific rules instead of accepting arbitrary keys at the root level.

## 4. Declaring the contract in JSON Schema and OpenAPI

JSON Schema supports `additionalProperties` to specify whether an object may contain undeclared fields. With `additionalProperties: false`, the object may contain only properties explicitly described in that schema.

JSON Schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "phoneNumber": {
      "type": "string",
      "maxLength": 20
    }
  }
}
```

Under this schema, a request containing `isAdmin` is invalid. `additionalProperties: false` must be placed in the right object scope; if an object has nested objects, each child schema must also define its own policy.

### 4.1. Nested objects and arrays

Example request with a shipping address:

```json
{
  "deliveryAddress": {
    "line1": "12 Nguyen Trai",
    "city": "Ho Chi Minh City",
    "isVerified": true
  }
}
```

If the root schema is closed but `deliveryAddress` lacks a closed child schema, `isVerified` could still be accepted. Declare `additionalProperties: false` in each nested object:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["deliveryAddress"],
  "properties": {
    "deliveryAddress": {
      "type": "object",
      "additionalProperties": false,
      "required": ["line1", "city"],
      "properties": {
        "line1": { "type": "string", "maxLength": 160 },
        "city": { "type": "string", "maxLength": 80 }
      }
    }
  }
}
```

For arrays, each element also needs a schema:

```json
{
  "type": "array",
  "maxItems": 20,
  "items": {
    "type": "object",
    "additionalProperties": false,
    "required": ["productId", "quantity"],
    "properties": {
      "productId": { "type": "string" },
      "quantity": { "type": "integer", "minimum": 1, "maximum": 20 }
    }
  }
}
```

Do not close only the top-level object. Unknown fields inside nested objects or array elements can also carry privileged data.

### 4.2. Notes on `$ref`, `allOf`, and schema composition

In JSON Schema, `additionalProperties` only considers properties declared within the same schema object according to the keyword's evaluation rules. When combining multiple schemas with `allOf` or `$ref`, placing `additionalProperties: false` on one branch can cause properties declared in another branch to be rejected.

In JSON Schema 2020-12, `unevaluatedProperties: false` may be more appropriate when closing an object after all schema branches have been evaluated. Check your actual validator and schema dialect; do not swap keywords mechanically. Write tests against the fully resolved schema rather than testing fragments in isolation.

### 4.3. OpenAPI

OpenAPI describes request/response schemas for client code generation and contract validation. For example, OpenAPI 3.1 can use compatible JSON Schema definitions:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        additionalProperties: false
        required:
          - displayName
        properties:
          displayName:
            type: string
            minLength: 1
            maxLength: 80
          phoneNumber:
            type: string
            maxLength: 20
```

In OpenAPI 3.0, `additionalProperties: false` is also commonly used to express closed objects, subject to that version's schema subset semantics. The contract must stay synchronized with runtime validation: documenting a closed schema while the server silently ignores unknown fields is contract drift.

## 5. Configuring Jackson/Spring to reject unknown fields

With Spring Boot and Jackson, `FAIL_ON_UNKNOWN_PROPERTIES` can be enabled so deserialization fails when JSON contains properties absent from the target DTO.

Example configuration in `application.yml`:

```yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
```

Or equivalent `ObjectMapper` configuration:

```java
@Bean
Jackson2ObjectMapperBuilderCustomizer strictUnknownFields() {
    return builder -> builder.featuresToEnable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
}
```

Property names and application details may depend on the Spring Boot/Jackson version. Verify the actual `ObjectMapper` used by the HTTP message converters, especially when the application defines multiple mappers or custom media-type configurations.

### 5.1. Use narrow request DTOs

```java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 80) String displayName,
        @Pattern(regexp = "^[0-9+ -]{8,20}$") String phoneNumber) {
}
```

Controller:

```java
@PatchMapping("/me")
public ProfileResponse updateProfile(
        @Valid @RequestBody UpdateProfileRequest request,
        @AuthenticationPrincipal ApiPrincipal principal) {
    return profileService.updateAllowedFields(principal, request);
}
```

This DTO declares only two fields. If the client also sends `role`, Jackson can reject it right at deserialization before the controller is invoked. The service must still verify that the caller is permitted to edit their own profile and update only the attributes permitted by the DTO.

### 5.2. Avoid disabling strictness on sensitive DTOs

The following annotation tells Jackson to ignore unknown fields:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record UpdateProfileRequest(
        String displayName,
        String phoneNumber) {
}
```

If the contract requires rejecting unknown fields, this annotation contradicts the policy. Similarly, `@JsonAnySetter` can collect all unknown fields into a map; use it only when the contract has an explicitly designed extension area with clear bounds and separate validation.

Never use an entity as `@RequestBody`. Dedicated DTOs ensure unsupported fields have no direct binding path into the persistence model, even if a mapper or JSON setting changes.

### 5.3. Global vs. per-endpoint configuration?

Enabling strict unknown-field rejection globally produces consistent behavior, but it can break endpoints that legitimately need open metadata or webhook providers with extensions. If contracts differ across endpoints, you can:

- Use dedicated mappers/readers for well-defined boundaries.
- Enforce JSON Schema validators per endpoint or media type.
- Isolate open data inside a dedicated `metadata` property and open the schema only there.
- Separate webhook adapters from internal business DTOs.

Avoid having controllers manually parse JSON differently from the system's HTTP converters. A request should not be checked by a closed schema at the gateway only to be deserialized with an open schema along an internal path without good reason.

## 6. Unknown fields in PATCH and JSON Patch

PATCH supports multiple formats and semantics; the contract must be explicit.

### 6.1. JSON Merge Patch

With `application/merge-patch+json`, the client sends fields to change. Omitted fields typically mean "keep unchanged," and `null` values typically mean "remove property" per JSON Merge Patch (RFC 7396). If the endpoint schema is closed, undeclared fields must still be rejected.

Example contract allowing only delivery note changes:

```http
PATCH /api/orders/ORD-200
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Leave at reception",
  "status": "COMPLETED"
}
```

If `status` is not part of the patch schema, the request must fail without modifying `deliveryNote` or status. Do not apply valid fields first and then fail upon encountering an unknown field unless the contract explicitly defines partial processing.

### 6.2. JSON Patch

With `application/json-patch+json` (RFC 6902), the request is a list of operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test`. The schema must bound operation structure; the policy must allowlist permissible paths and operations.

Example where the user may only replace `/deliveryNote`:

```json
[
  { "op": "replace", "path": "/deliveryNote", "value": "Leave at reception" },
  { "op": "replace", "path": "/role", "value": "ADMIN" }
]
```

`/role` may be disallowed by the contract. The server must reject the entire patch per contract and prevent the first operation from altering data before the second is rejected. Also check path escaping, nested paths, array indexes, and `copy`/`move` operations, as they can copy data from a sensitive property into another property.

## 7. Input channels beyond the JSON body

Unknown fields do not occur solely in JSON objects. Depending on the endpoint, define behavior clearly for:

- **Query parameters:** `/orders?status=PAID&stauts=PAID`. Many frameworks ignore undeclared query parameters; if the contract requires strictness, allowlist parameter names and check them before querying.
- **Form/multipart:** reject extra form fields if the endpoint has a fixed schema; bound part count, field names, sizes, and file types.
- **Headers:** process only defined headers; never treat arbitrary custom headers as permission sources. Unrelated standard headers may be added by proxies, so the contract must identify which headers belong to the application.
- **Path parameters:** route templates generally bound structure, yet type, format, and ID scope still require checking.
- **GraphQL:** schema validation rejects undeclared fields/arguments in operations; authorization must still be checked in resolvers for objects and properties.
- **Webhooks/events:** separate required core fields from open metadata regions per provider contract; verify signatures and sources before processing.

Do not attempt a blanket "reject anything unknown" rule across all HTTP headers, because proxies, tracing, and infrastructure add many headers. Close schemas over the data regions the API actually owns and interprets.

## 8. Error handling when unknown fields are encountered

When a request contains disallowed fields, the API must return a consistent, actionable error without leaking sensitive data.

Example response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/unknown-field",
  "title": "Invalid request body",
  "status": 400,
  "detail": "The request contains a field that is not supported.",
  "code": "UNKNOWN_FIELD",
  "errors": [
    {
      "path": "$.isAdmin",
      "code": "UNKNOWN_FIELD"
    }
  ]
}
```

`400 Bad Request` is generally appropriate when the body violates contract structure. An API may use `422 Unprocessable Content` for semantic content validation if that is a consistent convention; the key is documenting it and avoiding unpredictable mixing. Never echo rejected field values because they may contain secrets or sensitive data.

Error messages should point to the field path or location to fix when safe. Do not include stack traces, Java class names, SQL statements, lists of internal properties, or details of other objects in the response. Internal logs can record more detail, provided access is controlled and tokens/secrets are stripped.

## 9. Version compatibility and contract changes

Rejecting unknown fields tightens the contract, which has consequences when clients and servers deploy out of sync.

For example, a new server version adds `preferredLanguage` to a request. A newer client sending this field to an older server running a closed schema will receive an unknown-field error. Therefore, plan the rollout strategy:

1. Identify contract versions and active clients.
2. When adding a new field, deploy servers capable of accepting the field before new clients start sending it.
3. Enable sending the field in clients only after compatible backends are ready.
4. For multi-version APIs, maintain separate schemas per version and run corresponding contract tests.
5. If extensibility is required, add a bounded open region instead of opening the entire request object.

For responses, clients should generally tolerate new fields if the contract specifies forward compatibility. That is a separate decision from server request handling. You can design a server that is strict on requests yet extensible on responses for clients, as long as documentation makes it explicit. Do not confuse the requirement that clients ignore new response fields with a requirement that servers accept arbitrary new request fields.

Changing an existing schema from open to closed can be a breaking change if clients previously sent fields the server silently ignored. Check logs, telemetry, or contract tests before enabling strict mode on existing APIs.

## 10. Testing unknown-field rejection

Tests must verify both the response and data state. Returning `400` is insufficient if the server already performed side effects before validation failed.

| Scenario | Payload | Expected outcome |
|---|---|---|
| Valid body | Only declared fields | Accepted if other validations pass |
| Misspelled field | `phoneNubmer` | Rejected under closed schema |
| Privileged field | `isAdmin`, `role` | Rejected if outside request contract |
| Extra root field | `debug: true` | Rejected |
| Extra nested field | `address.isVerified` | Rejected if child schema is closed |
| Field inside array | An element has `adminNote` | Rejected per element schema |
| Wrong type | `quantity: "two"` | Rejected by type validation |
| Missing required field | Missing `displayName` | Rejected by required validation |
| Forbidden JSON Patch path | `replace /role` | Entire patch rejected |
| Unknown query parameter | `?stauts=PAID` | Rejected if query contract is strict |
| Duplicate key | Two `role` keys in one object | Parser handles per explicit duplicate-key policy |
| Oversized/too-deep body | Deeply nested object or huge payload | Rejected by parser/request limits |
| Valid extension | Field inside allowed open `metadata` | Accepted per extension schema and bounds |

### 10.1. Integration test with Spring Boot

Suppose the `PATCH /api/me` contract accepts only `displayName` and `phoneNumber` and rejects the entire request when an unknown field is present:

```java
@SpringBootTest
@AutoConfigureMockMvc
class UnknownFieldValidationIT {

    @Autowired MockMvc mockMvc;
    @Autowired UserProfileRepository repository;

    @Test
    @WithMockUser(username = "user-1", authorities = "profile:update")
    void rejectsUnknownFieldWithoutChangingProfile() throws Exception {
        UserProfile before = repository.findById(TestUsers.USER_1)
                .orElseThrow();

        mockMvc.perform(patch("/api/me")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "displayName": "Changed Name",
                      "isAdmin": true
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("UNKNOWN_FIELD"));

        UserProfile after = repository.findById(TestUsers.USER_1)
                .orElseThrow();
        assertThat(after.getDisplayName()).isEqualTo(before.getDisplayName());
        assertThat(after.isAdmin()).isEqualTo(before.isAdmin());
    }
}
```

This is an illustrative example; fixtures, principal setup, and property names must match the real application. If the controller uses a custom principal, tests must populate the proper security context rather than assuming `@WithMockUser` supplies tenant/user IDs. Tests must also verify no events are published or external services called when requests are rejected.

### 10.2. Standalone schema tests and contract tests

If using a JSON Schema/OpenAPI validator, write standalone tests for the schema alongside HTTP integration tests. Standalone tests verify `additionalProperties: false` on root, nested objects, arrays, and compositions. HTTP tests catch cases where runtime converters bypass the schema or Jackson configuration behaves unexpectedly.

Client-server contract tests should include payloads from all supported client versions. Whenever strictness changes, run compatibility tests before rollout.

## 11. Parser limits and edge cases

Rejecting unknown fields does not replace parser limits. A JSON payload with no unknown fields can still exhaust resources via oversized bodies, long strings, deep nesting, or huge arrays. Also enforce:

- Request body size limits and array item limits.
- JSON depth limits, field name length limits, and string length limits.
- Field count and nested object count limits.
- Body read timeouts and upload limits.
- Duplicate key checks if the parser/contract requires unique object keys; avoid layers behaving differently when keys repeat.
- Consistent handling of field casing/aliases so two names do not unexpectedly map to the same property.

For instance, `role`, `Role`, and `ROLE` may be treated differently depending on case-insensitivity or serializer alias settings. Do not rely on default parser case sensitivity if another mode is enabled elsewhere. Tests must reflect exact runtime settings.

## 12. Pre-release checklist

- [ ] Endpoint contract clearly defines which objects are closed and which regions allow extensions.
- [ ] Unknown fields are rejected per policy rather than depending accidentally on serializer behavior.
- [ ] Request DTOs are narrow and separated from entities and response models.
- [ ] Privileged fields do not appear in ordinary request DTOs; property authorization is still enforced on declared fields.
- [ ] Root, nested objects, and individual array items all have appropriate schemas.
- [ ] JSON Schema/OpenAPI and runtime validation are synchronized.
- [ ] `$ref`, `allOf`, or compositions are tested with the actual validator/dialect.
- [ ] PATCH/JSON Patch restrict operations and paths; rejected requests cause no partial updates.
- [ ] Query, form, multipart, GraphQL, and webhooks have dedicated unknown-field contracts.
- [ ] Error responses are consistent and do not expose stack traces or sensitive values.
- [ ] Limits exist for payload size, depth, and element counts.
- [ ] Version compatibility and rollout strategies exist before switching to a closed schema.
- [ ] Tests verify responses, database state, and side effects after non-conforming requests.

## Conclusion

Rejecting unknown fields is an API contract decision. When an endpoint uses a closed schema, the server should reject undeclared fields right at the input boundary, return consistent errors, and guarantee no partial data mutations occur. Combining narrow request DTOs, JSON Schema/OpenAPI definitions, explicit parser configuration, and tests covering nested objects, PATCH, and version compatibility catches integration errors, reduces mass assignment risk, and ensures all system layers interpret the same payload. Fields accepted by the schema must still pass authorization and business validation before being used.
