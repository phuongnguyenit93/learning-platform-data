# Separating Request DTOs and Response DTOs by API Contract

In a Spring application using Jackson, an endpoint typically receives JSON from a client, converts the JSON into a Java object, invokes a service to execute business logic, and returns a JSON response. A common design mistake is using the same class for the request, the response, and the database entity. This may look convenient initially because it reduces the number of classes and mapping code, yet it tightly couples the API contract to internal structure: adding a database field can accidentally leak data, changing input validation can affect responses, and clients can send properties the server never intended to allow updating.

The solution is to separate models by role:

- **Request DTO** describes the data a client is permitted to send into a specific use case.
- **Response DTO** describes the data the server commits to returning to the client.
- **Domain model/entity** describes internal application state and behavior or the persistence model.

Jackson handles binding request JSON into request DTOs and serializing response DTOs into JSON. Spring coordinates the HTTP lifecycle, validation, and exception handling. The service/domain layer owns business rules. Mapping between these models establishes clear boundaries and allows each contract to evolve independently.

## 1. Why Not Use One Class for All Directions?

Suppose the system has a user entity:

```java
@Entity
public class User {
    @Id
    @GeneratedValue
    private Long id;

    private String username;
    private String email;
    private String passwordHash;
    private boolean admin;
    private Instant createdAt;
    private Instant lastLoginAt;

    // Getters and setters
}
```

If the controller accepts `User` directly:

```java
@PostMapping("/users")
public User create(@RequestBody User user) {
    return userRepository.save(user);
}
```

clients can send fields such as `id`, `admin`, `passwordHash`, or `createdAt`. If Jackson binds these properties and the code saves the object directly, the application may allow clients to control values only the server should set. This is a mass assignment / over-posting risk.

If the entity is serialized directly, Jackson may expose `passwordHash`, login metadata, or internal fields in the response. With JPA, the entity may also contain lazy proxies, bidirectional relationships causing circular references, large collections, or data outside the API contract.

Separating DTOs restricts the controller to accepting and returning only fields defined for the use case:

```java
public record CreateUserRequest(
    String username,
    String email,
    String password
) {}

public record UserResponse(
    Long id,
    String username,
    String email,
    Instant createdAt
) {}
```

The entity still holds `passwordHash` and `admin`, but they do not appear in the request or response DTOs.

## 2. Three Models Have Three Different Responsibilities

| Model | Who Creates/Provides It? | Purpose | Should It Depend on Jackson? |
|---|---|---|---|
| Request DTO | Sent by client, bound by Jackson | Express input for an endpoint/use case | May have Jackson and validation annotations |
| Response DTO | Created by application, serialized by Jackson | Publish data to the client | May have Jackson annotations to control output |
| Domain model/entity | Service/domain/repository | Represent state, invariants, and persistence | Should stay independent of HTTP/JSON details when possible |

Every use case does not necessarily need its own separate class for every data type. However, request and response should only share a class when their contract, validation, lifecycle, and semantics are genuinely identical. Do not reuse a class merely because its current field names happen to match.

For instance, a user domain can have distinct DTOs:

- `CreateUserRequest`: `username`, `email`, `password`.
- `UpdateUserProfileRequest`: `displayName`, `phoneNumber`.
- `ChangePasswordRequest`: `currentPassword`, `newPassword`.
- `UserResponse`: `id`, `username`, `displayName`, `createdAt`.
- `AdminUserResponse`: adds role/status for authorized admin clients.

Each use case has different inputs and outputs. That expresses permissions and business meaning directly in Java types.

## 3. Request DTOs Contain Only Permitted Input Fields

A request DTO should describe the endpoint's input precisely. For example:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(min = 3, max = 40)
    String username,

    @NotBlank
    @Email
    @Size(max = 254)
    String email,

    @NotBlank
    @Size(min = 12, max = 128)
    String password
) {}
```

Clients have no `id`, `admin`, `passwordHash`, or `createdAt` properties in the request contract. Jackson binds only to components exposed by the DTO.

If using a traditional class instead of a record:

```java
public class CreateUserRequest {
    @NotBlank
    @Size(min = 3, max = 40)
    private String username;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @NotBlank
    @Size(min = 12, max = 128)
    private String password;

    public CreateUserRequest() {
    }

