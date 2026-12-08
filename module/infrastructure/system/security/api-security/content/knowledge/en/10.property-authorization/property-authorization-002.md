# Allowlisting Readable and Writable Fields

An endpoint may authenticate a user and verify that they are accessing the right object, yet still expose or allow modification of unauthorized properties. For example, a customer is permitted to view their own profile, but the response also returns `riskScore` and `internalNote`; or a customer is allowed to update their display name, but the request can include `role`, `tenantId`, or `emailVerified` to alter administrative data.

This is a property-level authorization problem. You must explicitly define which fields are readable and which fields are writable for each operation, principal, resource, and business context. Allowlisting turns that decision into an explicit rule: only approved fields may be included in a response or applied to data.

In the `SECURITY_API_SECURITY` module, API security is designed per endpoint, data object, and business flow. Checking permissions only at the route or object level is therefore insufficient. Every API must control the data it returns, the data it accepts, and the nested properties that can be modified.

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why object access does not grant permission to read or modify every field on that object.
- Design separate read allowlists and write allowlists by operation, principal, and resource.
- Distinguish between unauthorized fields, omitted fields, and `null` values.
- Safely handle mass assignment, over-posting, excessive data exposure, and nested properties.
- Apply allowlists to `POST`, `PUT`, `PATCH`, JSON Patch, exports, and response projections.
- Combine property authorization with object authorization, tenant isolation, and business state.
- Write negative tests proving that sensitive fields cannot be read or modified outside authorized permissions.

## 1. What is property-level authorization?

Property-level authorization is the decision of whether a principal is permitted to read or modify a specific property of a resource. This decision is more granular than endpoint invocation permissions and object access permissions.

Example with a customer profile:

| Field | Customer | Support agent | Administrator |
|---|---|---|---|
| `displayName` | Read, edit own | Read, edit when assigned to support | Read, edit within admin scope |
| `email` | Read; request change via verification flow | Partial read per assignment | Read, edit per permission and audit |
| `phoneNumber` | Read, request change via verification flow | Partial read | Read, edit per permission |
| `role` | No read, no edit | No edit | Only granted roles may change |
| `tenantId` | No edit | No direct edit | Dedicated administrative operations only |
| `riskScore` | No read, no edit | Read-only if task permits | Read per dedicated permission |
| `internalNote` | No read, no edit | Read, add, or edit within ticket scope | Read, edit per admin permission |

This table is only an example. Actual permissions depend on your system's data policies and business logic. Crucially, read permissions and write permissions must be defined independently. An agent may be allowed to view `riskScore` to handle an alert without being allowed to change that score. A user may edit `displayName` without being allowed to edit `emailVerified`.

### 1.1. Three control layers that must work together

A request typically requires at least three decisions:

1. **Function authorization:** Is the principal allowed to call this action/endpoint? For example, having `customer:update-profile`.
2. **Object authorization:** Is the principal allowed to operate on this specific customer profile? For example, the profile belongs to a user or tenant the principal can access.
3. **Property authorization:** Is the principal allowed to read or write each field in this operation? For example, editing `displayName` is allowed, but editing `role` is not.

In addition, the service must check state and business preconditions. Even with permission to edit an address, a user may not be allowed to modify it after the order has been handed over to the shipping carrier.

```mermaid
flowchart TD
    A[Receive request] --> B[Authenticate principal]
    B --> C[Check function authorization]
    C --> D[Check object and tenant authorization]
    D --> E[Check field allowlist for operation]
    E --> F[Validation and business preconditions]
    F --> G[Read projection or apply allowed fields]
    G --> H[Audit and return result]
```

Do not use field allowlists as a replacement for object checks. A user may be permitted to edit `displayName` on their own profile, but that does not allow them to edit `displayName` on another user's profile.

## 2. Why allowlists instead of denylists?

With a denylist, the application accepts all fields and tries to strip out forbidden ones such as `role`, `tenantId`, or `isAdmin`. This approach easily misses fields when new attributes are added to an entity, field names change, nested objects appear, or a new endpoint reuses an old mapper.

With an allowlist, the application accepts or returns only explicitly defined fields. A new field added to an entity does not automatically become readable or writable through the API.

For example, an entity might contain:

