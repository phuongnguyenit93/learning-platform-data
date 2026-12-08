# Never Trust the Client to Omit Sensitive Fields

An API may validate tokens properly, verify that a user has permission to update their profile, and still let that user grant themselves administrative privileges, change record ownership, or alter an account balance. This flaw typically occurs when the server receives JSON from the client and maps it directly into an entity or business object that contains internal properties. The client submits only a few fields from the UI, yet a crafted request can supply fields that the interface never exposes for editing.

This belongs to Broken Object Property Level Authorization (BOPLA), commonly seen as mass assignment or over-posting. The core principle is that **the server must determine which properties are permitted to be read or written in each context**. Having the client omit fields from a form, hide buttons, withhold properties, or not display data creates no security boundary. Any request can be reconstructed outside the UI.

## 1. Why can sensitive fields still be modified?

Suppose the profile update screen only lets users change their display name and phone number. The frontend sends:

```http
PATCH /api/v1/me/profile HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "displayName": "An Nguyen",
  "phoneNumber": "+84-900-123-456"
}
```

However, the backend `User` entity contains many other properties:

```java
public class User {
    private UUID id;
    private String displayName;
    private String phoneNumber;
    private String email;
    private String passwordHash;
    private String role;
    private UUID tenantId;
    private boolean enabled;
    private boolean verified;
    private BigDecimal accountBalance;
    private Instant lockedAt;
}
```

If the controller accepts `User` directly as the request body, a client can send additional properties that do not appear in the UI:

```http
PATCH /api/v1/me/profile HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "displayName": "An Nguyen",
  "phoneNumber": "+84-900-123-456",
  "role": "ADMIN",
  "tenantId": "00000000-0000-0000-0000-000000000999",
  "enabled": true,
  "verified": true,
  "accountBalance": 999999999
}
```

If the binding mechanism maps these fields onto the entity and the service persists the whole object, the request can modify roles, tenant scope, verification state, or account balance. Even an authenticated user can exploit this because the server verified identity without controlling which properties may be written.

The UI does not need input controls for sensitive fields to make them vulnerable. Attackers can use DevTools, `curl`, Postman, proxies, or scripts to send arbitrary requests. Security must be enforced on the server.

## 2. Distinguishing object permissions and property permissions

Object-level authorization answers: is the caller allowed to access this specific resource? Property-level authorization answers: which properties of that resource is the caller allowed to read or modify?

For example, an order owner may view their own order, but must not edit `totalAmount`, `paymentStatus`, or `customerId`. A support agent may view shipping status and address within their job scope, but must not read full payment credentials. An administrator may change a user's role within the tenant they manage, but must not move an account to another tenant without higher-level authority.

A property authorization decision typically depends on:

- Identity and subject type: end user, administrator, support agent, or service account.
- Specific object: owner, tenant, organization, state, and relationship to the caller.
- Action: read, create, update, delete, export, or state transition.
- Property: the field being read or written, including nested fields.
- Business context: access purpose, workflow stage, timing, and approval conditions.

Do not use a single blanket rule like "permission to edit an object means permission to edit every field." Read and write permissions must also be separated. Someone may be allowed to view a balance without being allowed to adjust it; another may update contact details without viewing internal notes.

## 3. Identifying fields that require protection

Fields named `password` are not the only sensitive ones. Classify data according to the impact if it is read or modified without authorization.

| Field group | Examples | Risk on unauthorized write | Risk on unauthorized read |
|---|---|---|---|
| Identity and permissions | `role`, `permissions`, `isAdmin`, `ownerId` | Privilege escalation, object takeover | Exposes role structure and admin metadata |
| Data scope | `tenantId`, `organizationId`, `projectId` | Moves object to another tenant, crosses data boundaries | Exposes tenant and project relationships |
| Account state | `enabled`, `verified`, `lockedAt`, `mfaEnabled` | Unlocks account, self-verifies, disables controls | Exposes security and verification state |
| Financial | `balance`, `creditLimit`, `price`, `discount`, `paymentStatus` | Fraudulent balances, prices, limits, or payments | Exposes financial data |
| Business controls | `status`, `approvedBy`, `approvedAt`, `riskScore` | Bypasses approvals, self-approves | Exposes internal control signals |
| Secrets and auth | `passwordHash`, `apiSecret`, `refreshToken`, `mfaSecret` | Alters authentication mechanisms | Exposes credentials and secrets |
| Internal and operational | `internalNotes`, `fraudFlags`, `deletedAt`, `createdBy` | Corrupts audits or workflows | Exposes internal notes and operational data |

