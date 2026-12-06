# DTOs for Requests, Responses, and Read-Only Fields

## 1. The role of DTOs in REST data representations

A REST resource has an identifier, business state, and one or more representations. The JSON that clients send or receive is a representation published by the API; it does not necessarily share the structure of a database table or an internal entity class.

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on designing the data contract at the HTTP boundary: what clients are allowed to propose changing, what information the server returns, and which values only the server has authority to decide. Examples use a customer resource, the `/customers` URI, HTTP methods, status codes, and Java/Spring to connect contract design with implementation.

A **DTO — Data Transfer Object** is an object that carries data across a system boundary. For REST APIs, DTOs typically describe request body or response body data. A DTO may carry formatting and validation annotations, but it should not become the place where queries, authorization checks, or business state transitions are executed.

After this lesson, learners will be able to:

- Separate creation, replacement, and response DTOs according to each operation's purpose.
- Identify client-writable fields, read-only fields, and internal information that must not be published.
- Perform controlled mapping between JSON, DTOs, and the application model.
- Distinguish missing fields, `null`, default values, and partial update semantics.
- Document the contract in OpenAPI and identify the tests needed to protect that contract.

## 2. Entities, business models, and DTOs answer different questions

Suppose a customer's internal data includes:

```text
Customer
  id
  tenantId
  name
  email
  phone
  creditLimit
  riskScore
  createdAt
  updatedAt
  deletedAt
  databaseVersion
```

An entity may need `tenantId` for data isolation, `databaseVersion` for concurrency control, and `deletedAt` for soft deletion. Those fields do not automatically become part of the public API.

| Model | Question to answer | Example |
| --- | --- | --- |
| Persistence entity | How is data stored and linked? | Primary keys, foreign keys, record version |
| Business model | Which states and transitions are valid? | Who may change credit limits, when a customer is locked |
| Request DTO | What data may the client send for this operation? | Name, email, and phone when creating a customer |
| Response DTO | Which representation may the caller receive? | Customer ID, contact details, and creation timestamp |

Returning an entity directly from a controller couples the API to storage layout. When getters or relationships are added to the entity, JSON can change unexpectedly; lazy-loaded relationships can also trigger extra queries or circular reference errors during serialization.

Accepting an entity directly as a request also risks **mass assignment**: client-supplied data gets bound onto too many internal properties. If a client sends `creditLimit`, `tenantId`, or `riskScore`, a generic binding or copy utility can turn them into real state changes.

DTOs help narrow the set of processed data. However, merely appending `Dto` to a class name provides no protection: if the DTO still contains every field and is copied wholesale into an entity, the risk remains.

## 3. Design the contract before writing Java classes

For the customer API in this lesson, assume:

- Callers are authenticated and belong to a specific tenant.
- Clients may set the customer's name, email, and phone number.
- The server assigns `id`, determines the tenant, and manages creation/update timestamps.
- Credit limit and risk score belong to a separate business workflow.
- The public response here serves callers authorized to view that customer.

These are conventions of the example, not mandatory rules for every REST API. For instance, another system might allow clients to supply an identifier upon resource creation; in that case, design the contract, authorization checks, and duplicate-ID handling accordingly.

### 3.1. Build a per-field permission matrix

| Field | Create request | Replace request | Detail response | Decision authority |
| --- | --- | --- | --- | --- |
| `id` | Not accepted | Not accepted in body; use URI | Present | Assigned by server on creation |
| `name` | Required | Required | Present | Sent by client, validated by server |
| `email` | Required | Required | Present | Sent by client, validated by server |
| `phone` | Optional | Optional; missing or `null` means clear | Present, may be `null` | Sent by client per contract |
| `createdAt` | Not accepted | Not accepted | Present | Assigned by server on creation |
| `updatedAt` | Not accepted | Not accepted | Present | Managed by server on state change |
| `tenantId` | Not accepted | Not accepted | Absent in this representation | Server-verified authentication context |
| `creditLimit`, `riskScore` | Not accepted | Not accepted | Absent in this representation | Separate business workflow |
| `databaseVersion`, `deletedAt` | Not accepted | Not accepted | Absent in this representation | Internal implementation detail |

