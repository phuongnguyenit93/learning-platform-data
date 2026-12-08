# Broken Object Property Level Authorization

## 1. What is BOPLA?

Broken Object Property Level Authorization (BOPLA) occurs when an API allows a caller to read or modify properties of an object that they are not authorized to access. The API may have already authenticated the user, verified that they are allowed to access the object, and restricted them to the right endpoint, yet still expose or allow modification of certain fields inside the object.

For example, a user is permitted to view their own profile via `GET /users/123`. The response additionally returns `internalRiskScore`, `roles`, `accountStatus`, and moderation information that the user has no right to see. On the write side, the `PATCH /users/123` endpoint accepts `role`, `tenantId`, `emailVerified`, or `creditLimit` and binds them directly into the entity. A user who only has permission to edit `displayName` can elevate their own role or change their limit.

In the 2023 OWASP API Security Top 10, BOPLA is API3:2023. This risk category covers two common patterns:

- **Excessive Data Exposure:** The API returns more properties than the caller needs or is authorized to view. Relying on the frontend to hide fields does not protect the data because the client still receives the entire response.
- **Mass Assignment:** The API automatically binds properties sent by the client into an internal object or model, allowing the client to modify fields that must not be changed.

Not every validation error is BOPLA. A field can have the right data type and format and still not be permitted to be read or written by the current principal. Authorization must be enforced per property and per business context.

## 2. Distinguishing BOPLA, BOLA, and BFLA

These three flaw types can appear at the same time, but the control questions they answer are different:

| Risk | Question to answer | Example |
|---|---|---|
| Broken Function Level Authorization (BFLA) | Is the caller allowed to execute this function? | A regular user calls an administrative endpoint to lock an account |
| Broken Object Level Authorization (BOLA) | Is the caller allowed to access this object? | User A changes an order ID to read User B's order |
| Broken Object Property Level Authorization (BOPLA) | Is the caller allowed to read or modify this field on this object? | A user reads `internalNotes` or edits `accountStatus` on their own profile |

A request can pass the first two layers and still suffer from BOPLA. For example, a user is authorized to view their own order, but the response contains `fraudReviewNotes` intended only for compliance staff. Or a user is authorized to update the shipping address, but the payload also allows changing `customerId` and `paymentStatus`.

Therefore, authorization at the endpoint or object level does not replace authorization at the property level.

## 3. Properties requiring protection are not just database fields

A property can be:

- A field stored directly in an entity or database table: `email`, `phone`, `salary`, `balance`, `role`.
- A nested field in an object: `shippingAddress.country`, `payment.cardLast4`, `employee.manager.compensation`.
- A computed field: `riskScore`, `eligibility`, `availableCredit`, `isAdmin`.
- Metadata: `ownerId`, `tenantId`, `createdBy`, `moderationStatus`, `internalTags`.
- Relationships and collections: member lists, sharing permissions, recipient lists.
- A field retrieved from another service: verification status, credit information, or identity data.
- A value in a command or event: `approvedBy`, `refundedAmount`, `workflowState`.

JSON responses are not the only exposure vector. Properties can leak through CSV exports, GraphQL, WebSockets, webhooks, notifications, reports, logs, caches, search, or file download endpoints. Protection rules must apply to every path that outputs data and every path that accepts data capable of changing state.

## 4. Threat model and common scenarios

| Scenario | Exploitation method | Impact |
|---|---|---|
| Response returns full entity | Call a valid endpoint and read internal fields in JSON | Exposure of private data, operational data, or anti-fraud information |
| Frontend only hides fields | Open DevTools or call the API directly | Data exposure even though the UI does not display it |
| Mass assignment | Add fields outside the form to the JSON request | Privilege escalation, owner change, fake email verification, or status modification |
| Nested property | Send a child object containing `ownerId` or `permission` | Unintended changes to permissions or relationships |
| JSON Patch | Use a path pointing to a sensitive field | Modify forbidden properties via a patch operation |
| GraphQL field selection | Request sensitive fields or traverse through relationships | Exposure of properties that REST endpoints already hide |
| Export and reporting | Use a data download feature with a broad projection | Bulk data leakage |
| Race condition | Send concurrent updates or update after a state change | Bypass workflow-dependent field rules |

