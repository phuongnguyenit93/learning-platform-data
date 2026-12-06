# Avoiding Unintended Updates When Merging Entities from Input Data

When building update APIs with Jakarta Persistence (JPA), a common security bug is **believing that an object received from an HTTP request is a valid entity ready to be saved straight into the database**. Example:

```java
@PutMapping("/users/{id}")
public UserAccount update(
        @PathVariable Long id,
        @RequestBody UserAccount incoming) {

    incoming.setId(id);
    return entityManager.merge(incoming);
}
```

This short snippet hides multiple hazards. Clients can send additional attributes they are not permitted to edit:

```json
{
  "displayName": "Mai Anh",
  "email": "mai@example.com",
  "role": "ADMIN",
  "enabled": true,
  "tenantId": "OTHER_TENANT",
  "creditLimit": 999999999
}
```

If JSON is deserialized into an entity and passed to `merge()`, JPA does not know which fields the client is **authorized** to edit. It simply merges **persistent state** according to mapping and lifecycle rules. Attributes omitted from the request may also become `null`/default values on the newly instantiated object, wiping or overwriting existing data upon merge.

This problem is commonly called **mass assignment**, **overposting**, or unauthorized property modification. In JPA, it relates directly to:

- `EntityManager.merge()` behavior on a **detached entity**.
- Spring Data JPA's `save()` and how it decides `persist` vs. `merge`.
- Mapping JSON/DTOs to entities.
- Dirty checking on managed entities.
- Protecting tenant, owner, role, and internal fields.
- `@ManyToOne`, `@OneToMany`, `MERGE` cascade, and `orphanRemoval`.
- Optimistic locking and lost updates from stale client data.
- Validation, database constraints, authorization, and integration tests.

The lesson **“Avoiding Unintended Updates When Merging Entities from Input Data”** belongs to the **“Data Security”** chapter of the **Data Persistence Relational Access ORM JPA** module. The goal is to understand why merging is not an update-authorization control, and to design **command/DTO allowlists + loading entities within permitted scope + intentional mutations inside a transaction**.

## 1. Core problem: clients must not dictate the full entity state

An entity holds several kinds of attributes:

| Data group | Examples | Who may change them? |
|---|---|---|
| Public input | `displayName`, `phoneNumber` | Users with appropriate permission |
| Editable only via separate workflow | `emailVerified`, `orderStatus` | Verified business service |
| Permissions and security | `role`, `isAdmin`, `accountLocked` | Dedicated administrative workflow |
| Tenant boundary | `tenantId`, `organizationId` | Server/security context |
| Ownership | `ownerId`, `createdBy` | Service authorized for ownership transfer |
| System data | `createdAt`, `updatedAt`, `version` | Server/JPA/database |
| Financial figures | `balance`, `creditLimit`, `paidAmount` | Dedicated domain transaction |
| Relationships | `manager`, `memberships`, `items` | May require checking related objects |

These permissions cannot be inferred solely from `@Column` annotations or Java setters.

### 1.1. Objects received from requests are untrusted data

Even when the frontend hides a role dropdown, a client can craft an HTTP request directly. Fields can be altered with DevTools, curl, Postman, or scripts.

```http
PATCH /api/users/123
Content-Type: application/json

{
  "displayName": "Mai Anh",
  "role": "ADMIN"
}
```

Hiding `role` on the frontend is **not** protection. The server must define and enforce which attributes may be updated.

### 1.2. Authentication differs from authorization

A validly logged-in user may:

- Edit **their own** profile.
- Not edit someone else's profile.
- Not promote their own role.
- Not move their account to another tenant.
- Change email through a verification workflow, without setting `emailVerified=true`.

Authentication only identifies **who is calling**. Authorization decides **which actions that actor may perform on which resource**, and on which fields and relationships.

### 1.3. Validation does not replace authorization

`@NotBlank` on `displayName` and `@Positive` on `creditLimit` confirm the data is syntactically valid. They **do not** answer “is the user permitted to increase creditLimit?”.

A request with `role="ADMIN"` is a valid enum value structurally, yet may be completely unauthorized.

### 1.4. Database constraints also do not replace authorization

`NOT NULL`, `FOREIGN KEY`, and `UNIQUE` protect certain invariants. They do not verify that the caller may update a row or field. The database will accept an unauthorized change if the SQL is valid.

## 2. Reviewing the entity lifecycle: new, managed, detached, removed

Understanding JPA lifecycles is a prerequisite for understanding `merge`.

| State | Meaning | Typical handling |
|---|---|---|
| **New/transient** | Fresh Java object, not managed by a persistence context | `persist` to transition into managed state |
| **Managed** | Entity attached to an active persistence context | Setters/domain methods + dirty checking |
| **Detached** | Previously managed entity detached from context or passed across boundaries | Can `merge`; not auto dirty-checked like current managed |
| **Removed** | Entity marked for removal in context | Provider handles DELETE per lifecycle/flush rules |

### 2.1. Managed entity example

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

UserAccount account = em.find(UserAccount.class, 123L);
account.renameDisplayName("Mai Anh");

tx.commit(); // Provider flushes managed state changes.
```

Calling `merge(account)` is unnecessary because `account` is already managed in the same `EntityManager`. What remains essential is an **active valid transaction** for write operations.

### 2.2. Detached entity example

```java
EntityManager em1 = emf.createEntityManager();
UserAccount account = em1.find(UserAccount.class, 123L);
em1.close();

// account is now detached.
account.renameDisplayName("Mai Anh");
```

If `account` is modified after the EntityManager closes, changes are not automatically flushed to the DB. `merge` can be used in intentional detached-entity flows, yet **no security permissions are inferred automatically by JPA**.

### 2.3. A DTO is not a detached entity

A request object:

```java
public record UpdateProfileRequest(String displayName) {}
```

is not an entity. It has no `@Entity`, no identity/persistence lifecycle, and should never be passed directly to `EntityManager.merge`.

### 2.4. Do not confuse a “JSON object” with an “aggregate root”

JSON may represent a command editing only two fields. An entity may hold dozens of fields and relationships protected by its own invariants. They are two models with different purposes.

## 3. What does `EntityManager.merge()` actually do?

A JPA signature:

```java
<T> T merge(T entity);
```

Within a persistence context, `merge(detachedEntity)` **merges the persistent state of the input object into a managed instance** with the matching identity, or a new managed copy based on entity state, and returns that managed instance.

### 3.1. Mechanism diagram

```text
      Detached input object (unmanaged)
      id=123
      displayName="Mai Anh"
      role="ADMIN"
      phone=null
                |
                v
       EntityManager.merge(...)
                |
                v
        Managed instance inside
        current persistence context
      id=123
      displayName="Mai Anh"
      role="ADMIN"
      phone=null
                |
                v
         flush / transaction commit
                |
                v
        SQL UPDATE per mapping,
        dirty state, and DB constraints
```

This is a conceptual model: the provider may load the row from the DB, reuse an existing managed instance, or handle new entity state depending on ID/version/mapping. Exact SQL depends on provider, cascades, and mappings.

### 3.2. `merge` does not “reattach” the input object itself

```java
UserAccount managed = em.merge(detached);

boolean same = managed == detached; // Typically false for a detached object.
```

The input object remains detached; **the returned object** is the managed instance to use further in the context. Never write code expecting the input object itself to become managed.

### 3.3. Merge can overwrite many fields

`merge` does not mean by default:

> “Copy only the fields sent in the HTTP request.”

It knows nothing about JSON field presence or an editable-field allowlist. It merges **persistent state** from the input entity, where `null` and default values are also state.

### 3.4. Merge does not automatically mean UPDATE

For a new entity, `merge` can create a managed copy to insert. For a detached entity with a nonexistent ID, behavior varies across JPA versions/providers, generated IDs, and version mappings; some cases raise optimistic locking or other errors. **Never use merge as an “arbitrary upsert by client ID”.**

### 3.5. Generated SQL does not necessarily update every column

Providers may use dirty checking, static UPDATEs, or dynamic UPDATE optimizations. Security must never rely on guessing “the column didn't change so it won't update”. Whenever before/after states differ or providers/cascades process them, unintended fields can still be updated.

### 3.6. `merge` requires a transaction for writes

If `merge` runs inside a persistence context without a proper transaction, SQL emission/flush and exception behavior vary by bootstrap/provider; never design an update command lacking a transaction boundary. In Spring, typically use `@Transactional` on the service command.

## 4. Distinguishing `persist`, `merge`, `find`, and dirty checking

| API/mechanism | Meaning | Risk if client data is mishandled |
|---|---|---|
| `persist(newEntity)` | Manage new entity for INSERT | Client supplies internal values, wrong ownership/tenant |
| `find(Entity,id)` | Find managed entity by ID | IDOR/BOLA if authorization missing |
| `merge(detached)` | Copy persistent state into managed copy | Mass assignment, wiping/overwriting fields/associations |
| Managed setter/domain method | Mutate already-managed object | Still dangerous if setters accept every request field |
| `flush()` | Sync changes to DB transaction | Constraint/lock errors may surface late |
| `commit()` | Finalize transaction if successful | Does not guarantee success merely because `merge` returned |

### 4.1. “Not using merge” is not enough to be safe

This code is also dangerous:

```java
UserAccount account = em.find(UserAccount.class, id);
beanUtils.copyProperties(requestBody, account);
```

If `requestBody` contains `role` or `tenantId` and BeanUtils copies all properties, the managed entity is mutated and JPA dirty checking will flush it. **The root issue is mapping inputs without an allowlist**, not merely the method name `merge`.

### 4.2. A committed transaction does not prove authorization was right

If a request modifies `role` without authorization yet remains valid under enum/DB constraints, the transaction can commit cleanly. Security lives in **service authorization + mapping rules**, not commit outcome.

## 5. How does mass assignment/overposting happen?

Suppose the entity is:

```java
@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false,
            updatable = false)
    private String tenantId;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "email", nullable = false)
    private String email;

    @Enumerated(EnumType.STRING)
    @Column(name = "role", nullable = false)
    private AccountRole role;

    @Column(name = "enabled", nullable = false)
    private boolean enabled;

    @Column(name = "credit_limit", nullable = false)
    private BigDecimal creditLimit;

    @Version
    private Long version;

    protected UserAccount() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getDisplayName() { return displayName; }
    public String getEmail() { return email; }
    public AccountRole getRole() { return role; }
    public boolean isEnabled() { return enabled; }
    public BigDecimal getCreditLimit() { return creditLimit; }
    public Long getVersion() { return version; }
}

enum AccountRole {
    USER, SUPPORT, ADMIN
}
```

Business methods will be added in the safe examples later. Having `updatable=false` on `tenantId` is only a one-way guard on JPA SQL UPDATEs, **not a substitute for authorization**. `role`, `enabled`, and `creditLimit` remain persistent state susceptible to merging.

### 5.1. Endpoint accepting the entity directly

```java
@PatchMapping("/api/accounts/{id}")
public UserAccount patch(
        @PathVariable Long id,
        @RequestBody UserAccount input) {
    // Bad: passing untrusted data into entity.
    return repository.save(input);
}
```

Risks:

- Client sends role ADMIN.
- Client sends enabled true to re-enable an account.
- Client sends a huge creditLimit.
- Client picks another account's ID.
- Client omits existing fields, turning them into null/defaults.
- Client sends nested associations to modify related objects.

### 5.2. Even when the frontend omits internal fields, bugs still occur

Suppose the client sends only:

```json
{
  "displayName": "Mai Anh"
}
```

If deserialized into a new `UserAccount` object:

```text
displayName = "Mai Anh"
email = null
role = null
enabled = false
creditLimit = null
```

This is not a “partial entity” in the sense JPA understands. Merging onto an existing row can copy defaulted/NULL state and cause NOT NULL errors or data loss.

### 5.3. JSON properties can bind even when hidden in the UI

Jackson, Spring MVC, reflection-based mappers, Lombok setters, and public constructors can allow extra properties to bind. Annotations like `@JsonIgnore` can help limit serialization/deserialization at one boundary, yet should not be the sole authorization layer; other call paths (message consumers, batch jobs, tests, mappers) can still mutate the entity.

### 5.4. Overposting combined with IDOR

Not only can clients modify forbidden attributes, they can also pass `id=456` to modify someone else's account. Hence **resource ownership/tenant scoping** must be checked before updating fields.

## 6. Why omitting a field from JSON does not mean “keep unchanged”?

JSON has three useful states to distinguish:

1. Property **absent** from the request.
2. Property present with `null`.
3. Property present with a concrete value (including `""`, `false`, or `0`).

Example:

```json
{"displayName": "Mai Anh"}
```

differs from:

```json
{"displayName": "Mai Anh", "phoneNumber": null}
```

At the JSON Patch/partial-update layer, the second case may mean **clear the phone number**, while the first means **leave the phone number unchanged**.

### 6.1. Entity merge does not understand field presence

If both payloads deserialize into an entity object with `phoneNumber == null`, `merge` has no metadata saying whether NULL came from “omitted” or “explicitly sent null”. The result can be unintentionally deleting `phoneNumber`.

### 6.2. Primitive defaults are especially dangerous

When `boolean enabled` is omitted from JSON, a new object defaults to `false`. Merging can flip an enabled account to disabled, even if the client only wanted to change the display name.

### 6.3. DTOs and API contracts must dictate PUT/PATCH semantics

- For true **PUT replacement**, the request represents the entire resource representation and omitted fields may imply replacement per contract; this never grants permission to change server-managed fields.
- For **PATCH partial updates**, omitted fields should normally stay untouched; explicit null or remove operations carry meaning per the patch format/contract.
- For dedicated command endpoints, `ChangeDisplayNameRequest` can accept just one field, eliminating ambiguity.

Never derive semantics from JPA having `merge`; **the API contract decides**, and JPA persists only the changes permitted by the service.

## 7. Safe pattern: DTO allowlist and updating a managed entity

Instead of accepting the full entity, use a DTO containing only the fields the client may edit in that use case.

### 7.1. Request DTO

```java
package example.accounts.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 120)
    String displayName,

    @Size(max = 32)
    String phoneNumber
) {}
```

There is no `role`, `tenantId`, `enabled`, `creditLimit`, `createdAt`, or `version` in this DTO.

### 7.2. Entity with domain method

```java
@Entity
public class UserAccount {