This matrix separates three concerns often conflated:

1. Whether the client is permitted to send the field name.
2. Whether the client has authority to request changing that value.
3. Whether the caller is authorized to see that value in the response.

For example, `id` can be viewed but not modified in the body. In this example, `tenantId` is neither sent nor needed in the response. A field absent from the request does not necessarily have to appear in the response either.

### 3.2. Requests and responses do not need to be symmetrical

Creating a customer:

```http
POST /customers HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "name": "Nguyễn An",
  "email": "an@example.test",
  "phone": "+84901234567"
}
```

Response:

```http
HTTP/1.1 201 Created
Location: /customers/4c352f11-4e1d-4f92-b44f-7d2f0e68c397
Content-Type: application/json

{
  "id": "4c352f11-4e1d-4f92-b44f-7d2f0e68c397",
  "name": "Nguyễn An",
  "email": "an@example.test",
  "phone": "+84901234567",
  "createdAt": "2026-11-17T03:00:00Z",
  "updatedAt": "2026-11-17T03:00:00Z"
}
```

`201 Created` describes the resource creation outcome; `Location` points to the newly created resource's URI. The response DTO carries the representation accepted by the server, including server-assigned values. Clients should not send the entire response back as the request for a subsequent write when the two contracts have different field sets.

The timestamp format in the example is an ISO 8601 string in UTC. JSON field names, `null` representation, and timestamp formats are all part of the public contract, not mere serializer details.

## 4. Separate DTOs by operation in Java

The snippets below illustrate Java 17, Spring MVC 6, Jakarta Bean Validation, and Jackson 2. They are fragments of an illustrative design, not a complete application with dependency configuration, persistence, and security. Each `public` type belongs in its own Java file in a practical project.

### 4.1. Creation DTO

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateCustomerRequest(
        @NotBlank
        @Size(max = 100)
        String name,

        @NotBlank
        @Email
        @Size(max = 254)
        String email,

        @Pattern(regexp = "^\\+[1-9][0-9]{7,14}$")
        String phone
) {}
```

Contract for this request:

- `name` and `email` must be present with non-empty, non-whitespace-only values.
- `phone` may be omitted or `null` on creation.
- When `phone` is provided, the example requires a `+` sign and 8 to 15 digits, with a non-zero first digit. This is a formatting rule chosen by the example API; it does not verify that the phone number is real or belongs to the caller.
- `@Email` checks syntax according to the active validation provider; it does not prove the email exists or has been verified.

`@Pattern` and `@Size` do not replace requiredness checks. A required field still needs an appropriate constraint such as `@NotBlank` or `@NotNull`.

Using a `record` models a data-carrying DTO and avoids post-construction setters. However, **immutability in Java does not mean read-only to the client**: Jackson can still populate data via the record constructor. To prevent clients from controlling `id`, the clean approach here is omitting `id` from the request DTO.

### 4.2. DTO for replacing client-managed data

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record ReplaceCustomerRequest(
        @NotBlank
        @Size(max = 100)
        String name,

        @NotBlank
        @Email
        @Size(max = 254)
        String email,

        @Pattern(regexp = "^\\+[1-9][0-9]{7,14}$")
        String phone
) {}
```

Both DTOs currently share the same structure yet express two distinct contracts. Separating their names identifies the operation at the controller and allows each to evolve independently. If two operations genuinely share the same contract and lifecycle, reusing a single type is an acceptable choice; do not duplicate classes just to inflate DTO counts.

In this example, `PUT /customers/{id}` completely replaces the client-managed portion of the representation. Omitting `name` or `email` makes the request invalid; omitting `phone` clears any previously stored phone number. The server preserves `id` and `createdAt`, while managing `updatedAt`.

Clients must know this convention before using `PUT`. If the goal is to update only email while keeping all other fields unchanged, an explicit partial-update contract must be used.

### 4.3. Response DTO

```java
import java.time.Instant;
import java.util.UUID;

public record CustomerResponse(
        UUID id,
        String name,
        String email,
        String phone,
        Instant createdAt,
        Instant updatedAt
) {}
```

