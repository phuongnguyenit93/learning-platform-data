# Designing Dedicated JSON Models for Each Use Case

A Java object in a system can serve multiple purposes: storing in a database, returning from a REST API, sending over a message broker, writing to an audit log, or exporting as a report file. These purposes often require different JSON structures. If the same entity or one large DTO is used for all cases, the application can easily expose internal data, create contracts that are hard to change, and force consuming systems to depend on implementation details.

With Jackson, annotations, serializers, filters, and mapper configurations can be used to change how a class is serialized. However, the foundation of a good output policy is **designing JSON data types per use case**. Each API or integration flow should have an output model that clearly expresses the allowed data to publish, field names, data types, null policies, and compatibility rules.

For example, the same user may require different representations:

- A public profile page only needs the display name and avatar.
- An admin screen also needs the lock status and roles.
- A `UserCreated` event needs the user ID, timestamp, and schema version.
- A report export file needs flat, stable columns.
- An audit log needs to describe the action and changed fields, but must not record passwords or tokens.

Jackson handles converting these output models into JSON. The decision of which model is used must be made at the application layer, which understands the caller's intent and access permissions.

## 1. Separating Domain, Persistence, and JSON Models

The three models typically have different responsibilities:

| Model | Responsibility | Example Contents |
|---|---|---|
| Domain model | Represents business state and rules | `User`, account status, lock/unlock methods. |
| Persistence model/entity | Maps stored data and database relationships | Internal IDs, JPA relationships, hash columns, created/updated timestamps. |
| JSON DTO/contract | Describes data exchanged with a specific client or system | `PublicUserResponse`, `AdminUserResponse`, `UserCreatedEvent`. |

An entity can contain information that the client must not know, lazy relationships, auditing data, or properties that only have meaning in the database. When returning an entity directly, Jackson can detect getters and include those properties in JSON. This causes adding a new getter or field to accidentally alter the API.

Treat a JSON DTO as an independent contract. A DTO should only contain the fields needed for its corresponding use case. The domain/entity can change internally without necessarily changing the JSON.

## 2. Starting from the Consumer and Purpose

Before creating a DTO class, answer these design questions:

1. Who receives the JSON: a public browser, mobile app, administrator, internal service, message consumer, or reporting system?
2. What action or decision does the recipient need to make with the data?
3. Which fields are permitted to be published based on the recipient's permissions?
4. Which data must remain stable across multiple deployment versions?
5. Which fields may be missing, null, empty, or added in the future?
6. What conventions represent dates/times, decimal numbers, enums, and collections?

Do not start by copying all fields of an entity and marking some fields with `@JsonIgnore`. That approach is a denylist: new fields can be leaked if a developer forgets to add them to the exclusion list. An allowlist-based DTO model declares only the fields permitted for output, making the publication scope clearer.

## 3. One Domain Object, Multiple JSON DTOs

Suppose the domain model holds account information:

```java
import java.time.Instant;
import java.util.List;

public class User {
    private final long id;
    private final String username;
    private final String displayName;
    private final String passwordHash;
    private final String internalNote;
    private final boolean locked;
    private final List<String> roles;
    private final Instant createdAt;

    public User(
            long id,
            String username,
            String displayName,
            String passwordHash,
            String internalNote,
            boolean locked,
            List<String> roles,
            Instant createdAt
    ) {
        this.id = id;
        this.username = username;
        this.displayName = displayName;
        this.passwordHash = passwordHash;
        this.internalNote = internalNote;
        this.locked = locked;
        this.roles = List.copyOf(roles);
        this.createdAt = createdAt;
    }

    public long getId() { return id; }
    public String getUsername() { return username; }
    public String getDisplayName() { return displayName; }
    public String getPasswordHash() { return passwordHash; }
    public String getInternalNote() { return internalNote; }
    public boolean isLocked() { return locked; }
    public List<String> getRoles() { return roles; }
    public Instant getCreatedAt() { return createdAt; }
}
```