The threat actor can be a curious legitimate user, a compromised account, an outdated mobile client, an integration partner, or a misconfigured internal service. There is no need to assume the attacker has database access; an endpoint accepting or returning properties beyond policy is enough.

## 5. Determining permissions by principal, object, property, and action

Property authorization decisions should be based on multiple factors:

1. **Principal:** the authenticated user, service account, or client.
2. **Tenant and organizational scope:** which tenant the principal is operating in and what scope of permissions they hold.
3. **Object:** the specific object, its owner, state, and relationships.
4. **Property:** the field or group of fields being read or modified.
5. **Action:** read, create, update, append, delete, approve, export, or transition.
6. **Business context:** workflow state, verification level, relationship with the customer, processing purpose, and timing.
7. **Request context:** caller source, client type, authentication level, or step-up authentication if required by business rules.

For example, a support agent may read an email address and order status to resolve a ticket, but must not read full payment details. A fraud analyst may view `riskScore` and `reviewNotes`, but must not modify them. A user may edit `phone` and `displayName` on their own profile, but cannot edit `role`, `tenantId`, or `emailVerified`.

Permissions should not be inferred from role names alone. The same role can have different permissions depending on the tenant, object, state, or working relationship. Policies should be expressed in the form: principal + action + resource + property + context.

## 6. Classifying properties and building a permission matrix

Before implementation, classify the fields of each resource:

| Property group | Examples | Typical rule |
|---|---|---|
| Public | Public `displayName`, published avatar | Publicly readable; still requires content and update controls |
| Personal | `email`, `phone`, address | Readable only by the subject or authorized parties |
| Sensitive | National ID number, payment data, salary | Narrow permissions; may require step-up authentication and auditing |
| Internal | `riskScore`, `moderationNotes`, `fraudFlags` | Only designated services or business teams |
| Immutable / system-managed | `id`, `createdAt`, `tenantId`, `ownerId` | Clients cannot write directly; assigned or managed by the server |
| Permission control | `role`, `permissions`, `accessLevel` | Changed only through authorized administrative flows |
| Workflow state | `approved`, `paid`, `refunded`, `verified` | Changed only via valid commands following the state machine |

Example permission matrix for the User resource:

| Property | Account owner | Support agent | Tenant admin | Verification service |
|---|---|---|---|---|
| `displayName` | Read, edit | Read | Read | Not needed |
| `email` | Read, edit via verification flow | Conditional read | Read per policy | Read for verification |
| `phone` | Read, edit via verification flow | Conditional read | Read per policy | Read for verification |
| `role` | None | None | Only via admin flow | None |
| `tenantId` | None | None | No direct edit | None |
| `emailVerified` | No edit | No edit | No direct edit | Updated only by verification service |
| `internalRiskScore` | None | None | None by default | Only authorized service/function |

This matrix is only an example. It must be tailored to the actual organizational model and responsibilities. Document both read and write permissions explicitly; a field may be readable but not editable, or editable only through a dedicated command rather than a direct update.

## 7. Protecting properties when reading responses

### 7.1 Do not serialize entities directly

Do not return JPA entities, ORM models, or internal objects directly from an API. Entities often contain persistence fields, lazy-loaded relationships, internal flags, and data the client does not need.

Example of a failure-prone design:

~~~java
@GetMapping("/users/{id}")
public UserEntity getUser(@PathVariable UUID id) {
    return userRepository.findById(id).orElseThrow();
}
~~~

The serializer may output every field configured as public or inadvertently traverse relationships. Adding a new field to the entity can also expand the response without anyone reviewing the API contract.

Instead, define a response DTO containing only the properties the endpoint is permitted to return:

~~~java
public record UserProfileResponse(
    UUID id,
    String displayName,
    String email
) {}
~~~

The service checks object-level authorization first, then maps only permitted fields:

