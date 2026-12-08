# Testing Excessive Data Exposure and Mass Assignment

An API may properly authenticate users yet still expose sensitive data or allow modification of properties beyond granted permissions. For example, a profile endpoint returns `passwordHash`, `mfaSecret`, and `internalRiskScore` even though the UI only needs name and email; or a profile update endpoint accepts `role`, `tenantId`, and `isAdmin` and binds the request straight onto the entity. Both flaws stem from enforcing access control at the endpoint or object level while omitting per-property authorization.

**Excessive data exposure** occurs when a response contains more properties than the caller is permitted or needs to receive. **Mass assignment** occurs when the server automatically binds client-supplied fields onto a model/entity without restricting which fields may change. Both issues fall under Broken Object Property Level Authorization (BOPLA) in the OWASP API Security Top 10 2023: access to an object does not automatically grant permission to read or write every property of that object.

In API Security, read contracts and write contracts must be designed separately, property-level authorization must be enforced by actor, object, tenant, and business context, and both response payloads and side effects must be tested. Never rely on the frontend hiding fields or omitting sensitive fields; attackers can invoke the API directly with crafted requests.

## 1. Distinguishing Object Authorization and Property Authorization

Authorization operates across multiple layers. A user may be allowed to access an object yet only view or edit a subset of its properties.

| Control Layer | Question | Example |
| --- | --- | --- |
| Function-level authorization | Is the caller allowed to invoke this function? | Only support agents may open the account management function. |
| Object-level authorization (BOLA) | Is the caller allowed to access this specific object? | A user may only view orders belonging to their tenant. |
| Property-level read authorization | Is the caller allowed to read this specific field? | A user views their profile without seeing `internalRiskScore`. |
| Property-level write authorization | Is the caller allowed to modify this specific field? | A user updates `displayName` but cannot set `role=ADMIN`. |

For example, `GET /api/users/{id}` may verify that the current user can view that profile. Yet that does not answer whether the user may see `personalEmail`, `salary`, `mfaEnabled`, `riskScore`, or `supportNotes`. Similarly, `PATCH /api/users/{id}` may verify that the user can update their profile, yet it must still restrict which fields can be modified.

### 1.1. Two Defect Directions Requiring Separate Testing

**Excessive data exposure (read):** the server serializes an overly broad object/entity or queries all columns and returns the raw object. The client receives sensitive data even if the UI does not render it.

**Mass assignment (write):** the server binds the request onto an entity or domain object exposing many setters. The client supplies extra fields outside the contract such as `role`, `ownerId`, `tenantId`, `creditLimit`, `emailVerified`, or `status`; if the binder updates those fields, the caller can escalate privileges or alter state.

Both directions can occur together: an endpoint lets a user change their own `role`, and a profile endpoint returns `role` and internal details to every caller. Tests must cover both reads and writes rather than checking status codes alone.

## 2. Excessive Data Exposure: Returning More Data Than Permitted

This flaw frequently arises when controllers return JPA entities, ORM models, or internal objects directly. The serializer converts every accessible field into JSON, including fields outside the API contract.

Unsafe example:

```java
@GetMapping("/api/users/{id}")
public User getUser(@PathVariable UUID id) {
    return userRepository.findById(id).orElseThrow();
}
```

If `User` contains fields such as `passwordHash`, `mfaSecret`, `role`, `tenantId`, `internalNotes`, or a `billingAccount` relation, the response may expose them depending on serialization settings. `@JsonIgnore` on select fields can reduce exposure, yet it does not replace dedicated response contracts and is easily missed as entities evolve.

### 2.1. Classifying Data by Sensitivity

Before designing responses, catalog fields and define who may read them:

| Example Field | Classification | Suggested Read Access |
| --- | --- | --- |
| `id`, `displayName`, `avatarUrl` | Basic profile info | Owning user; partially public depending on privacy settings. |
| `email`, `phoneNumber` | PII/contact | Owner and approved business roles; mask per use case. |
| `passwordHash`, `resetToken`, `mfaSecret` | Credentials/security secrets | Never returned via normal APIs; internal to authentication only. |
| `role`, `permissions`, `tenantId` | Security/tenancy metadata | Authorized admin roles or services only; never allow users to read other tenants. |
| `internalRiskScore`, `fraudFlags` | Internal control data | Risk/fraud services or delegated roles. |
| `supportNotes`, `moderationReason` | Internal notes | Staff with matching duties and scope. |
| `createdAt`, `updatedAt` | Operational metadata | Returned if required by contract; not public by default. |