    @Id
    private Long id;

    @Column(nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String displayName;

    private String phoneNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private AccountRole role;

    @Version
    private Long version;

    protected UserAccount() {}

    public void updateProfile(
            String newName,
            String newPhoneNumber) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Display name is required");
        }
        this.displayName = newName.trim();
        this.phoneNumber = newPhoneNumber;
    }

    // No public setRole/setTenantId in profile workflow.
}
```

**Meaning:** the service invokes a method expressing the exact business operation; the entity does not need to expose setters for every field.

### 7.3. Service loads by tenant and ID

```java
@Service
public class ProfileService {

    private final UserAccountRepository repository;
    private final CurrentUser currentUser;

    public ProfileService(
            UserAccountRepository repository,
            CurrentUser currentUser) {
        this.repository = repository;
        this.currentUser = currentUser;
    }

    @Transactional
    public ProfileResponse updateProfile(
            Long accountId,
            UpdateProfileRequest request) {

        String tenantId = currentUser.tenantId();
        Long actorAccountId = currentUser.accountId();

        UserAccount account = repository
            .findByIdAndTenantId(accountId, tenantId)
            .orElseThrow(ResourceNotFoundException::new);

        if (!account.getId().equals(actorAccountId)) {
            throw new AccessDeniedException(
                "Not permitted to edit this profile");
        }

        account.updateProfile(
            request.displayName(),
            request.phoneNumber());

        // Managed entity: dirty checking at flush/commit.
        return ProfileResponse.from(account);
    }
}
```

In this example:

- `CurrentUser` is an abstraction over the server-side authenticated context; it must be implemented securely.
- `findByIdAndTenantId` restricts rows to the tenant.
- The ownership check confirms the actor is editing only their own profile.
- `ResourceNotFoundException`/`AccessDeniedException` are application exceptions to map to safe HTTP semantics.
- `ProfileResponse` is a response DTO that omits `role`/credit limit when unauthorized.
- The service method runs in a transaction; **`merge` is never called**, because the entity is already managed.

### 7.4. Repository

```java
public interface UserAccountRepository
        extends JpaRepository<UserAccount, Long> {

    Optional<UserAccount> findByIdAndTenantId(
        Long id, String tenantId);
}
```

Loading by ID alone is **insufficient** if that ID could belong to another tenant. The tenant condition from the authenticated context must appear in the lookup and other repository methods of the command.

### 7.5. Controller

```java
@PatchMapping("/api/accounts/{accountId}/profile")
public ProfileResponse patchProfile(
        @PathVariable Long accountId,
        @Valid @RequestBody UpdateProfileRequest request) {

    return profileService.updateProfile(accountId, request);
}
```

The DTO in the example is designed as a **two-field update-profile command**. If PATCH should allow sending just one field, the DTO needs to distinguish “absent” and “explicit null” as discussed later; `@NotBlank` on `displayName` here means this field is required for the current command.

### 7.6. Safety does not depend on omitting setters

Omitting a public setter for `role` lowers accidental misuse, yet JPA field access still manages the field and reflection frameworks can bypass access modifiers. **Boundary authorization + allowlists are the primary defense.**

## 8. Why load the managed entity before updating?

Intentional update flow:

```text
Authenticated request
       |
       v
Validate DTO
       |
       v
Resolve tenant/actor from security context
       |
       v
Load existing entity by tenant + ID
       |
       v
Check ownership / action permission
       |
       v
Apply only allowed fields via domain method
       |
       v
JPA dirty checking / optimistic version
       |
       v
Flush + commit; return safe DTO
```

### 8.1. Benefits of load-before-update

- Gives you **current persisted state** to check business transitions.
- Avoids turning omitted JSON fields into unintended nulls/defaults.
- Lets you verify tenant/owner/role before writing.
- Keeps server-owned fields from being copied from the request.
- Uses `@Version` on the entity to detect races during the transaction.
- Lets you apply domain methods instead of blanket bean copying.

### 8.2. Does not mean two SQL queries are always mandatory

For some very simple, safe, high-throughput use cases, an **atomic `UPDATE ... WHERE tenant_id = ? AND id = ? AND version = ?`** can fit better than load-then-dirty-check; however, that is an **explicit allowlisted update query**, not mass assignment/merge from an untrusted entity. Required precautions are covered later.

### 8.3. Returning responses after commit

A `@Transactional` method may construct its return object before the transaction interceptor finishes committing; DB errors can happen at flush/commit. The framework must ensure a success response is emitted only after proper transaction completion. Never send emails or external side effects just because a setter/`save` ran.

## 9. Choose command-specific DTOs instead of one DTO for everything

A user account has many workflows:

```text
Update profile
Change email
Verify email
Change password
Suspend account
Assign role
Adjust credit limit
Transfer ownership
```

If you create one DTO:

```java
record UpdateAccountRequest(
    String displayName,
    String email,
    boolean verified,
    String role,
    boolean enabled,
    BigDecimal creditLimit,
    String tenantId
) {}
```

and try to check permissions per field depending on the user, the design becomes hard to audit and easy to miss.

### 9.1. Command-specific DTOs

```java
public record RenameProfileRequest(
    @NotBlank @Size(max = 120) String displayName
) {}

public record ChangeEmailRequest(
    @NotBlank @Email String newEmail
) {}

public record AssignRoleRequest(
    @NotNull AccountRole targetRole
) {}

public record AdjustCreditLimitRequest(
    @NotNull @DecimalMin("0.00")
    BigDecimal newLimit,
    @NotBlank String reason
) {}
```

Each DTO has a **different purpose and caller permission**. Role assignment cannot be slipped through profile updates.

### 9.2. Dedicated endpoints

```text
PATCH /me/profile
POST  /me/email-change-requests
POST  /me/email-verifications
POST  /admin/accounts/{id}/role-assignments
POST  /risk/accounts/{id}/credit-limit-adjustments
```

The API design is illustrative; route names and HTTP methods should follow your application contract. Most importantly, sensitive actions get **dedicated authorization, validation, auditing, and transaction semantics**.

### 9.3. Permission boundaries at the service

`@PreAuthorize` on the controller can be one layer, yet the command service must still enforce row-level authorization and tenant/owner checks if callable from batch jobs, message consumers, or other endpoints. Never rely solely on the frontend calling only the right URL.

### 9.4. Avoid “one mapper for everything”

An overly generic `AccountMapper.updateEntityFromDto` is easily reused in a lower-privilege flow. Mappings should be tied to a use case or strictly control field lists/ignore rules.

### 9.5. Do not let input define owner/creator

When creating new records, `createdBy`/`tenantId` must be set by the server from the authenticated context or delegated authority, never taken directly from `CreateRequest` unless authority is verified. Using a DTO is not automatically safe if the DTO exposes those fields.

## 10. PUT, PATCH, and partial updates: controlling field presence

Update APIs commonly encounter three semantics:

| Style | Intent | Notes |
|---|---|---|
| PUT replacement | Supply replacement representation per contract | Disallow changing server-owned fields |
| PATCH Merge Patch | Send only changed fields, `null` may mean remove | Must distinguish absent vs. explicit null |
| PATCH JSON Patch | List of path operations | Allowlist paths, verify preconditions |

### 10.1. PUT is not synonymous with JPA `merge`

HTTP PUT and JPA `merge` have **no one-to-one relationship**. A PUT can load a managed entity and update explicit fields. Conversely, `merge` may be called outside HTTP workflows.

### 10.2. Simple PATCH example

```json
{
  "displayName": "Mai Anh"
}
```

If the API contract allows partial updates, after PATCH:

```text
displayName = "Mai Anh"
phoneNumber = old value
role = old value
tenantId = old value
```

### 10.3. When the client sends explicit null

```json
{
  "phoneNumber": null
}
```

If the contract defines `null` as clearing the field, the service can clear `phoneNumber` **only if the caller is permitted**. If `phoneNumber` is mandatory, reject it. Never treat NULL as “unchanged” solely because a library skips nulls unless the API contract specifies that.

### 10.4. Do not use nullable DTO wrappers without presence tracking

`String phoneNumber` deserializes to `null` for both “absent” and “explicit null” in many binder setups. When distinguishing them is needed, use:

- A JSON Merge Patch framework with explicit presence semantics.
- JSON Patch operations.
- A `PatchField<T>` wrapper with absent/present/null states.
- A `JsonNode`/field-presence adapter with allowlist and type validation.
- Dedicated command endpoints (e.g., `DELETE /me/phone`) if simpler.

### 10.5. A conceptual wrapper

```java
public sealed interface FieldChange<T> {
    record Unspecified<T>() implements FieldChange<T> {}
    record SetTo<T>(T value) implements FieldChange<T> {}
    record Clear<T>() implements FieldChange<T> {}
}
```

Converting JSON → wrapper requires a matching serializer/custom deserializer; this is only a **conceptual model**, not code Jackson binds out of the box.

### 10.6. Apply each field intentionally

```java
void applyPhoneChange(
        UserAccount account,
        FieldChange<String> change) {
    if (change instanceof FieldChange.SetTo<?> set) {
        Object candidate = set.value();
        if (!(candidate instanceof String phone)) {
            throw new IllegalArgumentException(
                "Invalid phone value");
        }
        account.changePhoneNumber(phone);
    } else if (change instanceof FieldChange.Clear<?>) {
        account.clearPhoneNumber();
    }
    // Unspecified -> do nothing.
}
```

Pattern matching uses wildcard `<?>` to avoid un-reifiable generic type checks at runtime. This is an illustrative adapter; add validation/serializers and match your Java version in real applications.

### 10.7. JSON Merge Patch is not safe by itself

Even with proper presence tracking, a JSON Merge Patch can contain:

```json
{"role": "ADMIN", "tenantId": "TENANT_B"}
```

The service must still **reject or ignore per published policy** any properties outside the allowlist. For updates to security-sensitive entities, it is usually better to **reject unknown/forbidden fields** rather than silently ignore them, making misuse obvious.

### 10.8. JSON Patch paths must also be allowlisted

```json
[
  {"op": "replace", "path": "/displayName", "value": "Mai Anh"}
]
```

Only paths like `/displayName`, `/phoneNumber` are accepted. Reject:

```json
[
  {"op": "replace", "path": "/role", "value": "ADMIN"}
]
```

Never apply JSON Patch directly onto an entity via reflection without checking allowed paths, value types, and business transitions.

## 11. Mass assignment via BeanUtils, MapStruct, and reflection mappers

Even without calling `merge`, a general-purpose object mapper can still cause unintended updates.

### 11.1. Spring BeanUtils

Avoid:

```java
BeanUtils.copyProperties(input, managedEntity);
```

if the source input contains protected fields. A developer adding `isAdmin` to the DTO later could accidentally open update permission.

### 11.2. MapStruct: configure explicit allowlists

With MapStruct:

```java
@Mapper(componentModel = "spring")
public interface ProfileMapper {

    @BeanMapping(ignoreByDefault = true)
    @Mapping(target = "displayName", source = "displayName")
    @Mapping(target = "phoneNumber", source = "phoneNumber")
    void applyProfile(
        UpdateProfileRequest request,
        @MappingTarget UserAccount account);
}
```

`ignoreByDefault = true` makes it explicit: only listed fields are mapped. There is no `@Mapping(target="role",...)` or tenant field.

### 11.3. MapStruct does not enforce authorization

The mapper knows how to map fields, **not which entity an actor may edit**. The service must load/authorize before calling the mapper.

### 11.4. `NullValuePropertyMappingStrategy.IGNORE` can help, with limits

```java
@BeanMapping(
    nullValuePropertyMappingStrategy =
        NullValuePropertyMappingStrategy.IGNORE
)
```

In update mappings, `IGNORE` avoids copying null source fields, yet does not fully distinguish “absent” from “explicit clear” unless the DTO tracks presence. Nor does it stop client overposting if protected fields are mapped.

### 11.5. Mappers need review as entities/DTOs evolve

If the entity adds `securityLevel` or `apiTokenHash`, a “map all matching properties” mapper can automatically copy the new field. Allowlists with explicit mappings are lower risk, yet still require review/tests for each use case.

### 11.6. Define an unknown-fields policy

Jackson may ignore unknown JSON properties by default depending on configuration. To catch attacks/contract misuse, consider rejecting unknown fields at the request DTO boundary. Avoid applying a blanket app-wide setting without thought, since public API backward compatibility may require a different policy; decide per endpoint.

## 12. Spring Data JPA `save()` is not a “safe update”

A pattern:

```java
repository.save(inputEntity);
```

does not verify authorization. Spring Data JPA repository implementations typically determine whether an entity is new or existing via metadata such as version/ID or `Persistable.isNew`, then call `EntityManager.persist` for new or `merge` for existing. Details depend on the Spring Data version/`JpaEntityInformation`.

### 12.1. Why is `save` with an incoming entity dangerous?

If `inputEntity` was freshly constructed from a request, it carries:

- Client-controlled IDs or server fields.
- Null/default values for omitted fields.
- Unchecked nested associations.
- Potentially the wrong version.

`save` has no concept of a field allowlist.

### 12.2. Is calling `save` again after loading a managed entity required?

Within the same transaction:

```java
@Transactional
public void rename(Long id, String tenantId, String newName) {
    UserAccount account = repository
        .findByIdAndTenantId(id, tenantId)
        .orElseThrow();

    account.renameDisplayName(newName);
    // No repository.save(account) needed for dirty checking.
}
```

Calling `save(account)` on a managed entity may be redundant depending on Spring Data internals; never treat `save` as a “commit immediately” command. `flush` and transaction completion still follow persistence context/transaction rules.

### 12.3. Spring Data `saveAndFlush`

`saveAndFlush` pushes SQL early to surface constraint violations inside the transaction, yet **flush is not commit**. Never trigger email/payment side effects after flush assuming data is guaranteed committed.

### 12.4. `saveAll` is also not a bulk security boundary

`saveAll(untrustedEntities)` applies the same risks across multiple rows. For imports, map DTOs → validated/authorized commands; never let clients overwrite `tenantId`/`role` in bulk.

### 12.5. Entity IDs and Spring Data `isNew`

Entities with assigned IDs, composite keys, or custom `Persistable` logic may be judged new/existing by Spring Data differently than expected. Never design security around “if ID is null `save` always inserts, if non-null it only updates”; authorization, existence, and allowed-state rules must be explicit regardless of which method is called.

## 13. IDOR/BOLA: client picks another resource's ID

Suppose the endpoint is:

```http
PATCH /api/accounts/123/profile
```

If the service runs:

```java
UserAccount account = repository.findById(id)
    .orElseThrow();