    // Getters and setters
}
```

Jackson can bind records on versions supporting record constructors and can bind JavaBeans via default constructors/setters or creators. Use a Jackson version and configuration compatible with your project's Java baseline.

### 3.1. Do not use a request DTO as an entity

Request DTOs typically carry raw client data, such as a plaintext password or string country code. Entities may require `passwordHash`, domain enums, object relationships, and server-managed metadata.

The mapping service converts from request to domain:

```java
public User createUser(CreateUserRequest request) {
    User user = new User();
    user.setUsername(request.username());
    user.setEmail(request.email());
    user.setPasswordHash(passwordEncoder.encode(request.password()));
    user.setAdmin(false);
    user.setCreatedAt(clock.instant());
    return userRepository.save(user);
}
```

The server decides `admin`, password hashing, and timestamps. Clients cannot control those fields through the JSON request.

## 4. Response DTOs Contain Only Publishable Fields

A response DTO describes the API's output. For example:

```java
public record UserResponse(
    Long id,
    String username,
    String email,
    Instant createdAt
) {}
```

Mapping from the entity:

```java
private UserResponse toResponse(User user) {
    return new UserResponse(
        user.getId(),
        user.getUsername(),
        user.getEmail(),
        user.getCreatedAt()
    );
}
```

The response has no password hash, internal flags, reset tokens, or persistence relationships. Even if fields are added to the entity in the future, the JSON response will not change automatically unless the DTO is updated.

### 4.1. Use different responses by permission or use case

A public profile endpoint might return:

```java
public record PublicUserResponse(
    Long id,
    String username,
    String displayName
) {}
```

An administrative endpoint might return:

```java
public record AdminUserResponse(
    Long id,
    String username,
    String email,
    boolean enabled,
    Set<String> roles,
    Instant createdAt
) {}
```

Avoid using one huge `UserResponse` and hiding/showing fields conditionally per endpoint. Dedicated DTOs clarify contracts and make permission-based data control easier.

## 5. Jackson in the Spring Request/Response Lifecycle

In Spring MVC, `@RequestBody` asks an `HttpMessageConverter` to read the body. For JSON, the converter typically uses Jackson's `ObjectMapper` to deserialize the request DTO.

The response object returned by the controller is serialized through the corresponding converter.

Controller example:

```java
@RestController
@RequestMapping("/api/users")
public class UserController {
    private final UserService userService;

    public UserController(UserService userService) {
        this.userService = userService;
    }

    @PostMapping
    public ResponseEntity<UserResponse> create(
            @Valid @RequestBody CreateUserRequest request) {

        User user = userService.createUser(request);
        UserResponse response = toResponse(user);

        return ResponseEntity
            .created(URI.create("/api/users/" + response.id()))
            .body(response);
    }
}
```

Processing flow:

```text
HTTP JSON request
      |
      v
Jackson HttpMessageConverter
      |
      v
CreateUserRequest
      |
      v
Bean Validation (@Valid)
      |
      v
Controller / Service
      |
      v
Domain entity + repository
      |
      v
UserResponse mapping
      |
      v
Jackson HttpMessageConverter
      |
      v
