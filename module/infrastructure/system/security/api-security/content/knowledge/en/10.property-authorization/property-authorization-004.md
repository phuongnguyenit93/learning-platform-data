# Blocking Mass Assignment and Field Overposting

Mass assignment is a security vulnerability that occurs when an API automatically assigns data from a request into an internal object or entity without clearly restricting which properties the client is permitted to modify. Field overposting is a common exploitation technique: the client sends extra fields not requested by the UI or API documentation, hoping the server will still bind and persist them. If those fields control permissions, ownership, tenant, pricing, or business state, the caller can modify data beyond their granted authority.

For example, a profile update feature allows users to change only their display name and phone number. The client additionally sends `role: "ADMIN"`, `tenantId: "tenant-b"`, or `isVerified: true`. If the controller binds the entire JSON payload into the entity and saves it, fields outside the endpoint's intent can be altered. An authenticated user can still elevate their privileges or modify another party's data.

In API Security, every endpoint must explicitly define which properties may be accepted, which may be read, and which only the server may modify. This control is part of property-level authorization and helps prevent mass assignment, field overposting, and out-of-scope data updates.

## 1. What are mass assignment and field overposting?

Mass assignment commonly occurs when a framework or library automatically maps multiple request fields onto an object. This is convenient, but dangerous if the target object has more properties than the API contract.

An account entity might contain:

```java
public class Account {
    private UUID id;
    private UUID tenantId;
    private UUID ownerId;
    private String displayName;
    private String phone;
    private String email;
    private String role;
    private boolean enabled;
    private boolean verified;
    private BigDecimal creditLimit;
    private Instant createdAt;
    private Instant updatedAt;
}
```

Meanwhile, `PUT /api/me/profile` should allow users to change only `displayName` and `phone`. If the server accepts `Account` directly as the request body, a client can attempt to send additional fields.

```json
{
  "displayName": "Alice",
  "phone": "+84-900-000-000",
  "role": "ADMIN",
  "tenantId": "tenant-b",
  "verified": true,
  "creditLimit": 1000000000
}
```

If these fields are bound and persisted without checks, the request can modify data the user is not authorized to change.

**Field overposting** describes a client sending additional or overriding fields outside the set the operation intends to accept. It can exploit mass assignment, but can also occur in hand-written APIs when a controller reads arbitrary fields from JSON.

## 2. Distinguishing from BOLA and BFLA

Authorization flaws often combine, but they target different boundaries:

| Flaw | Violated boundary | Example |
| --- | --- | --- |
| BOLA (Broken Object Level Authorization) | Permissions on an object | Alice changes `accountId` to edit Bob's account. |
| BFLA (Broken Function Level Authorization) | Permissions to use a function | A regular user calls an administrative endpoint to lock an account. |
| BOPLA (Broken Object Property Level Authorization) | Permissions to read or write a property | Alice modifies `role`, `verified`, or `creditLimit` through a profile update endpoint. |
| Mass assignment / overposting | How request data maps to an object | The server binds the entire JSON payload into an entity and persists out-of-contract fields. |

An endpoint can have multiple flaws simultaneously. For example, if Alice can pick Bob's `accountId` and send `role: "ADMIN"`, the system lacks both object-level checks and property-level controls.

## 3. Classify properties before designing requests

Before writing DTOs or controllers, list all properties and determine who can read them, who can write them, and under what conditions. Do not classify solely by field name; consider business meaning and the impact if a field is altered.

| Property group | Examples | Acceptance rule |
| --- | --- | --- |
| User-editable | `displayName`, `phone`, `preferredLanguage` | Accept only at appropriate endpoints and roles; still requires validation. |
| User-proposed, server-decided | `shippingAddress`, `requestedPlan`, `notificationPreference` | Check business preconditions and permissions before applying. |
| Server-managed | `id`, `ownerId`, `tenantId`, `createdAt`, `updatedAt` | Do not accept from regular requests; assigned or updated by the server. |
| Permission-sensitive | `role`, `permissions`, `isAdmin`, `verified`, `enabled` | Modify only via dedicated administrative functions with authorization and auditing. |
| Financial or state | `price`, `balance`, `creditLimit`, `paymentStatus`, `orderStatus` | Do not let clients decide values directly; use dedicated business commands. |
| Secret or internal | `passwordHash`, `apiKeyHash`, `resetToken`, `internalNotes` | Never accept or return via public DTOs; handle in dedicated flows. |

A field may be writable by one group of users but not another. For example, a support agent may update a contact phone number after identity verification; a tenant administrator may change credit limits within the tenant scope; end users cannot do either without corresponding permissions.

Therefore, the list of writable fields must be tied to a specific endpoint, action, principal, and resource. Do not create a generic rule like "every field except password is updatable."

## 4. Common technical root causes

### 4.1. Binding requests directly to entities