Do not return `User` directly from every endpoint. Instead, create purpose-built output types.

### 3.1. DTO for Public Profiles

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;

public record PublicUserResponse(
        long id,
        String username,
        @JsonProperty("display_name") String displayName,
        Instant createdAt
) {
    public static PublicUserResponse from(User user) {
        return new PublicUserResponse(
                user.getId(),
                user.getUsername(),
                user.getDisplayName(),
                user.getCreatedAt()
        );
    }
}
```

The output JSON looks like:

```json
{
  "id": 42,
  "username": "an",
  "display_name": "An Nguyen",
  "createdAt": "2026-11-12T09:00:00Z"
}
```

This DTO does not contain `passwordHash`, `internalNote`, `locked`, or `roles`. Those fields cannot appear automatically just because the domain object has corresponding getters.

### 3.2. DTO for Admin Screens

Administrators may additionally need the status and roles:

```java
import java.time.Instant;
import java.util.List;

public record AdminUserResponse(
        long id,
        String username,
        String displayName,
        boolean locked,
        List<String> roles,
        Instant createdAt
) {
    public static AdminUserResponse from(User user) {
        return new AdminUserResponse(
                user.getId(),
                user.getUsername(),
                user.getDisplayName(),
                user.isLocked(),
                user.getRoles(),
                user.getCreatedAt()
        );
    }
}
```

Even an admin DTO does not need to include the password hash or internal notes if the screen does not require them. Administrative privileges do not mean every field in the domain is allowed to be sent.

### 3.3. DTO for Integration Events

A message event needs a stable contract and enough information for consumers to process it independently:

```java
import java.time.Instant;

public record UserCreatedEvent(
        int schemaVersion,
        String eventId,
        long userId,
        String username,
        Instant occurredAt
) {
    public static UserCreatedEvent from(User user, String eventId) {
        return new UserCreatedEvent(
                1,
                eventId,
                user.getId(),
                user.getUsername(),
                Instant.now()
        );
    }
}
```

The JSON event can be sent to a message broker:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-8f4a",
  "userId": 42,
  "username": "an",
  "occurredAt": "2026-11-12T09:00:00Z"
}
```

An event is an integration contract. Do not use `AdminUserResponse` or an entity directly as a message just because they happen to have similar fields. Consumers have their own deployment lifecycles and need version-stable structures.

### 3.4. DTO for Reports or Exports

A CSV/JSON file for reporting may require a flat structure and stable field names:

```java
public record UserExportRow(
        long user_id,
        String username,
        String display_name,
        String account_status,
        String created_date
) {
}
```

The export model should reflect the report's format and rules, such as date normalization, status display, or reference codes. Do not reuse a REST response if the report has different requirements for column order, default values, or data scope.

## 4. Placing Mapping Logic in One Intentional Location

Converting domain objects to DTOs should be done using factory methods, mapper classes, or a mapping library chosen by the project. For small applications, a static factory in the DTO may be clear enough. With multiple use cases, a dedicated mapper helps centralize rules.

```java
public final class UserResponseMapper {
    private UserResponseMapper() {
    }

    public static PublicUserResponse toPublic(User user) {
        return new PublicUserResponse(
                user.getId(),
                user.getUsername(),
                user.getDisplayName(),
                user.getCreatedAt()
        );
    }

    public static AdminUserResponse toAdmin(User user) {
        return new AdminUserResponse(
                user.getId(),
                user.getUsername(),
                user.getDisplayName(),
                user.isLocked(),
                user.getRoles(),
                user.getCreatedAt()
        );
    }
}
```

A mapper class makes it explicit that the two representations are created intentionally. When mapping logic is complex, MapStruct or a similar tool can be used, but keep allowlist mapping and inspect sensitive fields in the generated code.

