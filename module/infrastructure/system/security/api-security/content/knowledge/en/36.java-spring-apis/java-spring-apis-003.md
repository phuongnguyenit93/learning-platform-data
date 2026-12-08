# DTOs Instead of Exposing Entities Directly

In Java/Spring applications, a JPA entity models data persisted in the database and typically carries relationships, persistence state, internal keys, and business-supporting attributes. An HTTP API, however, requires a stable data contract that exposes only the fields a caller is permitted to send or see. Returning entities directly from controllers or binding request bodies directly to entities tightly couples these two models and can introduce security vulnerabilities.

A DTO (Data Transfer Object) is a data type designed for a specific exchange boundary. A request DTO defines what the client may send; a response DTO defines what the API may return. Entities remain in the domain/persistence layer. Services check permissions and business rules, then map between DTOs and entities using an attribute allowlist.

This design reduces the risk of mass assignment, internal data leakage, accidental modification of sensitive fields, serialization loops, and unintended API changes when the database schema evolves. DTOs do not create authorization by themselves; every operation must still authenticate the caller, enforce function/object/tenant permissions, and validate input data.

## 1. Entities and DTOs Serve Two Different Purposes

A JPA entity usually reflects the storage model and relationships:

~~~java
@Entity
@Table(name = "users")
public class UserEntity {
    @Id
    private UUID id;

    private String email;
    private String displayName;
    private String passwordHash;
    private boolean enabled;
    private String role;
    private UUID tenantId;
    private Instant createdAt;
    private Instant updatedAt;

    @OneToMany(mappedBy = "user")
    private List<OrderEntity> orders;
}
~~~

If this entity is returned directly, the API may accidentally serialize the password hash, role, tenant ID, internal timestamps, or the `orders` relationship into JSON. If the entity is used as the request body, clients can attempt to submit fields the endpoint never intended to allow changing.

DTOs contain only the subset of data appropriate for the use case:

~~~java
public record UserResponse(
    UUID id,
    String displayName
) {}

public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName
) {}
~~~

Entities describe data and behavior in the domain/persistence layer. DTOs describe the contract at the API boundary. One entity may back multiple endpoints, each with distinct request/response DTOs.

## 2. Why Is Exposing Entities Directly Dangerous?

Main risks:

| Risk | How It Happens | Consequence |
|---|---|---|
| Mass assignment | Request binds directly to an entity containing sensitive fields | Caller modifies role, owner, tenant, or state |
| Excessive data exposure | Serializing an entity containing fields not meant for clients | Leaks password hash, internal notes, PII, or metadata |
| Broken object property authorization | Failing to control read/write permissions per property | User modifies disallowed fields or reads out-of-scope data |
| Persistence coupling | Entity schema changes alter the JSON contract | Unintended breaking changes to API compatibility |
| Lazy loading/N+1 | Serializer accesses JPA relationships | Unexpected queries, large data loads, session errors |
| Circular references | Entity has bidirectional relationships | Recursive JSON, failed or oversized responses |
| Over-posting | Client sends extra fields unexpected by the controller | Business state is altered |
| Tenant leakage | Entity relationships pull in objects from another tenant | Cross-tenant data exposure |

For example, suppose an endpoint intends only to allow changing `displayName` but accepts `UserEntity`. An attacker adds `role`, `enabled`, or `tenantId` to the JSON. If the binder writes those fields into the entity and the service persists the whole object, the caller can escalate privileges or move resources to another tenant.

DTOs restrict which fields can be sent or received right at the API contract. Services must still enforce authorization and explicit mapping; DTOs do not replace those steps.

## 3. Request DTOs as an Input Allowlist

A request DTO should declare the exact fields the endpoint accepts. Do not reuse an entity as a DTO and try to exclude sensitive fields with annotations.

Profile update example:

~~~java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    @Size(max = 254)
    String contactEmail
) {}
~~~

Controller:

~~~java
@PutMapping("/api/v1/me/profile")
public UserResponse updateProfile(
        @Valid @RequestBody UpdateProfileRequest request,
        @AuthenticationPrincipal Jwt jwt) {

    UUID userId = UUID.fromString(jwt.getSubject());
    return userService.updateOwnProfile(userId, request);
}
~~~

