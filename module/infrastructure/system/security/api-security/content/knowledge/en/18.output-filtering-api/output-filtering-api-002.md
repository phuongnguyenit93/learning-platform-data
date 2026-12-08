# Do not serialize domain entities directly to APIs

An entity in a domain or ORM layer describes the data and state an application needs to manage. It typically contains many internal attributes, relationships across tables, persistence metadata, and business rules. An API response, by contrast, is a data contract intended for a specific group of clients. Because these two purposes differ, you should not return domain entities directly from controllers and let the framework automatically serialize them into JSON.

For example, a `User` entity might contain `passwordHash`, `roles`, `mfaSecret`, `internalNote`, `deletedAt`, and a relationship to `Organization`. The user only needs to view their display name and email. If the controller returns the intact entity, a minor change in the model or Jackson configuration can accidentally expose internal attributes, data from related objects, or database structure.

In API Security, output filtering means explicitly deciding **who is allowed to read which attribute of which object in which context**. The common approach is to create a dedicated response DTO or projection for each use case, mapped explicitly from the domain model after verifying permissions. Request DTOs must also be separated so clients can submit only the fields that the operation allows modifying.

## 1. Domain entities and API representations serve two different purposes

Entities are typically designed to represent domain state and relationships, support persistence, and enforce business rules. API representations are designed to transmit just enough data for a function, with stable field names, structure, and level of detail.

| Domain entity | API DTO/representation |
|---|---|
| Reflects the business and persistence model | Reflects the contract clients are permitted to use |
| May contain internal IDs, technical states, and sensitive data | Contains only fields necessary for the use case |
| Has ORM relationships, lazy proxies, or collections | Has an intentionally flat or nested structure |
| May change with database/domain refactoring | Should change in a controlled manner by API version |
| May be updated by domain services | Is exchange data; should not be treated as a trusted source of state |

Example user entity:

```java
@Entity
@Table(name = "users")
public class User {
    @Id
    private UUID id;
    private String email;
    private String displayName;
    private String passwordHash;
    private String mfaSecret;
    private boolean enabled;
    private boolean emailVerified;
    private String internalNote;

    @ManyToOne(fetch = FetchType.LAZY)
    private Organization organization;

    @ManyToMany(fetch = FetchType.LAZY)
    private Set<Role> roles;
}
```

This entity contains fields needed for authentication, administration, and persistence. A public profile page may only need `displayName` and an avatar. Returning the entire entity creates the risk of exposing `passwordHash`, `mfaSecret`, internal notes, roles, or organization data.

## 2. Risks of serializing entities directly

### Exposing sensitive or internal attributes

Framework serializers usually traverse accessible properties according to configuration. When a new field is added to an entity, that field may automatically appear in responses even though the controller author did not intend to publish it. Dangerous attributes commonly include:

- Password hashes, reset tokens, MFA secrets, API keys, or authentication credentials.
- Roles, internal permissions, administrative flags, or moderation statuses.
- Staff notes, account lock reasons, risk scores, and investigation data.
- Account balances, cost prices, internal discounts, or payment details not meant for that client.
- Internal IDs, foreign keys, table/column names, or unnecessary infrastructure details.
- Personal data of related objects such as addresses, emails, or phone numbers.

A response may not contain a plaintext password yet still leak a password hash or authentication secret. Never treat hashes as public data.

### Data exposure through nested relationships

An `Order` entity might reference `Customer`, `Payment`, `Address`, and `Employee`. When serializing an entity, the serializer can follow relationships and include data from related objects in the response. Permission to view an order does not automatically grant permission to view every customer attribute, payment detail, or staff note.

ORM relationships can also create circular references, such as `Order.customer.orders`. This can cause recursion errors, massive responses, or unintended exposure of unrelated collections. Cycle-handling annotations only alter how serialization behaves; they do not determine whether the caller is authorized to read the data.

### Coupling to ORM structure and performance

Entities can contain lazy proxies and collections. Direct serialization can trigger unexpected queries, cause N+1 queries, load large volumes of data, or throw `LazyInitializationException` once the persistence context is closed. A seemingly simple response can cause the ORM to load an entire object graph.

### Leaking implementation details and locking the API to the database

When responses mirror entities directly, renaming fields, relationships, or data types in the domain can unintentionally break or alter the API. Clients become coupled to the persistence structure; database refactoring becomes an API contract change.

### Creating unintended data write paths

