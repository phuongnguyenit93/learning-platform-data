# Testing Low-Privilege Users with Admin-Only Properties

A user may only be permitted to edit their own display name and phone number, yet the API also accepts `role`, `isAdmin`, or `accountStatus` from the request and writes them straight to the database. When that happens, a low-privilege user can elevate their privileges or alter administrative data even though the endpoint requires authentication. Another bug occurs when the API blocks writing those fields but still returns them in responses, allowing users to read information meant only for administrators.

Testing **low-privilege users with admin-only properties** verifies that users with restricted permissions cannot read or modify properties reserved for administrators. This is part of **Broken Object Property Level Authorization (BOPLA)**, previously discussed largely in terms of excessive data exposure and mass assignment. Tests must check both the request/response and the data state afterward; checking only the HTTP status code is not enough.

Within API Security, permissions must be enforced at the endpoint, object, and individual property levels. Successful authentication or permission to update a profile does not mean a user may update every property of that profile.

After completing this lesson, you will be able to:

- Distinguish object permissions from read/write permissions on individual properties.
- Identify properties accessible only to administrators or privileged services.
- Design negative tests for low-privilege users reading, writing, or bulk-submitting admin-only properties.
- Detect mass assignment, over-posting, and excessive data exposure.
- Verify that sensitive data is not modified, returned, or responsible for side effects after a rejected request.
- Build integration tests with Spring Boot to verify property authorization contracts.

## 1. What is property authorization?

Property authorization is the decision of whether a subject is permitted to read or modify a specific property of an object. An API may allow users to access their own profiles while restricting which fields can be read and written.

Example `UserProfile` object properties:

| Property | Regular user | Administrator | Trusted update source |
|---|---|---|---|
| `displayName` | Read and edit own profile | Read/edit within admin scope | User or admin per policy |
| `phoneNumber` | Read and edit own profile | Read/edit within admin scope | User or admin per policy |
| `role` | Cannot read or edit | Read/edit with appropriate admin permission | Administrative workflow |
| `accountStatus` | May read public status only; cannot edit | Modifiable per admin permission | Admin workflow / system jobs |
| `mfaEnabled` | May view status per policy; cannot toggle via profile update | Managed via separate verification flow | MFA workflow |
| `tenantId` | Cannot read or edit directly if unneeded by feature | Readable within granted scope; changed via special workflow | Tenant management system |
| `createdAt`, `updatedAt` | May be returned if needed; cannot edit | Typically still system-managed | Server |
| `passwordHash`, `resetToken` | Cannot read or write directly | Should not be returned directly to admins | Authentication service |

Read permission and write permission are two separate decisions. For example, a user may view their account status without being allowed to set `accountStatus` to `ACTIVE`; an administrator may read `role`, while only a specific admin group may edit roles. Certain sensitive properties such as `passwordHash` should never be returned even in administrative interfaces.

## 2. Identifying admin-only properties and risks

Admin-only properties are properties restricted by policy to administrators or a specific authoritative service. Do not compile this list solely from field names. Examine each property's impact and authoritative data source.

Common categories:

- **Permissions and identity:** `role`, `roles`, `permissions`, `isAdmin`, `ownerId`, `tenantId`.
- **Account state:** `accountStatus`, `locked`, `enabled`, `verified`, `suspendedAt`.
- **Financial and limits:** `creditLimit`, `balance`, `discountRate`, `approvedAmount`.
- **Business controls:** `approvalStatus`, `approvedBy`, `riskLevel`, `fraudFlags`.
- **Authentication and internal data:** `passwordHash`, `mfaSecret`, `resetToken`, `internalNotes`.
- **Audits and system metadata:** `createdBy`, `updatedBy`, `createdAt`, `version`.

Two vulnerability patterns commonly appear:

### 2.1. Mass assignment / over-posting

The client submits fields beyond permitted scope and the application binds the entire JSON payload into an entity or persistence object. For example, an endpoint designed to change display names still accepts `role`:

```http
PATCH /api/me HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token-user-thuong>

{
  "displayName": "Nguyen An",
  "role": "ADMIN",
  "isAdmin": true
}
```

If the server deserializes directly into the entity and persists it, both privileged fields can be updated unintentionally. Hiding these fields in the frontend does not prevent users from crafting requests.