~~~java
public UserProfileResponse getMyProfile(Principal actor) {
    User user = userRepository.findById(actor.userId())
        .orElseThrow(UserNotFoundException::new);

    authorization.requireCanReadProfile(actor, user);

    return new UserProfileResponse(
        user.getId(),
        user.getDisplayName(),
        authorization.canReadEmail(actor, user)
            ? user.getEmail()
            : null
    );
}
~~~

In this example, `null` is only appropriate if the API contract explicitly states that a field may be hidden as `null`. If you need to distinguish between an unauthorized field and a field that genuinely has no value, use a separate DTO/representation or omit the field from the response according to the contract. Do not accidentally turn data hiding into a side-channel signal that reveals existence or internal state.

### 7.2 Use separate response DTOs per use case

A `UserProfileResponse` for the account owner, a `SupportUserSummaryResponse` for support staff, and a `RiskReviewResponse` for the compliance team are usually easier to audit than one large entity with dozens of serialization conditions.

You do not need to create a separate DTO for every role if the fields are identical. Separate them by use case and permitted dataset, avoiding authorization logic scattered across controllers, serializers, and the frontend.

### 7.3 Query-level projection

When datasets are large or contain sensitive fields, query only the required columns. Projection reduces the chance of unintended fields entering intermediate objects, caches, or logs.

For example, a query for a support screen may select only `id`, `displayName`, `email`, and `accountStatus`. Do not load `passwordHash`, `riskScore`, or `paymentDetails` if the use case does not need them. This is a data-minimization and performance measure; authorization decisions must still be checked before returning data.

### 7.4 Controlling nested data and relationships

Do not filter fields only at the top level. A response can leak data through child objects:

~~~json
{
  "id": "order-123",
  "shippingAddress": {
    "city": "Da Nang",
    "recipientPhone": "..."
  },
  "payment": {
    "cardLast4": "1234",
    "processorReference": "internal-ref"
  }
}
~~~

A user may be permitted to view the shipping address but not `processorReference`. Define separate nested DTOs, enforce permissions on each field group, and avoid serializing related objects directly.

Permission to view a parent object does not automatically grant permission to view every child object. Likewise, permission to view a collection does not imply permission to read every property of every element.

## 8. Protecting properties when writing requests

### 8.1 Use an allowlist request DTO

Do not bind client-submitted JSON directly into an entity:

~~~java
@PatchMapping("/users/{id}")
public UserEntity update(
    @PathVariable UUID id,
    @RequestBody UserEntity body
) {
    // Unsafe: the client can send any field that has a setter.
    return userRepository.save(body);
}
~~~

Replace it with a DTO containing only the fields allowed to be updated in that use case:

~~~java
public record UpdateMyProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,
    @Pattern(regexp = "^[0-9+ -]{7,20}$")
    String phone
) {}
~~~

The controller or application service obtains the user ID from the principal, loads the object within the correct tenant, checks authorization, and updates only the fields in the DTO:

~~~java
public void updateMyProfile(
    Principal actor,
    UpdateMyProfileRequest request
) {
    User user = userRepository.findById(actor.userId())
        .orElseThrow(UserNotFoundException::new);

    authorization.requireCanUpdateProfile(actor, user);
    user.changeDisplayName(request.displayName());
    user.changePhone(request.phone());
    userRepository.save(user);
}
~~~

The client cannot supply `id`, `tenantId`, `role`, `ownerId`, or `emailVerified` through this DTO. If business requirements allow changing an email address or permissions, create a dedicated command/endpoint with appropriate verification and auditing.

### 8.2 Do not use entities as request models

Fields such as `role`, `tenantId`, `ownerId`, `balance`, `creditLimit`, `approvedAt`, `verified`, `passwordHash`, `createdAt`, and `internalNotes` are typically server-managed. Do not include them in general request DTOs.

Hiding fields with serializer annotations is not enough to protect the write path. A field hidden from responses can still be updated by the binder if the request is bound to an entity. Separate request models from response models.

### 8.3 Partial updates and null semantics

`PATCH` needs to clearly define three states:

- Field omitted: keep the current value.
- Field present with a valid value: update it.
- Field present with `null`: clear the value, set to empty, or reject according to the contract.

