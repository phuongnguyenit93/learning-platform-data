# Separate Client Data from Direct Domain Objects

When receiving a request, an application should not deserialize JSON directly into an entity or domain object and persist it. Doing so turns the system's internal structure into an unintended input contract. Clients can submit extra properties not shown in the UI that the entity still accepts, such as `role`, `tenantId`, `isAdmin`, `balance`, `ownerId`, `passwordHash`, or `approved`. If a framework automatically binds those fields onto the object, a routine request can alter data the sender is not authorized to control. This vulnerability is commonly called mass assignment or over-posting.

Instead, use a dedicated input data type for each operation, typically called a request DTO (Data Transfer Object). The DTO contains only the fields a client is allowed to send for that operation. After parsing and validating the DTO, the application layer verifies identity, permissions, and business rules, then explicitly maps permitted values into the domain object via constructors or business methods. When returning data, create a separate response DTO exposing only the fields the API permits callers to view.

This is a key control in application input/output security: external data must cross an intentional boundary before becoming internal state. DTOs narrow that boundary, though a DTO by itself does not replace authentication, authorization, business checks, or context-aware output encoding.

## 1. Why not bind requests directly into domain objects?

Suppose an API lets users update profile information. The UI displays only name and email, while the system entity contains additional internal fields:

```java
public class Account {
    private UUID id;
    private UUID tenantId;
    private String displayName;
    private String email;
    private String passwordHash;
    private String role;
    private boolean locked;
    private boolean verified;
    private Instant createdAt;
    private Instant updatedAt;
}
```

If the controller accepts `Account` directly:

```java
// Unsafe: the request can bind onto internal properties.
@PutMapping("/accounts/{id}")
public Account update(@PathVariable UUID id, @RequestBody Account account) {
    account.setId(id);
    return accountRepository.save(account);
}
```

callers can attempt sending a payload like this:

```json
{
  "displayName": "Nguyen Van A",
  "email": "a@example.test",
  "role": "ADMIN",
  "tenantId": "d0a80111-1111-4111-8111-111111111111",
  "locked": false,
  "verified": true
}
```

If those fields are bound and persisted without dedicated checks, the client can escalate privileges, move the resource to another tenant, or alter verification state. Omitting the `role` field from the UI is not a security control: HTTP requests can be crafted manually with any tool.

Binding directly into domain objects also introduces other risks:

- **Bypassing business rules:** entities can have state fields modified that should only change through valid approval workflows or state transitions.
- **Unintended relationship changes:** nested objects or ID lists can overwrite associations, change ownership, or attach unauthorized entities to an aggregate.
- **Internal structure exposure:** entity or persistence schema changes can inadvertently alter the public API.
- **Data leakage in responses:** serializing entire entities can expose password hashes, tokens, internal notes, operational flags, or tenant information.
- **Poor control over partial updates:** omitting a field in a client request can cause the framework to overwrite current state with defaults or `null`.

Domain objects represent system state and rules. Request DTOs represent the data accepted by a specific API operation. The two models serve different purposes and should not be used interchangeably.

## 2. Design request DTOs per operation

A well-designed DTO models the exact contract of the operation rather than copying every entity property. For instance, the following operations should each have their own input type:

| Operation | Client-submittable fields | System-controlled fields |
|---|---|---|
| Create account | Display name, email, initial password | ID, tenant, default role, verification status, creation timestamp, password hash |
| Update profile | Display name, email per policy | ID, owner, role, lock status, update timestamp |
| Change password | Current and new password, or valid password-reset token | Password hash, change timestamp, password history |
| Approve account | Reason or permitted business data | Approver from principal, approval status decided by domain |
| Transfer funds | Destination account and amount | Source account from authorized context, initiator, transaction state, audit trail |

Do not create a single shared `AccountRequest` containing every field and reuse it across all endpoints. Overly broad shared DTOs gradually accumulate fields valid only for specific operations, accidentally granting endpoints unintended write capabilities. Account creation, profile updates, password changes, and administration should have separate contracts.