The response DTO is constructed deliberately by the application from publishable data. Do not accept `CustomerResponse` as `@RequestBody` for endpoints creating or replacing customers.

The JSON examples in this lesson always include the `phone` key; when no phone number exists, its value is `null`. Actual serialization configuration must match this convention. If the application enables omitting `null` properties, responses and contract documentation must be aligned accordingly. Similarly, configure Jackson support for Java time types and string formatting for `Instant`.

DTOs should not carry persistence annotations like `@Entity`, `@ManyToOne` associations, or database session objects. Nor should they contain all internal state merely for mapping convenience.

## 5. Explicit mapping and separation of responsibilities

Typical processing flow:

```mermaid
flowchart LR
    A[JSON request] --> B[Request DTO]
    B --> C[Input validation]
    C --> D[Application service]
    P[Authentication context] --> D
    D --> E[Authorization and business rules]
    E --> F[Persist changes]
    F --> G[Map publishable fields]
    G --> H[Response DTO]
    H --> I[JSON response]
```

### 5.1. Pass only the fields the operation needs

The application layer can accept a dedicated command:

```java
public record CreateCustomerCommand(
        String name,
        String email,
        String phone
) {}
```

Mapping from request:

```java
CreateCustomerCommand command = new CreateCustomerCommand(
        request.name(),
        request.email(),
        request.phone()
);
```

This command has no `id`, `tenantId`, `riskScore`, or timestamps. Caller context is passed via a separate parameter verified by the server's authentication infrastructure. Never construct that context by trusting a `tenantId` field in JSON or an arbitrary client-supplied header.

A dedicated command is helpful when the application layer serves multiple entry points such as HTTP, queues, and background jobs. In smaller applications, fewer layers may be chosen, provided field assignment authority and validation responsibilities remain clear.

### 5.2. Illustrative resource-creation controller

```java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/customers")
public class CustomerController {
    private final CustomerApplicationService customers;

    public CustomerController(CustomerApplicationService customers) {
        this.customers = customers;
    }

    @PostMapping
    public ResponseEntity<CustomerResponse> create(
            @Valid @RequestBody CreateCustomerRequest request,
            @AuthenticationPrincipal ApiPrincipal principal) {

        CreateCustomerCommand command = new CreateCustomerCommand(
                request.name(),
                request.email(),
                request.phone()
        );

        CustomerSnapshot saved = customers.create(command, principal);
        CustomerResponse response = CustomerResponseMapper.toResponse(saved);
        URI location = URI.create("/customers/" + response.id());

        return ResponseEntity.created(location).body(response);
    }
}
```

In this snippet, `ApiPrincipal` is a custom principal supplied by the authentication system; the endpoint must be configured to require authentication and the service must handle invalid contexts. `CustomerApplicationService` is responsible for checking permission to create customers in the tenant, business rules, and transactions. `CustomerSnapshot` is a post-save data snapshot providing the accessors used by the mapper below. These components must be implemented when building a practical application.

`@Valid @RequestBody` combines JSON deserialization with Bean Validation on the DTO. For standard request object validation as shown, Spring MVC maps failures to `400 Bad Request` by default; applications can standardize the error body via an exception handler. [Spring MVC documentation on `@RequestBody`](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-methods/requestbody.html).

Validation annotations do not automatically verify whether the user belongs to the tenant, has permission to create customers, or whether the email already exists. Those decisions belong to security infrastructure, business services, and persistence constraints, respectively.

### 5.3. Output only selected fields

```java
public final class CustomerResponseMapper {
    private CustomerResponseMapper() {}

    public static CustomerResponse toResponse(CustomerSnapshot customer) {
        return new CustomerResponse(
                customer.id(),
                customer.name(),
                customer.email(),
                customer.phone(),
                customer.createdAt(),
                customer.updatedAt()
        );
    }
}
```

An explicit mapper shows precisely what information is exposed externally. `tenantId`, risk score, and soft-delete details do not appear because they were not selected.