Clients cannot update `passwordHash`, `role`, `enabled`, `tenantId`, or `createdAt` through this DTO because those fields do not exist in the contract. If a client sends extra unexpected fields, choose an explicit policy: reject unknown properties or ignore them per your compatibility contract; never bind undeclared fields onto an entity.

For sensitive APIs, rejecting unknown fields helps catch over-posting and client bugs early. If forward compatibility is required, explicitly define which fields are extensible and prevent unknown properties from affecting domain objects.

## 4. Response DTOs as an Output Allowlist

A response DTO defines the exact data the API exposes:

~~~java
public record UserResponse(
    UUID id,
    String displayName,
    String avatarUrl
) {}
~~~

Never return an entity and rely on the frontend to hide fields. Data present in the response can still be inspected via browser developer tools, proxies, or other clients.

A response DTO should:

- Contain only fields necessary for the use case.
- Exclude password hashes, tokens, secrets, internal flags, or cross-tenant data.
- Include PII only when the endpoint and caller are authorized to view it.
- Avoid exposing raw persistence relationships.
- Maintain stable field types and names per the API contract.
- Avoid automatically serializing large object graphs.

If there are multiple audiences—such as end users, tenant admins, and support operators—create separate response DTOs or projections per use case. Do not return one full `UserResponse` for every endpoint and hope each controller remembers to strip fields.

## 5. Split DTOs by Use Case, Not One DTO for Everything

A `User` entity may be used across several workflows:

| Use Case | Appropriate DTO | Typical Fields |
|---|---|---|
| View profile | `UserProfileResponse` | `id`, `displayName`, `avatarUrl` |
| Update profile | `UpdateProfileRequest` | `displayName`, `contactEmail` |
| Create user | `CreateUserRequest` | `email`, `displayName`, invitation data |
| User administration | `AdminUserResponse` | Permitted administrative fields |
| Change status | `ChangeUserStatusRequest` | Allowlisted action or target status |
| Reset password | `ResetPasswordRequest` | Reset token and new password per dedicated flow |

Avoid a single `UserDto` with dozens of nullable fields reused across create, update, admin, profile, and search. Multi-purpose DTOs obscure permission boundaries and create fields that are only valid on certain endpoints.

DTO names should reflect both use case and data direction, such as `CreateOrderRequest`, `UpdateOrderAddressRequest`, `OrderSummaryResponse`, or `OrderDetailResponse`.

## 6. Prevent Mass Assignment with Explicit Mapping

Do not do this:

~~~java
@PutMapping("/api/v1/users/{id}")
public UserEntity update(
        @PathVariable UUID id,
        @RequestBody UserEntity request) {
    UserEntity entity = userRepository.findById(id).orElseThrow();
    BeanUtils.copyProperties(request, entity);
    return userRepository.save(entity);
}
~~~

The code above binds every entity field and bulk-copies properties. If the entity has `role`, `enabled`, `tenantId`, or `ownerId`, the caller can attempt to modify those fields.

Instead, map each permitted field explicitly:

~~~java
@Transactional
public UserResponse updateOwnProfile(
        UUID authenticatedUserId,
        UpdateProfileRequest request) {

    UserEntity user = userRepository.findById(authenticatedUserId)
        .orElseThrow(UserNotFoundException::new);

    user.setDisplayName(request.displayName());
    user.setContactEmail(request.contactEmail());

    return userMapper.toProfileResponse(user);
}
~~~

The user ID comes from the authenticated principal, not from the request body. If an administrative endpoint permits updating another user, the service must verify permission over the target user before mapping.

Do not use `BeanUtils.copyProperties` or auto-configured mappers between requests and entities for sensitive objects without an explicit allowlist. With MapStruct, specify only required field mappings and consider configuring unmapped target/source checks so the build catches model changes.

## 7. Do Not Trust Client-Supplied IDs, Tenants, and Owners

A DTO may carry an object ID or tenant selector so the client can choose a resource, but those values are untrusted inputs requiring verification.

Unsafe request example:

~~~json
{
  "displayName": "Alex",
  "role": "ADMIN",
  "tenantId": "tenant-b",
  "ownerId": "user-999",
  "enabled": true
}
~~~

Fields like `role`, `tenantId`, `ownerId`, and `enabled` are typically server- or policy-managed. If business logic requires an admin to change one of those values, build a dedicated endpoint/use case, verify specific permissions, and record an audit log.

For tenant-scoped resources, query by both object ID and verified tenant:

~~~java
OrderEntity order = orderRepository
    .findByIdAndTenantId(orderId, tenantContext.id())
    .orElseThrow(ResourceNotFoundException::new);
~~~

Then check object-level and action permissions. Knowing a UUID does not prove the caller has access. Never take tenant context from a DTO or self-asserted header and pass it straight into repository queries.

## 8. Validation on Request DTOs

Bean Validation enforces structure and input bounds at the API boundary:

~~~java
public record CreateOrderRequest(
    @NotBlank
    @Size(max = 80)
    String reference,

    @NotNull
    @Positive
    Integer quantity,

    @NotNull
    UUID productId
) {}
~~~

Enable validation with `@Valid`:

~~~java
@PostMapping("/api/v1/orders")
public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(orderService.create(request));
}
~~~

DTO validation should check types, required fields, formats, ranges, lengths, and structure. Rules requiring database or domain state—such as whether a product is for sale, stock availability, tenant membership, and purchase permissions—must be verified in the service/domain layer.

Also limit body size, collection element count, nesting depth, and the number of errors returned. `@Size` on a single field does not cap total payload size or processing cost.

## 9. Cross-Field Validation and Business Rules

A request can have valid individual fields yet be invalid in combination. For example, a start date must precede an end date, or a payment method requires additional fields.

You can use a class-level constraint:

~~~java
@ValidDateRange
public record CreateReportRequest(
    @NotNull LocalDate from,
    @NotNull LocalDate to,
    @NotBlank String format
) {}
~~~

Validator:

~~~java
public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, CreateReportRequest> {

    @Override
    public boolean isValid(
            CreateReportRequest value,
            ConstraintValidatorContext context) {
        if (value == null || value.from() == null || value.to() == null) {
            return true; // @NotNull handles missing fields separately.
        }
        return !value.from().isAfter(value.to());
    }
}
~~~

This is a simplified example; define the `ValidDateRange` annotation and an appropriate error message. Do not cram every business rule into DTO validators. Conditions depending on current state, permissions, database records, or transactions must be checked in the service/domain layer and may need re-checking at commit time.

## 10. Nested DTOs and Collections

Nested DTOs require cascading validation:

~~~java
public record CreateShipmentRequest(
    @NotNull
    @Valid
    AddressRequest destination,

    @NotEmpty
    @Size(max = 20)
    List<@NotNull @Valid ShipmentItemRequest> items
) {}

public record AddressRequest(
    @NotBlank @Size(max = 120) String line1,
    @NotBlank @Size(max = 80) String city,
    @NotBlank @Size(max = 2) String countryCode
) {}

public record ShipmentItemRequest(
    @NotNull UUID productId,
    @NotNull @Positive Integer quantity
) {}
~~~

`@Valid` triggers validation on child objects; collection constraints cap the element count. Still, each `productId` must be resolved within the tenant context and checked to verify the caller is permitted to order it. Never allow nested DTOs to embed entity objects or automatically cascade persistence from requests.

For large collections, enforce maximum page sizes and batch sizes. Watch out for duplicate IDs, total quantities, total value, and query cost.

## 11. Response DTOs and Data Classification

Before designing a response DTO, classify its fields:

| Field Category | Examples | Handling |
|---|---|---|
| Public | Public display name, public status | May be returned per contract |
| Personal | Email, phone, street address | Return only when use case and caller are authorized |
| Internal | Internal notes, moderation flags, risk scores | Only for roles/services with explicit permission |
| Secret | Password hash, API key, reset token, private key | Never return in normal APIs |
| Authorization metadata | Roles, permissions, tenant memberships | Return only if the use case requires it and policy permits |
| Persistence metadata | Version, internal ID, audit columns | Expose only when intentionally part of the contract |