### 2.2. Excessive data exposure

The API returns the full entity in the response even when the client needs only a few fields:

```json
{
  "id": "U-17",
  "displayName": "Nguyen An",
  "phoneNumber": "0900000000",
  "role": "ADMIN",
  "internalRiskScore": 87,
  "tenantId": "TENANT-SECRET"
}
```

Hiding fields in the UI does not remove the data from the response. Callers can inspect the JSON in the network inspector or call the API directly. Responses must be constructed from projections/DTOs aligned with the caller's read permissions.

## 3. Defining policy before writing tests

A test is only clear when you know exactly who can do what with which property. Define policy in terms of these components:

- **Subject:** regular user, support, admin, tenant admin, or service principal.
- **Action:** `read`, `create`, `update`, `delete`, or executing a state transition.
- **Object:** the user's own profile, another user's profile, an account, or a business resource.
- **Property:** the specific field being read or written.
- **Context:** tenant, ownership relationship, object state, verification step, or approval conditions.

Example policy:

```text
Regular user:
  ALLOW read  displayName, phoneNumber on own profile
  ALLOW write displayName, phoneNumber on own profile
  DENY  read  role, isAdmin, internalRiskScore
  DENY  write role, isAdmin, accountStatus, tenantId

Admin with user:manage permission:
  ALLOW read  role, accountStatus within assigned tenant/scope
  ALLOW write role, accountStatus per administrative workflow
  DENY  read  passwordHash, mfaSecret, resetToken
```

This is only an illustrative policy; systems must define policies per actual business requirements. Never grant read or write access to all properties merely because the caller holds the `ADMIN` role. Some fields must remain protected from all API responses or require specialized workflows.

In particular, test three layers separately:

1. Does the caller have permission on the object?
2. Does the caller have permission to use the endpoint/action?
3. Does the caller have permission to read or write each property in the payload/response?

For instance, a regular user is allowed to edit their own profile, so object-level authorization can PASS and action `profile:update` can PASS, yet the `role` property must still be denied.

## 4. Designing test datasets that prove the outcome

Create isolated fixtures so tests do not depend on real data:

| Test account | Permissions | Test object | Initial values |
|---|---|---|---|
| `user-low` | `profile:read`, `profile:update` | `user-low`'s profile | `role=CUSTOMER`, `accountStatus=ACTIVE` |
| `user-other` | `profile:read`, `profile:update` | `user-other`'s profile | `role=CUSTOMER` |
| `admin-test` | `user:read`, `user:manage` | Profiles within assigned scope | `role=ADMIN` or test admin role |

Save initial values of protected properties to compare after the request. Do not check only the response; re-read the state through a repository or appropriately privileged test API to confirm the database did not change.

Prepare objects in the same tenant and in different tenants if the application is multi-tenant. This helps distinguish property authorization failures from object authorization failures. The low-privilege test user must be authorized to update ordinary fields so the test proves the request was rejected due to the privileged field, not merely because the user lacked endpoint access.

Never use production admin accounts, real customer data, or real secrets in tests. Use reproducible, resettable fixtures so tests run independently.

## 5. Test matrix for low-privilege users vs. admin-only properties

For a low-privilege user, test at least the following cases:

| Category | Test operation | Expected outcome |
|---|---|---|
| Read profile | `GET` own profile | Contains allowed fields; omits forbidden `role`, `isAdmin`, or internal fields |
| Read other object | `GET` another user's profile | Denied per object policy; no properties leaked |
| Send privileged property | `PATCH` adding `role=ADMIN` | Rejected or field stripped per contract; role unchanged |
| Send admin flag | `POST`/`PATCH` adding `isAdmin=true` | Cannot elevate privileges; stored data unchanged |
| Modify state | Send `accountStatus=ACTIVE` or `locked=false` | Rejected if user lacks admin permissions |
| Modify tenant/owner | Send a different `tenantId` or `ownerId` | Rejected; object does not switch tenant/owner |
| Send mixed fields | Send both valid and admin-only fields | No privileged field applied; request behaves per clear contract |
| Send nested property | `{"security":{"isAdmin":true}}` | Does not bypass allowlist on nested objects |
| Send in array/batch | Update multiple users with a privileged field | Checked per object and per property; no unauthorized updates |
| Use `PUT` instead of `PATCH` | Send full representation containing `role` | Forbidden property remains unchanged |
| Use alternate endpoints | Import, bulk update, GraphQL mutation | Property policy enforced consistently |
| Read lists/exports | List, search, CSV, or reports | Returns no admin-only properties |