HTTP JSON response
```

Jackson handles serialization/deserialization; Spring wires the mapper to HTTP and triggers validation; the service/domain handles business rules.

### 5.1. Do not let controllers return entities directly

Even if an entity currently serializes to the desired JSON, doing so couples the persistence model to the public API. Adding a lazy relation, renaming a field, or adding metadata can alter output unexpectedly.

Map entities to response DTOs before returning. If you need efficient projections from the database, query directly into a projection/DTO instead of loading the entire entity and mapping it.

## 6. Placing Bean Validation at the Request Boundary

A request DTO is the right place to check that input is structurally valid:

```java
public record RegisterRequest(
    @NotBlank
    @Size(min = 3, max = 40)
    String username,

    @NotBlank
    @Email
    String email,

    @NotBlank
    @Size(min = 12)
    String password
) {}
```

The controller uses `@Valid`:

```java
@PostMapping("/register")
public UserResponse register(@Valid @RequestBody RegisterRequest request) {
    return userService.register(request);
}
```

If constraints fail, Spring MVC typically throws `MethodArgumentNotValidException` (depending on version and method-validation declarations). You can handle it with `@RestControllerAdvice` to return consistent errors.

Do not use a response DTO to validate requests simply because fields overlap. Responses may have server-generated read-only fields, while requests have specific constraints such as required passwords or password confirmation.

### 6.1. Structural validation vs. business validation

Bean Validation is suited for rules such as:

- Not null, not blank.
- Length, patterns, and formats.
- Positive numbers or within-range values.
- Valid nested objects and collections.
- Cross-field relationships.

Checks such as whether a username already exists, whether a user has permission to change a role, whether an account is active, or whether a balance is sufficient usually require repositories or runtime state. They should be handled in the service/domain layer rather than relying solely on DTO annotations.

## 7. Do Not Use @JsonIgnore to Mask DTO Design Flaws

Jackson has annotations like `@JsonIgnore`, `@JsonProperty(access = READ_ONLY)`, or `WRITE_ONLY` to control properties during serialization/deserialization. They are useful where needed, but they do not replace separating request and response models.

Example:

```java
public class UserPayload {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;
}
```

`WRITE_ONLY` allows reading `password` from input without serializing it to output. However, if the same class also has `admin`, `id`, or other fields whose semantics vary by use case, a single DTO becomes increasingly difficult to manage.

A `CreateUserRequest` with `password` and a `UserResponse` without `password` are usually much clearer than one class stuffed with access-mode annotations.

### 7.1. @JsonIgnoreProperties(ignoreUnknown = true) is not an input allowlist

This annotation ignores unknown properties during deserialization. It does not guarantee the client sent only valid fields. If an endpoint needs to catch payloads sending extra fields, keep unknown-property failure enabled or use an appropriate schema/validation mechanism.

For security-sensitive inputs, avoid global lenient configuration that silently ignores typos or unauthorized fields.

## 8. Avoiding Mass Assignment and Over-Posting

Mass assignment occurs when client data is bound directly into an object containing more sensitive fields than the endpoint contract permits.

Dangerous example:

```java
@PatchMapping("/{id}")
public User update(@PathVariable Long id, @RequestBody User user) {
    user.setId(id);
    return userRepository.save(user);
}
```

A client can send:

```json
{
  "username": "alice",
  "admin": true,
  "enabled": true,
  "passwordHash": "attacker-value"
}
```

Depending on how binding and merging work, internal fields can be overwritten unexpectedly.

Separate request DTO:

```java
public record UpdateUserProfileRequest(
    @NotBlank String displayName,
    @Size(max = 30) String phoneNumber
) {}
```

The service updates only permitted fields:

```java
public User updateProfile(Long id, UpdateUserProfileRequest request) {
    User user = userRepository.findById(id)
        .orElseThrow(() -> new UserNotFoundException(id));

    user.setDisplayName(request.displayName());
    user.setPhoneNumber(request.phoneNumber());

    return userRepository.save(user);
}
```

Never blindly use reflection copiers or auto-mappers to copy all properties from a request into an entity. Input mapping should be an allowlist: only fields permitted by the use case are assigned.

## 9. Separating DTOs by Use Case Instead of Generic CRUD Entities

A single `Product` entity may serve multiple endpoints, each with different inputs:

```java
public record CreateProductRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @PositiveOrZero BigDecimal price
) {}

public record UpdateProductDetailsRequest(
    @NotBlank String name,
    @Size(max = 2000) String description
) {}

public record ChangeProductPriceRequest(
    @NotNull @PositiveOrZero BigDecimal newPrice,
    @NotBlank String reason
) {}
```

Responses may also differ:

```java
public record ProductSummaryResponse(
    Long id,
    String sku,
    String name,
    BigDecimal price
) {}

public record ProductDetailsResponse(
    Long id,
    String sku,
    String name,
    String description,
    BigDecimal price,
    boolean available,
    Instant updatedAt
) {}
```

These DTOs do not match the entity one-for-one, nor do they need to match each other. They accurately describe each use case and response contract.

## 10. Manual Mapping Between DTOs and Domain

Manual mapping is often a strong choice when field counts are small or business logic needs control over each assignment:

```java
private Product toNewProduct(CreateProductRequest request) {
    Product product = new Product();
    product.setSku(request.sku());
    product.setName(request.name());
    product.setPrice(request.price());
    product.setAvailable(false);
    return product;
}