Mapper generation tools can reduce boilerplate. Regardless of tooling, maintain tight control over mapped fields. Copying all same-named properties from a request onto an entity risks turning a future new field into an unintended write permission.

On update, first load the resource within the scope the caller is authorized to access, then assign only the operation's fields. Do not construct a new entity from the DTO and overwrite the entire record if doing so could erase internal state or write across tenants.

## 6. Read-only fields: understand each layer accurately

**Read-only to the client** means the client may observe the value per access rights, but cannot dictate the value via the write operation in question. In the example, `id`, `createdAt`, and `updatedAt` are server-managed fields.

| Concept | Meaning | What cannot be inferred from it alone |
| --- | --- | --- |
| Read-only field in API contract | Client cannot control the value via that write operation | Does not prove the server blocks incoming values |
| `final` or `record` in Java | Restricts mutating the object after instantiation | Does not stop clients from passing values into the constructor |
| `readOnly` in OpenAPI | Documents field direction for tools and readers | Does not automatically add a blocker in the controller |
| Read-only in the database | A privilege or rule at the persistence layer | Does not design responses or resource-level permissions |

### 6.1. Using Jackson annotations when sharing a type

Prefer explicit request/response designs as shown above. If an API has reason to share a single type, Jackson supports specifying property access direction:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;
import java.util.UUID;

public final class CustomerDocument {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    public UUID id;