Do not put access control decisions solely inside the mapper. The controller/service must authenticate the caller and check permissions before selecting a DTO. For example, only call `toAdmin()` after the service confirms the user has administrative privileges.

## 5. Selecting DTOs by Use Case at the Application Layer

The controller should return the exact response type that the endpoint publishes:

```java
@RestController
@RequestMapping("/users")
public class UserController {
    private final UserService userService;

    public UserController(UserService userService) {
        this.userService = userService;
    }

    @GetMapping("/{id}")
    public PublicUserResponse getPublicProfile(@PathVariable long id) {
        User user = userService.findById(id);
        return UserResponseMapper.toPublic(user);
    }
}
```

An admin endpoint should have an explicit route, authorization, and response type:

```java
@GetMapping("/admin/{id}")
public AdminUserResponse getAdminView(@PathVariable long id) {
    authorizationService.requireUserAdministration();
    User user = userService.findById(id);
    return UserResponseMapper.toAdmin(user);
}
```

This is an illustrative example; in a real application, method security such as `@PreAuthorize` or the existing authorization mechanism can be used. The important thing is that permissions are checked before sensitive data is placed into a DTO.

## 6. Request Models and Response Models Should Be Separate

The JSON a client sends in and the JSON a server returns often have different read/write permissions. An account creation request can accept a password, while the response must never send the password back.

```java
public record CreateUserRequest(
        String username,
        String password,
        String displayName
) {
}

public record UserCreatedResponse(
        long id,
        String username,
        String displayName,
        Instant createdAt
) {
}
```

The service receives `CreateUserRequest`, hashes the password, and creates the domain object. The controller returns `UserCreatedResponse`. Do not reuse a request object as a response just because it already has the needed fields.

If a field is input-only and should not be output, Jackson provides `@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)`. Similarly, `READ_ONLY` can be used for fields only output by the server. These annotations are useful in some bidirectional contracts, but separate request/response DTOs are usually easier to understand and control.

## 7. Choosing the Right JSON Shape

A DTO determines not only field names, but also nesting structure, pagination, collections, nulls, and special values.

### 7.1. Nested Objects vs. Flat Structures

If data has independent meaning and is reused, nested objects can clearly reflect relationships:

```json
{
  "id": 42,
  "name": "An",
  "address": {
    "city": "Da Nang",
    "countryCode": "VN"
  }
}
```

For reports or integrations requiring flat columns, you can choose:

```json
{
  "user_id": 42,
  "user_name": "An",
  "address_city": "Da Nang",
  "address_country_code": "VN"
}
```

There is no single right shape for every situation. Choose based on how consumers access the data and the required level of stability. Avoid unnecessary deep nesting or returning an entire entity graph just because Jackson can serialize it.

### 7.2. Envelopes and Pagination

Large lists often need pagination metadata:

```java
public record PageResponse<T>(
        List<T> items,
        int page,
        int size,
        long totalElements,
        int totalPages
) {
}
```

JSON:

```json
{
  "items": [
    {"id": 42, "username": "an"},
    {"id": 43, "username": "binh"}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 125,
  "totalPages": 7
}
```

An envelope helps clients understand the data and pagination state. If multiple endpoints share the same envelope and semantics, a generic DTO can be reused. Do not use the same envelope if one flow uses cursor pagination, another uses offset/page number, or the metadata differs in meaning.

### 7.3. Nulls, Missing Fields, and Empty Collections

Decide explicitly:

- A field is always present but may be `null`.
- A null field is omitted when writing.
- A field with no data is written as an empty array `[]`.
- An inapplicable field is omitted completely.