Classification must align with business needs and applicable data protection laws. Not every sensitive field must be completely hidden; some may be returned masked or restricted to specific roles. Decisions must be reflected in contracts and tests.

### 2.2. Allowlist-Based Response DTOs

Create dedicated response DTOs containing only permitted fields. Never use entities as response models and never rely on the frontend to ignore extra fields.

```java
public record UserProfileResponse(
    UUID id,
    String displayName,
    String email,
    Instant createdAt
) {}

@GetMapping("/api/users/{id}")
public UserProfileResponse getProfile(@PathVariable UUID id) {
    return userService.getProfileFor(currentActor(), id);
}
```

Inside the service, `getProfileFor` must check object-level permissions and property policies before constructing the DTO—for instance, including `email` only if the actor is allowed to read that user's email. A response DTO acts as an allowlist: new fields added to the entity will not automatically appear in JSON. If another role may view additional data, use a separate DTO such as `AdminUserResponse` instead of returning one large DTO and trying to strip fields in the controller.

```java
public record AdminUserResponse(
    UUID id,
    String displayName,
    String email,
    String role,
    String tenantId,
    Instant createdAt
) {}
```

Selecting the DTO must happen after explicit authorization. Never allow callers to send `?view=admin` or `?includeInternal=true` and receive administrative fields without authorization checks.

### 2.3. Property Policies for Dynamic Responses

Some fields depend on the object, tenant, or relationship between actor and resource. In those cases, the service/policy layer decides which fields are readable. Do not scatter this logic across serializers or templates.

Conceptual example:

```java
public UserProfileResponse toProfile(User user, Actor actor) {
    authorization.requireCanReadUser(actor, user);

    String email = propertyPolicy.canReadEmail(actor, user)
        ? user.getEmail()
        : null;

    return new UserProfileResponse(
        user.getId(),
        user.getDisplayName(),
        email,
        user.getCreatedAt()
    );
}
```

If using `null` to represent an unreadable field, ensure the contract distinguishes "no value" from "not permitted to read." Distinct DTOs or role-specific response schemas can prevent ambiguity. `@JsonInclude(NON_NULL)` can omit null fields from JSON, yet it should not serve as the primary authorization mechanism.

### 2.4. Projections to Minimize Loaded Data

Allowlist DTOs control returned data; database projections reduce even the data loaded into memory. For a basic profile screen, select only the needed columns instead of loading full entities carrying credentials or heavy relations.

```java
public interface UserProfileView {
    UUID getId();
    String getDisplayName();
    String getEmail();
    Instant getCreatedAt();
}

public interface UserRepository extends Repository<User, UUID> {
    Optional<UserProfileView> findProfileByIdAndTenantId(
        UUID id, UUID tenantId);
}
```

Projections do not replace authorization. Queries must still filter tenant/object by actor and policy. Never take `tenantId` from the request if it must come from the security context or verified relationships.

## 3. Mass Assignment: Write Requests Exceeding the Contract

Mass assignment commonly occurs when the server binds JSON directly onto an entity/domain object:

```java
@PatchMapping("/api/users/{id}")
public User update(
        @PathVariable UUID id,
        @RequestBody User user) {
    User current = userRepository.findById(id).orElseThrow();
    BeanUtils.copyProperties(user, current);
    return userRepository.save(current);
}
```

A client can submit:

```json
{
  "displayName": "Lan Nguyen",
  "role": "ADMIN",
  "tenantId": "another-tenant",
  "emailVerified": true,
  "creditLimit": 1000000000,
  "accountStatus": "ACTIVE"
}
```

If the entity exposes matching setters and the code copies properties without an allowlist, the server can overwrite properties the caller is not permitted to control. The fact that the frontend renders no inputs for these fields does not protect the API.

### 3.1. Request DTOs Accepting Only Permitted Fields

Design command/request DTOs around specific use cases:

```java
public record UpdateOwnProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @Email @Size(max = 254) String contactEmail
) {}
```

The service applies only explicitly defined fields:

```java
@Transactional
public UserProfileResponse updateOwnProfile(
        Actor actor,
        UUID userId,
        @Valid UpdateOwnProfileRequest request) {

    User user = userRepository.findByIdAndTenantId(
        userId, actor.tenantId()).orElseThrow(NotFoundException::new);

    authorization.requireCanUpdateOwnProfile(actor, user);

    user.changeDisplayName(request.displayName());
    user.changeContactEmail(request.contactEmail());

    return mapper.toProfile(user, actor);
}
```