If the same entity is used both to bind request bodies and to return responses, clients may submit extra fields such as `role`, `ownerId`, `tenantId`, `enabled`, or `status`. Binding bodies directly into entities can lead to mass assignment/overposting. Separating response DTOs and request DTOs enables independent control over both directions of data flow.

## 3. Use allowlist-based response DTOs

A response DTO defines the exact fields allowed to appear in a response. Prefer an allowlist: declare the fields to return rather than taking the whole entity and trying to exclude a few sensitive fields.

Example:

```java
public record UserProfileResponse(
    UUID id,
    String displayName,
    String email
) {}
```

Controller returns the DTO:

```java
@GetMapping("/api/v1/profile")
public UserProfileResponse getProfile(@AuthenticationPrincipal Jwt jwt) {
    UUID userId = UUID.fromString(jwt.getSubject());
    return userService.getProfile(userId);
}
```

Service or mapper maps the permitted fields:

```java
@Transactional(readOnly = true)
public UserProfileResponse getProfile(UUID userId) {
    User user = userRepository.findById(userId)
        .orElseThrow(() -> new EntityNotFoundException("User not found"));

    return new UserProfileResponse(
        user.getId(),
        user.getDisplayName(),
        user.getEmail()
    );
}
```

In this example, `passwordHash`, `mfaSecret`, `internalNote`, `roles`, and the `organization` relationship are absent from the DTO and therefore are not serialized. When fields are added to the entity, the response does not expand automatically.

DTOs do not perform authorization by themselves. Before mapping, the service must still verify that the caller is permitted to view the specific user and each attribute. For an endpoint viewing another person's profile, use a dedicated policy rather than accepting an arbitrary `userId` from the path and returning the same DTO.

## 4. Create dedicated DTOs per use case

Do not build one giant DTO containing every field and share it across personal profiles, admin screens, search lists, and reports. Each use case has different data requirements and permissions.

Example:

| Use case | Suitable response DTO | Typical fields |
|---|---|---|
| Personal profile | `UserProfileResponse` | The user's own ID, display name, and email |
| Employee directory | `UserListItemResponse` | ID, name, and work status allowed to be viewed |
| Account administration | `UserAdminDetailResponse` | Administrative fields required under admin permissions |
| Public profile | `PublicUserResponse` | Display name, avatar, and public information |
| Aggregate report | `UserMetricsResponse` | Aggregated figures without outputting unnecessary personal fields |

Example administrative DTO:

```java
public record UserAdminDetailResponse(
    UUID id,
    String email,
    String displayName,
    boolean enabled,
    boolean emailVerified,
    Instant createdAt
) {}
```

Even administrative DTOs should not contain `passwordHash`, MFA secrets, or tokens. Roles, permissions, and internal notes should be added only if the use case truly requires them, backed by field-level policies and appropriate auditing.

Do not infer permissions solely from a DTO's name. `UserAdminDetailResponse` does not protect the endpoint by itself; the controller/service must verify permissions and object scope. DTOs are the outbound data boundary, while authorization is the boundary deciding who may receive that data.

## 5. Separate request DTOs from response DTOs

A request DTO defines the fields a client is permitted to submit for an action. A response DTO defines the fields the server is permitted to return. The two structures can differ completely.

Example request to change display name:

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName
) {}
```

```java
@PatchMapping("/api/v1/profile")
public UserProfileResponse updateProfile(
        @Valid @RequestBody UpdateProfileRequest request,
        @AuthenticationPrincipal Jwt jwt) {

    UUID userId = UUID.fromString(jwt.getSubject());
    return userService.updateDisplayName(userId, request.displayName());
}
```

Clients cannot submit `role`, `enabled`, `tenantId`, `emailVerified`, or `passwordHash` through this DTO. To change an email address or password, create a dedicated use case and request DTO with additional verification instead of expanding a generic profile update endpoint.

Do not bind JSON directly into a JPA entity:

```java
// Avoid: clients can submit additional attributes that the entity allows binding.
@PutMapping("/api/v1/users/{id}")
public User update(@PathVariable UUID id, @RequestBody User user) {
    user.setId(id);
    return userRepository.save(user);
}
```

Even when using DTOs, the service must still check write permissions for each field and business state. A DTO restricts only the input schema; it does not prove the caller is authorized to modify the object.

## 6. Filter attributes by principal and context

An object can be viewed by multiple user groups with varying levels of data. For example, a buyer views their own order, support staff view details needed for handling, and finance staff view payment data within their granted scope.

| Principal/context | May view | Must hide or restrict |
|---|---|---|
| Order owner | Own order ID, items, status, shipping address | Internal notes, unrelated staff information |
| Support staff | Order ID, status, contact information needed for handling | Full payment data, information outside support scope |
| Finance staff | Total amount, payment status, authorized records | Personal data not serving business needs |
| Public user | Display name and public data | Private email, address, internal status |

Different DTOs or a context-aware mapper can be used to determine fields. If the mapper receives context, ensure the context is constructed from the verified security principal rather than reading `role` or `isAdmin` from query/body parameters.

Conceptual example:

```java
public OrderResponse toResponse(Order order, Viewer viewer) {
    boolean maySeeContact = policy.canReadCustomerContact(viewer, order);

    return new OrderResponse(
        order.getId(),
        order.getStatus(),
        order.getTotal(),
        maySeeContact ? order.getCustomer().getEmail() : null
    );
}
```

This only illustrates a field-level policy. In real applications, clearly define whether `null` means hidden or genuinely empty data. For some APIs, use separate DTOs or intentionally omit fields according to the schema so clients are not confused. Policies must be tested across principals, tenants, and object states.

## 7. Avoid data exposure through nested objects

Nested DTOs must also be designed with an allowlist. Example order response:

```java
public record OrderResponse(
    UUID id,
    String status,
    BigDecimal total,
    CustomerSummaryResponse customer,
    List<OrderLineResponse> items
) {}