```java
class Customer {
    UUID id;
    UUID tenantId;
    String displayName;
    String email;
    boolean emailVerified;
    String role;
    BigDecimal creditLimit;
    BigDecimal riskScore;
    String internalNote;
}
```

If a controller binds the entire request JSON into the entity and saves it, any field the framework can bind is at risk of being modified. When the entity is expanded in the future, the endpoint can inadvertently gain write permissions that nobody intentionally designed.

Allowlists force new permissions to be explicitly reviewed. When adding a `creditLimit` field, developers must decide which operations are permitted to read or write it before exposing it in the API contract.

## 3. Designing separate read and write allowlists

### 3.1. Read allowlist

A read allowlist defines which fields may appear in the response for a specific principal and operation. Do not serialize entities directly or return entire database rows.

Example response for a user's own account profile:

```json
{
  "id": "cus-1001",
  "displayName": "Mai",
  "email": "m***@example.com"
}
```

The response should omit `tenantId`, `role`, `riskScore`, or `internalNote`. If a support agent has permission to read part of `internalNote`, that should be a separate response/use case with a clear policy, audit trail, and DTO.

### 3.2. Write allowlist

A write allowlist defines which fields a request is allowed to modify in the current operation. For example, an endpoint for changing the display name accepts only:

```json
{
  "displayName": "Mai Nguyen"
}
```

Do not accept a full `Customer` entity and try to strip `role`, `tenantId`, and `emailVerified` after binding. Create a dedicated request DTO for this use case to constrain the input structure immediately.

### 3.3. Do not share a single allowlist across all operations

Field permissions depend on the action:

| Operation | Example write allowlist | Example read allowlist |
|---|---|---|
| `GET /me/profile` | None | `id`, `displayName`, `emailMasked`, `phoneMasked` |
| `PATCH /me/profile` | `displayName` | `id`, `displayName`, `emailMasked`, `phoneMasked` |
| `POST /me/email-change` | `newEmail` in a separate command | Verification status and instructions |
| `GET /support/customers/{id}` | None | Fields permitted for the ticket and support role |
| `PATCH /admin/customers/{id}/role` | `role` via a dedicated admin operation | `id`, `role`, permitted audit metadata |

Avoid creating a single `PATCH /customers/{id}` endpoint that lets callers modify every property and relies on role checks to filter manually inside a huge block of code. Sensitive use cases should have separate operations and DTOs so policies are easy to review and test.

## 4. Controlling input fields

### 4.1. Use per-use-case request DTOs