private ProductSummaryResponse toSummary(Product product) {
    return new ProductSummaryResponse(
        product.getId(),
        product.getSku(),
        product.getName(),
        product.getPrice()
    );
}
```

Advantages:

- Clearly shows which fields are allowed to be copied.
- Easy to add conversion logic, defaults, and normalization.
- Requires no additional mapping framework.
- The compiler catches constructor argument changes on records.

The drawback is repetitive mapping code when DTOs are large and endpoints are numerous.

### 10.1. Mapping should not embed complex business logic inside controllers

Controllers should coordinate HTTP, while mapping can live in an assembler/mapper component or service depending on scale. Do not turn controllers into a dumping ground for every conversion rule and domain update.

Example component:

```java
@Component
public class UserApiMapper {
    public UserResponse toResponse(User user) {
        return new UserResponse(
            user.getId(),
            user.getUsername(),
            user.getEmail(),
            user.getCreatedAt()
        );
    }
}
```

The mapper component only converts representations; permission checks and invariants still belong in the service/domain.

## 11. Using MapStruct or a Mapping Framework When Needed

When there are many DTOs and extensive mappings, MapStruct can generate mapping code at compile time:

```java
@Mapper(componentModel = "spring")
public interface UserApiMapper {
    UserResponse toResponse(User user);
}
```

MapStruct reduces boilerplate and catches some incomplete mappings at compile time. However, never configure it to automatically copy every field from a request into a sensitive entity.

For create/update requests, declare mappings explicitly:

```java
@Mapper(componentModel = "spring")
public interface UserCommandMapper {
    @Mapping(target = "id", ignore = true)
    @Mapping(target = "admin", ignore = true)
    @Mapping(target = "passwordHash", ignore = true)
    @Mapping(target = "createdAt", ignore = true)
    User toEntity(CreateUserRequest request);
}
```

After mapping, the service must still hash the password, set server-side metadata, and check permissions. If MapStruct cannot express a business rule cleanly, write explicit logic in the service instead of forcing the framework to handle it.

## 12. DTOs and Jackson Naming/Format Annotations

DTOs sit at the API boundary, so they can use Jackson annotations to stabilize JSON property names:

```java
public record CreateUserRequest(
    @JsonProperty("display_name")
    @NotBlank
    String displayName,

    @JsonProperty("email_address")
    @NotBlank
    @Email
    String email
) {}
```

JSON:

```json
{
  "display_name": "An",
  "email_address": "an@example.com"
}
```

`@JsonProperty` keeps wire-format names independent of Java property names. You can also use a mapper-wide naming strategy like snake_case, provided every endpoint follows the same contract. If an API uses special field names, explicit annotations can be easier to read.

### 12.1. @JsonAlias for legacy names during deserialization

When an API needs to support legacy names during migration:

```java
public record SearchRequest(
    @JsonAlias("q")
    String query
) {}
```

`@JsonAlias` accepts aliases during deserialization. During serialization, the primary property name is still used according to Jackson's metadata. This is a compatibility transition tool; do not keep aliases indefinitely once the contract is cleanly versioned.

### 12.2. @JsonProperty.Access

Jackson can specify an access mode:

```java
public class TokenResponse {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private String tokenId;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String secret;
}
```

`READ_ONLY`/`WRITE_ONLY` follow Jackson's read/write direction. Be careful because "read" in API annotations can be confused with the server's perspective; understand accurately whether it means deserializing input or serializing output per Jackson's definition. With separate request and response DTOs, you rarely need access modes to distinguish the two contracts.

## 13. Date/Time and Data Types in DTOs

Requests and responses should define time formats clearly. For example:

```java
public record CreateEventRequest(
    @NotNull
    Instant startsAt
) {}
```

With Jackson's Java Time module, `Instant` is typically serialized/deserialized according to `JavaTimeModule` and related features. APIs should standardize on ISO-8601 UTC or a documented representation.

When using `LocalDate`, `LocalDateTime`, `OffsetDateTime`, or `Instant`, distinguish their semantics:

- `LocalDate`: calendar date without timezone.
- `LocalDateTime`: local date/time without offset.
- `OffsetDateTime`: date/time with an offset.
- `Instant`: an absolute point on the UTC timeline.

Do not use `LocalDateTime` for global timestamps without a timezone rule. Request DTOs should choose types reflecting the contract, not merely whatever happens to be convenient for the entity.

## 14. PATCH and the Difference Between Absent, Null, and Empty

Separating request DTOs is especially important for PATCH. In an update request, three states can have distinct meanings:

- Field **absent**: client did not request changing the field.
- Field with **null**: client requested clearing/deleting the value if the contract permits.
- Field with **empty**: client set an empty string or empty collection.

A standard Java DTO:

```java
public record UpdateProfileRequest(String displayName) {}
```

cannot distinguish absent from JSON `null`: both can produce `displayName == null`. If the API needs to tell them apart, use a representation carrying presence information.

One approach is a wrapper like `JsonNullable<T>` (external library) or a custom field wrapper class. The idea:

```java
public record PatchField<T>(boolean present, T value) {}
```

The deserializer/DTO binder needs to record whether the key appeared. Then:

| JSON | Desired State |
|---|---|
| `{}` | `present=false` |
| `{"displayName":null}` | `present=true`, `value=null` |
| `{"displayName":""}` | `present=true`, `value=""` |
| `{"displayName":"An"}` | `present=true`, `value="An"` |

Do not invent your own presence wrapper if the project already follows JSON Merge Patch / JSON Patch standards or uses a compatible wrapper library. What matters is defining the contract semantics clearly and testing every case.

### 14.1. JSON Merge Patch and JSON Patch

JSON Merge Patch (RFC 7396) uses an object patch where `null` typically means deleting a member; JSON Patch (RFC 6902) describes operations such as `add`, `remove`, and `replace` by path. The two standards have different semantics.

If an endpoint uses `application/merge-patch+json` or `application/json-patch+json`, use a parser/representation suited to that media type and test `null`/absent according to the standard. Do not assume an ordinary PATCH DTO automatically exhibits those standards' semantics.

## 15. Collections and Nested DTOs

Requests and responses can contain nested objects and collections:

```java
public record AddressRequest(
    @NotBlank String street,
    @NotBlank String city,
    @NotBlank String countryCode
) {}