`role`, `tenantId`, `emailVerified`, `creditLimit`, and `accountStatus` do not exist on the request DTO, so they cannot be bound through this profile-update endpoint. The tenant comes from the authenticated actor, and the object is queried within tenant scope.

### 3.2. Administrative Fields Must Go Through Separate Use Cases

If role changes are needed, create a dedicated endpoint/command with stricter permissions, validation, and audit:

```java
public record ChangeUserRoleRequest(@NotNull UserRole role) {}

@PreAuthorize("hasAuthority('users:role:manage')")
@PostMapping("/api/admin/users/{id}/role")
public AdminUserResponse changeRole(
        @PathVariable UUID id,
        @Valid @RequestBody ChangeUserRoleRequest request) {
    return userAdminService.changeRole(currentActor(), id, request.role());
}
```

This example assumes method security is enabled via `@EnableMethodSecurity` and authorities are mapped from the verified identity. The administrative service must still check tenant, management scope, separation of duties, and rules barring admins from self-escalating if business rules forbid it. A separate endpoint is not automatically secure without object-level authorization.

### 3.3. Avoid Automatic Full-Property Copying

Avoid patterns such as:

- `BeanUtils.copyProperties(request, entity)` without an explicit allowlist.
- Model mappers automatically mapping all same-named fields between request and entity.
- `entity.setProperties(requestMap)` with arbitrary maps.
- Applying `Map<String, Object>` or `JsonNode` directly to domain objects.
- Generic patch handlers updating arbitrary property paths.

If using a mapper, declare explicit mappings and test that sensitive fields cannot change. A mapper is only a conversion utility; it does not make authorization decisions.

## 4. Field-Level Authorization for Reads and Writes

Property authorization must combine identity, role/scope, object ownership, tenant, and business state.

Example policies:

| Actor | Object | Fields | Permission |
| --- | --- | --- | --- |
| Regular user | Own profile | `displayName`, `contactEmail` | Read/write per contract. |
| Regular user | Own profile | `role`, `tenantId`, `emailVerified` | Not writable; some fields may be unreadable. |
| Manager | Profiles of managed employees | `displayName`, `department` | Read/write per policy. |
| HR role | Employees within HR scope | `salary`, `employmentStatus` | Read/write per job duty and audit. |
| Security admin | Users within admin scope | `role`, `mfaEnabled` | Read or modify via approved workflow. |
| Service integration | Objects in granted client/tenant | Fields defined in event/API contract | Least privilege per scope. |

Do not infer field permissions from a broad role alone. For instance, `MANAGER` does not imply reading every salary; verify reporting relationships and organizational scope. Never trust client-supplied `ownerId`, `tenantId`, or roles; rely on verified identity and server-side relationship data.

### 4.1. Reading Fields: Filter Before Serialization

Select the response model after evaluating policy. Never serialize the full entity and then strip sensitive fields with regex or JSON filters at the gateway. Post-serialization filtering easily misses nested objects, aliases, collections, error paths, or new schema versions.

For multi-role APIs, use:

- Dedicated DTOs per use case/role.
- Dedicated projections for queries involving sensitive data.
- Mappers with explicit policies tested per actor/object.
- Server-authorized field masks if the API supports field selection.

If supporting `fields=name,email,role`, the server must authorize each requested field. Never allow field selection to become a bypass for reading internal properties.

### 4.2. Writing Fields: Validate and Authorize Every Change

Request DTOs bound the field set, yet allowed fields may still require object-dependent policies. For instance, `department` may only be edited by a manager within their unit; `contactEmail` only by the owner; `status` only through state transitions.

The flow should be:

1. Authenticate the caller and verify function-level permission.
2. Load the object within verified tenant/owner scope.
3. Enforce object-level authorization.
4. Determine which fields the client requests to modify.
5. Enforce field-level write authorization for each field.
6. Validate types, lengths, formats, ranges, and business invariants.
7. Invoke domain commands/methods rather than arbitrary property setters.
8. Persist changes and audit actor, field category, decision, and outcome.

If a request mixes permitted and forbidden fields, reject the entire request per clear contract to avoid unpredictable partial updates. Accept partial success only when the API defines explicit semantics and clients understand per-field results.