Input DTOs should contain only the fields needed by the operation. Java/Spring example:

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName
) {}
```

Controller:

```java
@PatchMapping("/me/profile")
@PreAuthorize("isAuthenticated()")
public ProfileResponse updateProfile(
        @Valid @RequestBody UpdateProfileRequest request,
        Authentication authentication) {
    return profileService.updateDisplayName(authentication, request);
}
```

The service retrieves the authenticated principal, locates the profile belonging to the right user/tenant, and updates only the field permitted by the DTO:

```java
public ProfileResponse updateDisplayName(
        Authentication authentication,
        UpdateProfileRequest request) {
    CurrentUser actor = currentUser(authentication);
    Customer customer = customerRepository
        .findByIdAndTenantId(actor.customerId(), actor.tenantId())
        .orElseThrow(NotFoundException::new);

    customer.setDisplayName(request.displayName());
    customerRepository.save(customer);

    return profileMapper.toSelfProfileResponse(customer);
}
```

This simplified example shows that the request cannot set `role`, `tenantId`, or `emailVerified` through the DTO. Production applications still need transaction handling, optimistic locking where appropriate, and object ownership policies suited to the data model.

### 4.2. Handling unknown fields in requests

If a client sends:

```json
{
  "displayName": "Mai Nguyen",
  "role": "ADMIN"
}
```

the server should have well-defined behavior. For sensitive operations, it is usually best to reject requests containing undeclared fields to catch over-posting and client errors early. Some contracts may choose to ignore unknown fields for forward compatibility, but this is only safe when the parser does not bind unknown fields into the entity, does not mutate data, and the behavior is documented.

Do not let the framework automatically bind unforeseen properties into domain objects. If the schema specifies `additionalProperties: false`, ensure runtime validation actually enforces that rule; declaring it in OpenAPI/JSON Schema without server-side validation provides no protection.

### 4.3. Omitted fields, `null` fields, and valued fields

For `PATCH`, distinguish three states:

```json
{}
```

```json
{"displayName": null}
```

```json
{"displayName": "Mai Nguyen"}
```

The contract must clearly specify:

- Omitted field: keep the current value.
- Field with `null`: reject if null is not allowed, or perform a clear/delete operation if the use case allows it.
- Field with a value: validate and update if the field is in the allowlist.

Do not rely on language or DTO default values to infer whether a field was sent if doing so blurs the difference between absent and `null`. For complex requirements, use a command or data type that explicitly represents field presence.

### 4.4. Do not let clients update system state via generic fields

Fields such as `status`, `ownerId`, `tenantId`, `approvedAt`, `emailVerified`, `balance`, or `role` typically represent business state transitions or administrative permissions. Do not put them in generic update DTOs merely because they are properties on the entity.

Create dedicated operations such as `POST /orders/{id}/cancel`, `POST /users/{id}/verify-email`, or `POST /admin/users/{id}/role-change`. That operation must verify the principal, object, function permissions, current state, and additional preconditions. Do not treat a simple field allowlist as sufficient for a state transition with side effects.

## 5. Controlling output fields

### 5.1. Use response DTOs or projections

Do not return JPA entities directly. Create response DTOs representing the exact fields permitted to be read:

```java
public record SelfProfileResponse(
    UUID id,
    String displayName,
    String emailMasked,
    String phoneMasked
) {}
```

The mapper extracts only permitted fields:

```java
public SelfProfileResponse toSelfProfileResponse(Customer customer) {
    return new SelfProfileResponse(
        customer.getId(),
        customer.getDisplayName(),
        maskEmail(customer.getEmail()),
        maskPhone(customer.getPhoneNumber())
    );
}
```

Response DTOs make it easy to review what data is emitted. For large lists, use database projections to query only required columns, reducing the risk of accidentally serializing sensitive fields and reducing data processing overhead.

### 5.2. Read allowlists must apply to every representation

An API might return filtered JSON while its CSV, PDF, XML, GraphQL, or download endpoints return extra fields. Apply the same read policy to every data egress path, including:

- Detail responses and list responses.
- Exports, reports, downloads, and attachments.
- Nested objects and collections.
- Legacy API versions and internal endpoints.
- Caches, search indexes, events, and background jobs generating data for consumers.

If you allow clients to select fields via a query parameter like `?fields=id,displayName,email`, treat it as a response-filtering hint rather than an authorization grant. The server must intersect the requested fields with the allowlist for the principal and operation; unauthorized fields must be rejected or stripped according to a consistent contract.

### 5.3. Do not let metadata or error responses leak fields

Information such as `tenantId`, internal IDs, moderation flags, risk scores, verification status, account lock reasons, and internal notes can also be sensitive. Check headers, error bodies, validation messages, debug endpoints, and client-accessible logs. Never assume only success responses risk data exposure.

## 6. Nested fields, collections, and patch paths

### 6.1. Nested objects require recursive allowlists

Suppose a request has the structure:

```json
{
  "profile": {
    "displayName": "Mai",
    "preferences": {
      "language": "vi",
      "isStaff": true
    }
  }
}
```

Allowing updates to `profile.displayName` does not imply allowing updates to every field in `profile.preferences`. Define allowlists at every level, validate types, and enforce permissions on nested sensitive fields. Avoid deserializing the entire JSON tree into an entity and saving everything.

### 6.2. Collections and child items

For requests updating a list of addresses, write permission on the collection does not automatically grant permission to modify every property of every address. Determine:

- Can items be added or removed?
- Can existing items be edited, or only the default address?
- Which fields are writable within each item?
- Do item IDs belong to the parent object and current tenant?
- Are maximum item counts, sizes, and ordering constrained?

When receiving a list of IDs, verify that each item falls within the authorized scope. Never trust `customerId`, `ownerId`, or `tenantId` repeated inside individual payload items.

### 6.3. JSON Patch and JSON Merge Patch

JSON Patch allows path-based operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test`. If an endpoint supports JSON Patch, allowlist both the operations and the paths. For example, allowing `replace /displayName` does not imply allowing `replace /role` or `move /tenantId`.