In Java and Spring, an account-creation request can be defined as a record:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateAccountRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email,

    @NotBlank
    @Size(min = 12, max = 128)
    String password
) {}
```

This DTO omits `id`, `tenantId`, `role`, `locked`, `verified`, and `passwordHash`, so those fields cannot be assigned through this request contract. Size limits constrain inputs before deeper processing; email format checks only validate basic shape, while verifying email ownership is a separate workflow. Password policies must also be enforced at the appropriate layer, and passwords must be hashed using a dedicated algorithm before storage.

For profile updates, use a separate DTO:

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email
) {}
```

If email changes require verification, the service should not immediately mark the new email as verified. The domain can keep the active email, store the pending email, and initiate a confirmation workflow. The DTO only supplies requested data; the domain decides valid state.

## 3. Map explicitly into the domain and preserve business rules

The controller receives the DTO, triggers framework validation, and passes the data to the service. The service obtains caller identity from the authenticated context, checks permissions on the resource, and invokes a domain method with business meaning. Example:

```java
@RestController
@RequestMapping("/accounts")
public class AccountController {
    private final AccountService accountService;

    public AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @PostMapping
    public AccountResponse create(
        @Valid @RequestBody CreateAccountRequest request,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        return accountService.create(principal.userId(), request);
    }
}
```

The service explicitly maps each accepted field:

```java
@Service
public class AccountService {
    private final AccountRepository accountRepository;
    private final PasswordEncoder passwordEncoder;

    public AccountService(
        AccountRepository accountRepository,
        PasswordEncoder passwordEncoder
    ) {
        this.accountRepository = accountRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Transactional
    public AccountResponse create(UUID actorId, CreateAccountRequest request) {
        String passwordHash = passwordEncoder.encode(request.password());

        // Tenant/owner is taken from authenticated identity or server context.
        Account account = Account.register(
            actorId,
            request.displayName(),
            request.email(),
            passwordHash
        );

        accountRepository.save(account);
        return AccountResponse.from(account);
    }
}
```

`Account.register` should establish trusted defaults, such as initial role and unverified status. Clients must not choose those values. In multi-tenant systems, `actorId` is only an example of authenticated context; the service must determine the tenant from verified membership or trusted context and check whether the caller has permission to create accounts in that tenant.

When updating an existing resource, load the domain object from storage, check permissions on that exact object, and call a business method:

```java
@Transactional
public AccountResponse updateProfile(
    UUID accountId,
    UUID actorId,
    UpdateProfileRequest request
) {
    Account account = accountRepository.findById(accountId)
        .orElseThrow(AccountNotFoundException::new);

    authorization.requireCanEditProfile(actorId, account);
    account.changeProfile(request.displayName(), request.email());

    return AccountResponse.from(account);
}
```

Here, the URL ID only identifies which resource to look up. It does not prove the caller owns the resource. The service must verify permissions after loading the object in the proper tenant context. `changeProfile` can validate account status, email-change rules, and other invariants before applying updates. Avoid exposing arbitrary setters for every field simply because a framework can bind them.

Do not use generic copy operations such as `BeanUtils.copyProperties`, `ObjectMapper.updateValue`, or automated mappers without allowlists to copy an entire request into an entity. Future entity changes could unintentionally widen the fields writable by clients. If using MapStruct or mapping tools, configure explicit mappings, ignore undeclared fields by default, and review every writable field. For sensitive attributes, invoking a specifically named domain method is far easier to audit than a generic copy.

## 4. Control nested objects and resource references

A safe DTO should not embed full nested domain objects. For example, an order-creation request should not accept a complete `Customer` or `Product` object and attach it directly to the entity. Instead, accept only required inputs such as product IDs and quantities:

```java
public record OrderLineRequest(
    @NotNull UUID productId,
    @Min(1) @Max(100) int quantity
) {}

public record CreateOrderRequest(
    @NotEmpty @Size(max = 50)
    List<@Valid OrderLineRequest> lines
) {}
```

The service loads each product by `productId`, verifies the product is available for sale in the current tenant, checks quantity and price from trusted sources, and builds order lines through the domain. Never trust client-supplied prices, discounts, totals, `customerId`, or `ownerId` when those values must be determined by the system.

A syntactically valid ID can still reference a resource the caller is not permitted to access. Therefore, beyond schema validation, check permissions on every relationship. Never attach an object retrieved by ID to an aggregate solely because the repository returned it. Verify tenant, owner, status, and permission for the operation.

For lists or collections, clarify the request semantics: replacing the whole list, adding items, removing items, or updating a subset. Limit element counts and nested sizes. If an API only permits adding a member to a group, the DTO should contain the member ID and the service should invoke `group.addMember(...)` after checking permissions; never bind an entire `Group` with a client-controlled member list.

Nested DTOs also require dedicated limits. Validate recursively with appropriate framework mechanisms, limit depth and item counts, and avoid allowing arbitrary objects to nest indefinitely. For file uploads, request metadata should include only intentional fields; file content must pass real type verification, size caps, safe storage, and policy-driven scanning.

## 5. Handle partial updates and distinguish missing from null

`PUT` typically represents replacing a resource per a defined contract, while `PATCH` represents partial modification. Regardless of the HTTP method, the API must define clearly what omitted fields and explicit `null` values mean.

For example, in a profile update request:

- An omitted `displayName` may mean keeping the current name.
- `displayName: null` may be rejected because the name is required.
- `avatarId: null` may mean removing the profile avatar if specified by the contract.
- An omitted `avatarId` may mean keeping the current avatar.

If the framework deserializes both a missing field and a `null` field into the same Java `null`, the service cannot distinguish these meanings. When partial updates are needed, use a representation with explicit presence tracking, a library supporting presence-aware nullable values, or a specified patch format. Do not rely mechanically on `Optional<T>` if the binding library does not preserve the difference between absent and `null`.

Never deserialize a patch directly into an ORM-managed entity and persist it. That can modify disallowed properties, break relationship handling, or inadvertently bypass invariants. Instead, parse into a patch DTO, validate modifiable fields, load the domain object, check permissions, and apply each change through domain methods.

## 6. Control deserialization and polymorphic data types

DTOs restrict which fields a request can supply, but the target deserialization type must also be controlled. For JSON, bind to a specific application-defined request type. Do not let clients send Java class names, arbitrary type names, or metadata that could instruct the library to instantiate any class. Avoid enabling default polymorphic typing on untrusted data; certain configurations can lead to unexpected object creation or dangerous behavior during instantiation.

If an API genuinely needs multiple payload variants, use a discriminator with an allowlisted value set—for example, `paymentMethod` accepting only `CARD` or `BANK_TRANSFER`—and map each variant to a concrete DTO. Verify whether that variant is permitted in the current operation and tenant. Never use a client-controlled `class`, `@type`, or class-name field for dynamic type loading.

Never use Java native deserialization on data controlled by clients or external systems. If interacting with a legacy serialization format is unavoidable, enforce source authentication, size and object-graph limits, strict type allowlists, and a deprecation plan. Checking signatures or origin alone does not make a complex object-graph format safe if an allowed class has dangerous behavior.

Schema validation and DTO binding should work together: cap bytes before parsing, check encoding and syntax, bind to concrete types, validate required fields/types/ranges, and only then check business rules and permissions. Never fetch schemas or data types from payload-supplied URLs.

## 7. Use separate response DTOs for output

Data boundaries must also be controlled on output. If a controller returns an entity directly, internal changes can inadvertently expose new fields through the API. For example, an account response must not include `passwordHash`, password reset tokens, internal lock flags, admin notes, or tenant information not intended for the caller.