public record CreateCustomerRequest(
    @NotBlank String name,
    @NotNull @Valid AddressRequest address,
    @NotEmpty List<@NotBlank String> tags
) {}
```

`@Valid` triggers cascade validation into `address`. Container element constraints validate each tag. Jackson binds nested JSON into the corresponding nested DTOs.

Responses can use a different nested type:

```java
public record AddressResponse(
    String street,
    String city,
    String countryName
) {}

public record CustomerResponse(
    Long id,
    String name,
    AddressResponse address,
    List<String> tags
) {}
```

The request carries `countryCode`, while the response might return `countryName`. There is no need to share `AddressDto` when input and output have different meanings.

## 16. Response Projections and Query Performance

Separating response DTOs does not force loading full entities. For large lists or read-heavy queries, you can use projections:

```java
public interface UserSummaryProjection {
    Long getId();
    String getUsername();
    String getEmail();
}
```

The repository can return the projection, which is then mapped to the response DTO. Or use a JPQL constructor projection:

```java
@Query("""
    select new com.example.api.UserResponse(
        u.id, u.username, u.email, u.createdAt
    )
    from User u
    where u.id = :id
    """)
Optional<UserResponse> findResponseById(Long id);
```

This query example depends on the response DTO's constructor/type and the persistence provider. Keep DTOs in an appropriate API/application package; avoid letting the persistence layer depend on public web contracts if architecture requires strict layering.

Projections read only needed fields, avoid lazy loading, and reduce allocations. Still, query optimization should be based on measurement; DTO separation is primarily a decision about contracts and data safety.

## 17. Do Not Serialize JPA Entities Directly

Serializing entities directly can cause several issues:

- **LazyInitializationException:** Jackson accesses lazy relations after the persistence context has closed.
- **N+1 queries:** serializing collection relations can trigger many extra queries.
- **Infinite recursion:** bidirectional relations `User -> Orders -> User` create reference cycles.
- **Data exposure:** internal fields or sensitive relations get written out to JSON.
- **Contract instability:** changing entity mappings alters the API response.

You may see `@JsonManagedReference`, `@JsonBackReference`, `@JsonIdentityInfo`, or `@JsonIgnore` used to mitigate some issues when serializing entities. However, those annotations do not solve overall coupling and field exposure.

Building response DTOs inside a transaction/service or using projections is a better way to control output. Fetch only the needed data and prevent Jackson from walking the entire persistence object graph.

## 18. Package Organization for Request/Response DTOs

A simple organization:

```text
com.example.users
  api
    UserController.java
    request
      CreateUserRequest.java
      UpdateUserProfileRequest.java
      ChangePasswordRequest.java
    response
      UserResponse.java
      AdminUserResponse.java
      UserSummaryResponse.java
    mapper
      UserApiMapper.java
  application
    UserService.java
    command
      CreateUserCommand.java
  domain
    User.java
    UserRepository.java