For each patch operation:

1. Normalize and parse the path strictly per the standard; reject malformed paths.
2. Verify the path is in the allowlist for the principal and operation.
3. Verify the operation is permitted on that path; do not enable `copy`/`move` by default because they can read or write other fields.
4. Check permissions on the referenced object and collection element.
5. Apply the patch to a controlled copy or aggregate, validate the final result, and only then persist.

JSON Merge Patch has its own rules: absent fields usually stay unchanged, while `null` signifies deleting a field. Support it only if deletion semantics fit the business logic; the allowlist must govern deleted fields as well. Do not treat every patch format as a standard object update.

## 7. Policy models for allowlists

### 7.1. Static allowlists per operation

This is the simplest and most testable option when field permissions rarely change. Each endpoint has its own request DTO and response DTO. For instance, `UpdateProfileRequest` has only `displayName`, while `ChangeEmailRequest` has only `newEmail` and goes through a verification step.

### 7.2. Dynamic allowlists by principal and resource

Some systems have permissions that depend on roles, relationships, and state. In that case, a policy can compute the permitted field set from the principal, action, resource, and context:

```text
readableFields = policy.readableFields(actor, "customer:read", customer)
writableFields = policy.writableFields(actor, "customer:update", customer)
```

For example, a support agent can only read `internalNote` when the ticket is assigned to them; a manager can additionally read `riskScore`; a user reads only filtered profile fields. The policy must return an explicit allowlist, defaulting to an empty set when no rule matches.

### 7.3. Field masks are not access permissions

Some APIs let clients send `fields` or `updateMask` to select properties to read or write. Field masks can reduce payload size and clarify intent, but they do not grant permissions. The server must check each requested path against the allowlist for the principal and resource.

Example:

```http
PATCH /api/customers/cus-1001?updateMask=displayName,role
```

If the user is only allowed to edit `displayName`, this request must be rejected or handled per a clear contract without modifying `role`. Do not silently drop forbidden fields if the client could mistakenly believe the entire update succeeded.

### 7.4. Fail closed and handling policy failures

If the policy engine is unavailable, the principal is unknown, a field path is unrecognized, or no allowlist is configured, never infer permission to proceed. For writes, reject the request. For reads, return no fields outside the permitted set. Record policy errors in secure logs so operations teams can address them.

## 8. Comprehensive policy and implementation example

Suppose a customer may view their own profile and edit their display name. A support agent may additionally read internal notes when a ticket is assigned to them. Administrators have a separate operation to change roles.

| Principal / action | Object condition | Read allowlist | Write allowlist |
|---|---|---|---|
| Customer / `profile:read` | Profile belongs to current user | `id`, `displayName`, `emailMasked`, `phoneMasked` | None |
| Customer / `profile:update` | Profile belongs to current user | Self-profile response | `displayName` |
| Support / `customer:read` | Ticket assigned to support agent | `id`, `displayName`, `emailMasked`, `internalNote` | None |
| Support / `note:add` | Ticket assigned to support agent | `id`, `internalNote` | `internalNote` via separate command |
| Admin / `customer:change-role` | Holds appropriate admin permission | `id`, `role` | `role` via separate operation |

Example pseudocode:

```text
function updateCustomer(request, customerId, actor):
    require(actor.isAuthenticated)
    customer = loadCustomer(customerId)
    require(objectPolicy.canUpdate(actor, customer))

    allowed = propertyPolicy.writableFields(
        actor, "customer:update", customer
    )
    supplied = parseSuppliedFieldPaths(request.body)

    if supplied is not a subset of allowed:
        reject request

    command = mapOnlyAllowedFields(request.body, allowed)
    validate(command)
    validateBusinessState(actor, customer, command)
    apply(command, customer)
    save(customer)

    readable = propertyPolicy.readableFields(
        actor, "customer:read", customer
    )
    return projectResponse(customer, readable)
```

The pseudocode emphasizes that supplied fields must be a subset of the allowlist. In real implementations, you must separately handle absent vs. `null` fields, nested paths, collections, concurrency, and auditing. Do not use a custom `mapOnlyAllowedFields` function without thorough tests for the parser and mapper.

