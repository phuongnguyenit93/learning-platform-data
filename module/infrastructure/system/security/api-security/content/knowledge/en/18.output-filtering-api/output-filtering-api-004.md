# Role-based response differences and field authorization

An API returning an employee profile might contain name, work email, personal phone number, salary, HR notes, and internal evaluations. The employee may view their own name and email; a direct manager may view additional management information; Human Resources may be permitted to view salary; ordinary colleagues must not receive internal fields.

If the API merely checks that the caller is logged in and then serializes the entire database entity to JSON, the response can leak data even when the UI does not display those fields. Hiding columns in the UI, using CSS to conceal values, or stripping fields in JavaScript does not protect data already sent over the network.

**Output filtering is deciding which data is permitted to appear in a response before sending it to the client. Field-level authorization evaluates read permissions for each attribute based on the principal, object, and context.** Roles can be an input to the policy, yet should not be the sole basis when permissions also depend on tenant, relationship to the object, purpose of use, or business state.

## 1. What does response filtering protect?

Output filtering controls the content an API returns. It reduces excessive data exposure, protects personal data and internal information, and clarifies the data contract between server and client.

For example, an endpoint:

```http
GET /api/employees/emp-104
Authorization: Bearer <access-token>
```

The database might store:

```json
{
  "id": "emp-104",
  "displayName": "Nguyen An",
  "workEmail": "an@example.com",
  "personalPhone": "+84...",
  "salary": 42000000,
  "bankAccount": "...",
  "performanceNote": "...",
  "disciplinaryRecord": "...",
  "tenantId": "tenant-7"
}
```

Not every principal should receive every field. The API must build a response matching verified read permissions—for example, returning only `id`, `displayName`, and `workEmail` to colleagues; additionally returning `salary` to HR staff with the appropriate permission; and returning `personalPhone` only to the employee themselves or someone with a valid duty.

### 1.1. Output filtering is not UI filtering

UI filtering decides what is displayed on screen. Output filtering decides what is sent from the server.

| Approach | Effect | Does it protect API data? |
|---|---|---|
| Hide fields with CSS or component conditions | Fields may still exist in the response or DOM | No |
| Hide buttons for lower roles | Reduces actions shown in the UI | Does not replace server-side authorization |
| Delete fields in JavaScript after receiving JSON | Data has already reached the client | No |
| Server builds a DTO containing only permitted fields | Unpermitted fields never appear in the response | Yes, if the policy is evaluated properly |
| Server query projection fetches only needed fields | Reduces both data loaded into the app and accidental serialization risk | Yes, a useful mitigation layer |

Clients can always inspect responses using Developer Tools, proxies, or HTTP clients. Therefore, data that is not permitted to be read must be stripped on the server before the response leaves the trust boundary.

### 1.2. Distinguish object authorization from field authorization

Object-level authorization answers whether the principal may access this object. Field-level authorization answers which attributes of that object the principal may read.

For example, a manager has permission to view employee profiles in their team, yet is only permitted to read name, work email, and employment status. They are not permitted to view bank account numbers or disciplinary records. Permission to read an object does not automatically grant permission to read all its fields.

A secure response needs at least two layers:

1. Check whether the principal is allowed to read the object within the current tenant/relationship.
2. For an object allowed to be read, check which fields or field groups may be included in the response.

### 1.3. Output filtering differs from output encoding

These two controls address two distinct risks:

- **Output filtering** decides which fields or data are permitted to be sent to the caller. For example, omitting `internalNote` from responses to unauthorized employees.
- **Output encoding** represents data safely for its usage context so content is not interpreted as executable syntax. For example, when placing a user-entered name into HTML, the frontend must HTML-escape it instead of inserting it directly with `innerHTML`.

A response containing only permitted fields can still contain malicious strings if the client injects those strings into HTML unsafely. Conversely, HTML-escaping does not make a sensitive field permitted to read. The API must filter data by permissions; the client must render data safely for its context.

## 2. Field authorization by role and context

Role-Based Access Control (RBAC) can assign permissions to roles. Field authorization often needs to combine RBAC with attributes and relationships (ABAC/ReBAC) to decide which fields may be read.

A policy can depend on:

