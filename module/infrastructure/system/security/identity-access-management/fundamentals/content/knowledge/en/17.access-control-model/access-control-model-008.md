# Field-level access

## 1. What does field-level access protect?

**Field-level access** controls access at the granularity of individual data fields within a resource. Being permitted to access a record does not guarantee permission to read or modify every attribute in that record.

For example, an employee record might contain:

```json
{
  "id": "E-104",
  "displayName": "Lan",
  "department": "Platform",
  "workEmail": "lan@example.test",
  "homeAddress": "Illustrative address",
  "salary": 30000000,
  "managerNotes": "Illustrative internal notes",
  "tenantId": "acme",
  "managerId": "E-020"
}
```

All values in this article are fictitious sample data. Colleagues may need name, department, and work email. Lan needs to view her personal details. Managers need notes about direct reports. Payroll staff need salary figures within their assigned scope.

If an API checks only “allowed to view record E-104” and serializes the whole object, these callers can receive far more data than authorized.

OWASP classifies this family of flaws as Broken Object Property Level Authorization: access to an object does not justify reading or modifying every property of that object. Flaws occur on both data return paths and update paths. [Source: OWASP API Security Top 10 — API3:2023](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/).

In IAM, field-level access is a fine-grained authorization tier. It must combine identity, action, resource, relationships, and context aligned with business rules.

## 2. Distinguishing function, object, and field access

| Control level | Question | Example |
|---|---|---|
| Function-level | May the caller use this feature? | May they call the employee management API? |
| Object-level or row-level | May the caller access this specific object? | May they view record `E-104` in Acme? |
| Field-level or property-level | Which parts of the object may they read or write? | May they read `salary` or modify `managerId`? |

These layers complement one another.

Someone authorized to read `salary` for payroll still cannot read `salary` in another tenant without access to that object. Conversely, viewing a directory entry does not grant permission to read `salary`.

A conceptual expression:

```text
allow_read_field(subject, object, field, context)
    = permitted to access object within valid scope
      AND permitted to read field per policy
      AND satisfies mandatory conditions
```

For writes:

```text
allow_write_field(subject, object, field, proposed_value, context)
    = permitted to perform update kind on object
      AND permitted to modify field
      AND permitted to perform corresponding state transition
      AND proposed value is valid
```

Access rights and value validity are distinct conditions. A numeric salary within valid bounds must still be rejected if the sender lacks authority to adjust compensation.

## 3. Read and write permissions must be modeled separately

A field may be:

- Readable but not editable.
- Writable through a specialized business workflow without being readable verbatim afterward.
- Readable in redacted form while only a specific group views the full value.
- Excluded from ordinary APIs altogether.

For example, Lan can view her own `salary` but cannot give herself a raise. A manager can edit `managerNotes` for a direct report without necessarily reading `salary` if company policy restricts it.

Do not use a single shared `accessible=true` flag for both directions. A system may need distinct permissions:

```text
employee.read_field.salary
employee.update_compensation
employee.read_field.manager_notes
employee.write_field.manager_notes
employee.change_reporting_line
```

These are illustrative names, not mandatory conventions. Choosing a domain action like `update_compensation` is often clearer for operations needing approval or extra controls than letting a generic profile API mutate raw columns.

Permission to write one field does not implicitly allow altering related fields. Editing `displayName` does not allow modifying `tenantId`, `managerId`, or attributes governing authorization.

## 4. Example policy for employee profiles

### 4.1. Business assumptions

Consider an Acme HR application with these scopes:

- **Self**: user accessing the exact record bound to their own identity.
- **Direct manager**: active reporting relationship to the employee.
- **Assigned payroll**: user holding payroll rights over an assigned set of employees.
- **Colleague**: directory access only within organization-permitted bounds.

Assume all accounts are active and tenant and object-scope checks pass. The table below describes field access strictly under those conditions.

### 4.2. Read permissions

| Field | Self | Direct manager | Assigned payroll | Colleague |
|---|---|---|---|---|
| `id`, `displayName`, `department`, `workEmail` | Yes | Yes | Yes | Yes |
| `homeAddress` | Yes | No | No | No |
| `salary` | Yes | No | Yes | No |
| `managerNotes` | No | Yes | No | No |

Denying `homeAddress` to payroll in this example is a business choice. Another system might need addresses for tax filings, in which case grant access per that requirement rather than inferring it from the word “payroll”.