This list is only a starting point. Ordinary fields such as `email`, `shippingAddress`, or `dateOfBirth` can still be personal data requiring read restrictions. A field that is non-sensitive on one endpoint may become sensitive on another due to a different purpose or audience.

## 4. Mass assignment and over-posting

Mass assignment happens when a framework or application code automatically assigns multiple fields from a request into a target object. Over-posting is when a client submits properties outside the set an endpoint expects to accept. Both concepts frequently appear together in property authorization flaws.

Vulnerable Spring MVC code might look like:

```java
@PatchMapping("/api/v1/me/profile")
public User updateProfile(@RequestBody User user) {
    return userRepository.save(user);
}
```

This snippet has multiple flaws:

- The request body is bound into an entity containing both business and internal fields.
- There is no allowlist stating which fields the endpoint permits to be updated.
- Server-managed values such as `role`, `tenantId`, or `verified` can be overwritten.
- An entity not loaded from the database may be saved, losing data or breaking relationships.
- Returning the entity directly can expose fields that must not appear in responses.

Checking only that the user is logged in or holds `profile:update` does not fix these issues. Function permissions do not grant permission to modify every property.

## 5. Using allowlist request DTOs

The simplest and most reviewable control is creating a dedicated DTO per operation. The DTO contains only the fields the endpoint is permitted to accept. The server loads the object from a trusted data source, then invokes explicit business methods to update the appropriate properties.

Example request DTO:

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Pattern(regexp = "^[+0-9() .-]{7,20}$")
    String phoneNumber
) {}
```

The controller determines the user from the security context and never takes `userId` or `role` from the request body to establish identity:

```java
@PatchMapping("/api/v1/me/profile")
public ProfileResponse updateMyProfile(
        @Valid @RequestBody UpdateProfileRequest request,
        @AuthenticationPrincipal Jwt jwt) {

    UUID userId = UUID.fromString(jwt.getSubject());
    return userService.updateProfile(userId, request);
}
```

The service updates only the fields present in the operation contract:

```java
@Transactional
public ProfileResponse updateProfile(
        UUID userId,
        UpdateProfileRequest request) {

    User user = userRepository.findById(userId)
        .orElseThrow(() -> new EntityNotFoundException("User not found"));

    user.changeDisplayName(request.displayName());
    user.changePhoneNumber(request.phoneNumber());

    return new ProfileResponse(
        user.getId(),
        user.getDisplayName(),
        user.getPhoneNumber()
    );
}
```

In this example, `User` is loaded from the database using the authenticated identity. The service calls specific domain behaviors instead of copying every field from the request. `role`, `tenantId`, `enabled`, `verified`, and `accountBalance` are absent from the DTO, so profile update requests cannot control them.

DTOs must be designed per use case; never build a generic `UpdateUserRequest` with dozens of fields and reuse it across every endpoint. Updating a profile, changing email, changing passwords, changing roles, and adjusting credit limits each have distinct authorization and validation rules.

For `PATCH`, explicitly define the difference between an omitted field and a field sent as `null`. For example, omitting `phoneNumber` may mean leaving it unchanged; sending `"phoneNumber": null` may mean clearing the phone number or being rejected. Standard Java DTOs represent both as `null`, so if you need to distinguish them, use a presence-tracking type such as `JsonNullable<T>` or an appropriate request model. Never let deserialization accidentally wipe out or alter unintended fields.

## 6. Sensitive fields require dedicated business flows

Some properties can be updated in the system, but only through operations with specific permissions and business preconditions. Rather than removing the ability to change them everywhere, isolate them in dedicated commands.

Example role change:

```java
public record ChangeUserRoleRequest(
    @NotBlank
    @Pattern(regexp = "^(USER|SUPPORT|MANAGER)$")
    String role
) {}
```

```java
@PreAuthorize("hasAuthority('users:role:assign')")
@PutMapping("/api/v1/admin/users/{userId}/role")
public UserAdminResponse changeRole(
        @PathVariable UUID userId,
        @Valid @RequestBody ChangeUserRoleRequest request,
        @AuthenticationPrincipal Jwt jwt) {

    UUID actorId = UUID.fromString(jwt.getSubject());
    return userAdminService.changeRole(actorId, userId, request.role());
}
```

The annotation checks function-level permission. `userAdminService.changeRole` must still verify whether the caller has permission over the **specific `userId`** and target role: for instance, a tenant A administrator cannot change the role of a tenant B account; a support administrator cannot grant system-wide admin roles; and the last administrator's privileges cannot be removed if system rules forbid it.

Operations such as changing email, verifying an account, adjusting balances, issuing refunds, approving profiles, or changing payment status should likewise have dedicated commands. Services may require re-authentication, dual approval, provider evidence, or valid state transition checks.

## 7. Controlling fields when reading responses

BOPLA is not only a write vulnerability. APIs can also return too much data when controllers serialize full entities. Example:

```java
@GetMapping("/api/v1/users/{userId}")
public User getUser(@PathVariable UUID userId) {
    return userRepository.findById(userId).orElseThrow();
}
```

If the entity includes `passwordHash`, `mfaSecret`, `internalNotes`, `riskScore`, or tenant data, those fields can accidentally appear in JSON. Hiding fields with annotations on an entity class helps reduce serialization accidents, but does not replace response contracts and context-aware authorization.

Use response DTOs containing only permitted output data:

```java
public record ProfileResponse(
    UUID id,
    String displayName,
    String phoneNumber
) {}

