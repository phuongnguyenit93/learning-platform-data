# State-Based and Property-Level Authorization

A request may come from an authenticated user who is permitted to call the endpoint and access the record, yet still not be authorized to read or modify every property of that record. Permission on an object does not automatically imply permission on all fields of that object. Likewise, permission to perform an action can vary according to the current business state.

For example, a support agent may view a customer profile but must not view the full national ID number; a sales representative may edit the shipping address while an order is in `DRAFT` state, but must not change the address once the order is `SHIPPED`. An API must decide permissions by subject, action, object, property, and state at the time the request is processed.

## 1. Why is endpoint-level authorization not enough?

Endpoint-level authorization typically answers the question: "Is the subject allowed to call this function?" Object-level authorization answers: "Is the subject allowed to access this specific record?" Yet even those two layers can be too coarse.

An object typically contains fields with different sensitivity levels and modification rules:

| Object | Property | Applicable rule |
|---|---|---|
| Employee profile | `displayName` | Employee can edit their own; manager can edit within their assigned unit |
| Employee profile | `salary` | Readable only by HR or specially authorized staff; updatable only by authorized group |
| Customer profile | `phone` | Assigned agent can view; changes require authorization checks and auditing |
| Customer profile | `nationalId` | Readable only by roles with business need; response may mask part of it |
| Order | `shippingAddress` | Editable while the order has not yet been packed or shipped |
| Order | `paymentStatus` | Updatable only by authorized payment flows |
| Approval request | `approvedBy` | Recorded only by the system after a valid approval action |

If an API only checks `hasRole("USER")` and serializes the entire entity, sensitive data can be exposed. If an API accepts an entity from JSON and persists it directly, callers can modify fields such as `role`, `ownerId`, `tenantId`, `status`, or `approvedBy`.

Therefore, authorization must be enforced across multiple dimensions:

- **Function:** Which action or endpoint may the subject invoke?
- **Object:** Which record may the subject access?
- **Property:** Which field may the subject read or write?
- **State:** Is the action permitted in the current state?
- **Context:** Does permission depend on tenant, ownership relationship, time, channel, or business preconditions?

## 2. Distinguishing RBAC, ABAC, and object relationships

No single authorization model fits every endpoint. Many systems combine models to express policies accurately.

| Model | Based on | Example |
|---|---|---|
| RBAC (Role-Based Access Control) | Roles assigned to the subject | `HR` can view salary records |
| ABAC (Attribute-Based Access Control) | Attributes of subject, resource, action, and environment | Manager can view employees belonging to the department they oversee |
| ReBAC (Relationship-Based Access Control) | Relationships between subject and resource | Document creator or shared user can read the document |
| State-based policy | Business state and allowed state transitions | Order can be canceled only before shipment |

RBAC is useful for baseline permissions, but is often insufficient for expressing dynamic relationships. ABAC can combine role, tenant, department, classification, time, and resource attributes. ReBAC fits when permissions derive from relationships such as owner, member, reviewer, or delegate.

For example, a policy can be expressed as:

> A manager may view an employee's `salary` field if the manager belongs to the same tenant, oversees the employee's department, and the profile is not locked under an investigation workflow.

This policy uses role, management relationship, tenant, and profile state. Checking only the `MANAGER` role would not be enough.

## 3. Defining permissions per property

### 3.1. Separating read and write permissions

A property may be readable but not editable, editable but not readable in full, or editable only under specific conditions. Do not bundle all operations into a generic permission such as `profile:update`.

Example permission matrix:

| Property | Profile owner | Support agent | HR | System |
|---|---|---|---|---|
| `displayName` | Read, edit | Read | Read | Read, edit |
| `phone` | Read, edit | Read per assignment | Read | Read, edit |
| `nationalId` | Masked read | Not readable by default | Read per permission | Read, edit via verification flow |
| `salary` | Read if policy permits | No read | Read, edit per assignment | Read, edit per business flow |
| `role` | No full read, no edit | No edit | Propose only per workflow | Assigned via dedicated admin flow |
| `tenantId` | No edit | No edit | No direct edit | Assigned from trusted context |

This matrix is only an example. Actual policies must reflect job functions, separation of duties, data regulations, and organizational structure. In particular, read permission does not automatically grant write permission, and write permission does not mean the client may freely choose any new value.

### 3.2. Data classification and sensitivity levels

Before writing policies, classify data fields:

- Public: can be returned to any valid caller.
- Internal: returned only to users or clients within the organization's scope.
- Sensitive: viewable only by specific roles or for specific business purposes.
- Confidential or legally restricted: requires strict restriction, possibly extra verification and dedicated auditing.