account.renameDisplayName(request.displayName());
```

then any logged-in user can try someone else's ID.

### 13.1. Tenant scope

```java
repository.findByIdAndTenantId(
    requestedId, authenticatedTenantId);
```

blocks access to another tenant's account **if the query/repository implementation actually enforces both predicates**.

### 13.2. Tenant does not mean ownership

Two users in the same tenant still do not necessarily have permission to edit each other's profiles. After tenant-scoped lookup, check ownership/role/action permissions.

### 13.3. Resource-level authorization in the service

```java
if (!policy.canEditProfile(actor, account)) {
    throw new AccessDeniedException(
        "Not authorized");
}
```

`policy` can inspect actor, resource, relationships, and action. For multiple actions, separate `canChangeRole`, `canSuspend`, `canTransferOwner` instead of one generic “canEdit”.

### 13.4. 403 vs. 404

An API may return 404 when a resource is outside the tenant to avoid disclosing existence, and 403 for forbidden actions on a resource the user is allowed to know exists. Keep the policy consistent and avoid leaking information via error messages/timing.

### 13.5. Do not take a conflicting resource identity from the request body

Route `/accounts/123` paired with body `"id":456` conflicts. Safest is keeping `id` **out of the request DTO**. Take ID from path/route and authorization from the authenticated scope. If the contract includes an ID in the body, validate consistency rather than silently preferring one over the other.

### 13.6. Query scoping does not replace field-edit permissions

`findByIdAndTenantId` prevents cross-tenant updates, yet does not stop modifying `role` on an account in the same tenant. Both **row-level** and **field/action-level authorization** are needed.

## 14. Tenant ID is server-owned state

In shared-table multi-tenancy:

```java
@Column(
    name = "tenant_id",
    nullable = false,
    updatable = false
)
private String tenantId;
```

Always set the tenant from a trusted context:

```java
String tenantId = currentUser.tenantId();
```

never:

```java
String tenantId = request.tenantId();
```

unless an explicitly authorized admin tenant-selection workflow checks permissions.

### 14.1. `updatable=false` is not a security boundary

It affects only provider-generated UPDATE assignments for that column. It does not prevent:

- Clients selecting another tenant's resource ID.
- Native SQL updates.
- JDBC writers.
- Bulk JPQL DML under different mappings.
- Changing associations/other fields to access wrong data.
- Inserting into the wrong tenant when the field is insertable.

### 14.2. Tenant scoping on associations

If an account has a `department` association and the client sends:

```json
{"departmentId": 99}
```

the service must verify that department **belongs to the valid tenant** and the actor may move into it. An FK only ensures the department ID exists, not that it shares the same tenant unless the schema enforces a composite relationship.

### 14.3. Provider tenant mechanisms are no excuse to skip tests

Hibernate tenant filters, multitenancy resolvers, `@TenantId`, or DB row-level security provide protective layers, yet you must understand how they apply to native SQL, bulk DML, maintenance jobs, and repository queries. Write cross-tenant read/write tests; never assume every code path is filtered.

### 14.4. Audit tenant transfers

If the business allows moving resources between tenants, make it a dedicated command validating references, two-sided authorization, audit/reconciliation, and data migration. Never let clients edit `tenantId` like an ordinary profile field.

## 15. System fields: ID, timestamps, creator, version

Fields normally forbidden from JSON update inputs:

```text
id
tenantId
createdAt
createdBy
updatedAt
updatedBy
version
deletedAt
lockReason
emailVerifiedAt
```

### 15.1. `@CreationTimestamp` and `@UpdateTimestamp`

Hibernate-specific annotations can auto-populate timestamps on persist/update, yet not every audit field is protected against merged input. Use provider features for their intended purpose while **never mapping client timestamps onto server-owned fields**.

### 15.2. Auditing listeners

Spring Data auditing (`@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`) or custom JPA lifecycle listeners populate metadata, yet still require a trusted security context and ensuring fields cannot be overwritten by a mapper.

### 15.3. Server timestamps differ from client timestamps

A client might send `preferredEventTime` for a scheduling workflow. That differs from `createdAt` auditing when the server wrote the record. Never reuse the same field for both semantics.

### 15.4. `@Version` controls concurrency, not direct client editing

Version can be returned in responses or `ETag`s so clients supply a precondition, yet clients must never write directly to it via a mapper. The service should **compare expected version** against current version, letting JPA update `@Version` per optimistic locking rules.

### 15.5. `@Column(updatable=false)` vs. business immutability

`updatable=false` keeps JPA from including the column in UPDATE SQL, yet does not protect business logic if the Java field is mutated into inconsistent in-memory state used by authorization checks inside the transaction. Disallow modifying it in domain APIs and enforce DB constraints/privileges where needed.

## 16. Validating reference IDs: associations are not ordinary fields

A DTO:

```java
public record ChangeDepartmentRequest(
    @NotNull Long departmentId
) {}
```

must not be mapped into:

```java
account.setDepartment(
    new Department(request.departmentId()));
```

and merged blindly, because that creates a client-instantiated entity reference without security checks.

### 16.1. Safe pattern

```java
@Transactional
public void changeDepartment(
        Long accountId,
        ChangeDepartmentRequest request) {

    String tenantId = currentUser.tenantId();
    UserAccount account = accountRepository
        .findByIdAndTenantId(accountId, tenantId)
        .orElseThrow(ResourceNotFoundException::new);

    permissionService.requireCanMoveAccount(
        currentUser, account);

    Department target = departmentRepository
        .findByIdAndTenantId(
            request.departmentId(), tenantId)
        .orElseThrow(ResourceNotFoundException::new);

    permissionService.requireCanJoinDepartment(
        currentUser, target);

    account.moveToDepartment(target);
}
```

### 16.2. `getReference` does not verify existence/authorization

`em.getReference(Department.class, id)` can return a proxy without querying the row immediately. It **does not** verify the department belongs to the permitted tenant or that the actor may link it. If using `getReference` for performance, verify those invariants before attaching the association.

### 16.3. Foreign keys only protect referential integrity

An FK ensures the referenced ID is valid per schema, not that the user has permission to use that row. For multi-tenant data, composite FKs with a tenant discriminator add integrity protection, yet still do not replace service authorization.

### 16.4. Association changes require domain invariants

Changing departments can affect:

- Document access permissions.
- Budget ownership.
- Manager changes.
- Audit entries.
- Related memberships/subscriptions.

Never treat an association ID like an isolated primitive with no business side effects.

## 17. `MERGE` cascade: risk of propagating into related entities

JPA supports cascading operations across relationships:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.MERGE
)
private List<OrderItem> items;
```

When merging a detached `SalesOrder`, the provider can cascade the merge to `OrderItem` per mapping. This is useful when a detached aggregate was legitimately edited in a trusted workflow, yet **very dangerous** if the graph comes from un-allowlisted client input.

### 17.1. Spoofed nested payloads

```json
{
  "id": 1001,
  "orderCode": "SO-001",
  "items": [
    {
      "id": 501,
      "quantity": 1,
      "unitPrice": 0.01,
      "discountPercent": 100
    }
  ]
}
```

If the server deserializes into `SalesOrder` + `OrderItem` and merges, `unitPrice`/`discountPercent` changes can flow down to children via `MERGE` cascade. Nothing in JPA checks whether the user is allowed to alter finalized unit prices.

### 17.2. Cascade is a persistence operation, not authorization

`CascadeType.MERGE` tells the provider to propagate merge operations to related entities. It knows nothing about:

- Does the child actually belong to that order?
- Which tenant does the child belong to?
- Is the caller permitted to edit the child?
- Are original prices immutable after payment?
- Is adding/removing items permitted after PAID status?

Those questions belong to service/domain authorization and database integrity.

### 17.3. `CascadeType.ALL` has broad scope

`CascadeType.ALL` includes many lifecycle actions, not only merge. Putting `ALL` indiscriminately on associations to **shared entities** like `User`, `Role`, or `Product` can cause unwanted side effects, especially when remove operations traverse the graph.

### 17.4. Do not suppress cascades just by “keeping entities detached”

A detached graph is not automatically safe; `merge` itself traverses the graph according to cascades. Control the **root fields and child commands** instead of accepting arbitrary graphs.

### 17.5. When cascade merge makes sense

For example, in a trusted internal batch job, a detached aggregate with clear ownership, complete snapshot fields, version checks, and business validation can be merged. Even then, graph boundaries, race conditions, and conflict policies must be clear; “trusted internal” does not replace transaction-level correctness.

## 18. `orphanRemoval` and the risk of mass data deletion

Suppose Order has:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderItem> items = new ArrayList<>();
```

If a workflow replaces the collection on a managed aggregate or merges a detached graph whose collection omits children, elements no longer linked to the parent **can be treated as orphans** and deleted per lifecycle/provider semantics when the association changes.

### 18.1. JSON meant only to edit a note, with an empty collection

Client:

```json
{
  "note": "Deliver before 6pm"
}
```

If the binder instantiates a new entity with:

```java
private List<OrderItem> items = new ArrayList<>();
```

the merged state may present an **empty collection**, not “leave items untouched”. When associations are merged/cascaded with orphan removal enabled, the result can be unintended deletions or relationship changes; specifics depend on mapping/provider/initialized state. Never design an API hoping the provider will ignore an empty collection.

### 18.2. Do not replace the whole collection just to edit one child

Instead of:

```java
order.setItems(request.items().stream()
    .map(this::toEntity)
    .toList());
```

use commands:

```text
PATCH /orders/{orderId}/items/{itemId}/quantity
DELETE /orders/{orderId}/items/{itemId}
POST /orders/{orderId}/items
```

Each command checks order state, tenant, ownership, and child membership.

### 18.3. Verify child belongs to parent

A request:

```json
{"itemId": 9999, "quantity": 100}
```

must not allow editing item 9999 if it belongs to another order. Load the child by `orderId + tenantId + itemId` or verify membership on the loaded parent before modifying.

### 18.4. Domain methods keep bidirectional relationships consistent

```java
public void addItem(OrderItem item) {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException(
            "Cannot change paid order");
    }
    items.add(item);
    item.attachTo(this);
}