- **Principal:** authenticated user, service account, or client.
- **Role/permission:** `EMPLOYEE`, `MANAGER`, `HR_SPECIALIST`, `employee:salary:read`.
- **Object:** specific employee profile, invoice, transaction, or document.
- **Field:** `salary`, `bankAccount`, `internalNote`, `paymentToken`.
- **Context:** tenant, management relationship, processing purpose, profile state, authentication level, and time.

The decision can be expressed as:

```text
canReadField(principal, object, field, context)
```

Do not use an overly broad function like `isAdmin()` to allow serializing every field. A customer support administrator may need permission to lock accounts without needing to see bank account numbers or HR notes. Different roles may share some permitted fields; a role may also be scoped to specific tenants or objects.

### 2.1. Example role-and-field matrix

Suppose an API returns employee profiles with the following fields:

| Field | Employee (self) | Direct manager | HR | Colleague |
|---|---|---|---|---|
| `id`, `displayName` | Readable | Readable within management scope | Readable per duty | Readable if directory allows |
| `workEmail` | Readable | Readable within management scope | Readable per duty | Readable if directory allows |
| `personalPhone` | Readable | Only with specific purpose/permission | Readable per duty | No |
| `salary` | Per self-service policy | Only with dedicated salary permission | Readable per duty | No |
| `bankAccount` | May view partially masked | No | Only specifically authorized group | No |
| `performanceNote` | Per release workflow | Readable within management scope | Readable per duty | No |
| `disciplinaryRecord` | Per applicable policy and regulations | Not by default | Only authorized group | No |

This table is only an example. Actual permissions must be based on organizational policy, applicable laws, and data processing purposes. Do not assume everyone with the `HR` role needs access to every sensitive field.

### 2.2. Per-field permissions are clearer than broad roles

Instead of hard-coding:

```pseudo
if principal.role == "HR":
    include all employee fields
```

explicit permissions can be used:

```text
employee:profile:read
employee:personal-phone:read
employee:salary:read
employee:bank-account:read
employee:performance-note:read
```

Roles are a way to group permissions for easier management. Policies must still check object scope and context. For example, `employee:salary:read` applies only to profiles within the tenant or work scope assigned to the principal.

### 2.3. Read field permission and update field permission are separate

This article focuses on outbound data, yet the same field can have different read and write policies. Being allowed to view `paymentStatus` does not mean being allowed to modify that status; being allowed to edit `displayName` does not mean being allowed to edit `role` or `tenantId`.

Example:

```text
employee:salary:read
employee:salary:update
employee:bank-account:read
employee:bank-account:update
```

When handling `PATCH`, the server must use a dedicated request DTO/allowlist and check update permissions for each attribute. Do not use an output DTO as a request model, do not bind an entire entity, and do not infer write permissions from read permissions. Field filtering on responses does not automatically prevent mass assignment on requests.

### 2.4. Deny by default

If a field has no allow rule, omit it from the response by default. This is safer than serializing everything and trying to list a few prohibited fields.

Especially when a new field is added to an entity or schema, deny-by-default ensures the field does not automatically appear in responses for every role simply because the serializer discovers the new property.

## 3. Classify data before designing responses

You cannot build good field policies without knowing which fields are sensitive and why they need protection. Classify data according to impact if exposed, authorized users, and required retention period.

An illustrative classification:

| Category | Examples | Common output handling |
|---|---|---|
| Public | Product name, public description | Can be returned to any caller per policy |
| Internal | Processing status, operational code | Return only to users/services with a duty |
| Personal data | Email, phone number, address | Restrict by purpose, object, and role |
| Highly sensitive | Account number, financial details, disciplinary records | Dedicated permission, minimization, may be masked or audited |
| Authentication secrets | Password hash, API secret, private key, reset token | Do not return through normal APIs |

Some fields should never appear in business responses, even for ordinary administrators: password hashes, private signing keys, shared secrets, active reset tokens, or technical data that could be used for privilege escalation. If credential administration exists, provide dedicated actions such as create, rotate, or revoke; do not return stored secrets.

### 3.1. Attach classification metadata to fields

A data catalog or metadata can be maintained in code/schemas to record a field's category, owner, and required permissions. Example:

```text
Employee.salary
  classification: CONFIDENTIAL_FINANCIAL
  readPermission: employee:salary:read
  writePermission: employee:salary:update
  auditRequired: true

Employee.workEmail
  classification: INTERNAL_PERSONAL
  readPermission: employee:profile:read
  writePermission: employee:profile:update
  auditRequired: false
```