## 9. Testing property authorization

Tests must prove both permitted fields and forbidden fields. For each principal, object, and operation, construct requests containing valid fields, sensitive fields, unknown fields, nested paths, and `null` values.

| Test category | Scenario | Expected outcome |
|---|---|---|
| Read allowlist | User requests profile containing `role`, `riskScore`, `internalNote` | Response contains no unauthorized fields |
| Write allowlist | User sends `displayName` along with `role=ADMIN` | Entire request rejected; neither `role` nor `displayName` changes |
| Object boundary | User allowed to edit `displayName` sends another user's profile ID | Rejected before updating |
| Tenant boundary | Payload contains `tenantId` of another tenant | Tenant does not change; no cross-tenant data access |
| Null semantics | PATCH sends absent field, `null`, and value | Each case matches contract; no unintended deletion |
| Unknown property | Send a field not in the DTO/schema | Rejected or ignored per contract; no mass assignment |
| Nested object | Send `preferences.isStaff` or `address.ownerId` | Unauthorized path is rejected |
| Collection | Change an element ID in a list to another user's element | Out-of-scope element is not updated |
| JSON Patch | `replace /role`, `copy /internalNote`, or `move /tenantId` | Operations/paths outside allowlist are rejected |
| Field mask | Request `updateMask=displayName,role` | Cannot update `role` using standard profile permissions |
| Export/download | CSV contains fields hidden in JSON | Exports also enforce the read allowlist |
| Policy failure | Policy engine times out or returns indeterminate result | Fails closed; no out-of-scope fields returned or written |
| Side effects | Rejected request contains sensitive fields | Database, events, and downstream systems leave forbidden fields untouched |

For write tests, do not check only the HTTP status. Re-read the persisted data after the request and inspect events/audits to confirm forbidden fields did not change. For read tests, inspect raw responses, exports, and caches to catch fields leaking via alternate paths.

## 10. Logging, auditing, and operations

For operations on sensitive fields, audit logs should record the principal, tenant, resource ID, operation, names of changed fields, allow/deny result, and correlation ID. Log old/new values only if data policy permits; generally avoid writing verbatim sensitive content into logs.

Monitor for these signals:

- Requests repeatedly sending administrative fields such as `role`, `tenantId`, `isAdmin`, `creditLimit`.
- Unusual spikes in property authorization denials.
- A principal beginning to read or write more fields than baseline.
- Export endpoints or legacy API versions returning extra fields compared to standard responses.
- Policy engine errors or endpoints lacking configured allowlists.
- `PATCH`/JSON Patch requests with unusual paths, deep nesting, or abnormally large collections.

Logs must be redacted, access-controlled, and retention-limited. Do not log tokens, secrets, or entire payloads just to know which field was rejected; log safe path names and policy codes instead.

## 11. Pre-release checklist

- [ ] Each operation has separate read and write allowlists; the full entity is never used by default.
- [ ] Function authorization and object/tenant authorization are checked before reading or writing fields.
- [ ] Requests use per-use-case DTOs/commands rather than binding directly to domain entities.
- [ ] Responses use DTOs/projections rather than arbitrarily serializing entities or database rows.
- [ ] Sensitive fields and system-managed fields never appear in standard write allowlists.
- [ ] Rules for absent fields, `null`, and values are explicitly defined for `PATCH`.
- [ ] Unknown fields have documented behavior and cannot trigger mass assignment.
- [ ] Nested objects, collections, JSON Patch, and field masks are checked by path.
- [ ] Exports, downloads, caches, legacy API versions, and background jobs enforce the same read policy.
- [ ] Policies default to deny; policy failures never turn into allow.
- [ ] Tests cover forbidden fields and verify the database and events do not change outside authorized scope.
- [ ] Audits record relevant fields/actions without exposing sensitive data.

## Conclusion

Field allowlisting turns property-level authorization into explicit rules for each operation, principal, and resource. Read allowlists restrict returned data; write allowlists restrict modifiable data. By combining dedicated DTOs/commands, response projections, object/tenant checks, well-defined `PATCH` handling, and negative testing, systems prevent mass assignment, excessive data exposure, and bypasses through nested fields or exports. Default to denying any field that has not been explicitly authorized.