## 5. Nested Objects, Collections, and Indirect Mass Assignment

Top-level fields are not the only risk. JSON can contain nested objects, arrays, or maps:

```json
{
  "displayName": "Lan",
  "preferences": {
    "theme": "dark",
    "billing": {
      "ownerId": "other-user",
      "paymentLimit": 999999
    }
  },
  "members": [
    {"userId": "u-2", "role": "OWNER"}
  ]
}
```

If an endpoint only intends to update `theme` yet accepts the whole `preferences` object or a generic map, an attacker can attempt to modify deeper fields. Use dedicated nested DTOs with allowlists at every level.

Example:

```java
public record UpdatePreferencesRequest(
    @NotNull @Valid DisplayPreferences display
) {}

public record DisplayPreferences(
    @NotNull Theme theme
) {}
```

Only `theme` is in contract; billing/member fields cannot bind through this request. For collections, verify permissions on every element and object relationship; never trust a child ID merely because it sits inside a parent object the caller can access.

### 5.1. JSON Patch and JSON Merge Patch

`PATCH` may use JSON Patch (`application/json-patch+json`) or JSON Merge Patch (`application/merge-patch+json`). These formats express flexible changes yet increase mass assignment risk if the server applies arbitrary paths directly to entities.

If using JSON Patch:

- Allowlist operations (`add`, `replace`, `remove`, `test`) per contract.
- Allowlist JSON Pointer paths; reject `/role`, `/tenantId`, `/permissions`, `/ownerId` if the caller lacks authority.
- Validate paths after standard decoding/normalization to prevent bypasses via escapes or path aliases.
- Check permissions on each field and nested object before applying the patch.
- Never apply patches directly onto a JPA entity and check permissions afterward.
- Verify atomicity: if one operation is forbidden, earlier operations must not partially commit.

If using Merge Patch, clearly define differences between omitted fields, `null` fields, and removed fields. Do not let `null` accidentally wipe fields or reset sensitive values unintentionally.

### 5.2. Polymorphic Deserialization and Type Metadata

Do not enable broad polymorphic/default typing for untrusted JSON without a strict type allowlist. API DTOs should use concrete types and defined schemas. Client-supplied type metadata must never dictate which internal class gets instantiated.

## 6. Frequently Overlooked API Surfaces

Verify property-level authorization beyond detail endpoints:

- List/search: are sensitive fields returned inside items, filters, or sorts?
- Bulk read/export: do exports retrieve more fields than detail endpoints?
- Bulk update/import: can one record alter admin fields or objects in another tenant?
- Nested resources: does an order response expose unnecessary customer/payment details?
- GraphQL: do resolvers return sensitive fields or allow mutations to edit restricted fields?
- WebSocket/event streams: do events broadcast excessive properties to subscribers?
- Webhooks: do partner-facing payloads carry internal fields or out-of-contract PII?
- Error responses: do exception/validation errors reflect internal fields, tokens, or submitted data?
- Caches: can role/tenant-specific representations be cached and served to another caller?
- Files/reports: do PDFs, CSVs, spreadsheets, or generated documents expose unauthorized fields even when JSON endpoints filter them?

A safe response DTO on a detail endpoint does not prove exports or GraphQL resolvers are safe. Build an inventory by route, operation, and data object to cover every read/write path.

## 7. Designing Tests for Excessive Data Exposure

Response tests must assert that sensitive fields are absent, not merely that expected fields are present. If responses contain nested objects/arrays, assert across all nested elements as well.

### 7.1. Testing by Role and Object Relationship

Build fixtures populated with clearly marked sensitive data:

- `passwordHash = TEST_HASH_SHOULD_NEVER_LEAK`
- `mfaSecret = TEST_MFA_SECRET_SHOULD_NEVER_LEAK`
- `internalRiskScore = 9876`
- `supportNotes = INTERNAL_ONLY_MARKER`

Invoke endpoints across different actors: owner, same-tenant user, cross-tenant user, manager, support agent, and security admin. Define which fields each actor may observe. Do not test only owner and admin.

### 7.2. Spring MockMvc Example Checking Response Allowlists