This is an illustrative representation, not a mandatory metadata standard. What matters is that new fields are reviewed for classification, read/write permissions, and serialization behavior before release.

## 4. Secure response construction workflow

A processing flow can be structured as follows:

```mermaid
flowchart TD
    R[Request] --> A[Authenticate principal]
    A --> O[Authorize object and tenant]
    O --> Q[Query projection within permitted scope]
    Q --> F[Evaluate read permission per field]
    F --> D[Map to response DTO]
    D --> M[Mask / omit / transform if policy requires]
    M --> V[Validate response contract]
    V --> S[Send response]
```

Steps to perform on the server:

1. Authenticate the principal and build the security context from verified credentials.
2. Check read permissions for the object, tenant, and related relationships.
3. Query only the necessary columns or data when determinable up front.
4. Evaluate the field policy based on principal, object, field, and context.
5. Construct a dedicated response DTO/representation containing only permitted fields.
6. Apply masking or transformation when the policy permits returning partial data.
7. Validate the response against the schema/contract before sending.

Do not let the serializer automatically traverse the entire database entity. Entities often contain internal fields, lazy-loaded relationships, metadata, and future attributes that clients do not need to know.

## 5. Use DTOs and allowlists instead of serializing raw entities

A DTO (Data Transfer Object) is a structure dedicated to data exchanged over an API. DTOs clearly define the response contract and prevent database model changes from automatically changing published data.

### 5.1. Risky approach

```java
@GetMapping("/employees/{id}")
public Employee getEmployee(@PathVariable String id) {
    return employeeRepository.findById(id).orElseThrow();
}
```

If `Employee` has `salary`, `bankAccount`, `disciplinaryRecord`, or other internal fields, the serializer may put them into JSON. A future schema change can also accidentally expand the response.

### 5.2. Clearer contract approach

```java
public record EmployeeBasicResponse(
    String id,
    String displayName,
    String workEmail
) {}

public record EmployeeHrResponse(
    String id,
    String displayName,
    String workEmail,
    BigDecimal salary
) {}
```

The service verifies object scope and permissions before choosing the response representation:

```pseudo
principal = authenticate(request)
employee = loadEmployeeWithinAuthorizedTenant(employeeId, principal)
require authorization.can(principal, "employee:read", employee)

if authorization.canReadField(principal, employee, "salary"):
    return EmployeeHrResponse(
        employee.id,
        employee.displayName,
        employee.workEmail,
        employee.salary
    )

return EmployeeBasicResponse(
    employee.id,
    employee.displayName,
    employee.workEmail
)
```

In this example, choosing the DTO depends on verified permissions. For systems with many fields and policies, a centralized response mapper/policy-aware projection can be used instead of creating a DTO for every role combination. However, maintain a clear allowlist so new fields are not automatically emitted.

Do not rely on static serializer annotations like `@JsonIgnore` to express policies that vary by role. Such annotations typically hide fields for all callers or depend on global configuration; they do not evaluate the request's principal, object, and context. Annotations can be suitable for excluding fields that must never be public, whereas dynamic permissions should be handled through explicit DTOs/mappers/policies.

### 5.3. Why are denylists easy to miss?

A denylist like "serialize every field except `password` and `secret`" creates risk when `bankAccount`, `internalNote`, or `riskScore` is added to the entity. The new field can appear automatically because it has not yet been added to the prohibited list.

An allowlist defines which fields are returned for a representation. When a new field is added, it does not appear until it is reviewed and intentionally added to the response contract.

## 6. Query projections and minimizing sensitive data in memory

DTO filtering after loading the full entity can prevent fields from appearing in JSON, yet the application has still read sensitive data into the process. That increases the risk of exposure through debug logs, exceptions, traces, or other mapping code.

When it is known up front which fields a principal/role needs, select only the appropriate columns in the query:

```sql
SELECT employee_id, display_name, work_email
FROM employees
WHERE employee_id = :employeeId
  AND tenant_id = :principalTenantId;
```

When the principal has permission to view salary, a separate query/projection can add `salary` after the policy is checked. With object-dependent policies, you may need to fetch minimal metadata first, verify permissions, and then query sensitive fields.