```

In small applications, you may not need many subpackages. What matters is that readers can tell which classes belong to the HTTP contract and which belong to domain/persistence.

If the domain layer should not depend on the API module, request DTOs can be translated into application commands:

```java
public record CreateUserCommand(
    String username,
    String email,
    String rawPassword
) {}
```

The controller converts the request DTO into a command; the application service processes the command and returns a domain result; the API mapper constructs the response DTO. This provides deeper decoupling, useful when use cases are complex or multiple transports exist (HTTP, messaging, CLI).

## 19. Versioning and Evolution of API DTOs

Request/response DTOs are public contracts, so changes must be evaluated for compatibility.

### 19.1. Adding response fields

Adding an optional response field is usually compatible with clients that ignore unknown properties, though not every client does so. Some clients or generated models may be strict. Check actual consumers before releasing.

### 19.2. Adding request fields

Adding a required request field can break older clients. New fields should usually be optional/defaulted during a transition period or properly versioned.

### 19.3. Renaming fields

Old aliases can be accepted with `@JsonAlias` during migration, while responses should emit one canonical name. Never serialize both the old and new names simultaneously unless explicitly required by the contract.

### 19.4. Removing or changing semantics

Removing a field, changing units, changing enum tokens, or altering null semantics can break clients even if JSON still parses. Versioning must consider semantics, not just property names.

### 19.5. Versioning endpoints or media types

Depending on the system, you can version via URL (`/v1/users`), headers, media types, or a schema registry. Choose a consistent policy, include a deprecation window, and maintain contract tests for older consumers.

## 20. Standardizing Request Errors and Dedicated Error Responses

Request DTO validation can fail before the service runs. Error responses should have their own contract, for example:

```java
public record ApiErrorResponse(
    String code,
    String message,
    List<FieldErrorResponse> errors
) {}

public record FieldErrorResponse(
    String field,
    String code,
    String message
) {}
```

Exception handler:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiErrorResponse> handleValidation(
            MethodArgumentNotValidException exception) {

        List<FieldErrorResponse> errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> new FieldErrorResponse(
                error.getField(),
                error.getCode(),
                error.getDefaultMessage()
            ))
            .toList();

        return ResponseEntity.badRequest().body(
            new ApiErrorResponse(
                "VALIDATION_FAILED",
                "Request validation failed",
                errors
            )
        );
    }
}
```

This is a Spring MVC example; exceptions may differ when using method validation, different Spring versions, or custom converters. Never return sensitive rejected values such as passwords or tokens in errors. Use stable error codes for client handling and localizable messages.

## 21. Testing Request/Response Contracts

Separating DTOs makes contract testing clear. You should have the following test layers:

### 21.1. Jackson serialization/deserialization tests

Verify JSON field names and formats:

```java
class UserApiJsonTest {
    private final ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();

    @Test
    void bindsCreateRequest() throws Exception {
        String json = """
            {
              "username": "alice",
              "email": "alice@example.com",
              "password": "a-strong-password"
            }
            """;

        CreateUserRequest request = mapper.readValue(
            json,
            CreateUserRequest.class
        );

        assertEquals("alice", request.username());
        assertEquals("alice@example.com", request.email());
    }

    @Test
    void responseDoesNotExposeInternalFields() throws Exception {
        UserResponse response = new UserResponse(
            10L,
            "alice",
            "alice@example.com",
            Instant.parse("2026-01-01T00:00:00Z")
        );

        String json = mapper.writeValueAsString(response);

        assertTrue(json.contains("\"username\""));
        assertFalse(json.contains("passwordHash"));
        assertFalse(json.contains("admin"));
    }
}
```

Test response DTOs directly to confirm the output contract. For security-sensitive fields, also test the controller response to ensure entities are not returned by mistake.

### 21.2. Bean Validation tests