Do not assume a non-secret field can be returned to every caller. PII and authorization metadata can also be sensitive.

For role-based responses, prefer distinct DTOs/use cases or controlled projections. If conditional fields are needed, enforce the policy server-side; never send everything and hide fields with JavaScript.

## 12. Manual Mapping vs. MapStruct

### Manual Mapping

Manual mapping is explicit and easy to review:

~~~java
public UserResponse toProfileResponse(UserEntity entity) {
    return new UserResponse(
        entity.getId(),
        entity.getDisplayName(),
        entity.getAvatarUrl()
    );
}
~~~

Its strength is making exposed fields obvious without automatically pulling relationships. Its downside is boilerplate when DTO counts grow.

### MapStruct

MapStruct generates mapping code at compile time:

~~~java
@Mapper(componentModel = "spring")
public interface UserMapper {

    @BeanMapping(ignoreByDefault = true)
    @Mapping(target = "id", source = "id")
    @Mapping(target = "displayName", source = "displayName")
    @Mapping(target = "avatarUrl", source = "avatarUrl")
    UserResponse toProfileResponse(UserEntity entity);
}
~~~

For request-to-entity updates, map only permitted fields and use `@MappingTarget` where appropriate:

~~~java
@Mapper(componentModel = "spring")
public interface ProfileMapper {

    @BeanMapping(ignoreByDefault = true)
    @Mapping(target = "displayName", source = "displayName")
    @Mapping(target = "contactEmail", source = "contactEmail")
    void updateProfile(
        UpdateProfileRequest request,
        @MappingTarget UserEntity entity
    );
}
~~~

Even with MapStruct, never map permission/tenant/owner fields from a request unless the endpoint explicitly permits it. Review generated mapping code whenever entities or DTOs change. Mapping is data transformation, not authorization.

## 13. Do Not Serialize JPA Entities Directly with Jackson

Jackson can invoke getters and serialize entity properties. Bidirectional relationships such as `User` having `orders` and `Order` having `user` can cause infinite recursion or oversized responses. Lazy relations can trigger extra queries when the serializer invokes getters.

Annotations like `@JsonIgnore`, `@JsonManagedReference`, or `@JsonBackReference` solve some serialization issues, but they do not replace DTOs. A field marked `@JsonIgnore` on one endpoint may be needed on another; hiding fields via entity annotations makes the contract context-dependent.

Never use `@JsonView` as the sole authorization mechanism. `JsonView` can format responses, but field-level access permissions must still be enforced server-side and tested per role/use case.

DTOs give Jackson a small, explicit object graph with no lazy-relation dependencies. Avoid embedding JPA entities as fields inside DTOs, which brings back the same serialization risks.

## 14. Controlling Lazy Loading, N+1 Queries, and Response Size

If a controller returns an entity, the serializer can invoke getters on collections/relationships. Consequences include:

- Unexpected queries triggered outside business logic.
- Responses varying depending on fetch strategy.
- `LazyInitializationException` once the persistence context closes.
- Loading entire collections when an endpoint only needs a few fields.
- Leaking related records from another tenant if queries are improperly scoped.

DTO projections fetch only the required columns:

~~~java
public record OrderSummaryProjection(
    UUID id,
    String reference,
    OrderStatus status,
    Instant createdAt
) {}

@Query("""
    select new com.example.api.OrderSummaryProjection(
        o.id, o.reference, o.status, o.createdAt
    )
    from OrderEntity o
    where o.tenantId = :tenantId
    order by o.createdAt desc
    """)
Page<OrderSummaryProjection> findSummaries(
    UUID tenantId, Pageable pageable);
~~~

Projections reduce data read and serialized. You must still verify authorization before querying and cap page sizes. Never take `tenantId` from an arbitrary request value; use the verified tenant context.

## 15. DTOs for POST, PUT, and PATCH

HTTP methods have distinct semantics, so request DTOs should reflect their intent:

| Method | Typical Semantics | DTO |
|---|---|---|
| POST | Create a resource or execute a command | `CreateOrderRequest` |
| PUT | Replace a representation per contract | `ReplaceOrderRequest` |
| PATCH | Partially update permitted fields | `PatchOrderRequest` or JSON Patch policy |
| GET | Return a representation | `OrderResponse` |
| DELETE | Delete/close a resource | Typically no body; dedicated command DTO if contract requires |

Do not reuse one all-nullable DTO across POST/PUT/PATCH without clearly defining what `null` vs. absent means.

For PATCH, distinguish among:

- Absent field: retain the existing value.
- Field present with `null`: clear the value if the contract allows it.
- Field present with a value: update after validation.

Use wrapper/presence types or JSON Merge Patch (RFC 7396) with a clear policy. JSON Patch (RFC 6902) requires a path allowlist and per-path/operation permission checks; never let callers modify arbitrary entity properties.

## 16. Do Not Use DTOs to Allow Arbitrary State Updates

A request like:

~~~json
{
  "status": "APPROVED",
  "approvedBy": "user-999",
  "approvedAt": "2026-11-18T10:00:00Z"
}
~~~

can be over-posting if clients are allowed to mutate these fields directly. State transitions typically happen through business commands:

~~~java
public record ApproveOrderRequest(
    @Size(max = 500)
    String note
) {}

@PostMapping("/api/v1/orders/{orderId}/approve")
public OrderResponse approve(
        @PathVariable UUID orderId,
        @Valid @RequestBody ApproveOrderRequest request,
        @AuthenticationPrincipal Jwt jwt) {

    return orderService.approve(
        orderId,
        UUID.fromString(jwt.getSubject()),
        request
    );
}
~~~

The service checks approval permission, current state, segregation-of-duties rules, and business conditions. Actor, `approvedAt`, and `status` are determined server-side. Command DTOs express caller intent rather than letting callers assert outcomes.

## 17. DTOs Do Not Replace Authentication and Authorization

A valid request DTO only proves the payload is structurally valid. It does not prove the caller has permission to perform the action.

Every endpoint still needs to:

1. Authenticate the principal using the appropriate session/token/certificate.
2. Check function-level permissions.
3. Resolve tenant context from a trusted source.
4. Load the resource within the appropriate scope.
5. Check object-level permissions and sensitive property permissions.
6. Validate state and business rules.
7. Map strictly along the field allowlist.
8. Record audit logs for sensitive operations.

For example, `UpdateProfileRequest` contains only `displayName` and `contactEmail`, yet the server must still determine which user is being updated. An admin endpoint updating another user requires different permissions than a self-service profile update endpoint.

## 18. Splitting Response DTOs by Permission and Avoiding Property-Level Leakage

A user can be viewed in multiple contexts. For example:

~~~java
public record PublicUserResponse(
    UUID id,
    String displayName,
    String avatarUrl
) {}

public record OwnProfileResponse(
    UUID id,
    String displayName,
    String email,
    String phone
) {}

public record AdminUserResponse(
    UUID id,
    String displayName,
    String email,
    boolean enabled,
    Instant createdAt
) {}
~~~

Controllers/services select the DTO based on use case and verified authorization. Never return `AdminUserResponse` for all requests and rely on the client to hide `email` or `enabled`.

If viewing `email` depends on a tenant role, check the policy before mapping the field. For sensitive fields, use dedicated mapper methods requiring a verified authorization decision rather than letting mappers infer roles from entity data.

## 19. DTOs for File Uploads and Large Payloads

Not every request should bind into a single JSON object. File uploads require separate constraints:

- Metadata DTOs include only permitted fields such as document type and description.
- File bytes are handled via `MultipartFile`/streaming with size limits and content validation.
- File owner/tenant comes from principal/context, never trusted from client metadata.
- Filenames are sanitized; never use client-supplied paths to write directly to the filesystem.
- Check upload permissions on the target resource and enforce quotas.
- Responses return the document ID, scan status, and safe metadata; never return storage credentials or internal paths.

For batch requests, cap item counts and validate each item. Never allow a DTO to hold an unbounded collection that could exhaust memory or processing time.

## 20. DTOs, OpenAPI, and API Versioning