Query projections do not replace authorization. Tenant and object conditions must still come from the verified principal; never let the client pick an arbitrary `tenantId` to query. Also inspect secondary queries, ORM relationships, and lazy loading so out-of-scope data is not loaded.

### 6.1. Avoid serializing ORM entities directly

ORM entities often contain relationships such as `employee.manager`, `employee.payrollRecords`, or `employee.auditEvents`. Serializers can traverse deeply, trigger lazy loading, cause cycles, or unintentionally include sensitive data from related objects in responses.

Map explicitly to DTOs and bound the returned graph. Do not enable automatic serialization of all relationships just because the framework supports it.

## 7. Choosing among omit, mask, redact, and null

Fields do not always have to be stripped completely. Multiple representations can be used depending on the purpose and API contract.

| Handling | Meaning | Example |
|---|---|---|
| Omit | Do not include the field in the response | Do not return `salary` to a colleague |
| Mask | Show only a partial value | `**** 4821` for an account number |
| Redact | Replace the value with a removed-label marker | `[REDACTED]` in an internal report |
| Transform | Return only an aggregated/less sensitive form | Return `salaryBand` instead of exact salary |
| Null | Field exists in schema with a null value | Use only when null has clear business semantics |

### 7.1. Omit when the caller lacks read permission

Omission is usually appropriate when a field does not belong to the principal's representation. For example, a colleague's response does not contain `salary`:

```json
{
  "id": "emp-104",
  "displayName": "Nguyen An",
  "workEmail": "an@example.com"
}
```

Do not return a placeholder that could disclose that the field exists or distinguish policies when unnecessary. The API contract should document that certain fields may be absent depending on permissions.

### 7.2. Mask when partial data is still needed

Masking is useful when users need to confirm information without knowing the full value. For example, a payment screen might show the last four digits of a card or account.

Masking must be performed server-side. Do not send the full value and ask the UI to mask it. Also ensure no secondary endpoint, log, or export returns the full value to the same principal if they lack permission.

### 7.3. Null does not mean permission denied

If `salary: null` could mean "not yet entered", "not applicable", or "caller lacks permission", clients will struggle to distinguish them and may draw wrong conclusions. Using null to conceal permissions can also reveal that the field exists.

Define semantics clearly:

- `null` represents data that is genuinely absent or not applicable according to the schema.
- Omit represents a field that does not belong to the response representation or is not granted by policy, if the contract allows.
- Error response is used when the client explicitly requests a field disallowed by policy and the API chooses to reject the entire request.

There is no single approach for every API; what matters is consistency and avoiding accidental disclosure of sensitive data or structure.

## 8. Field selection and the `fields` query parameter

Some APIs allow clients to request the set of fields they need:

```http
GET /api/employees/emp-104?fields=id,displayName,workEmail
```

Field selection can reduce payload size and help clients retrieve only needed data. However, the client-requested field list is not authorization. The server must still enforce an allowlist and field authorization.

Example:

```pseudo
requestedFields = parseAndValidateFieldSelection(request.query.fields)
allowedFields = fieldPolicy.allowedReadFields(principal, employee, context)

if requestedFields contains field not in publicSchema:
    return 400

if requestedFields contains field not in allowedFields:
    return forbiddenOrConcealedResponseAccordingToPolicy

return project(employee, requestedFields intersect allowedFields)
```

Two common ways to handle unpermitted fields:

- **Reject the request:** suitable when the client explicitly requests a sensitive field; a generic error can be returned per policy so it does not reveal whether the field exists.
- **Ignore prohibited fields:** suitable for some flexible APIs, yet must be documented and avoid misleading clients into thinking the data does not exist.

Do not silently return full values merely because the client named the field. Also limit the number of fields, path depth, and response size so field selection cannot become an overly broad querying mechanism.

### 8.1. API contracts when responses vary by permission

If the same endpoint returns different field sets depending on the principal, API documentation must clearly describe which fields are always present and which are optional or appear only with specific permissions. When representations differ significantly, define separate response DTOs/schemas or `oneOf` in OpenAPI so clients understand valid response shapes.

Do not let clients rely on a sensitive field always being present and returning `null` when prohibited if `null` normally means the data does not exist. Clients should handle optional fields and not treat a missing field as proof of user permissions. When adding a new field, update the schema, policy, tests, and documentation in the same change.