Classification should align with intended usage. A field may be partially displayed for customer support, yet displayed in full only during an identity verification workflow. Masking reduces data exposure; it does not replace an authorization decision. If the subject has no right to view the field at all, the API should omit the field or reject per contract rather than merely masking part of it.

### 3.3. Do not let serialization decide permissions

Persistence entities typically contain more fields than the response contract. Returning an entity directly through a JSON serializer can expose fields added later without anyone reviewing permissions.

Use DTOs or response models with an explicit list of permitted fields. When constructing a response, assign only properties allowed by policy. For sensitive data, use dedicated mappers per permission group or a controlled projection layer.

Example:

```java
public record EmployeePublicView(
        UUID id,
        String displayName,
        String departmentName) {}

public record EmployeeHrView(
        UUID id,
        String displayName,
        String departmentName,
        BigDecimal salary,
        String nationalId) {}
```

Do not use a single DTO containing every field and hope annotations or serializers will strip all restricted data in every case. An explicit response model lets reviewers see exactly what data an endpoint can return.

## 4. State-based authorization

State is a property of a resource, but its security significance lies in which actions are permitted at each point in time. The same subject may be allowed to edit an object in `DRAFT` state, yet be denied once the object transitions to `SUBMITTED` or `APPROVED`.

Example order lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> APPROVED: approve
    SUBMITTED --> REJECTED: reject
    APPROVED --> FULFILLING: start fulfillment
    FULFILLING --> SHIPPED: ship
    SHIPPED --> DELIVERED: deliver
```

Every state transition must define:

1. Who is allowed to request the transition?
2. What state must the object be in before transitioning?
3. Which properties are allowed to change during that transition?
4. Must the approver be different from the creator or requester?
5. Which business preconditions must be satisfied?
6. Must an audit event be recorded, notification sent, or follow-up task created?

Do not let clients submit the `status` field directly and persist it as a generic update. State changes should go through explicitly named actions such as `submit`, `approve`, `reject`, `cancel`, or `ship`. The service checks the current state, actor's permissions, and business preconditions before executing the transition.

## 5. Do not trust client-supplied properties

A common mistake is binding request JSON directly into an entity or domain object and saving everything. This is mass assignment: clients can send extra properties hidden from the UI, including internal fields or permission-controlling fields.

For example, a valid request may allow only:

```json
{
  "displayName": "Nguyen An",
  "phone": "+84-900-000-000"
}
```

But a malicious client can send:

```json
{
  "displayName": "Nguyen An",
  "phone": "+84-900-000-000",
  "role": "ADMIN",
  "tenantId": "other-tenant",
  "ownerId": "other-user",
  "status": "APPROVED",
  "approvedBy": "attacker"
}
```

The API must never bind out-of-contract fields into the entity. It may reject unsupported fields or ignore them per an explicit contract; for sensitive fields, rejecting usually helps clients spot bugs and clarifies behavior. Either way, the server must determine the values of protected fields itself.

Example request DTO:

```java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 120) String displayName,
        @Pattern(regexp = "^[0-9+() .-]{7,24}$") String phone) {}