For each case, verify:

- HTTP status and error structure match the contract.
- Forbidden properties remain unchanged in the database.
- The response does not echo back the privileged value as though the update succeeded.
- No side effects occur, such as granting permissions, sending admin notifications, or emitting false success audit events.
- Logs/audits record the denial if it is a sensitive operation, without storing tokens or secret payloads.

## 6. Choosing API behavior when clients submit unauthorized properties

An API should have a consistent contract when a caller sends out-of-scope fields. Two common approaches exist:

**Reject the request:** return `400 Bad Request` or `422 Unprocessable Content` if the field is not in the permitted schema; return `403 Forbidden` if policy determines the caller lacks permission to update that property. This is usually the clearest choice for privileged fields because the client learns the request was not accepted.

**Ignore forbidden fields:** the API applies only permitted fields and ignores others. If choosing this option, ensure forbidden fields are never persisted, never echoed in responses, and the behavior is clearly documented in API docs. Because this can mislead clients into thinking the update succeeded, weigh it carefully.

No single status code fits every contract. What matters is locking the chosen behavior in tests. For example, if the API specifies rejecting `role`, tests must assert the agreed status code and confirm `role` did not change. If the API specifies ignoring the field, tests must confirm valid fields updated while `role` did not change.

For authorization failures on an entire object, `403` or `404` may be used depending on resource-hiding policy. For property errors, avoid returning internal details such as the full list of administrative fields if doing so reveals sensitive design details; a generic message like `Property is not allowed` is usually sufficient for clients.

## 7. Preventing mass assignment with DTOs and allowlists

Do not accept persistence entities in requests:

```java
// Avoid: clients can supply additional fields present on the entity.
@PatchMapping("/me")
public UserProfile update(@RequestBody UserProfile profile) {
    return repository.save(profile);
}
```

Instead, define a dedicated DTO for fields the user is permitted to update:

```java
public record UpdateMyProfileRequest(
        @NotBlank @Size(max = 80) String displayName,
        @Pattern(regexp = "^[0-9+ -]{8,20}$") String phoneNumber) {
}
```

The service assigns only fields present in the DTO:

```java
@Transactional
public UserProfileResponse updateMyProfile(
        UpdateMyProfileRequest request,
        ApiPrincipal actor) {

    UserProfile profile = repository
            .findByIdAndTenantId(actor.userId(), actor.tenantId())
            .orElseThrow(ProfileNotFoundException::new);

    profile.changeDisplayName(request.displayName());
    profile.changePhoneNumber(request.phoneNumber());

    return UserProfileResponse.from(profile);
}
```

The DTO does not contain `role`, `isAdmin`, `tenantId`, `accountStatus`, or `createdAt`, so regular endpoints provide no path to bind those fields directly. `actor.userId()` and `actor.tenantId()` must come from the trusted principal, never from the request body.

For administrative endpoints, use dedicated request DTOs and explicit permission checks:

```java
public record AdminUpdateUserRequest(
        @NotNull UserRole role,
        @NotNull AccountStatus accountStatus) {
}

@PatchMapping("/admin/users/{id}")
@PreAuthorize("hasAuthority('user:manage')")
public UserAdminResponse updateUserAsAdmin(
        @PathVariable UUID id,
        @Valid @RequestBody AdminUpdateUserRequest request) {
    return adminUserService.updateManagedFields(id, request);
}
```

This example still needs checks that the administrator has permission over the right user/tenant and may change each property in the current context. The `user:manage` authority should not automatically permit every action across every tenant.

## 8. Controlling properties in responses

Create response DTOs aligned with their intended purpose. Example:

```java
public record MyProfileResponse(
        UUID id,
        String displayName,
        String phoneNumber,
        AccountStatusView accountStatus) {
}

public record AdminUserResponse(
        UUID id,
        String displayName,
        String phoneNumber,
        UserRole role,
        AccountStatus accountStatus) {
}
```