## 9. Field authorization for nested responses and collections

Responses can contain nested objects:

```json
{
  "id": "order-1001",
  "customer": {
    "displayName": "Nguyen An",
    "email": "an@example.com",
    "personalPhone": "+84..."
  },
  "payment": {
    "status": "PAID",
    "cardLast4": "4821",
    "providerReference": "..."
  }
}
```

Permission to read an order does not automatically grant permission to read every field of customer or payment. Apply policies to each nested object and sensitive field. If a user may view `customer.displayName` but not `customer.personalPhone`, the serializer must handle that properly at the nested level.

### 9.1. Collections can contain objects with differing permissions

An employee list may include people from multiple teams or tenants. Do not compute a single field allowlist by role and apply it to every object if permissions depend on the relationship to each individual object.

For example, a manager may view `performanceNote` for employees on their team but not for employees on other teams. The API must filter objects first, then compute the field representation according to policy for each object or per group of objects sharing the same policy.

### 9.2. Pagination, counts, and aggregation

Field filtering must be consistent across list/search/count/export endpoints. Do not have the detail endpoint hide a field while the search endpoint returns `salary`, or have a list response omit objects while `totalCount` reveals the number of out-of-scope objects.

Aggregations can also leak data when groups are too small. For example, a manager who cannot view individual salaries could deduce an employee's salary if the API returns the average salary of a team with only one member. Evaluate permissions on both aggregated data and inference risks from the results.

## 10. Field authorization in GraphQL and flexible APIs

GraphQL allows clients to pick fields in queries, yet schema visibility or a field's presence in the schema does not mean the caller is authorized to read that field.

Example:

```graphql
query Employee($id: ID!) {
  employee(id: $id) {
    displayName
    workEmail
    salary
    disciplinaryRecord
  }
}
```

The resolver or service layer must check permissions for `salary` and `disciplinaryRecord`. Protecting only the `employee` resolver is insufficient if nested resolvers can be invoked independently or DataLoaders load unbounded data.

Key principles:

- Enforce authorization at the resolver/service layer for sensitive fields.
- Use DataLoaders with cache keys suited to principal/tenant, or cache only data already authorized in a safe shared layer.
- Limit query depth, complexity, and object counts to prevent resource abuse.
- Verify nested objects and fields independently; do not assume parent permissions propagate down to every child.
- Decide clearly how prohibited fields are handled: field-level error, null per schema, or another response; do not let errors accidentally leak values.
- Protect introspection/schema metadata according to the threat model, yet do not treat hiding the schema as authorization.

For REST, JSON:API, OData, or endpoints with sparse fieldsets, the same principle applies: clients can choose the representation, while the server decides which fields are permitted to be returned.

## 11. Field authorization for events, exports, and background jobs

Synchronous HTTP responses are not the only place where fields need filtering. Data can leave the system via:

- WebSockets or server-sent events.
- Webhooks sent to partners.
- CSV/PDF file exports.
- Email notifications and scheduled reports.
- Message queues or event streams.
- Background jobs generating downloadable files minutes later.

Each channel needs its own representation and policy. Do not serialize raw entities into events and broadcast them to all subscribers. When permissions change, pending subscriptions or jobs may need to re-evaluate permissions before emitting data.

For exports, check permissions at request creation time and when the job executes if data or permissions may have changed. Generated files must have appropriate access scope, download expiration, and auditing. Issue signed URLs only after verifying download permissions; the URL acts as a bearer capability during its validity window.

## 12. Caching and role-varying responses

When responses vary by principal or role, caching becomes a critical security boundary. If the cache key is based only on the URL, a response generated for HR could be served to another colleague.

Example:

1. HR calls `/api/employees/emp-104` and receives a response containing `salary`.
2. A CDN or reverse proxy caches the response by URL.
3. A colleague calls the same URL and receives the cached response without running field authorization.

This is a data leak even though the origin API enforces the right policy.

Measures:

- For responses containing private data, use `Cache-Control: private` or `no-store` as required and verify proxy/CDN configuration.
- If caching at the application layer, keys must be isolated by the necessary principal/tenant/permission context; do not use a simple role name if permissions also depend on the object.
- Invalidate caches when roles, permissions, tenant memberships, or object classifications change.
- Set TTLs suited to how quickly policies can change.
- Test warming the cache with a high-privilege role and then requesting with a low-privilege role, and vice versa.
- Review `ETag`/304, shared caches, browser caches, and DataLoader caches.