Do not use a DTO with primitives or default values that prevent the server from distinguishing an omitted field from a field sent with a default value. Use wrapper types, `Optional` with a clear convention, `JsonNullable`, or a command model with explicit presence tracking.

With JSON Merge Patch, `null` typically indicates removing a member; with JSON Patch, each operation has its own `path` and `op`. Understand the exact semantics your API advertises, check the property allowlist, and validate data types before applying changes.

### 8.4 JSON Patch and property paths

JSON Patch supports `add`, `remove`, `replace`, `move`, `copy`, and `test` operations on paths. If you only validate the object at the top level, callers can attempt paths such as `/role`, `/tenantId`, `/payment/status`, or deeply nested paths.

Countermeasures:

- Allowlist specific operations and paths for the endpoint.
- Reject paths targeting immutable fields, internal fields, or unauthorized relationships.
- Normalize and decode JSON Pointers exactly once; check escapes such as `~0` and `~1`.
- Check permissions on both the source and target of `move`/`copy`.
- Limit patch depth, number of operations, and payload size.
- Apply the patch to an authorized command/DTO rather than directly to the full entity.
- Enforce business invariant checks after applying the changes.

If a use case only needs to change `displayName` and `phone`, an allowlist DTO is usually simpler than supporting general-purpose JSON Patch.

## 9. Property authorization must be tied to business logic

Some fields may only be edited at specific points in time. For example:

- `shippingAddress` may be edited while the order has not yet been packed.
- `paymentMethod` may be edited before payment is processed.
- `refundAmount` may only be created by a refund flow that checks the paid amount.
- `email` may only be changed after verifying the new address.
- `role` may only be changed by an administrator authorized to manage members within the tenant.
- `approvedAt` and `approvedBy` are generated by the approve action, not by a generic update payload.

Do not allow clients to modify workflow state directly by sending `status=APPROVED` or `paymentStatus=PAID`. Instead, provide explicit commands such as `POST /orders/{id}/approve` or `POST /payments/{id}/refund`; the server checks the role, object permissions, current state, and transition preconditions.

Field-level authorization cannot be just a static list of fields per role. It must consider business state and business rules. A user may edit an address before an order is processed, but must not edit it after the goods have shipped.

## 10. At which layer should property checks happen?

No single annotation or middleware solves every case. Responsibilities can be divided as follows:

| Layer | Responsibility |
|---|---|
| API schema / DTO | Restrict input and output fields per use case; validate types, lengths, and formats |
| Controller / API adapter | Authenticate requests, obtain a trusted principal, select the appropriate command/response |
| Application service | Enforce property authorization by principal, object, action, and business context |
| Domain model | Protect invariants; expose only valid business methods to mutate state |
| Repository / query | Filter tenant/object and apply scoped projections; avoid loading excess data |
| Serializer / GraphQL resolver | Return only authorized properties; do not rely on the frontend to hide fields |
| Audit / monitoring | Record access or changes to sensitive fields without logging secret values |

For static fields and simple endpoints, dedicated DTOs may suffice to reduce surface area. For fields that depend on the object, role, or state, the application service must invoke a dedicated policy. For large systems, a policy engine can be used, provided it receives the verified principal and a resource loaded within a valid tenant.

### 10.1 Reusable policy model

A policy decision can take the form:

~~~text
canReadProperty(principal, resource, property, context)
canWriteProperty(principal, resource, property, context)
~~~

Example:

~~~java
boolean canReadEmail(Principal actor, User target) {
    return actor.userId().equals(target.getId())
        || supportPolicy.canReadContact(actor, target);
}

boolean canWriteRole(Principal actor, User target) {
    return tenantAdminPolicy.canManageMembers(actor, target.getTenantId())
        && !target.isProtectedSystemAccount();
}
~~~

These are illustrative examples. Real-world policies must check tenant boundaries, object ownership, management relationships, state, and granted permissions. Do not write policies based solely on a role string sent by the client.

### 10.2 Fail closed and consistent enforcement

If a policy cannot be evaluated or the policy service fails, never automatically allow reading or writing sensitive fields. Deny in a controlled manner or return a service error depending on the architecture. There must be no default rule like "allow unknown fields."