public record CustomerSummaryResponse(
    UUID id,
    String displayName
) {}

public record OrderLineResponse(
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}
```

Do not place `Customer`, `Product`, `Payment`, or `Employee` entities directly inside a DTO. Create summary DTOs containing only the necessary fields. If payment information is needed, create a dedicated `PaymentSummaryResponse` with data appropriate for the principal and use case.

When a response contains nested lists, verify permissions on each related object. For instance, an order might reference a deleted shipping address or a product belonging to another catalog. Do not rely on permission to read the parent object to automatically return the entire graph.

## 8. Projections to query only the data to be returned

DTO filtering at the mapping layer controls output, yet if the repository loads an entire entity graph with secret fields or large collections, it still wastes resources and increases the risk of accidental misuse. For lists or reports, projections can query only the required columns.

Example Spring Data interface projection:

```java
public interface UserListProjection {
    UUID getId();
    String getDisplayName();
    String getEmail();
}
```

```java
public interface UserRepository extends JpaRepository<User, UUID> {
    @Query("""
        select u.id as id,
               u.displayName as displayName,
               u.email as email
        from User u
        where u.organization.id = :organizationId
        """)
    Page<UserListProjection> findVisibleUsers(
        UUID organizationId, Pageable pageable);
}
```

Projections fetch only the needed fields and can reduce entity graph loading. However, the `organizationId` condition must come from a verified scope or be checked by policy; do not trust a client-chosen tenant ID. Projections also do not replace field-level authorization when different principals have different permissions over the same data.

For complex data, constructor projections or queries returning DTOs directly can be used. Restrict page size, sort fields, and record counts so list endpoints do not become an unbounded resource consumption vector.

## 9. Explicit mappers and avoiding overly broad automatic mapping

Mappers decouple domain models from API contracts. For sensitive responses, explicit mapping is typically easier to review than automatically copying every matching field name.

Example manual mapper:

```java
public final class UserMapper {
    private UserMapper() {}