`Vary: Authorization` can assist some HTTP caching models, yet does not replace secure cache configuration. Verify that CDNs/proxies actually honor the header and do not unintentionally log or share private responses.

## 13. HTTP statuses and errors when a field is not permitted

The API must consistently define how to handle requests where an object is accessible but a specific field is not permitted to be read.

Common options:

- Return a response DTO omitting the field per the principal's representation, typically still `200`.
- If the client explicitly requests a prohibited field, reject the entire request with `403` or an appropriate concealed response per policy.
- If the object itself is not accessible, use `403` or `404` per object authorization and anti-enumeration policy.
- If a field name does not belong to the public schema or the query is invalid, return a validation error such as `400`.

Do not return sensitive values in error details, stack traces, or validation messages. Nor should a message like "field salary exists but is restricted" expose internal schema details if the client does not need to know. Internal logs can record clearer reason codes, but access to them must be protected.

## 14. Common output filtering mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Returning raw ORM/entities | Internal fields appear automatically | Use allowlist DTOs |
| Hiding fields only on the frontend | Clients still receive full data | Filter on the server before responding |
| Denylisting a few secret fields | New fields leak out automatically | Default deny and allowlists |
| Using a generic admin role for all fields | Overly broad permissions | Dedicated permissions per field/action and context |
| Checking object without checking fields | Exposes sensitive attributes | Field-level authorization |
| Filtering only detail endpoints | List/export/search still leak | Use a consistent policy across all representations |
| Auto-serializing nested entities | Leaks fields in child objects | DTOs and policies for each nested resource |
| Caching solely by URL | High-role response reused for low-role callers | Cache isolation and private/no-store |
| Using null to conceal every field | Ambiguity between absent and unauthorized | Define clear semantics for omit/mask/null |
| Logging full responses | Data leaks outside the API | Mask/minimize logs and restrict access |
| Returning all data on policy error | Fail-open | Deny by default; fail closed for sensitive fields |
| Adding fields to schema without review | Unexpected response expansion | Review data classification and contracts when adding fields |

## 15. Testing field authorization

Testing must cover principals, roles, objects, tenants, fields, and how responses are built. One test verifying that "admin sees the salary field" is not enough; you must prove lower roles cannot obtain the field via direct API calls, field selection, or alternative endpoints.

### 15.1. Basic test matrix

| Principal | Object | Requested field | Expected outcome |
|---|---|---|---|
| Employee (self) | Own profile | `displayName`, `workEmail` | Present per policy |
| Employee (self) | Own profile | `bankAccount` | Masked or permitted per self-service policy |
| Colleague | Another's profile | `salary` | No value in response |
| Manager | Team member's profile | `performanceNote` | Present if policy allows |
| Manager | Other team's profile | `performanceNote` | Not readable |
| HR with permission | Assigned-scope profile | `salary` | Readable and audited if required |
| HR without specific permission | Any profile | `bankAccount` | Denied or omitted per policy |
| Tenant A user | Tenant B profile | Any private field | Denied by object authorization |
| Export service account | Assigned data | Export-permitted fields | Only fields in the export policy |

### 15.2. Required test groups

1. **Role matrix:** compare responses across different roles on the same object.
2. **Object/tenant matrix:** same role, different owner, team, or tenant.
3. **Field selection:** attempt to request sensitive fields via query parameters, GraphQL, or sparse fieldsets.
4. **Nested resources:** check fields on child objects and related relationships.
5. **Collection/export:** test list, search, count, aggregate, CSV/PDF, and background jobs.
6. **Cache isolation:** warm the cache with a high-privilege principal, then access with a low-privilege principal.
7. **Error behavior:** check that status/body/headers do not expose out-of-policy fields or schemas.
8. **Schema evolution:** add a new field in tests and verify it does not automatically appear in existing role DTOs.
9. **Logging:** verify sensitive fields do not appear in application logs, traces, or error reports.
10. **Policy failure:** simulate PDP/permission store failure and verify sensitive fields are not returned via fail-open.

### 15.3. Inspect actual responses