    public String name;

    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    public Instant createdAt;
}
```

In Jackson, `READ_ONLY` allows reading the property for serialization to JSON, while skipping assignment when deserializing JSON. Read/write direction is interpreted from the perspective of the Java property. This annotation does not guarantee an HTTP `400` response when a client sends that field; handling of ignored properties depends on configuration. [Jackson — `JsonProperty.Access`](https://fasterxml.github.io/jackson-annotations/javadoc/2.11/com/fasterxml/jackson/annotation/JsonProperty.Access.html).

The application must still actively assign `id` and `createdAt` in server logic. Do not infer that having the annotation lets services trust other data sources. Nor does the annotation replace authorization checks when an internal operation or admin UI is allowed to modify a similar attribute.

If sharing a type, test with your exact class structure and Jackson version; annotations on fields, getters, or constructors can interact with property-detection settings. Separating request DTOs usually avoids maintaining and reasoning about those interactions.

### 6.2. Distinguish not binding, ignoring, and rejecting

Suppose the client sends:

```json
{
  "name": "Nguyễn An",
  "email": "an@example.test",
  "id": "00000000-0000-0000-0000-000000000001",
  "createdAt": "2000-01-01T00:00:00Z",
  "tenantId": "other-tenant"
}
```

There are two reasonable policies to choose from and publish:

| Policy | Outcome | Trade-off |
| --- | --- | --- |
| Reject out-of-contract fields | Return error; do not create resource | Catches client mistakes early, but requires strict schema adherence |
| Ignore unaccepted fields | Create resource using only permitted fields | Tolerates extra client fields, but clients may believe a value was applied |

**This lesson chooses rejecting out-of-contract fields** for create and replace requests. Therefore, the request above must be rejected before persistence rather than ignored and returning success.

In Jackson 2, `FAIL_ON_UNKNOWN_PROPERTIES` controls errors on unrecognized properties; `FAIL_ON_IGNORED_PROPERTIES` handles properties marked as ignored. These are two distinct cases. Configure the mapper actually used by HTTP message converters and verify via endpoint requests. [Jackson Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features).

With this lesson's separate request DTO, `id`, `createdAt`, and `tenantId` are properties that do not exist on the DTO. Unknown-property checking can be enabled on the binding mechanism while avoiding annotations or catch-all maps that neutralize that policy. Do not assume the defaults of a newly instantiated `ObjectMapper` match the running Spring MVC configuration.

## 7. Write-only fields and data that must not be returned

A **write-only** field under the contract is data the client must supply that the API never returns as part of standard representations. Passwords during registration or password changes are a clear example.

A clean design uses `RegisterAccountRequest` containing `password`, while `AccountResponse` omits that property. If sharing a type, `JsonProperty.Access.WRITE_ONLY` can guide serialization direction, though the entire data path still needs control.

Distinguish:

- Input password is sensitive data; never put it in responses or logs.
- Password hash is an internal storage detail; also never put it in responses.
- A read-only field such as `createdAt` can still be publicly readable.
- A field omitted from a response is not necessarily secret; it may simply be unnecessary for that representation.

Preventing JSON serialization does not stop `toString()`, debuggers, tracing, or request logging from leaking data. Java records auto-generate `toString()` from their components; if a DTO holds secrets, never log the whole DTO. Validation messages should also never echo back rejected secret values.

## 8. Missing fields, `null`, and partial updates

### 8.1. Three states that must be distinguished

In JSON, the following requests express different intents:

```json
{}
```

```json
{"phone": null}
```

```json
{"phone": "+84987654321"}
```

For creation, the first two requests may both mean no phone number yet. For replacement via `PUT` under this lesson's contract, missing or `null` both mean clearing the phone number. For partial updates, an API may need to distinguish keep unchanged, clear, and replace.

An ordinary record with just `String phone` receives `null` for both a missing property and JSON `null`. It does not carry enough information for every PATCH contract. `Optional<String>` also does not automatically preserve all three states without specialized binding support.

### 8.2. When choosing JSON Merge Patch

Example:

```http
PATCH /customers/4c352f11-4e1d-4f92-b44f-7d2f0e68c397 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{
  "phone": null
}
```

With JSON Merge Patch, properties omitted from the patch remain unchanged; `null` requests removing the property from the target representation. The example API interprets removing `phone` as clearing the stored phone number. This rule applies to the `application/merge-patch+json` format; do not assume it by default for every PATCH request. [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html).

The application needs to:

1. Read the patch into a structure that preserves field presence, or use a specialized wrapper type supporting an absent state.
2. Accept only paths/fields permitted to be edited.
3. Apply the patch to a writable representation or intermediate command rather than merging arbitrarily onto an entity.
4. Validate data after applying: forbid removing `name` or `email` when they are required.
5. Persist changes atomically after authorization and business rule checks.

Do not reuse the creation request DTO for PATCH by stripping all `@NotBlank` annotations. That weakens validation and still fails to distinguish missing fields from `null`.

### 8.3. Default values of primitive types

A `boolean active` or `int priority` field in a DTO may receive a default value when omitted by the client, depending on binding configuration. If omitting the field means something different from `false` or `0`, primitive types cannot express that intent completely.

If a field must be explicitly provided, use `Boolean` or `Integer` combined with `@NotNull`. If the field belongs to a patch contract, include presence tracking. Do not use a sentinel value like empty string or `-1` to stand in for a missing state unless the contract defines that convention.

## 9. Validation, access control, and errors are complementary responsibilities

### 9.1. Validate at the right layer

| Check layer | Example | Primary responsibility |
| --- | --- | --- |
| Parse and bind | Malformed JSON syntax, incompatible data type | HTTP/JSON reader |
| Structural validation | Blank name, malformed email, string too long | DTO constraints and validator |
| Authorization | May caller edit this customer within this tenant? | Security policy and service |
| Business rules | Locked customer cannot modify specific fields | Business model / service |
| Storage integrity | Email must be unique within tenant | Database constraint and conflict handling |

Nested validation must be declared and triggered explicitly, such as `@Valid` on child DTOs. Checking that `address` exists does not automatically validate `address.postalCode`.

Checking for duplicate emails with a pre-write query does not replace a database uniqueness constraint: two concurrent requests can pass the check simultaneously. When saving fails due to a known conflict, translate it into a stable API error rather than exposing driver exception details.

### 9.2. Consistent error contract

This lesson adopts the following convention:

| Situation | Expected response status |
| --- | --- |
| Unreadable JSON, wrong data type, or request validation failure | `400 Bad Request` |
| Request contains out-of-contract fields | `400 Bad Request` |
| Not validly authenticated | `401 Unauthorized` |
| Authenticated but lacking permission | `403 Forbidden`, or `404` under a resource-hiding policy if defined by the API |
| Customer does not exist in accessible scope | `404 Not Found` |
| Email already used in the same tenant per uniqueness rule | `409 Conflict` |

A system may choose `422 Unprocessable Content` for certain content errors. What matters is publishing a clear convention, implementing it uniformly, and providing a structured error body clients can process.

Example error body using Problem Details with an API-defined `errors` extension:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "The request contains an unaccepted field.",
  "instance": "/customers",
  "errors": [
    {
      "field": "createdAt",
      "code": "FIELD_NOT_ALLOWED",
      "message": "Creation timestamp is managed by the server."
    }
  ]
}
```