If the same field appears across multiple endpoints, exports, GraphQL resolvers, and event consumers, use a shared policy or a single permission definition. Avoid hiding a field in one endpoint while another endpoint returns it without equivalent controls.

## 11. GraphQL, field selection, and flexible APIs

GraphQL lets clients choose which fields to read. This reduces data transfer, but it is not an authorization mechanism. A client can request fields exposed by the public schema or resolver; the server must still decide whether the current principal is authorized to view that field on that specific object.

Example:

~~~graphql
query {
  user(id: "123") {
    displayName
    email
    internalRiskScore
  }
}
~~~

The resolver for `internalRiskScore` must perform its own authorization check. Do not check permissions only on the `user` resolver and assume all child fields are allowed. For nested resolvers, verify relationships and tenants, and avoid N+1 queries or `DataLoader` instances sharing cached data across different principals.

On the write side, GraphQL input types should contain only the fields permitted for that mutation. Do not use a single shared `UserInput` containing all entity properties for creation, profile updates, and admin management.

APIs supporting field masks, sparse fieldsets, or a `fields` query parameter also require a field allowlist. If the client requests an unauthorized field, reject or strip it according to the contract, and never return a field simply because it appeared in the requested list.

## 12. Creating and updating objects: property authorization per operation

Properties permitted during object creation may differ from properties permitted during updates. For example:

| Operation | Client-supplied fields | Server-managed fields |
|---|---|---|
| Create user | `displayName`, `email`, `phone` | `id`, `tenantId`, default `role`, `emailVerified`, `createdAt` |
| Update profile | `displayName`, `phone` | `ownerId`, `tenantId`, `role`, `createdAt` |
| Admin invite | `email`, grantable permission groups | `inviterId`, `tenantId`, `inviteStatus`, `expiry` |
| Approve request | `decision`, bounded `reason` | `approvedBy`, `approvedAt`, state transition |
| Refund payment | bounded `amount`, `reason` | payment reference, refund status, ledger entry |

Do not reuse an overly broad DTO just to avoid creating multiple classes. Each command should express a clear business intent and allow only the necessary set of fields. The server assigns system-managed fields based on the principal and actual state.

When updating relationships, do not accept full nested objects from the client and persist them via automatic cascades. Use reference IDs, load the target object within the current tenant, verify linking permissions, and mutate the relationship only through authorized domain methods.

## 13. Error responses and side channels

APIs must choose a consistent way to respond when a caller is not permitted to read or write a property:

- For unauthorized readable fields, omit the field from the response or use a separate representation per the contract.
- For requests attempting to write forbidden fields, typically return `400` or `403` depending on API conventions: `400` if the field is not part of the supported schema/command; `403` if the field is recognized but the principal is not allowed to modify it.
- Do not return the current value of a sensitive field in error messages.
- Do not disclose internal policies, admin group names, or detailed anti-fraud reasoning.
- Do not let differences in error responses inadvertently reveal whether an object exists when BOLA or tenant isolation is also a concern.

Be consistent across endpoints. If an API silently strips forbidden fields, the client may assume the update succeeded. If the API rejects the request, the message should indicate which field is unsupported without disclosing sensitive values or other data. API documentation must describe this behavior.

## 14. Protecting properties in caches, events, and side channels

A field hidden from the primary response can still leak through:

- HTTP caches or internal caches not partitioned by tenant/principal.
- Search indexes, autocomplete, exports, and reports.
- Webhooks or events containing full entity snapshots.
- Notifications, emails, audit logs, and analytics.
- GraphQL subscriptions or WebSocket messages.
- File downloads, backups, and data lakes.

When publishing events, create dedicated event DTOs containing only the fields needed by consumers instead of serializing the entire entity. Each consumer should receive only data appropriate to its permissions and purpose. Do not use full internal events as public webhook payloads.

Caches must segregate representations by the proper scope. For personal or sensitive responses, consider `no-store`/`private` and configure shared caches accordingly. When permissions change, handle invalidation across caches, search indexes, and related replicas.

## 15. Testing BOPLA

Tests must verify both permitted fields and forbidden fields, on both read and write paths. A test that only checks HTTP `200` or `403` at the endpoint level does not prove property authorization works correctly.