Jackson supports `@JsonInclude` or mapper-level inclusion configuration:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record PublicProfileResponse(
        long id,
        String displayName,
        String avatarUrl
) {
}
```

`NON_NULL` omits fields with null values. It does not turn null into an empty string or empty collection. Clients need to know the difference between "no information", "value not set yet", and "list currently has no elements". For update APIs, the difference between a missing field and a null field can decide whether to preserve or clear a value.

### 7.4. Numeric Types, Dates/Times, and Enums

DTOs should use Java types matching the data's semantics:

- Money and decimals requiring precision: `BigDecimal`, do not convert via `double`.
- Event timestamps: typically `Instant` or an offset-based type per contract.
- Calendar dates: `LocalDate`.
- Statuses with a fixed set of values: enums, with a stable JSON string convention.

Do not let default formatting accidentally become the contract. Register the necessary date/time modules, define formats and timezones, and use `@JsonProperty` if the JSON field name must differ from the Java name. When changing an enum name or format, treat it as a contract change that can affect consumers.

## 8. Using Jackson Annotations at the Right Scope

Annotations help express the rules of a DTO, but should not be used to hide an overly broad output model.

| Annotation/Mechanism | Appropriate Purpose |
|---|---|
| `@JsonProperty` | Sets the JSON name or declares a property explicitly. |
| `@JsonPropertyOrder` | Stabilizes field order when the output format needs readable ordering or snapshots. |
| `@JsonInclude` | Selects conditions to include a value in JSON, such as omitting null. |
| `@JsonFormat` | Formats a date/time property or supported type. |
| `@JsonIgnore` | Excludes a specific property from JSON mapping. |
| `@JsonProperty(access = ...)` | Specifies the read/write direction of a property. |
| `@JsonView` | Selects property groups for defined representations. |
| `@JsonFilter` | Filters properties dynamically based on a configured filter. |
| Mix-in annotations | Applies annotations to types whose source code cannot be modified. |

### 8.1. `@JsonView` Does Not Replace Authorization

`@JsonView` can be used to create multiple views from the same class, such as a basic view and an admin view. This reduces the number of DTOs when representations are genuinely close. However, if an endpoint selects the wrong view or fails to check permissions before serializing, data can still be leaked.

A view is a property selection mechanism during serialization; it does not authenticate users and does not decide whether a user is authorized to see a field. For sensitive data or substantially different contracts, separate DTOs are usually clearer.

### 8.2. Dynamic Filters Need Allowlists and Access Control

`@JsonFilter` is useful when the set of fields is selected dynamically based on a valid request. However, if a filter is based on a denylist, new fields can be output before they are added to the exclusion list. Use allowlists and verify permissions before creating the filter. Do not accept arbitrary field names from clients and use them directly to decide what data to publish.

### 8.3. Custom Serializers Should Not Contain Authorization Logic

Serializers are appropriate for representing a value type in a special format, such as currency or a value object. Do not let a serializer query the current user itself, call an authorization service, or decide whether someone is allowed to see data. Those decisions belong to the application layer; a serializer should receive an appropriately prepared DTO.

## 9. One Shared Mapper or Multiple Mappers?

Most applications can use a single `ObjectMapper` configured globally for foundational rules: date/time modules, naming strategies, common serializers, and shared features. Differences in content should be expressed through DTOs.

If two integrations have genuinely different serialization requirements—for example, one needs a legacy timestamp format while another uses ISO-8601—separate mappers can be created per boundary. Each mapper must be fully configured before use and not mutated while handling requests.

For minor differences in a single operation, `ObjectWriter` or `ObjectReader` can create immutable variants:

```java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
String prettyJson = prettyWriter.writeValueAsString(response);
```

Do not mutate a singleton `ObjectMapper` per request to switch between public/admin policies. Select the right DTO and check authorization first; the mapper only performs serialization.

## 10. Designing Versioning and Compatibility for JSON Contracts

A JSON DTO consumed by clients or other services becomes a contract. Changing a field can affect code deployed elsewhere.

Commonly useful principles:

- Adding optional fields is usually more compatible than removing or renaming fields in use.
- Do not change a field's type, such as from number to string, without a consumer migration plan.
- Do not change a field's meaning while keeping the same name.
- Keep enum strings stable; have a strategy for new values unknown to older consumers.
- Define null, missing, and default values clearly.
- For events, store the schema version or manage versions via topic/subject/schema registry according to the integration platform.
- Document date/time formats, timezones, numeric precision, and pagination rules.

Example versioned event:

```java
public record UserCreatedEventV1(
        int schemaVersion,
        String eventId,
        long userId,
        String username,
        Instant occurredAt
) {
}
```

If a later version needs to add an account creation source, you can add an optional field or release a new schema/event version depending on compatibility requirements. Do not alter an existing event structure without checking active consumers.

For REST APIs, versions can be managed via URL, headers, or the organization's compatibility policy. Not every API needs a version inside every JSON object; what matters is that versioning is consistent and published.

## 11. Error DTOs Are Also a Separate Output Contract

Do not serialize Java exceptions or internal entities into error JSON. Define a stable error response:

```java
import java.time.Instant;
import java.util.Map;