```

The service updates only declared fields permitted by policy:

```java
public Employee updateOwnProfile(
        UUID employeeId,
        UpdateProfileRequest request,
        AuthenticatedActor actor) {

    Employee employee = employeeRepository.findById(employeeId)
            .orElseThrow(NotFoundException::new);

    authorization.requireCanEditProfile(actor, employee);

    employee.setDisplayName(request.displayName());
    employee.setPhone(request.phone());
    return employeeRepository.save(employee);
}
```

This is an illustrative example. In real applications, queries retrieving the object should be scoped by tenant or appropriate access boundary; format validation does not replace authorization. `role`, `tenantId`, `ownerId`, and `status` do not appear in the request DTO, so they cannot be overwritten via this profile update flow.

## 6. Controlling PATCH and partial updates

`PATCH` generally introduces higher property authorization risk than `PUT` because clients send only a subset of fields to change. The API must clearly define the semantics for each case:

- Omitted field: keep the current value.
- Field with value `null`: delete/clear the value or set to null per contract?
- Non-writable field: reject or ignore?
- State-restricted field: verify state at write time.
- Nested field: how permissions apply at the child object level and per property.

Do not use a helper that copies an entire map from JSON onto an entity. Parse the payload into a controlled structure, check the list of supplied fields, and apply each change through policy.

Example pseudocode:

```java
for (PatchOperation operation : patch.operations()) {
    String property = operation.path();

    propertyAuthorization.requireCanWrite(
            actor, employee, property, employee.getStatus());

    applyAllowedOperation(employee, operation);
}
```

In real implementations, normalize JSON Pointers or field names to prevent alternate encodings from bypassing the allowlist. Control nested paths, array indexes, `copy`/`move` operations, and hidden fields. Disallow patching system fields such as `id`, `tenantId`, `createdAt`, `ownerId`, `role`, or `status` unless a dedicated endpoint and policy exist for that business operation.

If the API supports JSON Merge Patch or JSON Patch, define semantics according to the chosen standard and test `null`, arrays, nested objects, path escaping, and invalid operations. Never assume patch libraries enforce property authorization automatically.

## 7. Evaluating policy with trusted context

An authorization decision can be modeled as a function:

\[
Decision = Policy(Subject, Action, Resource, Property, Environment)
\]

Where:

- `Subject`: the authenticated user, client, or service principal.
- `Action`: read, create, update, delete, approve, export, or a specific action.
- `Resource`: the record and its relationships to tenant, owner, and project.
- `Property`: the data field being read or modified.
- `Environment`: time, channel, verification level, risk state, or deployment context.

Attribute sources must be trustworthy. `subjectId` should come from the authenticated principal; tenant and roles must come from verified claims or an authoritative store; resource state must come from the database; never use `ownerId`, `tenantId`, `role`, or `status` from the request body as the basis for permission decisions.

For token claims, consider freshness. If permissions or relationships can change rapidly, stale tokens may no longer reflect current state. Sensitive endpoints should check the authoritative data source or apply appropriate versioning, revocation, or cache invalidation mechanisms.

### 7.1. Example attribute-based policy

A salary read policy may simultaneously require:

```text
ALLOW read employee.salary IF
    subject.role IN {HR, PAYROLL_ADMIN}
    AND subject.tenantId == resource.tenantId
    AND subject.departmentScope CONTAINS resource.departmentId
    AND resource.status != UNDER_INVESTIGATION
```

A shipping address edit policy may be:

```text
ALLOW update order.shippingAddress IF
    subject.id == resource.customerId
    AND subject.tenantId == resource.tenantId
    AND resource.status IN {DRAFT, SUBMITTED}
    AND resource.fulfillmentStarted == false
```

These conditions are business examples. The system must define precedence, deny handling, exception grants, and how policies are updated. In general, apply deny-by-default: if policy does not explicitly grant permission, deny.

### 7.2. Separating policy from controllers

Controllers should orchestrate requests and responses; complex authorization decisions should live in services or policy components that can be tested independently. Avoid scattering differing role, tenant, and status checks across multiple controllers, as that leads to inconsistent endpoint behavior.

You can define intention-revealing methods:

```java
authorization.requireCanReadProperty(actor, employee, "salary");
authorization.requireCanUpdateProperty(actor, order, "shippingAddress");
authorization.requireCanTransition(actor, order, OrderAction.APPROVE);
```

Method names alone do not guarantee safety; implementations must pull data from trusted sources, verify every condition, and have unit tests for each policy. When using an external policy engine, control policy versioning, caching behavior, decision auditing, and fallback behavior when the engine is unavailable.

## 8. Ensuring consistency when writing data

Checking permissions and updating afterward can introduce race conditions. For instance, an order is still in `DRAFT` when the API checks address-edit permission. Another request transitions the order to `SHIPPED` before the first request writes. If the update does not re-check state, the address can still be modified after shipment.

Use transactions, optimistic locking, or conditional updates. Example:

```sql
UPDATE orders
SET shipping_address = :new_address,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status IN ('DRAFT', 'SUBMITTED')
  AND fulfillment_started = FALSE
  AND version = :expected_version;