### 15.1 Read test matrix

| Principal | Object | Property | Expected result |
|---|---|---|---|
| Account owner | Own profile | `displayName` | Readable |
| Account owner | Own profile | `internalRiskScore` | Not present |
| User A | User B's profile | `email` | Denied at object authorization |
| Support agent | In-scope profile | `email` | Readable if policy allows |
| Support agent | Any profile | `paymentSecret` | Not present |
| Tenant A admin | Tenant B user | `role` | No cross-tenant access |
| Verification service | In-scope profile | `email`, `verificationState` | Only required fields returned |

### 15.2 Write test matrix

| Principal | Request | Expected result |
|---|---|---|
| Account owner | Valid `displayName` update | Succeeds |
| Account owner | Add `role=ADMIN` to payload | Rejected or field stripped per safe contract |
| Account owner | Add `tenantId`/`ownerId` | Data unchanged; preferably reject payload |
| Account owner | Send `emailVerified=true` | Cannot self-verify email |
| Support agent | Modify `internalRiskScore` | Rejected |
| Tenant admin | Assign `role` within permitted scope | Succeeds via audited admin command |
| Any principal | Change `status` directly bypassing workflow | Rejected |
| Client | JSON Patch targeting `/role` or nested `ownerId` | Rejected |

### 15.3 Testing techniques

- Construct payloads containing valid fields and sensitive fields simultaneously to test for mass assignment.
- Try different letter casing, aliases, nested property names, and nested collections.
- Test `null`, default values, omitted fields, duplicate fields, and unknown fields.
- Test JSON Merge Patch and JSON Patch with path encoding/escaping.
- Call the API via `curl`/Postman instead of relying only on the UI; the frontend may hide fields that the backend still accepts.
- Inspect JSON responses, GraphQL, exports, webhooks, caches, logs, and events.
- Test users in the same tenant, different tenants, different roles, and different workflow states.
- Test concurrency and race conditions when permissions or object state change between check and write.
- Add regression tests for every sensitive field and every new access path.

Tests must verify that data genuinely remained unchanged. An API returning `400`/`403` after a transaction has already persisted a sensitive field is still a vulnerability.

## 16. Example of a secure profile update flow

Suppose `PATCH /users/me` allows a user to update `displayName` and `phone`. The fields `role`, `tenantId`, `emailVerified`, `ownerId`, and `internalRiskScore` are system-managed.

Processing flow:

1. Validate the access token and extract the principal from the verified token.
2. Determine the user and tenant from the server-side principal/session; do not take `userId`/`tenantId` from the request body.
3. Parse the request into `UpdateMyProfileRequest` containing only `displayName` and `phone`.
4. Reject fields outside the contract, or handle them according to the documented unknown-field policy.
5. Validate the type, length, format, and business rules of each value.
6. Load the user in the correct tenant and verify profile update permissions.
7. Call domain methods `changeDisplayName`/`changePhone`; do not bind directly to the entity.
8. Save changes within a transaction and record appropriate audit metadata.
9. Build a response DTO containing only fields the user is allowed to read; do not serialize the entity.
10. If the email needs to change, initiate a separate verification workflow and update `emailVerified` only after the verification service completes.

Valid request:

~~~http
PATCH /api/users/me
Content-Type: application/json
Authorization: Bearer <access-token>
~~~

~~~json
{
  "displayName": "Nguyen An",
  "phone": "+84 901 234 567"
}
~~~

Payload that must be rejected:

~~~json
{
  "displayName": "Nguyen An",
  "role": "ADMIN",
  "tenantId": "another-tenant",
  "emailVerified": true,
  "internalRiskScore": 0
}
~~~

Do not rely solely on a DTO silently ignoring extra fields. For sensitive APIs, rejecting unknown/protected fields helps clients detect contract mistakes early and avoids creating the impression that every change was accepted. Whether you reject or ignore them, the server must guarantee that forbidden fields remain unchanged.

## 17. Monitoring and auditing sensitive properties

Monitor behaviors that may indicate BOPLA probing:

- Requests containing out-of-schema fields or privileged fields such as `role`, `ownerId`, `tenantId`, `balance`, `status`.
- Spikes in `400`/`403` rates on update endpoints.
- Users repeatedly requesting rarely used or internal fields in GraphQL/field masks.
- Repeated rejected attempts to modify properties.
- Exports with an unusual number of fields or records.
- Changes to `role`, `owner`, `tenant`, verification state, or high-value assets.

Audit logs should record the principal, tenant, object ID, action, property name, policy outcome, and correlation ID. For sensitive fields, avoid logging full old/new values unless there is a clear business requirement and strict access control. A fingerprint or change version can be stored for investigation.

Metrics should not use property values or unbounded user IDs as labels. Limit cardinality and avoid putting personal data on dashboards. Alert when a client probes multiple privileged fields or an account modifies many sensitive properties in a short period.

## 18. Common design mistakes

1. **Returning entities directly:** new database fields automatically appear in API responses.
2. **Hiding fields only in the frontend:** data already sent to the client can still be read.
3. **Using one DTO for all use cases:** requests accept many fields that individual endpoints do not need.
4. **Binding requests directly to entities:** enables mass assignment and unintended relationship updates.
5. **Checking only roles at the endpoint:** ignores object, property, and business state.
6. **Allowing clients to edit system fields:** `ownerId`, `tenantId`, `role`, `balance`, or verification state.
7. **Neglecting nested fields:** nested objects/collections can alter permissions or expose sensitive data.
8. **Trusting GraphQL selection sets:** a client requesting a field does not mean they are authorized to read it.
9. **Not validating JSON Patch paths:** syntactically valid operations can still modify forbidden fields.
10. **Filtering responses without controlling exports/events:** data leaks through side channels.
11. **Leaving `null` and unknown field semantics undefined:** leads to unpredictable update behavior.
12. **Checking permissions and writing non-atomically:** object state can change between the two steps.

## 19. Endpoint property authorization review workflow

For each endpoint, perform the following steps:

1. List the resource and all direct, nested, relational, and computed properties.
2. Classify properties: public, personal, sensitive, internal, immutable, permission-controlling, or workflow.
3. Identify the principal, tenant, object, action, and business context.
4. Build a property read/write matrix per use case; document exceptions and conditions.
5. Create dedicated allowlist request DTOs and response DTOs for the operation.
6. Check query projections, serializers, GraphQL resolvers, exports, events, caches, and webhooks.
7. Enforce policy in the application/domain layer; fail closed when permissions cannot be determined.
8. Check nested objects, JSON Patch, `null`, unknown fields, and race conditions.
9. Write negative tests for each sensitive field and verify that data is not modified.
10. Set up auditing, metrics, alerts, and reviews whenever schemas or business rules change.

## 20. Review checklist

- [ ] Permissions at the endpoint, object, and property levels are clearly distinguished.
- [ ] Sensitive, internal, immutable, and permission-controlling properties are cataloged.
- [ ] Response DTOs contain only fields the use case is permitted to return.
- [ ] Entities or internal relational objects are not serialized directly.
- [ ] Request DTOs use allowlists; owner, tenant, role, and state fields are server-managed.
- [ ] Read permissions and write permissions are evaluated separately.
- [ ] Policies account for principal, tenant, object, property, action, and business state.
- [ ] Nested objects, collections, GraphQL, field masks, and JSON Patch are controlled.
- [ ] Semantics for missing, `null`, and unknown fields are clearly defined.
- [ ] Workflow changes go through valid commands and domain invariants.
- [ ] Exports, webhooks, events, caches, logs, and notifications do not leak forbidden properties.
- [ ] Negative tests cover sensitive fields, cross-tenant access, and mass assignment.
- [ ] Audits record property access/changes without storing unnecessary secrets.

Broken Object Property Level Authorization reminds us that access to an object does not equate to permission to read or modify every field inside it. Secure API design requires controlling properties on both inbound and outbound paths, tying decisions to principal, tenant, object, and business state. Allowlist DTOs, explicit domain methods, testable policies, and consistent controls across every data channel prevent both information disclosure and unauthorized modification.