Never expose internal class names, SQL, stack traces, or sensitive values in errors. DTO annotations do not produce this exact structure on their own; an exception handler and the API's error mapping convention are required.

## 10. Describing DTOs with OpenAPI

OpenAPI schemas should accurately reflect the running DTOs and binding policies. With separate request/response types, omitting read-only fields from request schemas keeps the contract clear.

The snippet below uses **OpenAPI 3.0.3**; it is a partial document excluding endpoint definitions:

```yaml
openapi: 3.0.3
info:
  title: Customer API
  version: 1.0.0
paths: {}
components:
  schemas:
    CreateCustomerRequest:
      type: object
      additionalProperties: false
      required: [name, email]
      properties:
        name:
          type: string
          minLength: 1
          maxLength: 100
          description: Must not contain only whitespace.
        email:
          type: string
          format: email
          maxLength: 254
          description: Non-empty and must satisfy the API's email validation.
        phone:
          type: string
          nullable: true
          pattern: '^\+[1-9][0-9]{7,14}$'
    CustomerResponse:
      type: object
      required: [id, name, email, phone, createdAt, updatedAt]
      properties:
        id:
          type: string
          format: uuid
          readOnly: true
        name:
          type: string
          maxLength: 100
        email:
          type: string
          format: email
        phone:
          type: string
          nullable: true
        createdAt:
          type: string
          format: date-time
          readOnly: true
        updatedAt:
          type: string
          format: date-time
          readOnly: true
```

`additionalProperties: false` states that the request rejects keys outside the declared list. It becomes runtime behavior only when an enforcing validator or parser option is active; Spring MVC does not enforce every OpenAPI constraint automatically. `minLength: 1` also does not reject whitespace-only strings like `@NotBlank`; the description documents the extra rule to enforce.