    public static UserProfileResponse toProfile(User user) {
        return new UserProfileResponse(
            user.getId(),
            user.getDisplayName(),
            user.getEmail()
        );
    }
}
```

If using MapStruct or a similar library, declare mappings explicitly and configure appropriate unmapped target/source checks. For DTOs containing sensitive data, avoid modes that automatically copy all attributes while excluding only a few fields; when a field is added to an entity, the mapper should draw reviewer attention to the change.

Place mappers near the use case or API module rather than having entities provide `toJson()` containing all data. Constructing representations belongs in the layer responsible for the API contract and can accept policy/context when needed.

## 10. Do not rely on `@JsonIgnore` as the sole security layer

Jackson provides annotations such as `@JsonIgnore`, `@JsonProperty`, `@JsonView`, `@JsonManagedReference`, and `@JsonBackReference`. They are useful for serialization, but they do not replace DTOs and authorization.

Limitations to keep in mind:

- `@JsonIgnore` on an entity can be altered or forgotten when the model is reused at another endpoint.
- JSON read/write behavior can change due to `JsonProperty.Access`, mix-ins, or deserializer configuration; do not infer an input allowlist solely from an output annotation.
- `@JsonView` easily proliferates views and becomes hard to control when endpoints combine multiple objects or roles.
- `@JsonManagedReference`/`@JsonBackReference` handle certain circular references, not read authorization on related objects.
- Mix-ins or custom serializers can make output behavior depend on global configuration, which is hard to see at the controller.

Annotations can be used for defense-in-depth, yet the response contract should still be expressed via dedicated DTOs. Do not mark `passwordHash` with `@JsonIgnore` and assume the entity is safe to return from every endpoint.

## 11. Control polymorphic serialization and deserialization

Some systems use polymorphic types or configure Jackson polymorphic typing to serialize/deserialize multiple subtypes. If clients can control type metadata and the application allows instantiating unexpected types, the attack surface can expand significantly.

Do not enable broad default typing for untrusted JSON data. If polymorphism is needed, use an explicit subtype allowlist, a stable schema, and concrete DTOs. Do not let clients pick arbitrary Java classes via fields like `@class`. Request DTOs should represent action types using a validated enum or discriminator, which the service then maps to a valid handler.

## 12. Do not let the serializer drive database queries

Serializing entities can trigger lazy loading or leak data through relationships. Determine the data to be returned right in the query or use case, use an appropriate projection/fetch plan, and map to a DTO within a controlled transaction scope.

Key principles:

- Avoid returning unbounded entity collections; use pagination or cursors.
- Avoid letting serializers invoke getters that have side effects or trigger large queries.
- Avoid bidirectional relationships in DTOs; the response graph must have a finite structure.
- Do not set `EAGER` on every relationship merely to avoid lazy-loading errors; that can load excessive data.
- Monitor query counts, response sizes, and endpoint latency.
- Use projections for lists/reports and dedicated detail queries for use cases requiring deeper data.

## 13. Output filtering and caching

When responses vary by user, role, tenant, or field-level permissions, caches must distinguish contexts accurately. If a cache shares a key across two principals and the first principal's response contains more fields, the second principal may receive unauthorized data.

Consider:

- Do not cache shared sensitive responses without proper key partitioning.
- Use `Cache-Control: private` or `no-store` for personal/sensitive data according to policy.
- If caching by tenant/user/permission context, ensure the cache key reflects every factor that alters the representation.
- When permissions are revoked, have an invalidation mechanism or suitable TTL so stale responses are no longer served.
- Check caching at CDNs, reverse proxies, gateways, and browsers, not only in-application caches.

Do not treat `Vary: Authorization` as an automatic solution for all caches. Understand each proxy/CDN's caching behavior and avoid storing raw credentials in cache keys or logs. For sensitive responses, `no-store` is usually simpler and safer.

## 14. Errors and response metadata can also leak information

Output filtering applies not only to successful responses. Error responses can expose stack traces, SQL statements, class names, file paths, input data, or object existence.

Use a stable error DTO, such as Problem Details, containing only a public error code, an appropriate message, and a request ID. Internal logs can retain technical details needed for investigation, but access must be controlled and secrets must not be recorded.

Headers such as `ETag`, `Location`, `Link`, pagination metadata, and record counts can also disclose information. Return only necessary metadata and do not let counts or reference URLs expose objects outside the tenant scope.

## 15. Complete example: reading an order according to user permissions

Suppose the order owner may view the shipping address, support staff may view the status and customer name, and finance staff may view the total amount and payment status. DTOs can be split by use case:

```java
public record CustomerOrderResponse(
    UUID id,
    String status,
    BigDecimal total,
    String shippingCity,
    List<OrderLineResponse> items
) {}

public record SupportOrderResponse(
    UUID id,
    String status,
    String customerDisplayName
) {}