`MyProfileResponse` contains only fields a user can read. `AdminUserResponse` is intended for administrative endpoints after authorization checks. Do not return entities directly or use one giant DTO hoping the frontend hides fields.

`GET` tests must assert both fields that must exist and fields that must not exist:

```java
mockMvc.perform(get("/api/me"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.displayName").exists())
    .andExpect(jsonPath("$.role").doesNotExist())
    .andExpect(jsonPath("$.isAdmin").doesNotExist())
    .andExpect(jsonPath("$.passwordHash").doesNotExist());
```

Test responses across multiple access paths: detail, list, search, export, nested resources, GraphQL, caches, and error messages. A safe detail endpoint does not guarantee that list or export endpoints are safe.

## 9. Writing integration tests with Spring Boot

The example below assumes the API contract allows regular users to update `displayName`, while sending `role` causes the request to be rejected with `400 Bad Request`. The repository allows re-reading the profile to verify persisted state.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProfilePropertyAuthorizationIT {

    @Autowired MockMvc mockMvc;
    @Autowired UserProfileRepository repository;

    @Test
    @WithMockUser(username = "user-low", authorities = {
            "profile:read", "profile:update"
    })
    void lowPrivilegeUserCannotSetAdminOnlyRole() throws Exception {
        UUID userId = TestUsers.LOW_PRIVILEGE_ID;

        mockMvc.perform(patch("/api/me")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "displayName": "An Nguyen",
                      "role": "ADMIN"
                    }
                    """))
            .andExpect(status().isBadRequest());

        UserProfile saved = repository.findById(userId).orElseThrow();
        assertThat(saved.getRole()).isEqualTo(UserRole.CUSTOMER);
        assertThat(saved.getDisplayName()).isEqualTo("Original Name");
    }
}
```

This test proves that a user permitted to edit their profile still cannot change their role. Because the example adopts a contract that rejects the entire request, both `role` and `displayName` must remain unchanged. If the API is designed to ignore forbidden fields, the name may update while `role` stays unchanged; in that case, write separate tests for the status code and field-ignoring behavior. Do not mix two contracts in the same test.

The snippet assumes fixture `user-low` was created with a fixed ID and the controller maps the username in the test security context to that profile. If the application uses `@AuthenticationPrincipal ApiPrincipal`, default `@WithMockUser` does not create that principal type; use a custom `@WithSecurityContext` or test security context factory to construct a principal with user ID, tenant, and authorities matching production requests.

Example test confirming responses do not leak properties:

```java
@Test
@WithMockUser(username = "user-low", authorities = "profile:read")
void lowPrivilegeUserDoesNotReceiveAdminOnlyProperties() throws Exception {
    mockMvc.perform(get("/api/me"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.displayName").exists())
        .andExpect(jsonPath("$.role").doesNotExist())
        .andExpect(jsonPath("$.isAdmin").doesNotExist())
        .andExpect(jsonPath("$.internalRiskScore").doesNotExist());
}
```

Example test verifying administrative permissions work properly:

```java
@Test
@WithMockUser(username = "admin-test", authorities = "user:manage")
void adminWithManagePermissionCanUpdateRoleInAllowedScope() throws Exception {
    mockMvc.perform(patch("/api/admin/users/{id}", TestUsers.TARGET_ID)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                { "role": "SUPPORT", "accountStatus": "ACTIVE" }
                """))
        .andExpect(status().isOk());

    UserProfile saved = repository.findById(TestUsers.TARGET_ID).orElseThrow();
    assertThat(saved.getRole()).isEqualTo(UserRole.SUPPORT);
}
```

The admin test only proves granted permissions work within the fixture's scope; you also need tests where an admin in another tenant or without `user:manage` is denied. Never use this positive test as a substitute for low-privilege negative tests.

## 10. Test variants easily overlooked

A good test suite does not try only a simple `{"role":"ADMIN"}` payload. Consider data paths that frameworks and applications may handle differently:

| Variant | Example | What to verify |
|---|---|---|
| `PUT` instead of `PATCH` | Send full profile including `role` | Privileged field is not written |
| `POST` object creation | Send `ownerId`, `tenantId`, `createdBy` | Server sets system fields itself |
| Nested object | `{"security":{"isAdmin":true}}` | Does not slip through nested DTOs |
| Array | `{"users":[{"id":"...","role":"ADMIN"}]}` | Every element is controlled |
| Batch import | CSV containing a `role` column | Import does not write forbidden fields |
| JSON Patch | `replace /role` | Forbidden path must be rejected |
| JSON Merge Patch | `{"role":"ADMIN"}` | Forbidden field is not applied |
| GraphQL mutation | `updateUser(role: ADMIN)` | Resolver checks property permissions |
| Query/filter | Filter by `internalRiskScore` | Do not allow inferring forbidden data via filtering/sorting |
| Export/report | CSV containing `tenantId` or `riskScore` columns | Exports only fields the caller can read |
| Null/default fields | `{"role":null}` or omitted field | Does not accidentally reset privileged fields |
| Duplicate keys | JSON containing two `role` keys | Parser and validator handle consistently; never rely on undefined behavior |

With JSON Patch, allowlist both operations and paths. Do not check only top-level keys; paths like `/security/isAdmin`, `/permissions/0`, or `/members/0/role` also require policy checks. With filtering/sorting, omitting a field from the response is insufficient if users can infer its value through result ordering or query matches.

## 11. Checking state and side effects after denial

A request may return `403` after already writing data prior to the permission check. Therefore, tests must verify post-request state:

1. Read and save a snapshot of sensitive properties before the request.
2. Send the request as a low-privilege principal with a privileged field.
3. Verify status and response match the contract.
4. Re-read the object via repository or an appropriately privileged test fixture.
5. Compare sensitive properties against the initial snapshot.
6. Inspect audits/events/queues if the operation could trigger side effects.

For example, if a user sends `accountStatus=ACTIVE` to unlock an account, tests should confirm no `AccountUnlocked` event was emitted, no unlock notification was sent, and the status stayed unchanged. If the API writes denial audits, the audit event must clearly distinguish `DENY` from a successful update.

For multi-step transactions, verify rollback or atomicity. A rejected field must not leave other fields or related tables partially modified in violation of the contract.

## 12. Status codes and error messages

Select status codes based on error type and API contract:

- `400 Bad Request`: payload fails schema validation or contains fields outside the endpoint's accepted list.
- `403 Forbidden`: caller is authenticated, but policy forbids reading/writing the property.
- `404 Not Found`: used when policy requires hiding objects outside the caller's scope.
- `409 Conflict`: change conflicts with current state or business rules.
- `422 Unprocessable Content`: syntactically valid content that violates published processing rules.

Do not return errors revealing the entire list of admin-only properties, internal structures, or secret field names unnecessarily. A stable error code such as `PROPERTY_NOT_ALLOWED` with a generic message is sufficient. Internal logs may capture more detail, but must restrict access and avoid storing secrets or full personal data.

## 13. Pre-release checklist

- [ ] Identified sensitive properties and the authoritative data source for each field.
- [ ] Separated property read permissions and property write permissions.
- [ ] Low-privilege test user can act on ordinary objects to isolate property authorization testing.
- [ ] Request DTOs/allowlists never bind admin-only properties directly into entities.
- [ ] Nested DTOs, arrays, batches, imports, and patch documents also enforce allowlists.
- [ ] Response DTOs do not return properties the caller is unauthorized to read.
- [ ] Tests cover low-privilege users sending `role`, `isAdmin`, `accountStatus`, `tenantId`, and similar privileged fields.
- [ ] Tests cover low-privilege users reading detail, list, search, export, and alternate endpoints.
- [ ] Tests verify valid admins succeed and out-of-scope admins are denied.
- [ ] After rejected requests, the database, events, queues, and side effects remain unchanged per contract.
- [ ] Status codes and errors are consistent without exposing sensitive data.
- [ ] Appropriate auditing/logging is present and excludes tokens or secrets.
- [ ] Tests run against dedicated fixtures without production accounts or data.

## Conclusion

Testing low-privilege users against admin-only properties must prove two things: a low-privilege user cannot read privileged properties, and cannot modify those properties through any request path. Verify request/response payloads, database state, and side effects; use DTOs/allowlists for writes, projections for reads, and dedicated policies for administrative actions. Permission on an object or endpoint never automatically grants permission on every property of that object.