public record ApiErrorResponse(
        String code,
        String message,
        Instant timestamp,
        String requestId,
        Map<String, String> fieldErrors
) {
}
```

Example:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Request contains invalid fields",
  "timestamp": "2026-11-12T09:00:00Z",
  "requestId": "req-100",
  "fieldErrors": {
    "email": "must be a valid email address"
  }
}
```

Do not include stack traces, SQL, internal paths, secrets, tokens, or unfiltered exception messages in the response. Internal logs can retain appropriate details for investigation. An error DTO lets clients handle errors using stable codes instead of parsing free-form messages.

## 12. Output Security: Allowlists, Authorization, and Sensitive Data

Designing dedicated DTOs reduces the risk of accidentally publishing fields, but application-layer controls are still required.

- Only map fields necessary for the use case.
- Check permissions before retrieving or placing sensitive data into a DTO.
- Do not include passwords, password hashes, API keys, access tokens, refresh tokens, or secrets in normal responses.
- Do not record sensitive data in events, exports, or audit logs without explicit requirements and controls.
- Handle personal data according to appropriate purpose, access scope, and retention limits.
- Do not rely on fields being `private`, `transient`, or null to protect JSON.
- Do not use a serializer to mask data after an entire domain object has already been selected as the response.

For example, an audit event should describe a change without recording secret values:

```java
public record UserSecurityAuditEvent(
        String eventId,
        long actorId,
        long targetUserId,
        String action,
        List<String> changedFields,
        Instant occurredAt
) {
}
```

If a user changes their password, `changedFields` can contain `password`, but the event does not contain the old password, new password, or hash. This modeling still provides the necessary audit information without copying secrets into logs.

## 13. Testing JSON Contracts per Use Case