```java
class CreateUserRequestValidationTest {
    private final Validator validator = Validation
        .buildDefaultValidatorFactory()
        .getValidator();

    @Test
    void rejectsBlankUsername() {
        CreateUserRequest request = new CreateUserRequest(
            " ",
            "alice@example.com",
            "a-strong-password"
        );

        Set<ConstraintViolation<CreateUserRequest>> violations =
            validator.validate(request);

        assertTrue(violations.stream()
            .anyMatch(v -> v.getPropertyPath().toString().equals("username")));
    }
}
```

In real tests, close the `ValidatorFactory` appropriately for the test lifecycle or use a Spring-injected validator. Never create a new factory per production request.

### 21.3. Spring MVC integration tests

`MockMvc` can verify that JSON requests are bound, validation is invoked, and responses match the contract:

```java
@WebMvcTest(UserController.class)
class UserControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    UserService userService;

    @Test
    void rejectsInvalidRequest() throws Exception {
        mockMvc.perform(post("/api/users")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "username": " ",
                      "email": "bad-email",
                      "password": "short"
                    }
                    """))
            .andExpect(status().isBadRequest());
    }
}
```

Depending on the Spring Boot version, `@MockBean` may be replaced by a newer mock-bean API. This example only illustrates endpoint testing; use the annotation matching your project's baseline.

### 21.4. Testing disallowed fields

If the contract requires rejecting unknown properties, test requests containing fields like `admin` or `passwordHash` and verify the server rejects them. If the mapper is configured to ignore unknown properties, verify that the DTO does not bind sensitive fields and the service does not copy them from an arbitrary `Map`.

## 22. Common Mistakes

**Using a JPA entity as the request body.** Clients can manipulate internal fields, relationships, or state not permitted by the use case. Create request DTOs per use case.

**Returning an entity directly from a controller.** Risks exposing fields, lazy loading, N+1 queries, and circular references. Map to a response DTO.

**Using one DTO for create, update, and response.** Each direction has different required, default, and read-only fields. Separate models by contract.

**Relying solely on `@JsonIgnore` to protect fields.** Annotations can be changed or overridden by configuration; separate DTOs establish a clearer allowlist.

**Copying all request properties to an entity with a reflection mapper.** That opens a path to mass assignment. Input mapping should be an allowlist and enforce permission checks.

**Placing validation only in the service after writing data.** Request DTOs should be validated at the boundary before the use case runs; domain invariants must still be protected in the domain/service.

**Letting response DTOs contain nested entity objects.** That pulls the persistence model right back into the API. Create nested response DTOs/projections.

**Failing to distinguish absent from null in PATCH.** Plain DTOs can lose presence information. Choose JSON Patch / Merge Patch or a wrapper carrying presence information.

**Renaming properties without versioning or client migration.** Use temporary aliases, contract tests, and a deprecation plan.

**Using one giant response for every permission level.** Separate responses by audience/use case to prevent sensitive fields from appearing unintentionally.

**Testing only the mapper without testing the HTTP endpoint.** Spring converters, validation, and exception handlers are part of the API contract. Include integration tests for controllers.

## 23. Workflow for Designing DTOs for an Endpoint

1. Identify the use case and the data clients are allowed to send.
2. Create a request DTO containing only the necessary input fields.
3. Add Bean Validation constraints for null, blank, length, format, and range.
4. Define semantics for absent, null, empty, and defaults—especially for PATCH.
5. Let Jackson bind JSON into the request DTO via Spring `@RequestBody`.
6. Use `@Valid` to validate the request before invoking the service.
7. Convert the request DTO into a command/domain input via allowlist mapping.
8. Let the service/domain check permissions, invariants, and runtime state.
9. Create a response DTO containing only publishable fields.
10. Serialize the response DTO through Jackson; avoid returning entities directly.
11. Version field names, enums, date/time formats, and null semantics as an API contract.
12. Test Jackson binding, response JSON, validation, unknown fields, and controller HTTP behavior.

## Conclusion

Separating request DTOs and response DTOs keeps the API contract independent of domain entities and persistence models. A request DTO acts as an allowlist of client-permitted inputs and hosts input validation; the service converts the request into a command/domain state and controls server-managed fields. A response DTO publishes only what the endpoint commits to returning, avoiding exposure of password hashes, internal flags, lazy relations, or database details. Jackson binds requests and serializes responses through Spring message converters; manual mapping or MapStruct connects DTOs with the domain. For PATCH, preserve presence information when absent, null, and empty carry distinct meanings. Test both the mapper and the controller so actual JSON conforms to the contract, stays secure, and can evolve independently.