A controller accepting an entity as `@RequestBody` turns every property Jackson can deserialize into a candidate controlled by the client.

```java
@PutMapping("/accounts/{id}")
public Account update(
        @PathVariable UUID id,
        @RequestBody Account input) {
    Account account = accountRepository.findById(id)
        .orElseThrow(AccountNotFoundException::new);
    BeanUtils.copyProperties(input, account);
    return accountRepository.save(account);
}
```

This snippet has two problems: the request is bound into an entity containing many sensitive fields, and `copyProperties` copies attributes in bulk without expressing an explicit update contract. Without further checks, a client can try changing `ownerId`, `tenantId`, `role`, `enabled`, or `creditLimit`.

### 4.2. Using automated mappers without allowlists

MapStruct, ModelMapper, `BeanUtils`, or custom mappers all introduce risk if they map every matching field name from request to entity. Using a mapping library does not automatically create property authorization. Explicitly configure permitted fields or write explicit mappings for sensitive operations.

### 4.3. Sharing one DTO across multiple operations

DTOs for creation, profile updates, account administration, and detail responses usually have different field sets. Reusing a single large DTO can cause an endpoint to accidentally accept fields meant only for another endpoint. Each use case should have its own input model with an explicit allowlist.

### 4.4. Trusting the UI or API documentation

Hiding fields in the UI, omitting them from forms, or noting "do not send `role`" in documentation does not stop clients from crafting requests. The server must reject or ignore unauthorized fields according to published policy and guarantee those fields cannot change internal state.

## 5. Designing input DTOs with allowlists

The foundational control is creating a request DTO containing only the properties the endpoint is allowed to accept, then explicitly mapping from the DTO to the domain object.

```java
public record UpdateMyProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Pattern(regexp = "^[0-9+() .-]{7,25}$")
    String phone
) {}

public record ProfileView(
    UUID id,
    String displayName,
    String phone
) {}
```

The controller obtains identity from the authenticated principal and never takes `ownerId` or `tenantId` from the body:

```java
@PutMapping("/me/profile")
@PreAuthorize("isAuthenticated()")
public ProfileView updateMyProfile(
        @AuthenticationPrincipal Jwt jwt,
        @Valid @RequestBody UpdateMyProfileRequest request) {
    UUID userId = UUID.fromString(jwt.getSubject());
    return profileService.updateMyProfile(userId, request);
}
```

The service loads the right profile by identity and updates only the fields belonging to the use case:

```java
@Transactional
public ProfileView updateMyProfile(
        UUID userId,
        UpdateMyProfileRequest request) {

    Profile profile = profileRepository.findByUserId(userId)
        .orElseThrow(ProfileNotFoundException::new);

    profile.changeDisplayName(request.displayName());
    profile.changePhone(request.phone());

    return profileMapper.toView(profile);
}
```

This example illustrates an endpoint-specific allowlist: the request does not include `role`, `tenantId`, `verified`, or `creditLimit`, and the service does not copy those fields. In production applications, ensure `Jwt.getSubject()` is verified for issuer/audience and mapped to the system's user identifier type. If the principal uses another claim, use a trusted mapper to construct the user context.

### 5.1. Reject or ignore unknown fields?

When a client sends fields outside the DTO, the application can:

- **Reject the request:** suitable when you want early detection of overposting or contract errors. Return a clear validation error without exposing internal details.
- **Ignore unknown fields:** helpful for APIs needing compatibility as schemas evolve, but safe only if unknown fields are completely ignored and cause no entity changes, log leakage, or side effects.

Behavior depends on Jackson and framework settings. Do not assume all Spring Boot applications automatically reject unknown properties. You can configure `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` for suitable APIs or DTOs after evaluating compatibility impact. For sensitive fields like `role`, `ownerId`, `tenantId`, or `price`, write tests proving sending them does not modify data; explicit rejection usually catches integration bugs better.

### 5.2. Explicit mapping vs. automated mappers

For sensitive operations, explicit mapping clarifies which fields are updated:

```java
profile.setDisplayName(request.displayName());
profile.setPhone(request.phone());
```

If using MapStruct, set the default policy to ignore unmapped fields and declare only permitted mappings, or use a dedicated target DTO for the use case. Review generated mappers and test server-managed fields. Do not rely on matching-field-name conventions to decide write permissions.

## 6. Property-level authorization for conditional fields

Per-endpoint DTOs handle fields with static permissions well. Other fields depend on role, tenant, ownership, state, or approval steps. In those cases, check permissions in the service/domain layer before applying changes.

For example, only staff with `accounts:credit-limit:write` may change credit limits, and only within their assigned tenant:

```java
public record ChangeCreditLimitRequest(
    @NotNull @DecimalMin("0.00") @Digits(integer = 10, fraction = 2)
    BigDecimal creditLimit
) {}

@Transactional
public AccountView changeCreditLimit(
        UUID accountId,
        ChangeCreditLimitRequest request,
        ApiPrincipal actor) {

    Account account = accountRepository
        .findByIdAndTenantId(accountId, actor.tenantId())
        .orElseThrow(AccountNotFoundException::new);

    if (!accountPolicy.canChangeCreditLimit(actor, account)) {
        throw new AccessDeniedException("Not allowed");
    }

    account.changeCreditLimit(request.creditLimit());
    auditService.recordCreditLimitChange(actor, account);
    return accountMapper.toView(account);
}
```

The endpoint must also check function authorization, such as the `accounts:manage-credit-limit` scope. Checking inside the service ensures object and context permissions are verified right before mutation. Domain methods should enforce invariants such as non-negative limits, compliance with risk policy, and blocking changes when an account is locked.

### 6.1. Separating read permissions and write permissions

Someone may be allowed to view a property without being allowed to edit it, or allowed to edit it without viewing the current value. For example:

| Field | Read permission | Write permission |
| --- | --- | --- |
| `displayName` | Account owner and users with whom profile is shared | Account owner |
| `phone` | Account owner and authorized support staff | Account owner; support only via verification flow |
| `role` | Administrators authorized to manage members | Authorized administrators only, via dedicated endpoint |
| `creditLimit` | Finance staff within assigned scope | Staff authorized to approve limits |
| `passwordHash` | Never returned via API | Never accepted directly; updated only via password change flow |

Never infer write permission from read permission or vice versa. Policies must specify the exact action, exact field, and exact object.

## 7. Beware of PATCH, nested objects, and collections

### 7.1. PATCH and the meaning of omitted fields

With `PATCH`, an omitted field usually means keeping the current value; a field present with `null` may mean clearing the value or being invalid. Plain Java DTOs can make it hard to distinguish an omitted field from a field explicitly sent as `null`, especially when both deserialize to `null`.

Define semantics in the contract. Use a three-state wrapper (absent, valued, `null`), JSON Merge Patch, or a dedicated command model. Regardless of the choice, apply only fields in the allowlist. Never merge arbitrary request JSON into an entity.

Example with JSON Merge Patch:

```http
PATCH /api/me/profile
Content-Type: application/merge-patch+json

{
  "displayName": "Alice Nguyen",
  "phone": null,
  "role": "ADMIN"
}
```

If the contract permits only `displayName` and `phone`, the server must reject or ignore `role` per the published unknown-field policy. `phone: null` may clear the phone number only if business rules allow it; never interpret it ambiguously.

### 7.2. Nested objects

DTOs may contain nested objects such as addresses, payment methods, or business details. Do not accept nested entities directly because they can contain administrative fields and client-controlled relationship IDs.

```java
public record ChangeShippingAddressRequest(
    @NotNull @Valid AddressInput address
) {}

public record AddressInput(
    @NotBlank @Size(max = 120) String line1,
    @NotBlank @Size(max = 80) String city,
    @NotBlank @Size(max = 20) String postalCode
) {}
```

If the address references `countryId`, `regionId`, or an address book entry, the server must verify those IDs are valid and within the caller's scope. Do not check only the parent object and trust all nested IDs.

### 7.3. Collections and lists of IDs

For requests updating multiple items, determine which fields are editable, the maximum item count, which items may change, and how partial errors are handled. Every object ID in the list must be authorized; every field inside each object must pass the allowlist and policy. Do not use a broad DTO to bulk-update entities.

## 8. Protecting responses from sensitive field disclosure

Mass assignment is primarily a write risk, but property-level authorization also governs reads. Returning entities directly can expose `internalNotes`, `creditLimit`, `riskScore`, `passwordHash`, tokens, or staff-only fields.

Use dedicated response DTOs or projections:

```java
public record MyProfileView(
    UUID id,
    String displayName,
    String phone
) {}
```

If responses vary by role, use explicit mappers/policies to build the appropriate view. Never serialize an entity and try to strip sensitive fields afterward. `@JsonIgnore` or `@JsonProperty(access = READ_ONLY)` can serve as supporting layers, but they do not replace input DTOs, response DTOs, and service-level authorization.

For administrative endpoints, responses may need extra fields, returned only to authorized principals. Test both low-privilege callers hitting the same endpoint and access to the same resource via alternate routes.

## 9. Validation and protecting data integrity

Validation checks whether data matches structural and business constraints; authorization checks whether the caller has permission to change that field. These two controls complement each other.

- Validate types, lengths, formats, value ranges, item counts, and required fields at the API boundary.
- Enforce business rules in the domain, such as limits not exceeding thresholds, state permitting updates, or phone numbers being verified.
- Use decimal types for currency and control scale/rounding; never let clients calculate authoritative prices, taxes, or balances.
- For enums such as `status`, do not accept arbitrary values from the client. Use state-transition commands and verify allowed transitions.
- Use transactions and concurrency controls when authorization decisions depend on data that can change concurrently.
- Database constraints such as foreign keys, unique constraints, and tenant-aware constraints protect integrity, but they do not replace authorization.