public record FinanceOrderResponse(
    UUID id,
    BigDecimal total,
    String paymentStatus,
    String currency
) {}
```

The service verifies object and role permissions before constructing the representation:

```java
@Transactional(readOnly = true)
public Object getOrder(UUID orderId, Viewer viewer) {
    Order order = orderRepository.findVisibleOrder(orderId, viewer)
        .orElseThrow(() -> new EntityNotFoundException("Order not found"));

    if (viewer.isCustomer()) {
        return customerOrderMapper.toResponse(order);
    }

    if (viewer.hasAuthority("orders:support.read")) {
        return supportOrderMapper.toResponse(order);
    }

    if (viewer.hasAuthority("orders:finance.read")) {
        return financeOrderMapper.toResponse(order);
    }

    throw new AccessDeniedException("Not allowed to view this order");
}
```

This is a conceptual example; real code should use a unified return type or separate endpoints/handlers aligned with the API contract. `findVisibleOrder` must enforce tenant and object permissions in the query or policy; `Viewer` must be built from a verified principal. Do not rely on `isCustomer()` or authorities sent by the client.

If an API has only one endpoint for multiple principal types, OpenAPI/schemas must clearly describe the response variants and clients must handle them properly. For stable public APIs, separate endpoints are often easier to understand and test than a response that changes shape by role.

## 16. Testing output filtering

Tests must confirm that permitted fields are present and prohibited fields truly do not appear in JSON. Do not check only status codes or Java DTOs.

| Test category | Test cases |
|---|---|
| Sensitive fields | Responses do not contain password hashes, MFA secrets, tokens, internal notes, or other secrets |
| Role-based fields | Regular users do not see administrative fields; support does not see out-of-scope financial data |
| Object scope | User A does not receive order/customer data belonging to B or another tenant |
| Nested objects | Child DTOs do not accidentally contain entities or sensitive collections |
| Mass assignment | Requests sending extra `role`, `ownerId`, `tenantId`, `enabled` do not alter data |
| Serialization | No reference cycles, unintended lazy loading, or oversized response graphs |
| Cache | Responses for one principal/tenant are never served to another principal/tenant |
| Error output | No stack traces, SQL, class names, or sensitive data in errors |
| Schema contract | Entity changes do not automatically add fields to API responses |
| Pagination | Counts, sorting, and pages reflect only objects the caller is permitted to view |

Example JSON verification using Spring MockMvc:

```java
mockMvc.perform(get("/api/v1/profile")
        .with(jwt().jwt(jwt -> jwt.subject(userId.toString()))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.displayName").exists())
    .andExpect(jsonPath("$.email").exists())
    .andExpect(jsonPath("$.passwordHash").doesNotExist())
    .andExpect(jsonPath("$.mfaSecret").doesNotExist())
    .andExpect(jsonPath("$.internalNote").doesNotExist());
```

Tests should populate entities with sentinel values in sensitive fields to detect cases where the serializer accidentally outputs them. Have tests for every role, tenant, and use case, and verify the actual response body after passing through Jackson, filters, advice, and gateways if applicable.

## 17. Review process when adding fields or endpoints

Whenever adding a field to an entity, adding an ORM relationship, or creating a new endpoint, review:

1. Does the field belong to the API contract? If so, which use case needs it?
2. Which principals may read the field, and within which object/tenant scope?
3. Is the field sensitive, internal, or capable of enabling inference of other data?
4. Which DTOs need to change? Can a projection or summary DTO be used?
5. Is the mapper copying fields automatically too broadly?
6. Are response caches, logs, error handlers, and OpenAPI schemas affected?
7. Do tests verify permitted fields and prohibited fields for each role?

Do not treat the fact that a new field is not displayed in the UI as proof that it cannot be accessed. Clients can call the API directly and read the entire JSON response.

## 18. Checklist for not serializing entities directly

- [ ] Controllers do not return JPA/domain entities directly to API clients.
- [ ] Each use case has appropriate request DTOs and response DTOs.
- [ ] DTOs use allowlists, containing only necessary and publicly permitted fields.
- [ ] Object, tenant, and field permissions are checked before mapping/returning data.
- [ ] Request bodies are not bound directly to entities; mass assignment is prevented.
- [ ] Nested DTOs do not contain entities or unbounded collections.
- [ ] Projections/queries fetch only the data needed for the response.
- [ ] Mappers do not copy automatically too broadly; sensitive mappings are explicitly reviewed.
- [ ] Jackson annotations are not treated as the sole authorization layer.
- [ ] Polymorphic deserialization permits only allowlisted subtypes.
- [ ] Lazy loading, N+1 queries, circular references, and response size are controlled.
- [ ] Caches are partitioned by principal/tenant or disabled for sensitive data.
- [ ] Error responses and metadata do not expose internal information.
- [ ] Tests verify actual JSON, nested fields, roles, tenants, and mass assignment.
- [ ] Entity changes do not automatically alter the API contract.

## Conclusion

Domain entities are designed to manage application state and relationships; API responses are designed to publish the right data for a specific use case and principal. Serializing entities directly increases the risk of exposing sensitive fields, leaking nested objects, mass assignment, ORM coupling, and unintended API changes. Use allowlist-based request/response DTOs or projections, map explicitly after checking object and property permissions, and test the actual JSON produced through the serializer. This keeps the API contract stable and ensures it returns only the data the caller is authorized to receive.