```

The application must check the updated row count. If zero rows were updated, the state or version may have changed, or the object is outside the allowed scope. Never return a success response as though the change was applied.

For multi-step operations, transactions should cover both state checks and writes at an isolation level sufficient for consistency. If a policy depends on external services, consider pinning input snapshots, policy versions, and resource versions to prevent decisions based on out-of-sync snapshots.

## 9. Property authorization when reading responses

Property authorization does not apply only to write requests. APIs must also control returned data. Three common approaches exist:

1. **Role- or use-case-based projection:** queries select only the columns allowed for that response.
2. **Conditional DTO mapping:** mappers construct the response model according to evaluated policy.
3. **Rule-based masking:** return partial data when the subject has masked-view permission, such as showing only the last four digits.

Example:

```java
public EmployeeView toView(Employee employee, AuthenticatedActor actor) {
    boolean canReadSalary = authorization.canReadProperty(
            actor, employee, "salary");

    return new EmployeeView(
            employee.getId(),
            employee.getDisplayName(),
            canReadSalary ? employee.getSalary() : null,
            maskNationalId(employee.getNationalId()));
}
```

This example illustrates mapping; the response contract must clarify whether unauthorized fields are omitted, returned as `null`, or masked. Do not use the same `null` value indiscriminately to represent non-existent, hidden, and genuinely empty fields if doing so confuses clients or leaks information.

For sensitive data, query-layer projection reduces the chance of accidentally loading and logging unnecessary data. Whether using projections or mappers, object-level permissions must still be checked before returning the response.

## 10. Handling denials and recording audits

When a property is denied, responses must match the API contract and information-disclosure policy. Use `403 Forbidden` when the caller is recognized but lacks permission; use `404 Not Found` if policy requires hiding the existence of the resource. For requests containing non-writable fields, the API may return `403` or a validation error per contract, but must never silently apply a partial update in a way that misleads the client.

Audit events for sensitive operations should record:

- The actor or client principal that issued the request.
- Action, resource ID, tenant, and relevant properties.
- Allow/deny decision and evaluated policy/version if applicable.
- Before and after resource states at the necessary level of detail.
- Timestamp, correlation ID, and request source per policy.

Avoid logging full sensitive values in audit logs unless necessary. For changes to salary, national IDs, or payment details, log the field name, record ID, and change reference ID instead of storing plaintext old/new values in general logs. Audit stores also require read access controls, integrity protection, and appropriate retention limits.

## 11. Testing property and state authorization

Tests should cover every combination of subject, action, object, property, and state. Do not test only whether a role can enter an endpoint.

| Scenario | Outcome to verify |
|---|---|
| User reads public fields of an in-scope profile | Allowed per policy |
| User reads another user's salary field | Denied or field omitted per contract |
| Support agent reads full `nationalId` | Denied or receives masked form per policy |
| User adds `role=ADMIN` in JSON | Unable to change role |
| Client sends a different `tenantId` or `ownerId` | Unable to transfer ownership or tenant |
| Edit address while order is `DRAFT` | Allowed if actor and tenant are valid |
| Edit address while order is `SHIPPED` | Denied |
| Two concurrent requests change state and edit property | No update inconsistent with final state occurs |
| `PATCH` contains unauthorized field | Denied or handled per published contract |
| `PATCH` uses unusual nested JSON path | Does not bypass property allowlist |
| Permissions in token are stale after revocation | Sensitive endpoint enforces defined freshness limit |
| Policy engine or permission store fails | Follows safe fail-closed policy; never grants permission automatically |

Use matrix tests or data-driven tests to combine roles, tenants, relationships, and states. Add integration tests against the real API to catch fields leaking via serializers, nested objects, exports, search, bulk endpoints, and alternate update paths.

## 12. Endpoint design checklist

Before releasing a read or write endpoint, verify:

- [ ] Identified whether the actor is a user, client, or service principal.
- [ ] Checked function authorization and authorization on the exact object.
- [ ] Classified properties and defined read permissions separately from write permissions.
- [ ] Defined which states allow each action or state transition.
- [ ] Sensitive properties such as `role`, `tenantId`, `ownerId`, and `status` cannot be mass-assigned.
- [ ] Request DTOs contain only fields the client is allowed to send.
- [ ] `PATCH` has explicit rules for omitted fields, `null`, nested paths, and forbidden fields.
- [ ] Response DTOs/projections do not unintentionally serialize the full entity.
- [ ] Permission decisions use trusted data sources with explicit freshness bounds.
- [ ] Permission checks and writes are protected against race conditions.
- [ ] Access denials are consistent and avoid disclosing unnecessary data.
- [ ] Audits record sufficient decision context without exposing sensitive values.
- [ ] Tested the matrix of roles, tenants, properties, states, and concurrent requests.

## 13. Design principles

State-based and property-level authorization keeps API data protection aligned with business logic. Explicitly define who can do what, on which object, to which property, and in which state. Use RBAC for baseline permissions, ABAC or ReBAC when attributes and relationships matter; use dedicated state transitions for business actions; and keep request/response DTOs scoped strictly to permitted data.

Never trust permission fields sent by clients, never serialize entities by default, and never decouple state checks from sensitive write operations. **An endpoint is secure only when the action, object, every property, and the business state are all verified using trusted data at decision time.**