Do not test only Java DTO objects in unit tests. Call the endpoint via HTTP integration tests and verify the final JSON:

```pseudo
response = GET /api/employees/emp-104 with tokenFor("COLLEAGUE")
assert response.status == 200
assert response.json contains "displayName"
assert response.json does not contain "salary"
assert response.json does not contain "bankAccount"
assert response.body does not contain knownSalaryValue
```

Check field names, aliases, nested properties, response headers, error details, and cached data. If the API uses compression or encoding, tests should parse responses according to the protocol rather than searching raw bytes for substrings.

## 16. Logging, auditing, and monitoring output filtering

For sensitive fields, the system may need to audit who read which field, on which object, and for what purpose. It is not necessary to log entire responses; access events can record the field group and reason code.

Example audit event:

```json
{
  "event": "sensitive_field_read",
  "principalId": "user-42",
  "action": "employee:salary:read",
  "objectType": "employee",
  "objectId": "emp-104",
  "fieldGroup": "compensation",
  "decision": "ALLOW",
  "requestId": "req-7f31",
  "timestamp": "2026-11-18T10:15:30Z"
}
```

Do not log sensitive field values into audit events unless necessary. Logs require restricted access, encryption, retention, and tamper-detection capabilities.

Signals to monitor:

- Read counts for sensitive fields by principal, role, tenant, and endpoint.
- Spikes in requests asking for `salary`, `bankAccount`, `internalNote`, or secret-category fields.
- Field authorization denial rates and attempts to query fields not in the schema.
- Exports containing sensitive fields and the number of objects returned.
- Cached responses that differ by permission yet share a cache key.
- Policy decision timeouts or mapping errors causing abnormal field omissions/allows.

Do not create unbounded metric label cardinality using every object ID or user ID. Use aggregated metrics by group; investigation details belong in controlled logs/audits.

## 17. Pre-release checklist for responses with role-based data

- [ ] Classify fields by sensitivity level, purpose, and data owner.
- [ ] Clearly define the principal, object, field, and context used in policies.
- [ ] Verify object authorization before evaluating field permissions.
- [ ] Use DTOs/allowlists; do not serialize raw ORM entities or object graphs automatically.
- [ ] New fields do not appear by default until reviewed and permitted.
- [ ] Query projections fetch only necessary data when possible.
- [ ] Nested objects, lists, searches, counts, aggregates, exports, and events all apply appropriate filtering.
- [ ] Omit/mask/redact/null have clear and consistent semantics.
- [ ] Client-requested field selections are still authorized by the server.
- [ ] Caches are isolated by principal/tenant/policy or responses are marked private/no-store appropriately.
- [ ] Errors, logs, traces, analytics, and exports do not expose out-of-policy fields.
- [ ] Policy engine failures do not cause sensitive fields to be returned by default.
- [ ] Integration tests exist for roles, objects, tenants, fields, nested responses, and caching.
- [ ] Auditing/monitoring is in place for sensitive field access as required.

## 18. Key principles to remember

The response is part of the API security boundary. A user may be allowed to read an object without being allowed to read every field inside it. Roles help group permissions, yet field policies must still consider the object, tenant, relationship, and context. Classify data, use allowlists/DTOs, and serialize only permitted fields.

Hiding fields in the UI, removing fields in JavaScript, or serializing entities while hoping no one notices does not protect data. Query projections reduce sensitive data entering the process; DTOs and policy-aware mappers control the response contract. Omit, mask, redact, and null must have clear semantics.

Test actual HTTP responses across detail, list, search, GraphQL, export, event, and cache paths. A field hidden in the primary endpoint that appears in a nested response or CDN cache is still a vulnerability. When no allow rule exists, do not return the field by default; when the policy service fails, do not let sensitive data be sent out.

## References

- OWASP API Security Top 10 (2023) — API3:2023 Broken Object Property Level Authorization.
- OWASP Authorization Cheat Sheet — deny by default and verify permissions on every request.
- OWASP REST Security Cheat Sheet — response data minimization and access control.
- OWASP GraphQL Cheat Sheet — authorization in resolvers, query limits, and field protection.
- OWASP Mass Assignment Cheat Sheet — allowlisting properties that may be bound and updated.
- RFC 9110 — HTTP Semantics: cache directives, status codes, and representations.