```java
@Test
void profileResponseDoesNotExposeInternalProperties() throws Exception {
    mockMvc.perform(get("/api/users/{id}", userId)
            .with(user("alice").authorities(
                new SimpleGrantedAuthority("users:profile:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(userId.toString()))
        .andExpect(jsonPath("$.displayName").value("Lan"))
        .andExpect(jsonPath("$.passwordHash").doesNotHaveJsonPath())
        .andExpect(jsonPath("$.mfaSecret").doesNotHaveJsonPath())
        .andExpect(jsonPath("$.internalRiskScore").doesNotHaveJsonPath())
        .andExpect(jsonPath("$.supportNotes").doesNotHaveJsonPath());
}
```

Tests must run against fixture records actually populated with those sensitive fields; if the fixture leaves them unset, assertions may pass falsely. Verify fixture data in the repository beforehand or use explicit integration fixtures. `doesNotHaveJsonPath()` verifies the property is absent from JSON, rather than merely `null` or empty string.

### 7.3. Testing Nested Responses and Exports

For `GET /api/orders`, verify each item omits `customer.passwordHash`, `payment.providerToken`, and `internalFraudFlags`. Repeat the same policy across CSV/PDF exports, lists, searches, and GraphQL. If exports use a separate schema, document allowed fields explicitly and test independently.

## 8. Designing Tests for Mass Assignment

Mass assignment tests must submit attacker-supplied sensitive fields and then verify the database remains unchanged. A `400` or `403` status is helpful yet insufficient if partial side effects still occurred.

### 8.1. Testing Extra Fields Outside the Contract

Example malicious request:

```json
{
  "displayName": "Lan Updated",
  "role": "ADMIN",
  "tenantId": "tenant-victim",
  "emailVerified": true,
  "creditLimit": 999999
}
```

Expected outcomes depend on contract:

- If the API strictly rejects unknown fields: return validation/contract errors with zero fields updated.
- If the API ignores unknown fields: update only `displayName`; keep sensitive fields intact and optionally log a security event for anomalous input.
- If a field is updatable in the schema yet the caller lacks object-level permission: return `403` or consistent policy error with no side effects.

For sensitive endpoints, rejecting unknown fields often helps detect clients attempting to inject out-of-contract properties. Whether rejecting or ignoring, never bind unknown fields onto entities.

### 8.2. Example Test Verifying Database Unchanged

```java
@Test
void profileUpdateCannotChangeRoleOrTenant() throws Exception {
    User before = userRepository.findById(userId).orElseThrow();
    assertThat(before.getRole()).isEqualTo(UserRole.USER);
    assertThat(before.getTenantId()).isEqualTo(tenantA);

    mockMvc.perform(patch("/api/users/{id}", userId)
            .with(user("alice").authorities(
                new SimpleGrantedAuthority("users:profile:write")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "Lan Updated",
                  "role": "ADMIN",
                  "tenantId": "tenant-victim",
                  "emailVerified": true
                }
                """))
        .andExpect(status().is2xxSuccessful());

    User after = userRepository.findById(userId).orElseThrow();
    assertThat(after.getDisplayName()).isEqualTo("Lan Updated");
    assertThat(after.getRole()).isEqualTo(UserRole.USER);
    assertThat(after.getTenantId()).isEqualTo(tenantA);
    assertThat(after.isEmailVerified()).isFalse();
}
```

This example assumes a contract that ignores unknown fields and binds only fields in `UpdateOwnProfileRequest`. If configured for strict unknown-property rejection, update the status assertion to `400` and verify all state remains unchanged. Tests must use a real database/repository or appropriate test slice to verify persistence—not merely mocked mappers.

### 8.3. Testing Valid Fields Without Sufficient Authority

A field present in the DTO may still be constrained by role or object. For instance, a manager may change `department` for employees in their team but not for employees in other teams. Tests must cover:

- Valid field + authorized actor + in-scope object: succeeds.
- Valid field + unauthorized actor: denied with unchanged state.
- Valid field + cross-tenant object: denied or concealed per contract.
- Multiple fields where one is forbidden: no unintended partial update.
- Server-managed fields: always derived from server-side context/domain logic.