In OpenAPI 3.0, `readOnly: true` scopes the field to responses; if that field is in `required`, the requirement applies to responses. `writeOnly` applies in the opposite direction. Never mark a field both `readOnly: true` and `writeOnly: true`. [OpenAPI 3.0.3 — Schema Object](https://spec.openapis.org/oas/v3.0.3.html#schema-object).

The example places `phone` in the response's `required` list so the key always appears, while allowing `null` via `nullable: true`. Thus, "key is required" differs from "cannot be null." When documenting `PUT`, define or reference a replacement schema with the exact rules rather than reusing `CustomerResponse` for the request.

In OpenAPI 3.1, `readOnly` and `writeOnly` are annotations; tooling must account for request/response direction when applying them. How nullable types are expressed also differs from 3.0. Do not copy `nullable` verbatim into a 3.1 schema assuming tools interpret it identically. [OpenAPI 3.1.2 — Schema Object](https://spec.openapis.org/oas/v3.1.2.html#schema-object).

When generating OpenAPI from Java annotations, inspect the generated specification: data types, required fields, nullability, read/write direction, and examples may not match the author's intent completely.

## 11. Selecting representations by need and keeping contracts stable

### 11.1. List DTOs differ from detail DTOs

A customer list may only need:

```json
{
  "items": [
    {
      "id": "4c352f11-4e1d-4f92-b44f-7d2f0e68c397",
      "name": "Nguyễn An"
    }
  ],
  "nextCursor": "opaque-next-page-token"
}
```

`CustomerSummaryResponse` may suit list items better than the full `CustomerResponse`. When paginating, publish only necessary metadata; do not return raw pagination objects or persistence query objects if you want to avoid coupling the contract to them.

Similarly, an ordinary user and a privileged staff member may need different responses. Separating DTOs helps limit exposed data, though the service must still check permissions before selecting and returning the appropriate representation.

### 11.2. Entity changes should not automatically alter JSON

Adding an `internalReviewNote` column to the database should not automatically introduce a new field in responses. DTOs and mappers preserve that separation.

Changes requiring contract-level evaluation:

- Changing `id` from string to number or renaming `createdAt` can break clients.
- Adding a required field to a request can cause older clients' requests to fail.
- Removing a response field or changing from an explicit `null` key to omitting the key can affect clients.
- Adding an optional response field is usually safer if clients tolerate unknown fields, but never assume every client does.
- Changing a field from writable to read-only changes permissions and operation behavior; plan a proper transition.

### 11.3. DTOs do not replace the HTTP contract

DTOs only describe part of the API. Related aspects still need dedicated design:

- **URI and method:** `id` in the path selects the resource; the request body describes operation data.
- **Caching:** choose response fields and cache policies suited to authorized viewers. Private data of one tenant must never be shared simply because DTO shapes match.
- **Idempotency:** separating a request DTO does not make `POST` idempotent. If an endpoint supports idempotency keys, storage, matching, and replay of results must be implemented by the server.
- **Concurrency control:** DTOs do not prevent overwriting another caller's changes. Conditional headers such as `If-Match` with ETags can be used under a dedicated contract.

If `PUT` has already reached the desired state, updating `updatedAt` solely because the request was repeated can cause unnecessary churn. Clearly define what counts as a business state change and how the server handles a no-op write.

## 12. Test scenarios to protect

The scenarios below serve as testing guidance for learners implementing the API, not results from running a test suite in this lesson.

| Scenario | What to verify |
| --- | --- |
| Create valid customer | `201`, `Location` present, server-assigned ID, response matches schema |
| Missing or whitespace-only `name` | `400`, customer not persisted |
| Malformed or overlong email | Validation error per contract |
| Sending `id`, `createdAt`, `tenantId`, or misspelled field | `400` per this lesson's rejection policy; not persisted |
| Read customer | Published response fields present; no risk score or internal data |
| Customer without phone number | Response includes `phone` key with `null` value |
| `PUT` omitting `phone` | Existing phone cleared per replacement contract |
| `PUT` omitting `name` | Error; existing data is not partially modified |
| Merge patch omitting `phone` | Existing phone preserved |
| Merge patch with `phone: null` | Transitions to having no phone |
| Patch attempting to edit `createdAt` | Rejected before persistence |
| Request targeting a customer in another tenant | Blocked per authorization policy; data unchanged |
| Response from endpoint accepting secret input | Does not leak password, hash, or other secret values |
| Duplicate email under concurrent load | Storage constraint enforced; conflict error normalized |

Mapper tests catch wrong field mappings. Serialization/deserialization tests protect field names and read/write direction. HTTP-level tests are essential to confirm mapper configuration, validation, authentication, exception handlers, and status codes work together properly.

Do not merely assert that `createdAt` in the response differs from a fake value sent by the client. If the policy is rejection, verify the error response and that nothing was persisted. If another API chooses ignoring, verify both the final server-determined value and any alternative update paths.

## 13. A practical design workflow to apply right away

When designing a new endpoint, follow these steps in order:

1. Write down the exact resource operation: create, read, replace, partial update, or a dedicated business transition.
2. List each field and the authority permitted to determine its value.
3. Choose the minimal set of input fields needed to express the operation.
4. Choose the set of response fields appropriate for callers' needs and permissions.
5. Define required fields, `null`, omitted fields, defaults, and unknown-field policy.
6. Choose DTOs and mappers that enforce those decisions accurately.
7. Add validation, authorization checks, and data integrity safeguards at the proper layers.
8. Document requests/responses in OpenAPI and test behavior over HTTP.

For the customer in this lesson, the resulting design is: clients provide contact details via operation-specific DTOs; the server determines identity, tenant, and timestamps; responses publish only selected fields. Read-only fields are protected by input design and update-application logic, and documented consistently in the API contract.