A user with multiple relationships or roles must be evaluated under designed combination rules. For instance, a payroll user viewing their own profile can see `homeAddress` via the self relationship even though the payroll branch does not grant it.

### 4.3. Write permissions

| Operation or field | Authorized actor in example |
|---|---|
| Update `displayName` via self-profile flow | Self |
| Update `homeAddress` via self-profile flow | Self |
| Edit `managerNotes` | Employee’s direct manager |
| Adjust `salary` | Assigned payroll, via compensation-adjustment workflow |
| Change `department` or `managerId` | Dedicated HR admin workflow, outside self-profile API |
| Change `id` or `tenantId` | Disallowed across all APIs under consideration |

The salary-adjustment workflow also enforces separation of duties: a payroll user cannot adjust their own salary in this example. Holding the role does not remove that constraint.

Mandatory invariants like tenant boundaries or separation of duties must never be bypassed accidentally by an overly broad allow branch. Define evaluation order and policy combination explicitly.

### 4.4. Combining RBAC, ABAC, and ReBAC

A decision may rely on multiple fact types:

```text
May read salary if:
    caller is the employee themselves
    OR is assigned payroll within valid scope

May edit managerNotes if:
    caller holds active direct-manager relationship

May adjust salary if:
    holds matching payroll permission
    AND is assigned to target employee
    AND caller is not the employee themselves
    AND adjustment workflow allows this transition
```

Roles express capabilities, relationships express management or assignment scope, and attributes/context express additional constraints. Field-level access is a decision granularity, not a mandate to use one single model.

## 5. Controlling reads: construct only the permitted representation

### 5.1. Never return raw domain entities

An approach prone to data leaks is:

```text
requireCanReadEmployee(principal, employee)
return serialize(employee)
```

That check might grant only directory access while the entity still holds `salary`, `homeAddress`, and `managerNotes`.

A clearer approach builds the response strictly from permitted fields:

```text
requireObjectAccess(principal, employee)

readableFields = policy.readableFields(principal, employee, context)
response = approvedProjection(employee, readableFields)

return response
```

Never send the entire entity to the client and use JavaScript to hide fields. Data delivered to the browser remains visible in DevTools or another HTTP client.

### 5.2. Controlled mapping example

The Java-style snippet below illustrates building a response. It assumes object access was checked and directory fields are always readable in this flow:

```java
Map<String, Object> response = new LinkedHashMap<>();
response.put("id", employee.id());
response.put("displayName", employee.displayName());
response.put("department", employee.department());
response.put("workEmail", employee.workEmail());

if (policy.canRead(principal, employee, EmployeeField.HOME_ADDRESS, context)) {
    response.put("homeAddress", employee.homeAddress());
}

if (policy.canRead(principal, employee, EmployeeField.SALARY, context)) {
    response.put("salary", employee.salary());
}

if (policy.canRead(principal, employee, EmployeeField.MANAGER_NOTES, context)) {
    response.put("managerNotes", employee.managerNotes());
}
```

This illustrates the concept, not ready-to-drop-in repository code. Real types and policy services must be implemented in the production system.

The key point is that output fields are explicitly selected. When a sensitive column is added to the entity later, it will not appear accidentally just because a serializer discovers a new getter.

### 5.3. DTOs and projections reinforce data boundaries

A directory DTO might include only:

```java
record EmployeeDirectoryView(
    String id,
    String displayName,
    String department,
    String workEmail
) {}
```

A DTO clarifies the output contract, yet does not verify whether the caller may view the object. For fields governed by relationships or context, policies must still run before assembling the view.

Query-level projections avoid fetching unneeded columns. However, selecting fewer columns and evaluating authorization are separate responsibilities; a static projection does not replace dynamic policies.

## 6. Omitting fields, returning null, and partial masking

### 6.1. Omit the field from the response

If a caller cannot read `salary`, the API can omit `salary` from the response. This signals the field is absent from the granted representation.

Example directory response:

```json
{
  "id": "E-104",
  "displayName": "Lan",
  "department": "Platform",
  "workEmail": "lan@example.test"
}
```

### 6.2. Returning null

Some API contracts return `salary: null`. In that case, specify whether `null` means absent, hidden, or either.

If clients must distinguish “not entered” from “not authorized to view”, a dedicated representation may be needed. Even metadata indicating whether a field has a value can be sensitive; do not expose `hasSalary=true` unless policy permits it.

### 6.3. Masking is a level of disclosure

A bank account field might not be returned in full, yet disclose its trailing digits:

```json
{
  "bankAccountLast4": "4321"
}
```

This grants permission to read a redacted representation, not full `bankAccount`. Ensure the full value does not remain in hidden fields, response headers, logs, or adjacent nested objects.

Masking is also not encryption or anonymization. Last four digits, length, or prefixes can still be sensitive depending on data and context.

### 6.4. Requesting fields does not grant permission

An API may accept:

```text
GET /employees/E-104?fields=id,displayName,salary
```

Returned fields must lie within both requested and permitted sets:

```text
returned_fields
    = requested_fields
      INTERSECT allowed_read_fields
      INTERSECT supported_response_fields
```

A contract may also reject the request if disallowed fields are requested rather than returning a subset. Choose explicit, consistent behavior.

Either way, requesting `salary` never grants the client permission to read `salary`.

## 7. Controlling writes and mass assignment

### 7.1. Binding requests directly into entities

Suppose the profile API allows editing `displayName` and `homeAddress`. A user sends:

```json
{
  "displayName": "New Lan",
  "homeAddress": "New illustrative address",
  "salary": 90000000,
  "tenantId": "other-tenant",
  "managerId": "E-999"
}
```

If a framework binds every field onto the entity and the backend calls save, sensitive attributes can be overwritten even though the UI never rendered inputs for them.

This is a form of mass assignment. OWASP recommends dedicated input DTOs and allowlisting bindable properties; those measures must still accompany object- and action-level authorization checks. [Source: OWASP — Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

### 7.2. Allowlists beat excluding a few known fields

If input allows everything except `salary` and `tenantId`, a newly added field like `isPrivileged` becomes writable as soon as the entity grows.

A name-update contract can accept strictly:

```java
record ChangeDisplayNameCommand(String displayName) {}
```

This contract contains neither `managerId` nor `salary`. The backend still must verify whether the caller is authorized to change `displayName` on that exact profile.

Never reuse a full read DTO as an update DTO. Readable and writable field sets usually differ.

### 7.3. Choose how to handle forbidden fields

In this example, we choose strict behavior: if a profile-update request contains any unauthorized field, the entire request is rejected and no fields are saved.

Thus, the request in Section 7.1 cannot update `displayName` while silently ignoring `salary`. The client receives a contract-consistent rejection and can correct the payload.

Other APIs may intentionally ignore certain unknown fields for compatibility, yet must cleanly separate harmless unknown fields from forbidden sensitive fields. Never report update success for values the system actually refused.

### 7.4. Check before mutating managed entities

Safe processing order:

```text
1. Authenticate principal.
2. Load exact object within tenant scope.
3. Parse requested fields and operation.
4. Verify object permission and all involved fields.
5. Validate values and business state transitions.
6. Apply permitted changes.
7. Persist changes within an appropriate transaction.
8. Construct response per read permissions, never returning the raw entity.
```

Avoid binding directly into an ORM-managed entity before checking permissions. Dirty checking or an early flush could persist mutations before authorization completes.

Under our strict contract, a forbidden field must still be rejected even if the submitted value matches the current stored value. Never use secret comparisons against user input to decide whether they are allowed to submit that field.

## 8. Partial updates: absent, null, and deletions

### 8.1. Omitted fields differ from explicit null

In a partial-update API:

```json
{
  "displayName": "New Lan"
}
```

omitting `homeAddress` should not automatically be interpreted as clearing `homeAddress`.

Whereas:

```json
{
  "homeAddress": null
}
```

may mean clearing or setting null depending on contract. Both assigning and clearing are mutations requiring permission.

A DTO with plain nullable fields cannot distinguish “omitted” from “explicitly sent null”. Request parsing must preserve presence metadata when the protocol requires it.

### 8.2. JSON Merge Patch

In JSON Merge Patch, a `null` value in an object member signals removing that member from the target document; omitted members remain untouched. That is the semantics of the format, not a universal rule for every JSON `PATCH`. [Source: RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396).

When mapping onto a domain model, specify what removing a member means and whether business rules permit it. Mandatory or system-managed fields cannot be deleted merely because a patch is syntactically valid.

### 8.3. Full object replacement

A replace operation can affect fields absent from the body because the contract may reset them to defaults or remove them.

Do not inspect only keys present in the payload and ignore implicit resets. Determine all intended side effects before saving.

For records with many system-managed fields, dedicated action endpoints maintain clearer boundaries than an arbitrary entity-replacement endpoint.