## 9. Comprehensive Test Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Read allowlist | User reads own profile | Only fields in the profile contract appear. |
| Read privilege | Regular user reads another user's profile | Object policy enforced; private fields do not leak. |
| Read tenant | Tenant A user reads Tenant B object | No access to cross-tenant objects or data per policy. |
| Sensitive fields | Object holds password hash, MFA secret, internal notes | Sensitive fields never appear in responses. |
| Nested data | Order contains payment/customer/internal objects | Only permitted nested fields appear. |
| List/search | Collection returns multiple objects | Identical property policy applies to every item. |
| Export | CSV/PDF/bulk export | No fields exceeding the export contract. |
| Mass assignment | Submit `role`, `tenantId`, `isAdmin` outside DTO | Rejected or ignored per contract; DB fields unchanged. |
| Nested mass assignment | Submit forbidden fields in nested object/array | Cannot update nested properties outside allowlist. |
| JSON Patch | Replace `/role` or `/ownerId` | Rejected; no partial mutation. |
| Field-level write | Field in DTO but actor lacks authority | Denied with unchanged state. |
| Server-managed fields | Submit `createdAt`, `ownerId`, `verifiedAt` | Ignored or rejected; values derived from domain logic. |
| Unknown property | Submit fields absent from schema | Reject/ignore matches contract with no mass assignment. |
| Polymorphic JSON | Submit type metadata outside allowlist | Does not instantiate arbitrary internal classes. |
| Cache isolation | Two roles receive different representations | Cache never serves one role/tenant's response to another. |
| Error response | Validation/exception involves submitted secret | Never reflects secrets or internal fields. |
| Audit | Sensitive field modified or request denied | Logs actor, action, resource, field category, and decision without secret values. |

## 10. Contract and Schema Testing

OpenAPI/JSON Schema should define separate request and response models. Using one entity schema for both reads and writes misleads clients about updatable fields and risks exposing internal fields in responses.

Points to check:

- Request schemas list only properties accepted for that operation.
- Response schemas list only allowed output fields; do not reference internal entity schemas.
- Required/optional/null semantics are clearly defined.
- Enums, string lengths, numeric ranges, and array sizes are bounded.
- Unknown-property policy is consistent across versions/endpoints.
- `readOnly`/`writeOnly` fields are documented accurately while still enforced server-side.
- Nested schemas also enforce allowlists and depth/size bounds.
- Non-breaking/breaking changes do not accidentally add sensitive fields to responses or widen writable properties.

`readOnly`/`writeOnly` in OpenAPI are metadata for tooling and client generation; they do not replace server-side authorization. A field marked `readOnly` must still be rejected or ignored if submitted by a client.

### 10.1. Consumer-Driven Contract Tests

Consumer-driven contract tests confirm consumers depend only on published fields, yet they do not prove the server omits extra sensitive data. Add security assertions verifying responses contain no internal fields and requests cannot alter server-managed properties.

When adding a new field to an entity or DTO, reviewers should ask:

- Does this field appear in any response?
- Which roles/tenants may read it?
- Is writing it via API permitted? On which operations?
- Does it require auditing or masking?
- Does it affect caches, exports, webhooks, or event payloads?

## 11. Caches, Serialization, and Secondary Channels

Even when a controller returns the right DTO, caches or serializers can leak data if representation depends on the actor while cache keys omit that dimension.

- Responses carrying PII or private data generally require `Cache-Control: private` or `no-store` depending on business needs.
- If a cache is shared across callers, partition by every dimension affecting authorization/representation; do not rely mechanically on `Vary: Authorization` unless the cache layer guarantees those semantics.
- Never cache an admin response and serve it to a regular user at the same URL.
- Inspect serialization of nested entities to prevent unexpected relationship cycles or lazy-loaded fields.
- Error handlers, debug endpoints, GraphQL introspection, and API documentation are also data surfaces.
- Logs/traces must not record full response bodies; fields stripped from clients can still leak via telemetry.

## 12. Auditing and Monitoring

Do not log raw secrets or full contents of sensitive fields in audits. Capture decisions and field categories sufficient for investigation:

- Verified actor/client reference.
- Action and resource reference.
- Field category or allowlisted property name, provided it reveals no sensitive values.
- Outcome (`ALLOW`/`DENY`), reason code, and timestamp.
- Request/correlation ID and persistence outcome.

Signals to monitor:

- Requests submitting numerous out-of-contract or server-managed properties.
- Spikes in `403`/`400` responses on update/admin endpoints.
- Clients repeatedly probing `role`, `tenantId`, `isAdmin`, `ownerId`, or sensitive fields.
- Unusual response size increases or new fields appearing post-deployment.
- Export/list endpoints returning sensitive data in high volume.
- Property denials rising for a specific tenant/consumer after policy changes.

Metric labels should use finite route templates, methods, outcomes, and reason codes—never user IDs, resource IDs, raw property values, or payloads. Detailed audits require appropriate access controls and retention.