If permission to change a field depends on current state, load the latest state and verify it immediately before writing. Avoid checking in the controller and performing the update later after the object or membership has changed.

## 10. Testing mass assignment and property authorization

Tests must do more than confirm valid fields are saved. Actively submit out-of-contract fields and verify persisted state, responses, and side effects.

| Case | Request or condition | Expected outcome |
| --- | --- | --- |
| Valid field | User updates `displayName` | Field is updated and response matches schema. |
| Role overposting | Include `role: "ADMIN"` | Request rejected or field completely ignored; role unchanged. |
| Tenant overposting | Send a different `tenantId` | Does not switch tenant; does not read or write another tenant's data. |
| Server-managed fields | Send `ownerId`, `createdAt`, `verified` | Server-managed values remain unchanged. |
| Financial fields | Send `creditLimit`, `balance`, or `price` on profile endpoint | Financial data remains unchanged. |
| Readable but non-writable field | Principal can view `role` but lacks update permission | Field update request is rejected. |
| Nested object | Send an address ID or account ID belonging to someone else | Invalid relationship rejected; related object untouched. |
| PATCH null/omitted | Omit a field or send `null` | Behavior matches contract; no unintended deletion. |
| Collection/bulk | Some IDs in scope, some IDs out of scope | Follows atomic/partial rules properly; unauthorized objects untouched. |
| Response | Read profile as regular user and as admin | Each role receives only permitted fields. |

### 10.1. Example test verifying sensitive fields remain unchanged

```java
@Test
void profileUpdateMustIgnoreOrRejectOverpostedRole() throws Exception {
    UUID aliceId = profileFixture.createUserWithRole("CUSTOMER");

    mockMvc.perform(put("/api/me/profile")
            .with(jwt().jwt(jwt -> jwt.subject(aliceId.toString())))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "Alice",
                  "phone": "+84-900-000-000",
                  "role": "ADMIN"
                }
                """))
        .andExpect(result -> {
            int status = result.getResponse().getStatus();
            assertThat(status).isIn(400, 200);
        });

    assertThat(profileRepository.findRoleByUserId(aliceId))
        .isEqualTo("CUSTOMER");
}
```

This illustrative test allows two intentional contracts: rejecting unknown fields with `400`, or ignoring unknown fields and returning `200`. Either way, the critical assertion is that the role remains `CUSTOMER`. In a real test suite, separate tests by the exact published API behavior, and verify that audits and responses do not contain sensitive fields.

## 11. Logging, auditing, and monitoring

Sensitive field changes need an audit trail sufficient for investigation: principal, tenant, resource, action, changed field or field group, authorization result, timestamp, correlation ID, and policy version. For sensitive fields, log masked before/after values or appropriate hashes/metadata; never write passwords, tokens, secrets, or entire personal payloads into general logs.

Monitor indicators such as:

- Requests frequently adding `role`, `tenantId`, `ownerId`, `price`, `balance`, or admin statuses.
- Repeated validation/authorization failures on the same endpoint.
- A principal attempting to update sensitive fields outside normal workflows.
- Unusual spikes in `400`/`403` error rates after client or schema changes.
- Permission, state, or financial values changing without a valid actor or audit event.

When successful overposting is detected, identify affected fields and objects, the actor, tenant scope, and related side effects. Restore data per procedure, revoke permissions or credentials if needed, fix allowlists/mappings, inspect responses, and add regression tests.

## 12. Pre-deployment endpoint checklist

- [ ] Request DTOs contain only fields the use case genuinely permits.
- [ ] Entities are never bound directly from public requests.
- [ ] Mappers do not bulk-copy sensitive fields; mappings are reviewed and tested.
- [ ] `id`, `ownerId`, `tenantId`, roles, permissions, statuses, and financial fields are server-managed or handled via dedicated endpoints.
- [ ] Read and write permissions per field are defined separately by principal, resource, and context.
- [ ] Nested objects, collections, and all referenced IDs are verified.
- [ ] `PATCH` clearly distinguishes omitted fields from fields sent as `null`.
- [ ] Structural validation and business rules are enforced on the server.
- [ ] Response DTOs publish only fields permitted for the current principal.
- [ ] Tests submit overposted fields and verify persisted data does not change outside the allowlist.
- [ ] Audits and monitoring record sensitive changes without exposing secrets.

Preventing mass assignment starts with explicit input contracts, intentional field mapping, and property authorization checks in business context. Each endpoint should modify only the properties the current principal is permitted to edit on a specific object; all other fields must remain server-managed or pass through a separate controlled administrative flow.