Request/response DTOs form the core of your API schema. Publish the contract in OpenAPI:

- Separate schemas per operation.
- Required, nullable, enum, format, min/max length, and collection limits.
- Response schemas excluding internal entity fields.
- Request/response examples using synthetic data.
- Error response and validation error formats.
- Deprecated fields/versions and migration guidance.

Never auto-expose JPA entity schemas in OpenAPI. When entities change due to database migrations, the API need not change. When contract changes are required, version or extend DTOs intentionally and verify backward compatibility.

Avoid sharing the same Java DTO across API versions if semantics differ. You can map multiple versioned request DTOs to a common application command/domain model, or map one domain result to version-specific response DTOs.

## 21. Complete Flow Example in Spring Boot

A straightforward package structure:

~~~text
controller/
  UserController.java
dto/
  UpdateProfileRequest.java
  UserProfileResponse.java
service/
  UserService.java
mapper/
  UserMapper.java
repository/
  UserRepository.java
entity/
  UserEntity.java
~~~

Repository:

~~~java
public interface UserRepository extends JpaRepository<UserEntity, UUID> {
    Optional<UserEntity> findByIdAndTenantId(UUID id, UUID tenantId);
}
~~~

Service:

~~~java
@Service
public class UserService {
    private final UserRepository repository;
    private final UserMapper mapper;
    private final TenantContextProvider tenantContext;
    private final UserAuthorization authorization;

    public UserService(
            UserRepository repository,
            UserMapper mapper,
            TenantContextProvider tenantContext,
            UserAuthorization authorization) {
        this.repository = repository;
        this.mapper = mapper;
        this.tenantContext = tenantContext;
        this.authorization = authorization;
    }