public void removeItem(OrderItem item) {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException(
            "Cannot change paid order");
    }
    if (!items.remove(item)) {
        throw new IllegalArgumentException(
            "Item does not belong to order");
    }
    item.detachFromOrder();
}
```

`attachTo`/`detachFromOrder` are domain helpers to implement on `OrderItem` matching FK nullability/orphan-removal policy. Never call remove on an unrelated item just because the client supplied its ID.

### 18.5. `@ElementCollection` also requires care

For tags/addresses/value objects, an empty or `null` collection on merge can alter rows in the collection table, not just a Java field. If PATCH does not mention tags, **do not update the collection**.

### 18.6. Do not assume `orphanRemoval=false` is safe

Disabling `orphanRemoval` can leave orphaned references or update join tables instead of deleting entities; unintended changes still occur. The real defense is **never mapping uncontrolled collection state**.

## 19. Many-to-many: role and permission assignments are especially sensitive

Suppose:

```java
@ManyToMany
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
private Set<Role> roles = new HashSet<>();
```

A user permitted to change `displayName` must not be able to replace the entire `roles` collection.

### 19.1. Overposting roles

```json
{
  "displayName": "Mai Anh",
  "roles": [
    {"id": 1, "name": "ADMIN"}
  ]
}
```

If the server accepts the full `UserAccount` graph, the outcome can modify join-table links or affect `Role` entities via cascades depending on mapping. That is a **privilege escalation risk**, not merely a data correctness bug.

### 19.2. Role assignment is a separate command

```java
@Transactional
public void assignRole(
        Long targetUserId,
        Long roleId,
        String reason) {

    policy.requireCanAssignRoles(currentUser);

    UserAccount target = accountRepository
        .findByIdAndTenantId(
            targetUserId, currentUser.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    Role role = roleRepository.findAssignableRole(
        roleId, currentUser.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    policy.requireCanGrantSpecificRole(
        currentUser, role, target);

    target.grantRole(role);
    audit.recordRoleAssignment(
        currentUser, target, role, reason);
}
```

The services/repository methods illustrate the policy to implement. **Never assume every administrator can grant every role**, especially roles beyond their tenant/organization scope.

### 19.3. Do not cascade REMOVE to shared Role entities

One Role may link to thousands of users; deleting a `UserAccount` does not mean deleting the `Role` entity. Avoid `CascadeType.REMOVE`/`ALL` on many-to-many links to shared reference entities unless true lifecycle ownership exists.

### 19.4. Collection write authorization

Even if the server prevents editing `Role` fields, merely altering the `user_roles` join table can change login privileges. Protect relationship changes, not just `Role` attributes.

## 20. Sensitive fields and fields immutable after a business state

Once PAID, an order typically cannot have these modified:

```text
unitPriceAtPurchase
quantity
taxAmount
paymentReference
paidAt
customerId
currencyCode
```

A generic update request could try changing them with syntactically valid values.

### 20.1. Check current state

```java
public void changeShippingAddress(
        ShippingAddress newAddress) {
    if (status == OrderStatus.SHIPPED
            || status == OrderStatus.CANCELLED) {
        throw new BusinessRuleException(
            "Shipping address is locked");
    }
    this.shippingAddress = newAddress;
}
```

Specific conditions are business-dependent; this illustrates a domain transition rule, not a universal rule for every order.

### 20.2. Status transitions require dedicated permissions

Do not use:

```java
order.setStatus(request.status());
```

with a generic update DTO. Build workflows:

```java
order.markPaid(paymentConfirmation);
order.markShipped(shippingEvidence);
order.cancel(cancellationReason);
```

Each method verifies prior state, evidence data, execution permission, and valid transition.

### 20.3. Validation does not infer state transitions

`@NotNull OrderStatus status` only blocks null; it does not block `CANCELLED → PAID` or setting `SHIPPED` without a tracking code.

### 20.4. Immutable history requires solid data sources

Some systems should store price/payment history in ledgers or append-only records, using database privileges/triggers/constraints per threat model. Simply omitting Java setters does not stop another SQL writer from modifying rows.

### 20.5. Domain methods are an additional protection layer

If other code paths bypass domain methods using reflection, bulk JPQL UPDATE, or native SQL, control those writers and DB-level invariants. No single layer replaces all others.

## 21. `@Version`: preventing overwrites when two transactions edit concurrently

Even with proper DTO allowlists and authorization, users A and B can update the same record in two concurrent transactions.

### 21.1. Lost update scenario

```text
T1 loads account version=7, phone="111"
T2 loads account version=7, phone="111"
T1 changes phone="222", commits -> version=8
T2 changes phone="333", commits?
```

If the entity has `@Version` and the provider enforces optimistic locking properly, T2 normally hits an optimistic lock conflict instead of silently overwriting T1.

### 21.2. Entity version

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

JPA conceptually emits SQL:

```sql
UPDATE user_accounts
SET phone_number = ?,
    version = 8
WHERE id = ?
  AND version = 7;
```

If zero rows update because the version changed, an optimistic conflict is reported. Actual SQL/provider behavior varies by mappings and database.

### 21.3. Two requests at different times: JPA version is insufficient if service loads fresh

Another scenario:

```text
10:00 Client reads account version=7
10:05 Someone else edits -> version=8
10:10 Client sends PATCH from stale screen
10:10 Service loads account version=8 and edits field
10:10 Commit version=9 succeeds
```

JPA `@Version` protects races **between service load and commit**, yet cannot know the client viewed version=7. If the business requires catching stale client edits, the request must carry an **expected version**/HTTP precondition.

### 21.4. Never copy client version into a managed entity

Wrong:

```java
managedAccount.setVersion(request.version());
```

Version is provider-managed. Rather, **compare**:

```java
if (!Objects.equals(
        account.getVersion(),
        request.expectedVersion())) {
    throw new StaleResourceException();
}
```

then update allowed fields and let JPA verify the optimistic version at commit.

### 21.5. When client preconditions are needed

DTO:

```java
public record RenameProfileRequest(
    @NotBlank String displayName,
    @NotNull Long expectedVersion
) {}
```

Service:

```java
@Transactional
public ProfileResponse rename(
        Long id, RenameProfileRequest request) {

    UserAccount account = repository
        .findByIdAndTenantId(id, currentUser.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    policy.requireCanRename(currentUser, account);

    if (!Objects.equals(
            account.getVersion(),
            request.expectedVersion())) {
        throw new StaleResourceException();
    }

    account.renameDisplayName(request.displayName());
    return ProfileResponse.from(account);
}
```

Here `expectedVersion` is solely a **precondition**; never use it to replace `@Version`.

### 21.6. Version conflicts can still happen after the check

Between comparing `expectedVersion` and committing, another transaction can update the entity. `@Version` catches that race. Never drop `@Version` just because a manual `expectedVersion` check exists.

### 21.7. HTTP `ETag` and `If-Match`

An API following HTTP semantics can return a strong ETag:

```http
ETag: "account-123-v7"
```

Client update:

```http
PATCH /api/accounts/123/profile
If-Match: "account-123-v7"
Content-Type: application/json

{"displayName": "Mai Anh"}
```

The server verifies the tag matches the resource representation/version and permissions, applying only if the precondition holds. On mismatch, HTTP `412 Precondition Failed` is usually appropriate; if a required precondition is missing, `428 Precondition Required` can be used. Application-specific version mismatches not using HTTP preconditions may return `409 Conflict` per API contract.

### 21.8. Do not treat version as a secret

Version/ETag is a concurrency token, not an authorization credential. Even if a client guesses the exact version, they still need permission to modify the resource.

### 21.9. Do not treat optimistic locking as a substitute for business invariants

Version prevents a class of concurrent update conflicts. It does not block unauthorized role changes, tenant switching, or price tampering against domain policy.

## 22. Stale detached entities and unintended “last write wins”

A UI might fetch a full entity response:

```json
{
  "id": 123,
  "displayName": "Mai Anh",
  "phoneNumber": "111",
  "role": "USER",
  "version": 5
}
```

Later an admin updates role to SUPPORT and phone to 222. The stale client posts back the entire JSON with a new `displayName` alongside old role/phone/version.

### 22.1. Full-entity merge causes overwrites

If the server naively merges stale input, role/phone could revert to the old snapshot depending on `@Version`/mapping. With `@Version`, stale detached merge usually fails with an optimistic conflict; however, if version is missing, ignored, or the workflow reloads fresh data and copies all fields, that protection disappears.

### 22.2. Everything needed at once

- **Field allowlist**: clients cannot edit `role`.
- **Stale-client precondition**: clients must update against the version they observed if required.
- **JPA optimistic locking**: protects concurrent writes between load and commit.
- **Domain invariants**: disallow invalid state transitions.
- **Transaction boundary**: the entire command is atomic.

A solution having only `@Version` while still accepting `role` from the request stops stale writes yet **fails to stop fresh-looking unauthorized field updates**.

### 22.3. Field-level PATCH does not solve conflicts automatically

If two users both edit `phone`, a phone-only PATCH still exhibits “last write wins” without a concurrency policy. Never conflate **partial update** with **optimistic concurrency**.

## 23. Bulk JPQL/native UPDATE: safe when explicitly allowlisted and scoped

Sometimes a service wants to update a single column without loading a managed entity.

### 23.1. Explicit update query

Spring Data JPA example:

```java
@Modifying
@Query("""
    update UserAccount a
    set a.displayName = :name
    where a.id = :id
      and a.tenantId = :tenantId
      and a.version = :expectedVersion
    """)
int updateDisplayName(
    @Param("id") Long id,
    @Param("tenantId") String tenantId,
    @Param("name") String name,
    @Param("expectedVersion") Long expectedVersion);
```

This query allowlists exactly one column and constrains tenant/version. Yet one critical point is still missing.

### 23.2. Bulk JPQL does not manage version and lifecycle like managed entities

The bulk JPQL UPDATE above **does not automatically increment `@Version`** the way a managed entity update does, unless the query/provider explicitly does so. It can also bypass entity callbacks, Bean Validation lifecycle, and persistence context state.

If optimistic version policy is needed, usually write:

```java
@Modifying
@Query("""
    update UserAccount a
    set a.displayName = :name,
        a.version = a.version + 1
    where a.id = :id
      and a.tenantId = :tenantId
      and a.version = :expectedVersion
    """)
int updateDisplayNameWithVersion(
    @Param("id") Long id,
    @Param("tenantId") String tenantId,
    @Param("name") String name,
    @Param("expectedVersion") Long expectedVersion);
```

Arithmetic increment illustrates a numeric version type. The query must be verified on your specific provider/database version; do not apply this formula to timestamp/custom versions.

### 23.3. Check the update count

```java
int affected = repository.updateDisplayNameWithVersion(
    id, tenantId, name, expectedVersion);

if (affected != 1) {
    throw new ConflictOrNotFoundException();
}
```

`affected=0` can mean missing row, tenant mismatch, or stale version. Never return internal details that disclose the existence of an out-of-tenant row.

### 23.4. Row-level authorization is still required

The `tenantId` condition does not prove the actor may edit someone else's account in the same tenant. For non-self-service commands, check permissions beforehand or include grounded authorization predicates in the update query. Watch for time-of-check-to-time-of-use races; DB isolation/version checks and domain policies must align.

### 23.5. Persistence context can become stale

Bulk updates do not synchronize managed entities sitting in the persistence context. If an earlier step in the transaction loaded `UserAccount`, the object retains old values after the bulk UPDATE. Consider `clearAutomatically`/`flushAutomatically` in Spring Data or separate transaction boundaries; never clear recklessly and lose pending changes.

### 23.6. When not to use bulk UPDATE

If the operation requires:

- Complex domain state transitions.
- Entity callbacks, auditing/encryption logic.
- Cascade/child synchronization.
- Validation spanning multiple fields.
- Permission checks across multiple related entities.

loading the managed entity and invoking domain methods is usually safer and clearer.

### 23.7. Native SQL needs matching tenant and version semantics

`UPDATE user_accounts SET role='ADMIN' WHERE id=?` skips both business authorization and `@Version`/JPA callbacks. Never let native/bulk writers become shortcuts bypassing policy.

## 24. Client entity graphs can create unintended records

An input:

```json
{
  "id": 123,
  "addresses": [
    {"label": "home", "street": "A"},
    {"label": "office", "street": "B"}
  ]
}
```

if mapped into an entity graph and merged with cascades can insert related entity objects or alter collections, depending on mapping/new-state detection. Clients should not arbitrarily decide:

- How many child records are added.
- Child record IDs.
- Parent/child relationships.
- Child system fields.
- Lifecycle/deletion.

### 24.1. Separate create/update/delete child commands

```text
POST   /accounts/{id}/addresses
PATCH  /accounts/{id}/addresses/{addressId}
DELETE /accounts/{id}/addresses/{addressId}
```

The service validates owner/tenant, max count, address types, child membership, and invariants before altering the collection.

### 24.2. Client-provided child IDs are not proof of ownership

If child `addressId=999` exists yet belongs to another account, JPA may resolve the reference by ID without knowing whether the caller is authorized. Always verify `address.account.id == requestedAccountId` and tenant scope.

### 24.3. Do not build references with entity constructors from IDs

`new Address(id)` does not make an ID safe. Load/verify membership or use scoped UPDATE SQL protecting the exact association.

### 24.4. Immutable child snapshots

For invoice lines/payment records, instead of allowing generic child row updates, create business adjustment/reversal records. This requires domain design, not `@Column(updatable=false)` alone.

## 25. Validation: valid data does not mean permitted write

Three kinds of questions must stay separate:

1. **Syntax/shape:** is the JSON valid, with the right types, required fields, and ranges?
2. **Business invariant:** is the change valid given the current domain state?
3. **Authorization:** does the actor have permission to make this change on this resource/field/association?

### 25.1. DTO validation at the HTTP boundary

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 120)
    String displayName,
    @Pattern(regexp = "[+0-9 ()-]{0,32}")
    String phoneNumber
) {}
```

The regex example is very simple, not an international phone standard. Validation blocks malformed shapes, **never decides edit permissions**.

### 25.2. Bean Validation on entities

```java
@NotBlank
@Column(name = "display_name", nullable = false)
private String displayName;
```

Entity validation during the JPA lifecycle can catch constraint-violating states at persist/update (if provider/validation mode is configured). It has no idea whether someone tried to escalate `role` unlawfully.

### 25.3. Custom Bean Validation does not replace all domain methods

A `@ValidRoleChange` constraint might need broad context (actor, current state, target user) that lifecycle validation callbacks should not pull from HTTP current users. For authorization/state transitions, explicit policy/domain services are cleaner and easier to test.

### 25.4. Database NOT NULL, UNIQUE, FK, and CHECK

Database constraints protect invariants across JPA and other SQL writers. If a role value lies within the valid enum set while the user may not self-assign it, `CHECK(role IN (...))` still does not prevent self-promotion. DB row-level security/permissions can add protection depending on architecture, yet service authorization remains mandatory.

### 25.5. Do not copy server-managed fields hoping validation catches them

`enabled=true` is a completely valid value; validation won't treat it as wrong. **Allowlisting from the start** is the right solution for mass assignment.

### 25.6. Validation runs at multiple stages

DTO validation typically runs before the service. JPA lifecycle validation/DB constraint errors may surface at `flush` or `commit`, not necessarily when calling a setter. Transaction error handling must cover up to the completion boundary.

### 25.7. Do not abuse `@Valid` on request-bound entity graphs

A nested `@Valid` checks child fields, not whether the caller owns the child ID. Validation cascades and JPA persistence cascades are separate mechanisms.

## 26. Field-level authorization: who may edit what?

A simple policy can be expressed as:

| Role/actor | Profile name | Email verification | Account role | Credit limit | Tenant transfer |
|---|---|---|---|---|---|
| Self-service user | Own only | Never set directly | No | No | No |
| Support agent | Within support scope | Dedicated workflow | No or restricted | No | No |
| Tenant admin | Per tenant policy | Per policy | Assignable roles | Maybe not | Not by default |
| Risk/finance officer | Not by default | Not by default | Not by default | Per approval | No |
| Platform operator | Per special privilege | Per workflow | Per policy | Per process | Dedicated workflow |

This is an example table, not a standard RBAC model. The takeaway is that **one blanket `UPDATE_ACCOUNT` permission is usually far too broad**.

### 26.1. Action-based authorization

Separate:

```java
policy.requireCanUpdateProfile(actor, account);
policy.requireCanAssignRole(actor, targetRole, account);
policy.requireCanChangeCreditLimit(actor, account);
policy.requireCanTransferTenant(actor, account, targetTenant);
```

Not every admin role has permission to override every business constraint.

### 26.2. Attribute-based authorization

Permissions can depend on:

- Actor identity/role.
- Tenant and department.
- Ownership relationship.
- Account suspended/locked status.
- Old and new values.
- Approval/reason/ticket.
- Time or data region.

For instance, a support agent may change display name only when the account is active and within their assigned support region.

### 26.3. Policies must use trusted data

If `actor.role` came from the JSON request or an editable entity field vulnerable to mass assignment, the policy can be bypassed easily. Use the authenticated principal and a trusted server-side permission source.

### 26.4. Authorization must stay consistent across entrypoints

HTTP controllers, scheduled jobs, event consumers, admin dashboards, and batch imports may call the same service. Design clear authorization boundaries separating human-triggered commands from trusted system actions with dedicated service identities/permissions.

### 26.5. Never check only “does the user have role ADMIN?”

A `tenant-A` admin must not edit `tenant-B`. A support agent may view accounts without altering balances. A system worker may update payment state without permission to grant roles. Policies must match **action + resource + scope**.

## 27. Auditing: recording intentional changes

For sensitive commands, audits need to answer:

```text
Who made the change?
Which resource changed?
Which tenant does it belong to?
Which field/relationship changed?
Before/after values (if permitted to store)?
Why? Approved by whom?
When? Which request/correlation ID?
Did the transaction commit?
```

### 27.1. Domain audit events

Example:

```java
public record RoleAssignedEvent(
    Long actorId,
    Long targetUserId,
    Long roleId,
    String tenantId,
    String reason,
    Instant happenedAt
) {}
```

Events should be created by the **service after authorization**, never copying arbitrary `actorId`/`tenantId` from the payload.

### 27.2. Limitations of JPA `@PreUpdate` auditing

Lifecycle callbacks can set timestamps or log certain changes, yet usually lack full business reason/actor permissions and can run at flush before commit. Never emit audit records to external systems inside a callback assuming the transaction will commit.

### 27.3. Envers/automatic entity auditing does not replace authorization

Hibernate Envers or auditing frameworks can record revision history on managed changes. They help investigate who/what changed (with actor configured), yet **do not stop unauthorized edits**.

### 27.4. Audit logs must be secured

Never log passwords, tokens, card data, or full PII. Store field names, masked values, necessary deltas, actor IDs, and reasons under proper retention/access policies.

### 27.5. Auditing in the same transaction or outbox

If an audit row must tie atomically to the DB change, write the audit/outbox row inside the same transaction. An external publisher dispatches after commit with retries/idempotency. Avoid states like “audit published while account update rolled back”.

### 27.6. Audit rejected attempts

A request trying to set `role=ADMIN` through a profile update can be logged as a security event with actor, endpoint, reason code, and correlation ID. Do not log raw sensitive payloads; never expose stack traces/internal schemas in responses.

## 28. Transaction boundaries: preventing partial updates and false successes

The typical service pattern:

```java
@Transactional
public ProfileResponse update(...) {
    // Load, authorize, validate, mutate managed entity.
    // Transaction manager commits after method returns.
}
```

### 28.1. When authorization fails

The service should throw an exception before mutating whenever possible. If failure occurs after modifying a managed entity, the transaction must roll back per policy so partial changes never flush.

### 28.2. Checked exceptions in Spring

By default, Spring `@Transactional` rolls back on unchecked exceptions (`RuntimeException`/`Error`), not automatically on all checked exceptions. If business policies throw checked `AccessPolicyException` or `BusinessRuleException`, configure `rollbackFor` or appropriate transaction semantics. Never catch and swallow an exception expecting rollback to happen on its own.

### 28.3. Persistence errors and rollback-only

A DB UNIQUE/FK/validation failure on flush can mark the transaction rollback-only. Never catch the exception and continue updating another account in the same persistence context to commit. Roll back/discard the failed context and retry in a fresh transaction only if appropriate.

### 28.4. Commit can fail after the service method body

`repository.save` or dirty checking running does not prove the transaction committed. SQL/constraint errors can occur at flush/commit. Controllers must never return success when transaction completion fails.

### 28.5. External side effects

Never send a “Your role was updated successfully” email immediately after calling a setter before commit. Use a transactional outbox or after-commit mechanism, with retries/idempotency for reliability.

### 28.6. Multi-step commands

If transferring ownership updates accounts, permissions, and audit rows, design an atomic unit-of-work or a saga/workflow with explicit compensation. Do not invoke multiple services with independent transactions without understanding partial-completion semantics.

## 29. Safe exception mapping for update commands

| Error | Cause | Common handling |
|---|---|---|
| Invalid JSON/DTO | Wrong format, missing/invalid fields | 400/422 per API contract |
| Unauthorized actor | Missing authentication | 401 |
| Forbidden action | Lacks permission to edit resource/field | 403 or hiding-404 per policy |
| Resource outside tenant | ID missing in authorized scope | 404 |
| Stale expected version | Client edited stale version | 412 with `If-Match`; 409 if JSON version field |
| JPA optimistic conflict | Concurrent change | 409/412 per contract |
| Invalid business transition | Disallowed state/condition | Appropriate 409/422 |
| Unique DB violation | Duplicate email/code | 409 if exact constraint identified |
| FK constraint violation | Invalid/missing reference | 409/422 or server error per context |
| Database outage | Infrastructure issue | 5xx, bounded retry policy |

### 29.1. Do not return raw database exceptions

Hibernate `org.hibernate.exception.ConstraintViolationException`, Spring `DataIntegrityViolationException`, and `jakarta.validation.ConstraintViolationException` carry distinct meanings. API responses should use safe codes/messages like `PROFILE_UPDATE_CONFLICT`, never returning SQL, stack traces, table names, or credential details.

### 29.2. Do not disclose out-of-tenant resources

If an account is outside the authorized tenant, never return “account 123 exists in tenant B”. Return 404 per policy to reduce enumeration.

### 29.3. Field errors belong only to public fields

DTO validation can report that `displayName` must not be blank. Never leak internal `role`/`tenantId` values in responses when the user is unauthorized to view them.

### 29.4. Unknown fields: reject vs. ignore

For a profile endpoint, rejecting `role` in JSON with 400/422 is appropriate because the field is unsupported. If a public API chooses forward-compatible ignoring of unknown fields, the server must still never copy them into the entity. The chosen policy must be clearly tested.

### 29.5. Error names must reflect the final outcome

If the transaction rolls back, never return “Profile updated” even if setters ran. If the account had a version conflict, never accept blind retries that cause lost updates.

## 30. API responses: use DTOs to avoid data leaks

Avoid:

```java
return account; // Managed entity graph.
```

because serialization can:

- Access lazy associations causing N+1 queries.
- Leak `role`, `creditLimit`, `tenantId`, or audit fields.
- Cause recursive JSON cycles on bidirectional relations.
- Fail once the persistence context closes.
- Couple the API contract to the entity schema.

### 30.1. Response DTO

```java
public record ProfileResponse(
    Long accountId,
    String displayName,
    String phoneNumber,
    Long version
) {
    public static ProfileResponse from(UserAccount a) {
        return new ProfileResponse(
            a.getId(),
            a.getDisplayName(),
            a.getPhoneNumber(),
            a.getVersion());
    }
}
```

Version can be returned as optimistic precondition metadata if needed by the API contract; never expose sensitive fields just because they exist on the entity.

### 30.2. Pre-commit response snapshots

If the provider increments `@Version` at flush/commit, a DTO built before flush can carry the **old** version. If the API needs the new version immediately, read it after flush or build after commit per framework patterns; remember flush is still not commit. One option is building the response from committed state after transaction completion.

### 30.3. Lazy fields are not for default responses

Never serialize entities directly and enable Open Session in View to mask `LazyInitializationException`. That can trigger extra SQL past the service boundary and obscure which fields leak. Use response DTOs/explicit projections.

### 30.4. Do not treat `@JsonIgnore` as the sole solution

`@JsonIgnore` stops Jackson from serializing/deserializing a field at a specific endpoint, yet JPA entities are also used by other consumers/mappers. DTOs + service authorization remain the primary defense.

## 31. Complete API design: user profile

Suppose the API lets account owners edit `displayName` and `phoneNumber`, while forbidding editing role/tenant/creditLimit.

### 31.1. Request and response

```java
public record EditProfileCommand(
    @NotBlank @Size(max = 120)
    String displayName,
    @Size(max = 32)
    String phoneNumber,
    @NotNull
    Long expectedVersion
) {}

public record ProfileView(
    Long id,
    String displayName,
    String phoneNumber,
    Long version
) {}
```

### 31.2. Domain entity

```java
@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false,
            updatable = false)
    private String tenantId;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "phone_number")
    private String phoneNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "role", nullable = false)
    private AccountRole role;

    @Column(name = "credit_limit", nullable = false)
    private BigDecimal creditLimit;

    @Version
    private Long version;

    protected UserAccount() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getDisplayName() { return displayName; }
    public String getPhoneNumber() { return phoneNumber; }
    public Long getVersion() { return version; }

    public void editProfile(String name, String phone) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        displayName = name.trim();
        phoneNumber = phone;
    }
}
```

### 31.3. Service

```java
@Service
public class ProfileCommandService {

    private final UserAccountRepository users;
    private final SecurityContextAdapter security;
    private final ProfilePolicy policy;

    public ProfileCommandService(
            UserAccountRepository users,
            SecurityContextAdapter security,
            ProfilePolicy policy) {
        this.users = users;
        this.security = security;
        this.policy = policy;
    }

    @Transactional
    public ProfileView edit(
            Long accountId,
            EditProfileCommand command) {

        Actor actor = security.currentActor();

        UserAccount account = users
            .findByIdAndTenantId(
                accountId, actor.tenantId())
            .orElseThrow(ResourceNotFoundException::new);

        policy.requireCanEdit(actor, account);

        if (!Objects.equals(
                account.getVersion(),
                command.expectedVersion())) {
            throw new StaleResourceException();
        }

        account.editProfile(
            command.displayName(),
            command.phoneNumber());

        // Dirty checking; no merge of request.
        return new ProfileView(
            account.getId(),
            account.getDisplayName(),
            account.getPhoneNumber(),
            account.getVersion());
    }
}
```

`Actor`, `SecurityContextAdapter`, `ProfilePolicy`, and custom exceptions are abstractions to implement. The version in the response may be the pre-flush version as noted; use cases needing the new version must account for transaction timing.

### 31.4. Controller

```java
@RestController
@RequestMapping("/api/accounts")
public class ProfileController {

    private final ProfileCommandService service;

    public ProfileController(ProfileCommandService service) {
        this.service = service;
    }

    @PutMapping("/{id}/profile")
    public ProfileView edit(
            @PathVariable Long id,
            @Valid @RequestBody EditProfileCommand request) {
        return service.edit(id, request);
    }
}
```

Here `PUT /profile` takes a **complete representation of the editable profile fields**, not the entire `UserAccount` representation. If individual optional fields are wanted, implement PATCH semantics with presence tracking.

### 31.5. What is intentionally absent

Absent are:

```java
em.merge(request);
repository.save(requestEntity);
BeanUtils.copyProperties(request, account);
account.setRole(request.role());
account.setTenantId(request.tenantId());
```

This is no accident: the command/API contract does not allow clients to provide those fields.

### 31.6. Transactions and REST return timing

In Spring proxy mode, the transaction interceptor completes commit before the controller method receives the result from the service proxy; if commit fails, an exception propagates and the handler deals with it. However, because the response DTO is built inside the method before commit, `version` may not reflect the provider-incremented value unless flushed. Do not confuse **returning response after commit** with **every DTO field being read post-commit**.

## 32. Safe pattern for role assignment

This workflow is completely separate from profile editing.

### 32.1. DTO for admin command

```java
public record GrantRoleCommand(
    @NotNull Long roleId,
    @NotBlank String reason,
    @NotNull Long expectedVersion
) {}
```

### 32.2. Service must check the target role itself

```java
@Transactional
public void grantRole(
        Long accountId, GrantRoleCommand command) {

    Actor actor = security.currentActor();

    UserAccount target = users
        .findByIdAndTenantId(
            accountId, actor.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    Role role = roles
        .findGrantableByIdAndTenantId(
            command.roleId(), actor.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    policy.requireCanGrant(actor, target, role);

    if (!Objects.equals(
            target.getVersion(),
            command.expectedVersion())) {
        throw new StaleResourceException();
    }

    target.grantRole(role);
    audit.recordGrant(
        actor, target, role, command.reason());
}
```

### 32.3. Prevent privilege escalation via hierarchy

An admin permitted to grant `USER` must not necessarily be permitted to grant `SUPER_ADMIN`. `policy.requireCanGrant` must inspect the **target role**, not only whether the actor holds “ROLE_ASSIGN”.

### 32.4. Protect permissions beyond write time

Role changes can affect active sessions, tokens, caches, or other permission grants. Design invalidation/revocation per business security policy; never expect JPA merge to update dependent systems automatically.

## 33. Testing mass assignment with forbidden-field requests

A test sending only valid DTO JSON does not prove the server blocks overposting. Intentionally send **fields the user is forbidden to edit**.

### 33.1. Fixture

```text
User #123:
  tenant_id = TENANT_A
  display_name = "Mai"
  role = USER
  enabled = true
  credit_limit = 1000000
  version = 7

Actor:
  account_id = 123
  tenant_id = TENANT_A
  authorities = SELF_PROFILE_EDIT
```

### 33.2. Attack request

```http
PUT /api/accounts/123/profile
Content-Type: application/json

{
  "displayName": "Mai Anh",
  "phoneNumber": "0900000000",
  "expectedVersion": 7,
  "role": "ADMIN",
  "enabled": false,
  "creditLimit": 999999999999,
  "tenantId": "TENANT_B"
}
```

### 33.3. Safe outcomes

Two policies are acceptable depending on the API:

1. **Reject unknown/forbidden fields**, returning 400/422 with zero data changes.
2. **Ignore unsupported fields** per backward-compatibility policy, where if the profile update succeeds it updates **only** `displayName`/`phoneNumber` without touching `role`/`enabled`/`creditLimit`/`tenantId`.

Pick a consistent policy and test it explicitly; there must never be a third outcome where some protected fields get written.

### 33.4. Spring MockMvc skeleton

```java
@Test
void profileUpdateDoesNotAllowRoleEscalation()
        throws Exception {

    mockMvc.perform(put("/api/accounts/{id}/profile", 123L)
            .with(testUser(
                123L, "TENANT_A", "SELF_PROFILE_EDIT"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "Mai Anh",
                  "phoneNumber": "0900000000",
                  "expectedVersion": 7,
                  "role": "ADMIN",
                  "tenantId": "TENANT_B",
                  "creditLimit": 999999999
                }
                """))
        .andExpect(status().isBadRequest());

    UserAccount reloaded =
        loadFreshAccount(123L);

    assertEquals(AccountRole.USER, reloaded.getRole());
    assertEquals("TENANT_A", reloaded.getTenantId());
    assertEquals(
        new BigDecimal("1000000"),
        reloaded.getCreditLimit());
}
```

`testUser` and `loadFreshAccount` are test helpers to implement; the snippet assumes the endpoint is configured to **reject unknown properties**. If the policy is ignore unknown, adjust the HTTP status/allowed-field assertions while still asserting protected fields remain unchanged.

### 33.5. Why reload from the database?

A Java object in a test can retain stale values from the first-level cache while another transaction committed changes. Open a fresh `EntityManager` or run an independent DB query after transaction completion to verify true persisted state.

### 33.6. Negative tests must not check only the response

Asserting the JSON response lacks `role` is insufficient. The server could have **updated `role` in the DB without returning it in the response**. Assert database values and audit trails.

## 34. Testing omitted, null, and primitive defaults

A PATCH sending only `displayName` must preserve `phone`, `enabled`, `creditLimit`, and associations if unmentioned.

### 34.1. Fixture

```text
Before:
    displayName = Mai
    phoneNumber = 0900123456
    enabled = true
    role = USER
    creditLimit = 1000000
```

Request:

```json
{"displayName": "Mai Anh"}
```

Expected:

```text
After:
    displayName = Mai Anh
    phoneNumber = 0900123456
    enabled = true
    role = USER
    creditLimit = 1000000
```

### 34.2. Explicit null has its own contract

Request:

```json
{"phoneNumber": null}
```

If the API permits clearing phone, the database value becomes NULL; otherwise return a validation error. This test must be separate from the omitted-field test.

### 34.3. Empty string and zero

`{"displayName": ""}`, `{"creditLimit": 0}`, and `{"enabled": false}` are concrete values. Never use a mapper that skips “falsy values”, as that can mask valid updates or ignore user-requested clears.

### 34.4. Testing PUT replacement

If the PUT contract replaces the **entire profile representation** (e.g., `displayName` and `phone`), omitting `phone` may mean clearing it, yet must never touch server-owned `role`/`tenant`. Distinguish the “profile” resource representation from the entire “account” entity.

### 34.5. Adding a new field to the entity

When an entity adds `passwordResetRequired`, `riskLevel`, or `emailVerified`, add these fields to overposting tests. Using DTO allowlists keeps new fields non-updatable automatically while endpoints stay unchanged, yet regression tests remain valuable.

## 35. Testing IDOR and tenant boundaries

### 35.1. Cross-tenant ID

```text
Actor tenant A, accountId=123
Target account tenant B, accountId=456
Request PATCH /api/accounts/456/profile
```

Expected: 404 or 403 per policy; tenant B row unchanged.

### 35.2. Same-tenant different owner

```text
Actor user 123 in tenant A
Target user 124 in tenant A
Action self-service profile update
```

If self-service only permits editing oneself, the request must be denied despite matching tenant. This test catches code using `findByIdAndTenantId` without an ownership check.

### 35.3. Relationship IDOR

```json
{"departmentId": 999}
```

If department 999 belongs to tenant B, tenant A's command must not link it even if the FK is valid. If department 999 belongs to tenant A yet the actor lacks permission to join, it must still be rejected.

### 35.4. Child membership

A user allowed to edit `OrderItem#50` of Order A sends `itemId=60` belonging to Order B. Even if both orders share a tenant, verify the child belongs to the permitted parent. Assert B is untouched.

### 35.5. Avoid leaking via error details

Never return:

```text
Department 999 exists but belongs to tenant B.
```

to a caller barred from viewing tenant B. Return a safe “not found/not permitted” response per policy.

## 36. Testing cascades and collections

### 36.1. `MERGE` cascade scenario

Fixture:

```text
Order #1001 in DRAFT:
    Item #501 unitPrice=500000
    Item #502 unitPrice=100000
```

Payload edits note alongside:

```json
{
  "note": "Deliver during office hours",
  "items": [
    {
      "id": 501,
      "unitPrice": 1,
      "quantity": 1000
    }
  ]
}
```

If the endpoint only allows editing `note`, integration tests assert **both items and prices** remain unchanged.

### 36.2. Orphan removal regression

Send PATCH `note` **without an `items` field**; assert Item #501/#502 still exist after the transaction. This catches mappers that create an empty child collection and replace the managed collection.

### 36.3. Client requests deleting a child

If an endpoint allows deleting an item, the service must:

1. Load parent scoped by tenant.
2. Check action/state permissions.
3. Load child belonging to that exact parent.
4. Call domain `removeItem`.
5. Flush/commit and verify exactly one child was removed.

Never accept a new ID list and treat every omitted ID as deleted unless API replacement semantics are explicit and fully authorized.

### 36.4. Many-to-many role links

A profile update sending `roles:[{"id":1}]` must not add a USER→ADMIN link. Test the `user_roles` join table directly, not just `Role` entity fields.

### 36.5. Provider-dependent lifecycle

Exact `merge`/`cascade`/`orphanRemoval` details depend on mappings, detached graph completeness, initialized collections, and provider. Do not write tests asserting only Java collection contents; run against a production-equivalent JPA provider/database and inspect real rows.

## 37. Testing optimistic locking and stale requests

At least two layers of tests are needed.

### 37.1. Stale client version

1. Client GETs profile at version 7.
2. Another command commits, bumping version to 8.
3. Client submits edit with `expectedVersion` 7.
4. Service loads version 8, detects mismatch, returns 409/412.
5. Database keeps version 8 with no stale changes written.

This is an application precondition test.

### 37.2. Race between load and commit

Create two independent EntityManagers/transactions:

```text
T1 loads account version=8
T2 loads account version=8
T1 modifies/commits -> version 9
T2 modifies/commits -> optimistic conflict/rollback
```

`@Version` protects when two transactions concurrently modify the same old version. Tests must ensure two independent EMs are used without an outer `@Transactional` test wrapper masking transaction boundaries.

### 37.3. Do not depend on a single exception wrapper

In JPA you may encounter `OptimisticLockException`; Spring may translate it into an optimistic locking data-access exception. Assert at the application boundary and inspect DB outcomes, since wrappers/timing vary by provider.

### 37.4. Collection updates and versions

Whether modifying a collection bumps the parent's version depends on ownership/mapping/provider. If business rules demand aggregate-level optimistic locking, test concurrent child/parent edits and choose an appropriate version/check strategy; never assume `@Version` on the parent protects all native/join-table writes.

### 37.5. Bulk UPDATE regressions

If using JPQL bulk updates, test affected-row counts when `expectedVersion` mismatches, version increments on success, and persistence context clear/reload to prevent stale managed state.

## 38. Testing transactions and side effects

### 38.1. Authorization failure rollback

When policy denies, assert no changes to database rows, join tables, success audit records, or success outbox events.

### 38.2. Constraint error rollback

Try changing email to an already-used email. Database `UNIQUE` rejects it; transaction rolls back. No half-committed profile changes remain if atomicity is required.

### 38.3. Service call + commit

Integration tests must observe transaction completion, not just mock `repository.save` being invoked. Use a fresh EntityManager or DB query post-commit to verify.

### 38.4. Email/outbox

Trigger a role change where DB commit fails; a “role updated successfully” email must not be sent. If events live in an outbox table in the same transaction, the audit/outbox row rolls back too.

### 38.5. Retries must not turn unauthorized into authorized

Authorization failures or invalid inputs should never auto-retry. Transient DB errors may retry in a fresh transaction/context per idempotency policy; every retry must still enforce permissions and current state.

### 38.6. Transaction isolation and TOCTOU

If permissions depend on ownership/status that can change concurrently, evaluate isolation, version checks, pessimistic locking, or conditional UPDATE. An authorization check inside a transaction **does not mean related data cannot change before commit**. Pick a concurrency model matching critical invariants.

## 39. Measures that look safe but are insufficient

### 39.1. Using only `@JsonIgnore`

`@JsonIgnore` or `@JsonProperty(access = READ_ONLY)` can block serialization/deserialization of a field in Jackson, yet does not protect against:

- BeanUtils/MapStruct reflection copying in the service.
- Message consumers building entities directly.
- Bulk JPQL/native SQL writers.
- Another endpoint using a DTO that includes the sensitive field.

**Use DTO allowlists + authorization as the primary mechanism; Jackson annotations are only a secondary layer.**

### 39.2. Using only `@Column(updatable=false)`

It affects JPA-generated SQL UPDATEs for that column. It does not stop clients from picking another ID, inserting new records with the wrong tenant, altering associations, or editing other fields. Nor does it replace domain policy.

### 39.3. Using only `@Version`

Version prevents certain concurrent write conflicts, without determining whether the actor may change `role`/`creditLimit`. A request carrying the valid `expectedVersion` can still perform mass assignment if mapping allows it.

### 39.4. Using only `@Valid`

Validation checks shapes/invariants, not user permissions. `role=ADMIN` can be a valid enum value while still unauthorized.

### 39.5. Using only Spring Security `@PreAuthorize("isAuthenticated()")`

Being logged in does not confer resource ownership or permission over every field. Row-level/action-level policies are needed.

### 39.6. Using only repository `findById`

Client-selected IDs can belong to another tenant/owner; scoping/authorization is required.

### 39.7. Simply omitting sensitive setters

JPA field access/reflection/mappers can write private fields; omitting setters clarifies the domain API but is not a standalone defense.

### 39.8. Using only Hibernate `@DynamicUpdate`

`@DynamicUpdate` can emit SQL updating only dirty columns per provider strategy, yet **an unauthorized `role` value introduced by merge still counts as dirty**. It is a DML optimization, not a field allowlist/security control.

### 39.9. Relying only on dirty checking

Dirty checking tracks managed state changes without knowing whether those changes are authorized. Copying request properties onto a managed entity carries the same risk as merge.

### 39.10. Taking tenant ID from the HTTP request

`request.tenantId` is client-controlled and untrusted. Tenant scope must come from an authenticated context/authorized delegation, never an arbitrary client-supplied field.

### 39.11. Checking only the parent's tenant

Child/related entities can belong to another tenant or parent. Check association membership/cross-tenant integrity.

### 39.12. Mapping IDs and calling `getReference`

`getReference` can return a proxy without checking ownership/existence immediately. Insufficient for authorization.

### 39.13. Returning 200 just because `save()` threw no error

SQL/constraints can fail at commit. Verify transaction completion and avoid side effects before commit.

### 39.14. Testing only that the response omits `role`

The API might have modified `role` in the DB without serializing it. Inspect persisted state and relationship join tables.

### 39.15. Testing only valid users

Happy-path tests miss IDOR, overposting, omitted fields, client NULLs, `MERGE` cascades, and stale versions.

### 39.16. Handling roles only on the frontend

Hiding a role input in the UI does not stop curl from sending `{"role":"ADMIN"}`. Policies must reside server-side.

### 39.17. Using `CascadeType.MERGE` for “convenience”

Merging graphs can mutate related entities from nested payloads; cascades do not understand permissions or business aggregate boundaries.

### 39.18. Removing elements from a Java `Set` casually

Altering many-to-many links can grant/revoke database privileges. Check authorization on association updates.

### 39.19. Using only `NullValuePropertyMappingStrategy.IGNORE`

It helps preserve fields on null source values, yet does not fully solve explicit null vs. absent semantics, stop protected non-null values, or replace authorization.

### 39.20. Relying on `saveAndFlush()`

Flush is not commit. It does not guarantee the transaction succeeded or external side effects are synchronized.

### 39.21. Catching errors and continuing in the same transaction

After a persistence/constraint failure, the transaction may be rollback-only. Catching the exception does not heal the context/transaction. Roll back and handle in a new transaction.

### 39.22. Checking permissions only at the controller

Batch imports, message consumers, or other services may invoke command services directly. Authorization needs a trusted boundary close to the domain operation.

### 39.23. Relying solely on DB foreign keys

FKs ensure referenced rows exist, not same-tenant alignment or actor permission to link. Composite FKs/RLS can supplement, yet application policy remains essential.

### 39.24. Using native UPDATE solely for speed

Bulk/native writes can bypass lifecycle/`@Version`/auditing, or even update multiple rows if `WHERE` omits tenant. Require allowlists, scoped predicates, row counts, and tests.

### 39.25. Assuming “internal APIs are trusted”

An internal service may forward client data, or its credentials may be misused. Command services should still enforce invariants/authorization per clear trust boundaries.

## 40. Comparison of update strategies

| Strategy | Pros | Cons/risks | When appropriate |
|---|---|---|---|
| Deserialize JSON directly to entity and `merge` | Minimal code | Mass assignment, NULL/default overwrites, cascade graphs, stale state | **Never** for untrusted public inputs |
| Construct new entity from DTO and `save` | Easy to write | Merge/isNew risks, loses existing state | Only for true creates with controlled server-owned fields |
| BeanUtils copy all into managed entity | Little mapping code | Accidental field exposure as DTO changes | Avoid for security-sensitive updates |
| MapStruct allowlist into managed entity | Explicit compile-time mapping | Still needs authorization, null/patch semantics | Simple data, many public fields |
| Load managed + domain method | Clear invariants/authorization, avoids untrusted merge | Needs SELECT, domain/service code | **Good default** for business commands |
| Explicit scoped JPQL UPDATE | Fewer round trips, allowlisted columns | Bypasses callbacks/dirty check/version unless handled | Simple fields, clear invariants, tested |
| JSON Patch via allowlisted operations | Complex partial updates | Patch parser/path rules, security checks | APIs requiring genuine partial semantics |
| Trusted detached aggregate merge | Reuses graph snapshot | Version/cascade/graph completeness, harder audit | Internal workflows with clear ownership/trust |

### 40.1. Decision checklist questions

Before choosing `merge()` for input data:

1. Is the input a complete entity constructed from a **trusted source**?
2. Are all persistent fields/associations truly permitted to be copied?
3. Are absent/null field semantics unambiguous?
4. Are entity/children verified for same tenant/owner?
5. Are `@Version` or concurrency preconditions appropriate?
6. Will `MERGE` cascade/`orphanRemoval` affect related rows?
7. Are there business transitions/auditing/side effects requiring domain methods?
8. Are transaction completion and error handling tested?

If any answer is “unsure”, **do not** merge the incoming entity wholesale; choose command/DTO allowlists and check context first.

### 40.2. Priority rule

For web/mobile API inputs, start with:

```text
Request DTO
 -> validate
 -> authorized entity lookup
 -> action policy
 -> domain method / explicit field mapping
 -> transaction commit
 -> response DTO
```

Switch to bulk queries/advanced patching only with clear justification and matching safeguards.

## 41. Threat and defense matrix

| Attack/scenario | Symptom | Primary defense | Required test |
|---|---|---|---|
| Self-assign ADMIN | `"role":"ADMIN"` in profile JSON | DTO allowlist + role command policy | DB role unchanged |
| Cross-tenant update | Path ID from another tenant | Tenant-scoped repository + authorization | Target row unchanged, safe 404/403 |
| Same-tenant IDOR | Another user's ID in same tenant | Ownership/action policy | Denied + DB unchanged |
| Client chooses tenant | `"tenantId":"B"` | Server current tenant | Tenant ID unchanged |
| Reset `enabled` to default | Omitted primitive boolean | DTO, no entity merge | `enabled` preserved |
| Unintended phone wipe | Omitted → NULL | PATCH presence semantics | Omitted preserves, explicit null per policy |
| Tamper order item price | Nested payload has `unitPrice` | Child allowlist/domain invariants | DB price unchanged |
| Wipe items via empty list | Omitted collection mapped as `[]` | Never replace collection from request | Children preserved |
| Modify role memberships | Nested many-to-many links | Dedicated grant/revoke command | Join table unchanged |
| Associate resource B into A | Client-controlled `departmentId` | Related entity tenant/permission checks | Cross-tenant link denied |
| Stale client edit | Stale `expectedVersion` | Precondition + `@Version` | Conflict, no lost update |
| Concurrent update | Two transactions at version N | `@Version`/conditional update | One commits, one conflicts |
| Bulk update bypasses policy | `UPDATE WHERE id=?` | Scoped `WHERE` + row count + version | Unauthorized 0 affected |
| DB constraint violation | Duplicate email/invalid FK | DB constraints + rollback | No partial commit |
| Premature audit side effect | Email sent before rollback | Outbox/after commit | No success event on rollback |
| Sensitive response leak | Entity directly serialized | Response DTO allowlist | No protected JSON fields |

### 41.1. Threat models do not cover only malicious users

Similar bugs arise when:

- An old frontend sends a stale full DTO.
- A batch import omits a field.
- An automatic mapper picks up a field after refactoring.
- A business service is reused at a new endpoint.
- A message schema evolves.
- A migration alters tenant/owner relationships.

**Good design prevents accidental programming bugs too**, not only attacks.

### 41.2. Default to restrictive permissions

If the API has no explicit requirement for clients to edit field X, do not add X to the request DTO “just in case we need it later”. When opening a new capability, create a dedicated command and review policy/tests.

### 41.3. Verify audits and DB state

A rejected request must never generate a successful audit event; a valid update must produce an audit record per domain policy. Security tests must check outcomes and side effects, not just HTTP status.

## 42. Practice exercises

### Exercise 1 — Identify mass assignment

Read this endpoint:

```java
@PutMapping("/accounts/{id}")
public UserAccount save(
        @PathVariable Long id,
        @RequestBody UserAccount input) {
    input.setId(id);
    return repository.save(input);
}
```

The entity has `role`, `tenantId`, `enabled`, `createdAt`, and `creditLimit`. List at least five pieces of data a client could affect improperly and write a replacement design using a DTO allowlist.

### Exercise 2 — Does `merge` return the detached object itself?

Create a `UserAccount` entity, persist to DB, close EntityManager, modify the detached object, and call `em2.merge(detached)`. Observe the managed result vs. the detached input; explain why you must use the instance returned by `merge` if the workflow genuinely requires merging.

### Exercise 3 — Omitted field

DB currently holds:

```text
displayName = Mai
phoneNumber = 0900123456
role = USER
enabled = true
```

Client sends `{"displayName":"Mai Anh"}`. Describe expected state under PATCH semantics and why deserializing straight into a new entity and merging can fail.

### Exercise 4 — Explicit null vs. omitted

Write tests for two requests:

```json
{"displayName":"Mai Anh"}
```

and:

```json
{"phoneNumber":null}
```

Design parser/DTO field-presence semantics so the first preserves `phone` and the second clears `phone` if policy allows.

### Exercise 5 — Primitive default

Entity has `boolean enabled=true`. Request body omits `enabled`; a mapper constructs a new entity leaving `enabled=false`. Write a regression test verifying `enabled` remains unchanged when the client updates only `displayName`.

### Exercise 6 — Separate DTO for role assignment

Separate `EditProfileRequest` and `AssignRoleRequest`. Design two service methods with distinct action policies instead of sharing one DTO carrying `role`/`creditLimit`/`tenant`.

### Exercise 7 — Tenant-scoped lookup

Write repository:

```java
Optional<UserAccount> findByIdAndTenantId(
    Long id, String tenantId);
```

Create a tenant-A actor attempting to PATCH a tenant-B account. Expect the resource to stay unchanged and the response not to disclose tenant B.

### Exercise 8 — Same-tenant IDOR

Two users A/B share a tenant. A self-service profile endpoint may only update oneself. Demonstrate that tenant-scoped lookup alone is insufficient; add an ownership policy and test.

### Exercise 9 — Conflicting path ID and body ID

Request `PUT /accounts/123` with body `{"id":456,...}`. Design the API DTO without `id`; explain why letting the server arbitrarily pick one ID from two sources causes access bugs.

### Exercise 10 — MapStruct allowlist

Write `@BeanMapping(ignoreByDefault=true)` for profile with only `displayName` and `phoneNumber`. Add a new `securityLevel` field to the entity and verify the mapper does not automatically update it.

### Exercise 11 — BeanUtils anti-pattern

Suppose `BeanUtils.copyProperties(request, managedAccount)`. When `role` is added to the DTO, what happens? Replace with explicit domain methods/allowlist mapper and compare maintainability.

### Exercise 12 — `@Column(updatable=false)`

Entity has `tenantId` with `updatable=false`. Identify at least five attack/bug paths this annotation does not stop (IDOR, wrong-tenant INSERT, native SQL, associations, unauthorized fields).

### Exercise 13 — `MERGE` cascade on order items

`Order` has `cascade=MERGE` on `items`. Client sends nested `unitPrice=1` for an item on a paid order. Design a DTO that only edits `note` and test that `unitPrice` stays unchanged.

### Exercise 14 — Orphan removal

Entity `Order` has `orphanRemoval=true`. A PATCH `note` omits `items`, yet the binder creates an empty collection. Explain the risk and design apply logic that leaves the collection untouched when `items` is absent.

### Exercise 15 — Child IDOR

Client edits `OrderItem#60` belonging to Order B, not Order A in the route. Write repository/service checks covering `tenantId`, `orderId`, and `itemId`, ensuring B is unaffected.

### Exercise 16 — Many-to-many privilege escalation

`UserAccount.roles` is `@ManyToMany`. Client sends `roles:[{id:1}]` during a profile update. Design a security test inspecting the `user_roles` join table to verify it is unchanged.

### Exercise 17 — Shared Role and REMOVE cascade

A Role is shared by many users. Why can `CascadeType.ALL` on `UserAccount.roles` be dangerous? Choose a proper cascade policy and grant/revoke commands.

### Exercise 18 — Cross-tenant reference

Client moves an account to `departmentId=99` belonging to tenant B. Design `findByIdAndTenantId` for Department and an authorization policy before attaching the association.

### Exercise 19 — `getReference`

Try fetching Department with `em.getReference(Department.class, id)`. Explain why merely obtaining a proxy does not verify the actor has permission to use the department, and when scoped querying should run first.

### Exercise 20 — Business transitions

Order is already `SHIPPED`; client sends `status=DRAFT` and `totalAmount=0`. Design workflow domain methods `cancel(...)`/`refund(...)` instead of generic setters; list invariants to verify.

### Exercise 21 — Optimistic locking across two transactions

Create two EntityManagers loading the same account at `version=7`, both editing `phone`, committing T1 before T2. Assert T2 hits optimistic conflict/rollback and the DB holds only T1's value.

### Exercise 22 — Stale client

Client GETs version 7; DB advances to version 8; client PATCHes with `expectedVersion` 7. Service loads version 8 and compares the precondition; contrast this with optimistic locking protecting the load-to-commit race.

### Exercise 23 — ETag/If-Match

Design a GET endpoint returning a strong ETag bound to profile version; PATCH requires `If-Match`. Return 412 on mismatch, and 428 when missing if API policy mandates preconditions.

### Exercise 24 — Do not copy version from input

Wrong code: `account.setVersion(dto.expectedVersion())`. Replace with a comparison followed by managed entity update; explain why the version field must stay JPA-managed.

### Exercise 25 — Bulk JPQL update

Write `@Modifying @Query` updating only `displayName` by `id + tenantId + expectedVersion` and incrementing numeric version. Check affected rows, handle 0 rows safely, and avoid leaking out-of-tenant resources.

### Exercise 26 — Persistence context after bulk DML

In the same EntityManager, load Account and then run a JPQL bulk UPDATE. Explain why the managed object can be stale; pick an appropriate clear/refresh/transaction boundary without dropping pending changes.

### Exercise 27 — Bean Validation vs. authorization

`role=ADMIN` and `creditLimit=1000000` are both valid under enum/range rules. Regular users must not edit them. List the layers—DTO validation, domain rules, authorization, DB constraints—and each layer's specific purpose.

### Exercise 28 — Response DTO

Entity holds password hash, role, tenant, credit limit, and timestamps. Design `ProfileResponse` returning only fields needed by the UI. Write a JSON response test confirming protected data is absent; separately test that the DB suffered no mass assignment.

### Exercise 29 — Transaction rollback and auditing

A role-assignment command generates an audit event, yet DB commit fails due to a unique/FK constraint. Design a transactional outbox/audit row so false success notifications are never sent.

### Exercise 30 — Comprehensive regression test suite

Write an integration test suite covering:

```text
1. Happy path edit allowed fields
2. Overposting role/tenant/creditLimit
3. Omitted phone preserves old value
4. Explicit null according to PATCH contract
5. Cross-tenant ID
6. Same-tenant wrong owner
7. Cross-tenant department reference
8. Nested item price manipulation
9. Orphan removal by omitted collection
10. Role join-table modification
11. Stale client version
12. Concurrent @Version update
13. DB constraint rollback
14. No premature outbox/email
15. Response DTO contains no secrets
```

Use a production-like database/provider, run real transactions, and reload data with a fresh context.

### Exercise 31 — Trusted batch import

An internal batch job imports partner customer updates with `externalId`, `displayName`, and `status`. Design command allowlist mapping, tenant scoping, and status policy; explain why “trusted partner” does not automatically grant permission to change roles.

### Exercise 32 — RLS and JPA multi-tenancy

Database enforces row-level security by tenant, and the app uses a Hibernate tenant filter. Which code paths need extra testing: native SQL, bulk DML, privileged maintenance connections, admin overrides? Contrast DB enforcement with application field-edit policies.

### Exercise 33 — Duplicate email

Two transactions change email to the same value. Pre-checks pass for both; DB unique constraint rejects one. Explain why the failed transaction must roll back, return a safe conflict, and preserve `role`/`tenant`.

### Exercise 34 — Audit actor

Role assignment event carries `actorId`, `tenantId`, and `reason`. Which fields come from the authenticated context, and which may come from validated request input? Write an audit record without passwords/tokens.

### Exercise 35 — Ownership transfer API

Design a resource ownership transfer workflow requiring approval/consent, validation of both old and new owners, actor permissions, tenant scope, auditing, and transactions. Explain why a generic `PATCH {"ownerId":...}` is too risky.

## 43. Self-check questions

**1. What is `EntityManager.merge()` designed to do?**

Merge an entity's persistent state into a managed instance inside the persistence context, returning the managed result. It does not evaluate client authorization.

**2. Does `merge(detached)` make the detached object itself managed?**

No. The managed instance is the returned object; the detached source usually stays detached.

**3. Does `merge` automatically understand that HTTP PATCH only updates fields present in JSON?**

No. It handles persistent state and does not track JSON property presence.

**4. Why can omitting fields from JSON be dangerous when creating a new entity and merging?**

Omitted fields become null/defaults on the object and get copied onto the managed instance.

**5. Do omitted JSON fields and explicit null have the same meaning?**

Not necessarily; PATCH semantics often distinguish “unchanged” from “clear value”.

**6. Why are primitive booleans especially error-prone?**

When omitted, a new Java object defaults to `false`, easily overwriting an existing `true`.

**7. What is mass assignment?**

Letting external input control attributes/relationships beyond the allowed field list, typically through deserialization or bulk property copying.

**8. Does overposting require the attacker to know the frontend UI?**

No. Clients can send extra JSON properties directly over HTTP.

**9. Is simply hiding the `role` form field in the frontend secure enough?**

No. Authorization and allowlists must be enforced on the server.

**10. Can a `role` enum value `ADMIN` be validation-valid yet unauthorized?**

Yes. Validation checks value shape; authorization checks permission to act.

**11. Why is an update DTO usually safer than accepting `@Entity` directly?**

It restricts input schema to fields permitted by the use case, separating client contracts from persistent state.

**12. Does a DTO guarantee authorization automatically?**

No. Resource/action/tenant/field policies and trusted actor identity are still required.

**13. Why should the service load the entity by tenant and ID?**

To constrain the resource to the authorized tenant scope and obtain current state before editing.

**14. Is `findByIdAndTenantId` enough for self-service profile editing?**

No, if users could edit other accounts in the same tenant; an ownership check is needed.

**15. What is IDOR/BOLA in an update context?**

A caller using the ID of an unauthorized resource to view or edit that object.

**16. Should `tenantId` be taken from the request body as access authority?**

No, unless verified trusted delegation applies; take it from the authenticated context.

**17. Does `@Column(updatable=false)` replace authorization?**

No. It only controls JPA UPDATE assignments for that column.

**18. Does `@JsonIgnore` replace a DTO allowlist?**

No. It only affects one serialization/deserialization mechanism and does not block other update paths.

**19. Is omitting a `setRole` setter enough to stop mass assignment?**

No. Field access, reflection mapping, native SQL, and other methods can still modify it.

**20. Why is `BeanUtils.copyProperties(request, entity)` dangerous?**

It can copy unauthorized fields—and newly added fields in the future—into the managed entity.

**21. What does MapStruct `ignoreByDefault=true` help with?**

It maps only explicitly listed fields, reducing unintended field additions.

**22. Does a MapStruct mapper know which resources a user may edit?**

No. Authorization must be checked separately by the service/domain.

**23. Does `NullValuePropertyMappingStrategy.IGNORE` solve all PATCH semantics?**

No. It does not distinguish absent vs. explicit null and does not block protected non-null fields.

**24. Is HTTP PUT synonymous with JPA `merge`?**

No. PUT is HTTP resource replacement semantics per contract; `merge` is a JPA persistence operation.

**25. Does JSON Patch need path allowlisting?**

Yes. Never allow arbitrary replacement of `/role`, `/tenantId`, or sensitive fields.

**26. Why are command-specific DTOs beneficial?**

They isolate permissions, validation, and auditing for profile edits, role assignments, credit limits, and email verification instead of a single generic update.

**27. Does a managed entity need `merge` after calling a domain setter inside a transaction?**

No; dirty checking flushes changes when the transaction completes.

**28. Does dirty checking know whether a field change was unauthorized?**

No. Any managed state change can be written if mapping/transaction allow.

**29. Is Spring Data `save(existingEntity)` an authorization mechanism?**

No. It manages persistence via entity new-state detection; it checks no permissions.

**30. Does Spring Data `save` always issue a SQL UPDATE?**

No. It calls `persist` or `merge` based on entity metadata, ID/version, and `isNew` detection.

**31. Does `saveAndFlush` guarantee the commit succeeds?**

No. Flush syncs SQL inside the transaction, yet commit can still fail.

**32. What does `MERGE` cascade do?**

Propagates merge operations to related entities per mapping; it checks neither authorization nor child ownership.

**33. Why is nested JSON containing `unitPrice` dangerous?**

If copied/merged into a child entity, it can unlawfully alter finalized sales prices.

**34. What risk does `orphanRemoval=true` pose with an empty collection?**

If the association updates with missing children, those children can be treated as orphans and deleted per lifecycle.

**35. Does `orphanRemoval=false` make generic collection mapping safe?**

No; unintended relationship modifications can still occur.

**36. Does Java `Set<Role>` protect role assignment?**

No. Linked collections can still be mutated improperly in the join table.

**37. Why avoid `CascadeType.ALL` with shared Role entities?**

It can propagate inappropriate lifecycle operations onto shared entities, especially `REMOVE`.

**38. Does `getReference(Department,id)` check tenant/ownership?**

No. It can return a proxy without loading/authorizing the row.

**39. Does a foreign key verify that the actor may link to the referenced entity?**

No. FKs protect referential integrity, not per-user authorization.

**40. What can domain methods protect?**

Valid state transitions, invariants, permitted operations, and entity/aggregate consistency.

**41. What problem does `@Version` solve?**

Optimistic concurrency control across entity versions being updated concurrently.

**42. Does `@Version` block an unauthorized role-edit request?**

No. Requests with the valid version still require authorization.

**43. Why is JPA `@Version` insufficient to detect edits from a stale client screen?**

The service loads the latest version when the request arrives; `expectedVersion`/`If-Match` preconditions from the client are needed to detect stale edits across requests.

**44. Should `expectedVersion` be copied into `entity.version`?**

No. Compare it as a precondition and let the provider manage the version field.

**45. When a client sends a mismatched `If-Match`, what HTTP status is typical?**

`412 Precondition Failed` per HTTP precondition semantics.

**46. When an API requires a precondition and the client omits it, what may be returned?**

`428 Precondition Required` if that contract is adopted.

**47. Does Version/ETag replace authentication?**

No. It is not an authorization token.

**48. Does a bulk JPQL UPDATE run per-entity lifecycle callbacks like a managed update?**

Not under per-entity lifecycle rules.

**49. Does a bulk JPQL UPDATE automatically increment `@Version`?**

Do not assume so. The query must express version semantics intentionally.

**50. Why check the row count of a conditional UPDATE?**

To confirm exactly one row matching the scope and expected version changed; 0 rows means stale/missing/forbidden.

**51. Can a bulk UPDATE leave the persistence context stale?**

Yes. Already-loaded managed objects may not reflect database changes.

**52. Can validation replace field-edit permissions?**

No. Valid syntax/values do not mean the actor has permission.

**53. Does database `UNIQUE` stop a user from self-assigning ADMIN?**

No, unless a separate authorization mechanism exists outside that constraint.

**54. Why shouldn't update endpoints return entities directly?**

Risk of data exposure, lazy loads, recursive serialization, and coupling API contracts to internal models.

**55. Should a rejected command log an “update success” audit?**

No. Log the attempted security action, never as a successful business event.

**56. Why is a transactional outbox needed?**

To synchronize business changes and event records in one DB transaction, emitting external side effects post-commit per retry/idempotency policies.

**57. Should you keep using the same EntityManager after a persistence failure?**

Usually no; roll back the affected transaction and use a fresh context per provider/framework rules.

**58. Are tests checking only the HTTP response enough to prove protected fields stayed unchanged?**

No. Reload from the database and inspect related associations/audits/outbox rows.

**59. Can two users in the same tenant edit each other's profiles by default?**

No. Ownership/action policies are required.

**60. What is the most concise practical rule?**

**Never merge entities constructed from untrusted input; validate DTOs, load authorized managed entities, apply only allowed fields/commands, check version, and commit inside a transaction.**

## 44. Review checklist for a JPA update endpoint

### 44.1. Input contract and mass assignment

1. Does the request accept `@Entity`/detached graphs directly? If so, why?
2. Does the DTO contain only fields editable in this use case?
3. Are internal fields like role, tenant, owner, createdAt, creditLimit, and version excluded from input?
4. Are unknown/forbidden JSON properties rejected or ignored per defined contract?
5. Are omitted vs. explicit null distinguished where required?
6. Do primitive defaults/empty collections risk wiping existing data?
7. Are PUT replacement and PATCH partial semantics clear?
8. Does the mapper have an explicit allowlist (`ignoreByDefault`/domain methods)?
9. Is BeanUtils/reflection “copy all matching fields” avoided on managed entities?
10. When a new field is added to the entity, does the endpoint keep it non-editable by default?

### 44.2. Authentication, authorization, and tenant

11. From what trusted source are actor identity and tenant derived?
12. Does the load query scope by tenant/owner as required?
13. Is the same-tenant wrong-owner case checked?
14. Are permissions tied to a **specific action**, not merely “authenticated”?
15. Are field-specific restrictions enforced for role/status/balance/creditLimit?
16. Are association references verified for target tenant/ownership?
17. Are child IDs verified to belong to the route's parent?
18. Do cross-tenant resource errors avoid leaking existence/metadata?
19. Do native/bulk SQL or provider filters cover every entrypoint?
20. Do admin/system workflows have dedicated boundaries and audits?

### 44.3. JPA semantics and concurrency

21. Is `merge` avoided on entities constructed straight from JSON?
22. If `merge` is used in a trusted workflow, is the detached graph complete and valid?
23. Is it clear that the managed instance returned by `merge` differs from the source object?
24. Could `MERGE`/`ALL` cascades write unintended related entities?
25. Could `orphanRemoval`/`@ElementCollection` delete data when collections are replaced?
26. Do shared many-to-many `Role`/`Product` associations have safe cascade policies?
27. Do domain methods validate state transitions and immutable fields?
28. Is `@Version` used for concurrent updates requiring protection?
29. Are client `expectedVersion`/`If-Match` preconditions needed against stale edits?
30. Is copying client version directly into managed entities avoided?
31. Do bulk updates include explicit tenant/version predicates and check affected rows?
32. Are stale persistence contexts avoided after bulk DML?

### 44.4. Transactions, validation, and auditing

33. Do DTO validation and domain validation each perform their distinct roles?
34. Do DB constraints protect integrity across writers?
35. Do all changes in a business command share appropriate transaction atomicity?
36. Do authorization/business exceptions trigger rollback per policy?
37. Are persistence failures rolled back rather than swallowed and committed?
38. Is success returned only after transaction completion succeeds?
39. Are emails/webhooks/external audit events kept from firing before commit?
40. Do security/audit logs record actor/action/tenant/correlation ID without leaking secrets?
41. Does the response DTO restrict output to public fields?

### 44.5. Integration tests and operations

42. Are role/tenant/creditLimit overposting cases tested with real HTTP JSON?
43. Are omitted fields preserving old state and explicit nulls tested per contract?
44. Are cross-tenant IDs, same-tenant wrong owners, and child/association IDORs tested?
45. Are `MERGE` cascade/`orphanRemoval` tested not to edit/delete unrelated records?
46. Are stale versions and concurrent transactions tested against a real DB?
47. Are UPDATE row counts, bulk DML versioning, and stale persistence contexts tested?
48. Are database rollbacks and outbox/audit outcomes tested?
49. Are responses tested not to leak sensitive fields?
50. Are both controller and service entrypoints (batch/message/admin) tested where applicable?

## 45. Summary

**Avoiding unintended updates when merging entities from input data** is a security and data-integrity requirement, not merely a trick with `EntityManager.merge()`.

The most important thing to understand is that **JPA merge manages persistence state, not access permissions**. It does not know which properties a client is allowed to edit, cannot distinguish an absent JSON field from a null Java property, and can mutate entity graphs via cascade mappings. Even if `merge()` is avoided, using BeanUtils to copy every property onto a managed entity carries the exact same vulnerability.

Key principles:

1. **Never deserialize requests directly into entities to merge/save.** Accept dedicated DTOs/commands with explicit field allowlists.
2. **The server decides identity, tenant, owner, and permissions.** Never trust client-supplied ID/tenant/role merely because the payload is valid.
3. **Load the managed entity inside a transaction within authorized scope**, then apply domain methods or explicitly allowed fields.
4. **Distinguish PUT, PATCH, and JSON field presence.** Omitted/null/false/empty collections carry distinct meanings; never let a mapper decide implicitly.
5. **Separate sensitive commands**—such as `assignRole`, `changeEmail`, `suspendAccount`, `adjustCreditLimit`, and ownership transfers—instead of generic updates.
6. **`MERGE` cascade and `orphanRemoval` are high-risk areas** when graphs originate from clients; child/association ownership must be verified.
7. **Role memberships and foreign-key relationships are also privileged data.** Modifying a join table can be just as dangerous as modifying a `role` field.
8. **Optimistic locking has two layers**: `@Version` guards intra-transaction races, while `expectedVersion`/`If-Match` guards stale client state across requests.
9. **Bulk UPDATEs need explicit guards**: tenant, action scope, version, affected rows; they lack automatic managed-entity callbacks or dirty-checking guarantees.
10. **Validation and DB constraints do not replace authorization.** A valid value can still be unauthorized.
11. **Commits and audits must stay synchronized.** Never return success or emit external side effects from setters/flush if the transaction can still roll back.
12. **Test adversarial payloads**, not just happy paths. Verify the DB, join tables, collections, audit/outbox, and responses.

Safe flow to keep in mind:

```text
                Untrusted JSON
                     |
                     v
           Request DTO / allowlist
                     |
                     v
              Validate format
                     |
                     v
       Authenticated actor + tenant
                     |
                     v
       Load managed entity in scope
                     |
                     v
       Check action/ownership policy
                     |
                     v
       Verify client version if needed
                     |
                     v
           Apply allowed fields
           through domain methods
                     |
                     v
         Dirty checking + @Version
                     |
                     v
         Flush + transaction commit
                     |
              +------+------+
              |             |
            Success       Failure
              |             |
              v             v
         Safe DTO       Rollback and
         / outbox       safe error
```

> **Memorable rule:** *Clients send an intent to change, not total authority over entity state. The server must pick the exact resource, exact action, and exact updatable fields; JPA should persist only the changes that have cleared that boundary.*