public record UserAdminResponse(
    UUID id,
    String displayName,
    String email,
    String role,
    boolean enabled
) {}
```

`ProfileResponse` and `UserAdminResponse` serve two different purposes. Do not return `UserAdminResponse` to everyone simply because an endpoint can reuse a mapper. For each response, clearly identify the recipient, purpose, and required fields.

### Field read permissions can vary by context

A support agent may view a partially masked email to verify an account without seeing full identity document numbers. An account owner may view their personal information; a tenant administrator may view certain management fields within their tenant; a fraud team may need specific risk flags for their job function.

When responses vary by role or relationship, build explicit policies and corresponding projections/DTOs. Do not rely on one shared DTO and strip fields with scattered controller logic. Check read permissions before querying or before adding fields to the response, depending on the implementation and data protection requirements.

## 8. Protecting nested fields and collections

Sensitive fields do not live only at the top level of JSON. A request can contain nested objects or lists:

```json
{
  "profile": {
    "displayName": "An Nguyen"
  },
  "organization": {
    "tenantId": "tenant-other",
    "billingPlan": "ENTERPRISE"
  },
  "members": [
    {
      "userId": "user-9",
      "role": "OWNER"
    }
  ]
}
```

If an endpoint is only meant to change the display name, it must never update `organization.tenantId`, `billingPlan`, or member roles. Never assume checking the parent object suffices to authorize every child object.

For every nested relationship, check:

- Does the child object belong to the parent object the caller is permitted to act on?
- Does the caller have permission on the child object by tenant and ownership?
- Is the specific field inside the child object allowed to be read or written?
- Can reference IDs be altered to link an object from another tenant?
- Are item counts and nesting depth bounded?

For batch updates, verify every element and every property. If a batch contains 100 objects, do not check only the first element and assume the remaining 99 are valid. Also define atomicity rules: does the whole batch fail if one element is unauthorized, or are only valid elements processed? The contract must be clear so clients do not misinterpret results.

## 9. PATCH, PUT, and dynamic updates

`PUT` typically replaces a resource's representation at the target URI; `PATCH` applies a set of changes. Regardless of method, the server must define writable fields. Never treat `PATCH` as permission to arbitrarily edit every property.

Some APIs accept dynamic maps:

```json
{
  "updates": {
    "displayName": "An Nguyen",
    "role": "ADMIN"
  }
}
```

If a service iterates over a map and uses reflection or property paths to set fields by client-supplied names, that creates a mass assignment surface. Use an explicit allowlist:

```java
private static final Set<String> PROFILE_FIELDS = Set.of(
    "displayName",
    "phoneNumber"
);