Define a response DTO containing only fields approved for disclosure:

```java
public record AccountResponse(
    UUID id,
    String displayName,
    String email,
    Instant createdAt
) {
    public static AccountResponse from(Account account) {
        return new AccountResponse(
            account.getId(),
            account.getDisplayName(),
            account.getEmail(),
            account.getCreatedAt()
        );
    }
}
```

In this example, the mapping selects only four published fields. Sensitive fields do not exist on the response type, so the serializer cannot accidentally emit them. Administrative APIs may require a separate response DTO with strict access control; never expand a shared response for all roles.

Response DTOs also do not replace output encoding. When returning JSON, use the framework's standard serializer rather than manual JSON string concatenation. When JSON data enters HTML, JavaScript, URLs, or shells in another system, the consumer must encode or parameterize according to that context. Do not HTML-escape all data inside the DTO because the same value may be consumed across different contexts. DTOs define which fields may be emitted; output encoding protects representation at the point of use.

Logs are also an output channel. Never automatically log full request/response DTOs if they contain passwords, tokens, personal data, or sensitive fields. Use an allowlist of loggable fields, mask or omit secrets, and restrict log access.

## 8. Testing against mass assignment and data leakage

Testing should focus on API boundaries and actual side effects. A useful test suite includes:

- Sending valid requests containing only allowed fields; verifying the service creates or updates the domain per rules.
- Sending extra `role`, `isAdmin`, `tenantId`, `ownerId`, `verified`, `locked`, `balance`, or `passwordHash` fields; verifying these cannot be altered through the operation. Depending on API policy, unknown fields may be rejected or intentionally ignored, yet never bound to the domain.
- Sending wrong types, `null` for required fields, oversized strings, out-of-range numbers, oversized arrays, and invalid nested objects; verifying the request is rejected before any side effects occur.
- Using IDs of resources belonging to another tenant or user; verifying the service denies access by permission even when the ID exists and is validly formatted.
- Attempting to alter relationships, member lists, prices, discounts, and states using out-of-DTO fields; verifying the domain derives authoritative values itself.
- For `PATCH`, testing missing fields, `null` fields, and valid values separately; verifying each exhibits its documented semantics.
- Verifying responses contain no password hashes, tokens, internal flags, ORM properties, or cross-tenant data.
- Verifying payloads with abnormal discriminators or type metadata cannot instantiate unlisted classes.

Beyond unit tests for mappers and domain methods, include integration tests sending real HTTP requests through framework binding. This catches serializer, binder, or auto-mapper configurations that behave differently than intended. For sensitive endpoints, inspect database state and emitted events after rejected requests to ensure no partial side effects occurred.

## Request and domain boundary design checklist

- [ ] Each write operation has its own request DTO with an explicit field allowlist.
- [ ] Requests are never bound directly onto entities, ORM models, or domain aggregates.
- [ ] Size, types, value ranges, lengths, and nesting structures are constrained before deep processing.
- [ ] Permitted fields are mapped explicitly; generic copy helpers that could widen write permissions are avoided.
- [ ] IDs and relationships are loaded from trusted sources, then checked for permissions and tenant scope.
- [ ] Prices, roles, owners, states, password hashes, and internal metadata are server/domain-controlled.
- [ ] Partial updates clearly distinguish missing fields from `null` fields.
- [ ] Deserialization uses concrete types and discriminator allowlists; unsafe polymorphic typing or native deserialization is disabled for untrusted data.
- [ ] Response DTOs expose only permitted fields; logs do not leak secrets.
- [ ] Tests cover mass assignment, cross-tenant access, nested objects, `PATCH` semantics, and response leakage.

Separating DTOs from domain objects allows an API to publish a small, stable, and inspectable input contract. When every change passes through allowlisted mapping, permission checks, and business methods, clients can request only the changes permitted by that operation while the domain retains authority over valid system state.