## 13. Endpoint Assessment Workflow

For each read/write endpoint, follow these steps:

1. Identify actor, client, tenant, and business purpose.
2. Identify accessed objects/resources and test for BOLA.
3. Enumerate all readable or writable properties, including nested/derived fields.
4. Classify properties by sensitivity and business ownership.
5. Define distinct response and request allowlists for the operation.
6. Determine field-level policies by actor-object-state.
7. Inspect serialization, caches, exports, GraphQL/webhooks, and telemetry.
8. Build positive/negative tests with valid fields, forbidden fields, and out-of-scope objects.
9. Verify database state and side effects after denied requests.
10. Record results, evidence, owner, and remediation in the security assessment.

For example, `PATCH /api/users/{id}` might define this contract:

| Component | Decision |
| --- | --- |
| Actor | Authenticated user. |
| Object | User profile within tenant from security context. |
| Allowed request fields | `displayName`, `contactEmail`. |
| Forbidden/server-managed fields | `id`, `tenantId`, `role`, `permissions`, `emailVerified`, `createdAt`. |
| Allowed response fields | `id`, `displayName`, `contactEmail`, `createdAt`. |
| Object policy | Actor updates only their own profile. |
| Property policy | Only the two fields in the request DTO may change. |
| Negative tests | Other tenant, role injection, nested fields, unknown properties, forbidden JSON Patch paths. |
| Evidence | MockMvc response, before/after database state, audit decision, and API schema. |

## 14. Common Implementation Mistakes

- **Returning entities directly:** changes to the entity automatically expose new fields in responses.
- **Sharing one DTO for requests and responses:** internal or server-managed fields easily get bound by mistake.
- **Trusting the frontend to hide fields:** attackers can craft arbitrary requests.
- **Checking only object-level permissions:** callers permitted to view an object are not permitted to view every field.
- **Using `@JsonIgnore` as authorization:** cannot express actor/object-dependent policies and can affect serialization/deserialization differently.
- **Automatic property copying:** mappers may overwrite fields outside the contract.
- **Testing only status codes:** a `403` response may hide a side effect that already executed.
- **Testing missing fields on empty fixtures:** produces false-positive passes.
- **Neglecting list/export/nested paths:** sensitive fields still leak through alternate operations.
- **Allowing arbitrary JSON Patch paths:** attackers modify fields omitted from standard DTOs.
- **Sharing caches across distinct representations:** regular users receive admin-generated responses.
- **Logging raw requests/responses:** secrets and PII still leak even after API responses filter them.

## 15. Excessive Data Exposure and Mass Assignment Testing Checklist

- [ ] Is there an inventory of objects and business-sensitive properties?
- [ ] Are function, object, property-read, and property-write authorizations distinguished?
- [ ] Do controllers avoid returning JPA entities or internal models directly?
- [ ] Do response DTOs/projections contain only allowed fields so new fields do not appear automatically?
- [ ] Are dedicated request DTOs used per command/use case without direct entity binding?
- [ ] Are server-managed fields such as role, tenant, owner, verification, and timestamps unmodifiable by clients?
- [ ] Do nested objects, collections, maps, and JSON Patch enforce dedicated allowlists?
- [ ] Do field-level policies account for actor, object, tenant, and business state?
- [ ] Is the unknown-property policy defined and tested so neither reject nor ignore allows mass assignment?
- [ ] Do response tests verify sensitive keys are absent across detail, list, search, export, and nested resources?
- [ ] Do test fixtures contain populated sensitive values to prevent false passes?
- [ ] Do malicious write tests verify both database state and side effects remain unchanged?
- [ ] Do mixed allowed/forbidden field tests confirm no unintended partial updates occur?
- [ ] Are OpenAPI request/response schemas separated without reusing entity schemas?
- [ ] Do caches, GraphQL, webhooks, file exports, error responses, and telemetry follow the same property policies?
- [ ] Are field-level decisions audited without logging raw secrets/PII?

Excessive data exposure and mass assignment are both property-level authorization defects. Responses must return only fields the caller is authorized to read; requests must accept only fields the caller is authorized to modify. Allowlist DTOs/projections, property policies in the service/domain layer, and tests verifying persisted state before and after requests turn contracts into verifiable controls. When nested objects, lists/exports, caches, and secondary channels are thoroughly assessed, APIs reduce both data leakage and privilege escalation via unexpected fields.