Each important output DTO should have tests verifying the published fields. Tests should not only verify required fields are present, but also assert that sensitive fields do not appear.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PublicUserResponseTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void publicResponseContainsOnlyPublicFields() throws Exception {
        User user = new User(
                42L,
                "an",
                "An Nguyen",
                "password-hash",
                "internal note",
                false,
                List.of("USER", "ADMIN"),
                Instant.parse("2026-11-12T09:00:00Z")
        );

        PublicUserResponse response = PublicUserResponse.from(user);
        JsonNode json = mapper.readTree(mapper.writeValueAsString(response));

        assertEquals(42L, json.path("id").asLong());
        assertEquals("an", json.path("username").asText());
        assertEquals("An Nguyen", json.path("display_name").asText());
        assertFalse(json.has("passwordHash"));
        assertFalse(json.has("internalNote"));
        assertFalse(json.has("roles"));
        assertFalse(json.has("locked"));
    }
}
```

For systems with multiple clients, schema or snapshot tests should match the contract. Snapshot tests are useful for catching unintended structural changes, but must be updated intentionally when contracts change. Beyond serialization tests, test authorization to ensure endpoints do not return admin DTOs to unauthorized users.

## 14. Common Design Mistakes

### 14.1. Returning JPA Entities Directly

Entities can contain getters for internal fields, lazy relationships, or structures unsuitable for APIs. Direct serialization turns the persistence model into a public contract. Map to DTOs instead.

### 14.2. One Giant DTO for Every Endpoint

A DTO with dozens of nullable fields and flags to toggle fields on/off makes the contract hard to understand. Split by use case or groups of representations with stable meanings.

### 14.3. Using `Map<String, Object>` for a Known Schema

Maps are flexible but lose compile-time type checking, are prone to field name typos, and are hard to version. Use typed DTOs when the structure is known; only use maps when data is genuinely dynamic.

### 14.4. Relying on `@JsonIgnore` as the Sole Security Layer

Annotations can be altered or affected by mix-ins or other configurations. Allowlist DTOs combined with explicit authorization create a safer boundary.

### 14.5. Selecting `@JsonView` from Client Parameters Without Authorization

Views only select properties. Letting callers pick views unchecked can expose administrative data. View selection must be tied to verified permissions.

### 14.6. Mutating a Shared Mapper During Request Processing

Changing naming strategies, timezones, or features per request on a singleton can cause inconsistent behavior. Configure the mapper before use; use DTOs, `ObjectWriter`, or separate mappers for independent contracts.

### 14.7. Reusing Event DTOs as Response DTOs

Events and HTTP responses have different recipients, lifecycles, compatibility requirements, and semantics. Only share a type when two contracts are truly identical and share the same lifecycle; do not reuse solely to reduce class count.

## 15. Process for Designing a New JSON Model

When adding a new endpoint or integration, you can follow this sequence:

1. **Identify the consumer and purpose:** who reads the data and what do they need to do?
2. **Finalize the allowlist:** list permitted fields and why each field is needed.
3. **Choose Java types:** `BigDecimal` for exact decimals, date/time types matching semantics, enums, or value objects with clear contracts.
4. **Design the structure:** nested objects, arrays, envelopes, pagination, and null policies.
5. **Create a dedicated DTO:** name it to reflect the use case; do not use entities as responses.
6. **Write the mapping:** convert domain data to the DTO after checking permissions.
7. **Configure Jackson:** use shared naming, modules, formats, and features; avoid mutating shared mappers per request.
8. **Document versioning:** define rules for adding/removing/changing fields and enums.
9. **Test contracts and permissions:** verify field presence/absence, formats, and authorization.

## 16. Choosing Representations by Use Case

| Case | Model to Consider | Key Notes |
|---|---|---|
| Public profile | `PublicUserResponse` | Contains only public data, small allowlist. |
| Admin screen | `AdminUserResponse` | Check permissions before building DTO; only add needed admin fields. |
| Create/update request | `CreateUserRequest`, `UpdateUserRequest` | Separate from response; define missing/null and validation clearly. |
| Message event | `UserCreatedEvent` | Stable schema, event ID, timestamp, version, and idempotency. |
| Report/export | `UserExportRow` | Flat structure, fixed column names and formats. |
| Audit log | `UserSecurityAuditEvent` | Records action and changed fields; does not record secrets. |
| REST API error | `ApiErrorResponse` | Stable error codes, safe information, no stack trace exposure. |
| Truly dynamic data | `JsonNode` or controlled map | Validate structure and limit input; do not replace DTOs when schema is known. |

Jackson provides many ways to customize JSON, but a sustainable output policy begins with choosing the right data model for the right consumer. Domain models and entities serve business logic and persistence; public DTOs, admin DTOs, requests, events, exports, and audits may each need separate contracts. Prefer allowlists, intentional mapping, and application-layer authorization. Use annotations and serializers to express formatting rules, use stably configured mappers, and test JSON against each contract. That way, internal Java changes rarely affect consumers, while published data matches its intended purpose and access permissions.