    @Transactional
    public UserProfileResponse update(
            UUID targetUserId,
            UUID actorId,
            UpdateProfileRequest request) {

        UUID tenantId = tenantContext.requireTenantId();
        UserEntity user = repository
            .findByIdAndTenantId(targetUserId, tenantId)
            .orElseThrow(UserNotFoundException::new);

        authorization.requireCanUpdateProfile(actorId, user);
        user.setDisplayName(request.displayName());
        user.setContactEmail(request.contactEmail());

        return mapper.toProfileResponse(user);
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/v1/users")
public class UserController {
    private final UserService service;

    public UserController(UserService service) {
        this.service = service;
    }

    @PutMapping("/{userId}/profile")
    public UserProfileResponse update(
            @PathVariable UUID userId,
            @Valid @RequestBody UpdateProfileRequest request,
            @AuthenticationPrincipal Jwt jwt) {

        UUID actorId = UUID.fromString(jwt.getSubject());
        return service.update(userId, actorId, request);
    }
}
~~~

This is an illustrative example; add appropriate imports, exception handlers, and security configuration. `TenantContextProvider` must derive context from completed authentication/membership verification. The authorization service must verify the actor against the target user. If only self-updates are allowed, omit `targetUserId` from the route and use the token subject directly.

## 22. Testing DTOs and API Contracts

Tests must not merely verify that valid requests work. They must prove callers cannot send or read fields outside the contract.

| Test Group | Scenario | Expected Outcome |
|---|---|---|
| Input allowlist | Send valid `displayName` | Only permitted fields change |
| Mass assignment | Also send `role`, `enabled`, `tenantId`, `ownerId` | Rejected or ignored per contract; no sensitive fields change |
| Output allowlist | GET profile | No `passwordHash`, internal roles, secrets, or unintended entity relations |
| Unknown properties | Send undeclared field | Behavior matches unknown-field policy |
| Validation | Null, blank, oversized, bad format | Returns consistent validation error |
| Nested validation | Invalid child item or oversized collection | Request rejected before business processing |
| Object authorization | User swaps object ID to another user's | Rejected per policy |
| Tenant isolation | Send a different tenant selector | Cannot access another tenant's data |
| Property authorization | Caller lacks access to email/internal fields | Response omits those fields |
| PATCH semantics | Absent field, `null`, and value | Each case matches contract |
| State transitions | Send `status: APPROVED` directly | Cannot alter state outside permitted commands |
| Serialization | Entity has bidirectional/lazy relations | Response DTO triggers no recursion or unexpected queries |
| Pagination/size | Page size or batch exceeds limit | Capped or rejected |
| OpenAPI | Request/response schemas | Do not expose entity/internal fields |
| Regression | Add a new field to entity | API request/response does not change automatically |

Mass assignment test example:

~~~java
mockMvc.perform(put("/api/v1/users/{id}/profile", userId)
        .with(jwt().jwt(jwt -> jwt.subject(actorId.toString())))
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "displayName": "Alex",
              "role": "ADMIN",
              "tenantId": "00000000-0000-0000-0000-000000000099",
              "enabled": true
            }
            """))
    .andExpect(status().isBadRequest());

assertThat(userRepository.findById(userId).orElseThrow().getRole())
    .isEqualTo("CUSTOMER");
~~~

This test assumes Jackson is configured to reject unknown properties. If the contract ignores unknown fields instead, assertions must prove that sensitive fields remained unchanged. What matters is preventing mass assignment and avoiding entity exposure in responses.

## 23. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Fix |
|---|---|---|
| Returning JPA entities from controllers | Exposes fields/relationships and persistence details | Use response DTOs |
| Using entities as `@RequestBody` | Clients can over-post fields | Use allowlist request DTOs |
| Bulk-copying properties with `BeanUtils` | Easily overwrites unauthorized fields | Map fields explicitly |
| One DTO for all endpoints | Nullable fields and permissions blur together | Use case-specific DTOs |
| Embedding child entities in DTOs | Brings back serialization/persistence coupling | Use separate nested DTOs |
| Relying solely on `@JsonIgnore` | Does not address input binding or authorization | Use separate input/output DTOs |
| Relying solely on `@JsonView` | Views do not prove caller authorization | Enforce policies + response DTOs |
| Trusting `tenantId` inside a DTO | Cross-tenant access | Resolve tenant server-side |
| Using DTO validation instead of business validation | State/permissions can still fail or race | Enforce service/domain checks |
| Returning full objects and hiding fields in the frontend | Data is already leaked in the response | Enforce server-side response allowlists |
| Mapping all nullable fields in PATCH | Fails to distinguish absent vs. null and overwrites data | Define explicit PATCH semantics |
| Serializing entity collections | N+1 queries, recursion, oversized responses | Use projections/pagination |

## 24. Secure DTO Design Checklist

- [ ] Every endpoint has use-case-specific request/response contracts.
- [ ] Requests never bind directly to JPA entities.
- [ ] Controllers never return entities or entity graphs directly.
- [ ] Request DTOs contain only fields the caller is permitted to send.
- [ ] Response DTOs contain only fields the caller is permitted to view.
- [ ] Roles, tenant, owner, status, and audit fields are server/policy-managed.
- [ ] Mapping from DTOs to entities uses an explicit allowlist.
- [ ] Validation covers type, required, format, range, length, and nested collections.
- [ ] Business rules and authorization are enforced at the service/domain layer.
- [ ] Objects are queried within a verified tenant scope.
- [ ] Read/write permissions on sensitive properties are checked independently.
- [ ] PATCH distinguishes absent, `null`, and value.
- [ ] Jackson annotations are never used as the sole authorization control.
- [ ] Responses do not trigger lazy loading, N+1 queries, recursion, or unbounded data loads.
- [ ] OpenAPI describes DTOs and never exposes entity schemas.
- [ ] Tests cover mass assignment, output leakage, object/tenant authorization, and contract regressions.

## Conclusion

DTOs establish a clean boundary between persistence models and HTTP contracts. Request DTOs restrict what clients can send; response DTOs restrict what the API reveals; explicit mapping prevents sensitive fields from being written or exposed unintentionally. Design DTOs per use case, validate inputs, enforce function/object/property authorization, and resolve tenants from verified sources. Keep entities in the domain/persistence layer; never let Jackson or data binders turn database schemas into API contracts. When DTOs, service policies, mappings, and contract tests are designed together, Spring APIs become more maintainable and dramatically reduce the risks of mass assignment, excessive data exposure, and tenant isolation failures.