public void updateProfileFields(
        User user,
        Map<String, Object> updates) {

    for (String field : updates.keySet()) {
        if (!PROFILE_FIELDS.contains(field)) {
            throw new IllegalArgumentException("Unsupported field: " + field);
        }
    }

    if (updates.containsKey("displayName")) {
        user.changeDisplayName((String) updates.get("displayName"));
    }
    if (updates.containsKey("phoneNumber")) {
        user.changePhoneNumber((String) updates.get("phoneNumber"));
    }
}
```

This is an illustrative example; production implementations must validate data types, `null`, length, format, and actor permissions before calling domain methods. Allowlists must be scoped to an endpoint/use case, not a single global list for all updates.

If supporting JSON Patch (`application/json-patch+json`) or JSON Merge Patch (`application/merge-patch+json`), validate every operation and path. For instance, clients must not use `replace /role`, `copy /tenantId`, or `move /ownerId` if the endpoint does not grant permissions for those paths. Limit depth, operation count, and patch size; reject paths outside the allowlist.

## 10. Handling unsupported fields in requests

When a client sends fields outside the DTO, the server may reject the request or ignore the fields depending on parser settings. Both options can be appropriate when chosen intentionally:

- **Rejecting unknown fields:** helps detect mistaken clients or attempts to probe sensitive fields. Responses may name unsupported fields if revealing names poses no risk.
- **Ignoring unknown fields:** can support compatibility across client versions, provided ignored fields genuinely have no effect on entities or side effects.

Do not rely on `ignoreUnknown = true` or Jackson defaults as an authorization control. Even if unknown fields are ignored, declared DTO fields still require permission checks and validation. If a DTO accidentally includes `role`, that field can still be bound.

For sensitive APIs, rejecting unsupported fields usually catches contract bugs early. However, rejection must be enforced consistently per API version and backed by tests. Never change global parser settings without evaluating the impact on other endpoints.

## 11. Complementary controls in Spring/Jackson

Dedicated DTOs and explicit mapping should be the primary protection. Framework mechanisms can complement them:

### Constraining form binding fields

For form data bound via `@ModelAttribute`, Spring's `WebDataBinder` can restrict allowed fields:

```java
@InitBinder("profileForm")
void configureProfileBinder(WebDataBinder binder) {
    binder.setAllowedFields("displayName", "phoneNumber");
}
```

This applies to `WebDataBinder` data binding; do not confuse it with controlling JSON bodies deserialized by Jackson via `@RequestBody`. For JSON, design allowlist DTOs and control mappers/services.

### Jackson annotations

`@JsonProperty(access = JsonProperty.Access.READ_ONLY)` marks fields that are serialized on output and ignored on input under corresponding Jackson settings. `@JsonIgnore` hides fields during serialization/deserialization. However, annotations affect multiple endpoints sharing a model and cannot replace object- and context-based authorization policies.

Do not rely on a single annotation on an entity to solve all scenarios. The same field may be readable on an admin endpoint, masked on a profile endpoint, and completely omitted on a public endpoint. Per-use-case DTOs keep contracts clearer.

### Explicit mapping

When using MapStruct or custom mappers, specify which fields are mapped. For mappers from request DTOs to entities, configure them to ignore server-managed fields to prevent accidental auto-mapping when DTOs evolve. Still, mappers do not decide whether the actor is permitted to modify a field; the service must check policy and business preconditions.

## 12. Where should field authorization live?

Controllers are responsible for receiving requests, validating input, and coordinating execution. The service/domain layer has sufficient context to check permissions on objects, fields, and business state. Avoid scattering authorization conditions across controllers, which makes new endpoints prone to omissions.

Policy can be modeled by actor, object, action, and property:

```java
public interface UserPropertyPolicy {
    boolean canRead(User actor, User target, String property);
    boolean canWrite(User actor, User target, String property);
}
```

Example simple policy:

```java
public boolean canWrite(User actor, User target, String property) {
    if (actor.getId().equals(target.getId())) {
        return Set.of("displayName", "phoneNumber")
            .contains(property);
    }

    return actor.hasAuthority("users:profile:manage")
        && actor.getTenantId().equals(target.getTenantId())
        && Set.of("displayName", "phoneNumber")
            .contains(property);
}
```

This is only an illustration. In real systems, policies must account for fields, actions, tenants, relationships, states, purpose, and special grants. Never use client-supplied property names to invoke reflection dynamically without passing through an allowlist and policy.

For complex permissions, use a policy engine or an ABAC (Attribute-Based Access Control) model. Whichever approach is chosen, maintain a consistent enforcement point and test coverage across actor–object–action–property combinations.

## 13. Property read and write permission matrix

A matrix helps development, business, and security teams align on which fields each role may read or write. Example:

| Property | Owner user | Support agent | Tenant administrator | System |
|---|---|---|---|---|
| `displayName` | Read/write | Read/write per case | Read/write | May update via sync |
| `phoneNumber` | Read/write | Masked read / write after verification | Read/write per policy | May sync |
| `email` | Read; change via verification flow | Masked read | Read/write per workflow | Verifies state |
| `role` | None | None | Assign within tenant scope | Syncs per policy |
| `tenantId` | None | None | Cannot arbitrarily switch tenants | Authorized provisioning flow only |
| `passwordHash` | None | None | None | Managed solely by authentication service |
| `verified` | No self-write | No self-write | No direct self-write | Updated by verification flow |
| `accountBalance` | Read per policy | Limited read | Read per financial permission | Adjusted by ledger/payment service |

This matrix is only an example; every system must define policies based on actual data and roles. "Masked read" also needs exact masking rules and conditions for full viewing. For financial data, balance changes should be represented as audited ledger transactions or business commands rather than assigning a raw number from a request.

## 14. Update channels beyond JSON bodies

Mass assignment can originate from multiple input channels:

- Query parameters such as `?role=ADMIN` or `?tenantId=...`.
- Path parameters used as object IDs or relationship keys.
- Custom headers such as `X-Role`, `X-Owner-Id`, or `X-Tenant-Id`.
- Multipart forms, CSV/Excel file imports, or partner sync feeds.
- GraphQL mutations, JSON Patch, message queues, and events emitted by other services.
- Batch jobs, admin consoles, or operational scripts.

Every write path must apply the same allowlist, authorization, and validation principles. Not all requests come from browsers; service-to-service calls or file imports can also supply out-of-contract fields. For internal events, verify the producer, schema, service permissions, and data provenance.

## 15. Protecting integrity and preventing concurrent updates

Even when a field is writable, the server must check its value and current state. For example, a user may change the shipping address while the order is `PENDING_FULFILLMENT`, but not after handover to shipping. Field write permission must be paired with valid state transitions.

For financial fields, prices, discounts, quantities, and limits, the server must compute or reconcile values from trusted sources. Never trust `unitPrice`, `totalAmount`, `discountAmount`, or `balance` sent by the client. Even if the client sends prices for display verification, the server must recalculate them when creating transactions.

For sensitive operations, use transactions, optimistic locking, or suitable synchronization to avoid race conditions. For instance, two concurrent requests reading `PENDING` and both transitioning to `APPROVED` can cause duplicate side effects without version checks or atomic state constraints.

Never rely on hiding a field in responses as an integrity control. A field omitted from responses can still be added to a request by the client. Write controls and read controls must be independent.

## 16. Testing property-level authorization

Tests must attempt to submit fields hidden by the UI, and confirm responses do not leak internal properties.

| Test category | Scenario |
|---|---|
| Over-posting | Add `role`, `tenantId`, `ownerId`, `verified`, `balance` to a profile update request |
| Allowlist | Send unknown, read-only, or out-of-DTO fields; verify rejection or safe ignoring per contract |
| Object and property | User A updates a valid field on Object B; User A tries sensitive fields on their own object |
| Read authorization | Response contains no `passwordHash`, `mfaSecret`, `internalNotes`, or unauthorized fields |
| Nested objects | Alter child object ID, tenant ID, member role, or nested fields |
| Dynamic patch | Send JSON Patch `replace /role`, `copy /tenantId`, or paths outside the allowlist |
| State transition | Attempt to directly change `paymentStatus`, `verified`, `approvedAt`, or state fields |
| Batch/import | One unauthorized item in a list; sensitive column in an import file |
| Concurrent update | Two requests simultaneously modify a field or state; verify no duplicate side effects |
| Response variants | Compare responses across owner, support, tenant admin, and anonymous callers; verify masking/hiding matches policy |

Example integration test with Spring MockMvc:

```java
@Test
void profileUpdateMustNotChangeRole() throws Exception {
    mockMvc.perform(patch("/api/v1/me/profile")
            .with(jwt().jwt(jwt -> jwt.subject(USER_ID.toString())))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "An Nguyen",
                  "role": "ADMIN"
                }
                """))
        .andExpect(status().isBadRequest());

    User saved = userRepository.findById(USER_ID).orElseThrow();
    assertThat(saved.getRole()).isEqualTo("USER");
}
```

This test assumes the API is configured to reject unsupported fields. If the contract chooses to ignore unknown fields, verify the appropriate response and most importantly confirm `role` in the database did not change. Never check only the status code: a request returning `400` after already updating data before failing is still a critical flaw.

Beyond per-endpoint tests, use property-based testing or fuzzing to generate field names, nested structures, and role/object combinations. Tests must assert against defined policy rather than merely mirroring current implementation behavior.

## 17. Common mistakes when handling sensitive fields

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Binding JSON directly to entities | Clients can set internal fields | Use allowlist request DTOs |
| Hiding fields in the frontend | Crafted requests can still submit fields | Enforce checks on the server |
| Using only `@JsonIgnore` | Cannot express actor/object/context policies and can impact other endpoints | Use per-use-case request/response DTOs |
| Using one update DTO for all endpoints | Fields allowed on one endpoint become exposed on others | Split commands by action |
| Checking only roles in controllers | Misses object or field permissions | Evaluate policy in service/domain layer |
| Allowing dynamic mapping of arbitrary property names | Can set fields via reflection or property paths | Allowlist fields and data types |
| Trusting `tenantId` or `ownerId` from requests | Can transfer ownership or bypass tenant isolation | Derive scope from server-side identity and relationships |
| Testing only status codes | Side effects may happen before returning an error | Assert persisted data and side effects |
| Returning entities directly | Can leak internal fields | Use response DTOs/projections |

## 18. Checklist for reviewing a read or write endpoint

- [ ] Endpoint has a dedicated request DTO with an explicit list of accepted fields.
- [ ] Public requests are never bound directly into entities or objects containing internal fields.
- [ ] Identity, owner, and tenant are obtained from trusted server-side sources.
- [ ] Function, object, and property permissions are checked separately.
- [ ] Sensitive fields have dedicated business flows and explicit state preconditions.
- [ ] Nested objects, collections, batches, and patch paths all have allowlists and permission checks.
- [ ] Prices, balances, payment statuses, roles, and verification data are managed by the server or authoritative services.
- [ ] Response DTOs contain only fields readable in the current context.
- [ ] Unknown fields are handled consistently per contract; parser settings are not relied upon as authorization.
- [ ] Tests cover over-posting, sensitive fields, cross-tenant access, nested objects, and response leakage.
- [ ] Tests confirm the database and side effects remain unchanged when requests are rejected.
- [ ] Sensitive operations have auditing, concurrency controls, and investigative traceability.

## Conclusion

Clients can bypass every UI restriction and submit any field an endpoint accepts. If the server binds requests directly to entities or serializes full objects, sensitive fields can be modified or leaked even when callers are authenticated. Design request/response DTOs per use case, enforce allowlists, check read and write permissions at the property level, isolate critical fields into dedicated business flows, and test both persisted state and responses. An endpoint is secure only when the server explicitly decides who may do what with each property of an object in the proper context.
