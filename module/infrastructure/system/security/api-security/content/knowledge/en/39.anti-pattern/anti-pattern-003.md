# Serializing Full Entities and Hiding Fields on the Client

A common API design mistake is returning a persistence entity/database model directly from the backend, letting the serializer convert nearly all attributes into JSON, and relying on the frontend to hide fields the user should not see. For example, a response contains `salary`, `internalNote`, `riskScore`, `passwordHash`, `tenantId`, or `isAdmin`, while the UI renders only a few necessary fields. This creates a false sense of security because the user cannot see the extra data on screen.

This is a **data exposure anti-pattern**. Once the server sends a field in an HTTP response, the caller can inspect it via DevTools, a proxy, mobile instrumentation, curl, or any HTTP client. CSS, JavaScript, component conditionals, or frontend display permissions only control the UI; they cannot retract data already transmitted over the network. The API must decide server-side which fields are permitted for reading and serialize only that subset.

Within the scope of `SECURITY_API_SECURITY`, responses must be designed around the endpoint, principal, tenant, object, and business purpose. Use allowlist-based response DTOs or projections, enforce field-level authorization on the server, verify nested relationships, and include only the minimum required data in the contract. An entity is the backend's persistence model; it is not automatically the API's public contract.

## 1. Why does hiding fields on the client fail to protect data?

Suppose an endpoint returns:

~~~json
{
  "id": "emp-104",
  "displayName": "Nguyen An",
  "department": "Finance",
  "salary": 52000000,
  "bankAccount": "00123456789",
  "internalNote": "Under investigation",
  "riskScore": 87,
  "isAdmin": false
}
~~~

The UI displays only `displayName` and `department`. The remaining fields still reside in the response body and have already been delivered to the caller's device. A user can:

- Open the Network tab in browser DevTools and read the raw JSON.
- Call the API directly with curl, Postman, or a script.
- Use a proxy to capture and inspect the response.
- Read the data from application memory/state after JSON parsing.
- Modify JavaScript to remove the field-hiding condition.
- Extract responses from a mobile app or browser extension.
- Observe the data persisted in caches, analytics, crash reports, or client logs.

Therefore, "not rendered" does not mean "not disclosed." If a caller is not permitted to read a field, that field must not appear in the response sent to the caller.

### 1.1. The client is not a security boundary

The frontend executes inside a user-controlled environment. A user can modify:

- JavaScript bundles or source maps.
- State management/stores.
- Component conditionals and CSS.
- Request URLs, query parameters, and headers.
- Response parsers or role-checking logic.
- Mobile application binaries/runtime.

The example below only hides a UI element:

~~~javascript
if (currentUser.role !== "HR_ADMIN") {
  hideSalaryColumn();
}
~~~

If the API already returned `salary`, the user can read the value without displaying the column. Such a condition may help UX, but it is not authorization.

### 1.2. Data can leave the system through many paths

The response body is not only visible on screen. It can be stored or forwarded by:

- Browser caches, service workers, and offline storage.
- Mobile local databases or application caches.
- Reverse proxies, CDNs, or API response caches.
- Observability agents, request/response loggers, and APMs.
- Analytics SDKs, session replays, or crash reports.
- Extensions, debugging tools, and user proxies.

Not every system stores raw responses in all of these places, but sending unnecessary data increases the number of places where exposure can occur. Data minimization reduces both the attack surface and the impact when a logging or caching layer is misconfigured.

## 2. Entities and API response DTOs serve different purposes

Entities typically describe persistence state and domain relationships. They may include internal fields, workflow states, metadata, foreign keys, audit fields, or ORM relationships. An API response DTO describes the exact set of information a caller is allowed to receive for a given use case.

| Persistence entity | API response DTO |
|---|---|
| Serves storage and domain logic | Serves the consumer contract |
| May contain all internal attributes | Contains only approved fields |
| Has ORM relationships and lazy proxies | Has a stable, explicit response structure |
| Changes with schema/domain refactoring | Evolves with API versioning and contract |
| May include secret references, audit data, internal state | Excludes unnecessary or unauthorized data |
| Should not be serialized directly | Serves as a controlled serialization boundary |

An `Employee` entity might contain `salary`, `bankAccount`, `disciplinaryNote`, `managerId`, `tenantId`, `createdBy`, and `updatedAt`. A public directory endpoint only needs `id`, `displayName`, and `department`. Never use a single shared entity and hope every frontend remembers to hide sensitive fields.

### 2.1. An entity is not a contract

If a controller returns an entity directly, persistence changes can accidentally change the API:

- Adding an internal field to the entity may automatically expose it in JSON.
- Changing an ORM relationship may expand or create circular references in responses.
- Renaming a property can break clients.
- Adding a getter can cause Jackson to serialize an extra property.
- A new field can be returned to all roles without going through security review.

Separating DTOs lets the database/domain evolve without unintentionally altering the public contract.

### 2.2. Do not use one giant DTO for every role

Another risky approach is creating an `EmployeeResponse` containing all fields and conditionally populating subsets per role. Large DTOs easily cause confusion, default/null ambiguity, and missed permission checks when adding new properties.

Prefer use-case-specific response models:

- `EmployeeDirectoryItem`: basic fields for directory listings.
- `EmployeeSelfProfile`: personal information the user is allowed to view.
- `EmployeeHrRecord`: HR fields restricted to authorized HR roles.
- `EmployeePayrollSummary`: payroll data intended for payroll roles.

DTOs may share safe value objects, provided the contract and authorization remain explicit. If fields must vary dynamically by permission, that decision must occur on the server before building the response.

## 3. Data minimization: return only what is needed

Data minimization is the principle of collecting, processing, and disclosing only the data necessary for a specific purpose. For API responses, ask:

1. Which use case does the consumer need this field to complete?
2. Is the current caller authorized to read this field?
3. Does the field contain personal, secret, internal, or cross-tenant data?
4. Can a less sensitive value or aggregate be returned instead of the raw value?
5. Does the field need to appear in every API version and for every role?
6. Could the field be copied into caches, logs, or analytics?

Examples:

| Use case | May need to return | Typically should not return |
|---|---|---|
| Employee directory | ID, display name, team | Salary, bank account, disciplinary note |
| Self profile | Viewable/editable contact info | Internal risk score, admin flags |
| Order list | Order ID, status, display total | Payment token, internal fraud signal |
| Payment status | Payment ID, status, authorized amount | Full card data, provider credentials |
| Support case | Case ID, public status, messages | Internal moderation notes, secret debug data |

Do not return fields "just in case the frontend needs them later." When a new use case arises, add the field to the contract only after confirming permissions, data classification, and actual consumer need.

### 3.1. Classify data before designing responses

You can use internal classification tiers such as:

- Public: permitted to be published without authentication.
- Internal: for use only within the organization or authorized workloads.
- Confidential: customer/employee data or sensitive business data.
- Restricted/secret: credentials, private keys, tokens, password verifiers, or data whose disclosure carries severe consequences.

Tier names and counts depend on organizational policy. What matters is that each field has an owner, purpose, and access rule. Never put secrets into a DTO and rely on annotations or client hiding.

## 4. Field-level authorization must be enforced on the server

Authorization does not only decide whether a caller can invoke an endpoint. One endpoint may return a different subset of data depending on the principal and object.

Examples:

- An employee viewing their own profile.
- A manager viewing the names and teams of members within their managed group.
- HR viewing specific personnel fields aligned with their job function.
- A payroll service reading salary data for a valid payroll cycle.
- A support operator viewing only data granted by a ticket/time-bound authorization.

You cannot infer that a user with `employees:read` may read every field of every employee. Combine function permissions, object scope, tenant boundaries, and field policies.

### 4.1. Field and actor matrix

| Field | Employee self | Same-team manager | HR role | Public directory |
|---|---|---|---|---|
| `displayName` | Read | Read | Read | Read |
| `department` | Read | Read | Read | Read |
| `workEmail` | Read | Scoped read | Read | Readable if published |
| `salary` | Per policy | Not by default | Purpose-scoped read | Deny |
| `bankAccount` | Dedicated workflow | Deny | Restricted payroll role | Deny |
| `disciplinaryNote` | Dedicated process | Deny | Authorized role | Deny |
| `internalRiskScore` | Deny | Deny | Specialized role only if lawful | Deny |
| `tenantId` | Usually unnecessary | Usually unnecessary | Internal use if needed | Deny |

This table is illustrative. Actual permissions must reflect system policies, legal requirements, purpose, and data classification.

### 4.2. Decide field access prior to serialization

A safe flow:

1. Authenticate principal/service identity.
2. Load the object within the principal's tenant/scope.
3. Check function permission.
4. Check object-level authorization.
5. Determine fields permitted for the actor and purpose.
6. Map to an allowlisted response DTO.
7. Serialize the DTO and return the response.

Do not serialize the full entity and strip fields in a response interceptor or on the client. If a role-based response filter is used, it must be server-side, fail-closed, testable, and backed by an explicit policy; dedicated per-use-case DTOs are generally easier to audit.

### 4.3. Do not scatter role-name checks across controllers

Logic such as `if (role == "ADMIN")` scattered in many places easily becomes inconsistent. Use a permission/policy service or a mapper receiving a verified access context. However, do not turn the mapper into a place that guesses permissions from client-sent fields. Principal, tenant, and grants must originate from a trusted security context.

## 5. Allowlist-based response DTOs

An allowlist means each response model explicitly enumerates the fields permitted for return. When an entity gains a new field, the DTO does not automatically include it in the response.

Example internal entity:

~~~java
@Entity
class Employee {
    @Id
    private UUID id;
    private String displayName;
    private String department;
    private String workEmail;
    private BigDecimal salary;
    private String bankAccount;
    private String internalNote;
    private UUID tenantId;
    private boolean admin;
    // getters and domain behavior
}
~~~

Should not be returned directly:

~~~java
@GetMapping("/employees/{id}")
Employee getEmployee(@PathVariable UUID id) {
    return employeeRepository.findById(id).orElseThrow();
}
~~~

The controller above can cause the serializer to expose every property it discovers, depending on Jackson settings, getters, annotations, and proxies. Having private fields on an entity does not stop serialization if getters or property accessors exist.

Explicit response DTO:

~~~java
public record EmployeeDirectoryResponse(
    UUID id,
    String displayName,
    String department
) {}
~~~

The mapper copies only approved fields:

~~~java
EmployeeDirectoryResponse toDirectoryResponse(Employee employee) {
    return new EmployeeDirectoryResponse(
        employee.getId(),
        employee.getDisplayName(),
        employee.getDepartment()
    );
}
~~~

Controller:

~~~java
@GetMapping("/employees/{id}")
EmployeeDirectoryResponse getEmployee(
        @AuthenticationPrincipal ApiPrincipal principal,
        @PathVariable UUID id) {
    Employee employee = employeeService.findVisibleEmployee(principal, id);
    authorization.requireCanReadDirectoryEntry(principal, employee);
    return employeeMapper.toDirectoryResponse(employee);
}
~~~

Adapt this example to your actual framework and policies. `findVisibleEmployee` must scope by tenant/visibility; authorization must verify the object; the mapper only builds the allowlisted response. DTOs do not perform authorization themselves, and authorization does not replace data minimization.

### 5.1. Separate request DTOs and response DTOs

Do not reuse the same class for requests and responses. Requests contain only fields the caller is permitted to submit; responses contain only fields the caller is permitted to read. These two sets usually differ:

- `CreateOrderRequest`: product ID, quantity, shipping selection.
- `OrderResponse`: order ID, status, display total, timestamps.
- `OrderEntity`: tenant ID, fraud state, internal notes, audit fields, persistence version.

Never accept `tenantId`, `ownerId`, `approvedBy`, or `isAdmin` from requests if the server must determine them. Do not return those fields merely because they exist on the entity.

### 5.2. Projections for large queries

For list/search endpoints, query a projection containing only needed fields rather than loading the entire entity and mapping afterwards. This minimizes data access, prevents accidental lazy-loading, and clarifies the response contract.

JPQL projection example:

~~~java
public record EmployeeRow(
    UUID id,
    String displayName,
    String department
) {}

@Query("""
    select new com.example.api.EmployeeRow(
        e.id, e.displayName, e.department
    )
    from Employee e
    where e.tenantId = :tenantId
    """)
Page<EmployeeRow> findDirectoryRows(
    UUID tenantId, Pageable pageable);
~~~

Here, tenant ID must come from the verified authenticated principal/tenant context, not directly from a query parameter as an authoritative source. Object visibility and permissions must still be checked against domain policies; query projections reduce loaded fields but do not replace authorization.

## 6. Nested relationships and object graph serialization

Entities often hold relationships like `Employee.manager`, `Employee.payroll`, `Order.customer`, `Order.payment`, or `User.roles`. Serializing an object graph directly can cause responses to expand unexpectedly.

Risks:

- Sensitive fields inside related entities get serialized along with the root object.
- Bidirectional relationships cause loops or infinite recursion.
- Lazy relationships load unexpectedly.
- N+1 queries slow down endpoints or invite abuse.
- Consumers receive extra data merely because an ORM relation was added.
- An object from another tenant leaks through a nested relationship.

For example, `Order` has `customer` and `payment`; an order list response does not necessarily need the entire customer entity and payment entity. Define nested DTOs:

~~~java
public record CustomerSummary(UUID id, String displayName) {}

public record OrderResponse(
    UUID id,
    String status,
    BigDecimal displayTotal,
    CustomerSummary customer
) {}
~~~

Map `CustomerSummary` only after verifying that the relationship is authorized for display. Never return the full `PaymentEntity` just to expose `payment.status`.

### 6.1. Collections and pagination

Do not serialize entire collections like `customer.orders` or `employee.auditEvents` inside a single response. Use dedicated endpoints, pagination, controlled field selection, and quotas. Limit item counts, nesting depth, and response sizes.

### 6.2. GraphQL and field resolvers

GraphQL lets clients pick fields, but the fact that a client does not request a field is not authorization. Any caller can add sensitive fields to their selection set. Every sensitive resolver/field must check permissions and object scope; schema visibility does not replace runtime authorization if callers can still query the field.

## 7. Serializer annotations are not the primary allowlist strategy

Jackson provides annotations like `@JsonIgnore`, `@JsonProperty`, `@JsonView`, or custom serializers. They are useful for controlling serialization mechanics, but relying on them directly on entities to manage security creates tight coupling and hard-to-verify policies.

### 7.1. `@JsonIgnore`

`@JsonIgnore` can serve as a defense-in-depth layer for a field that must never be serialized by any API. However:

- Role-specific visibility cannot rely on a static annotation alone.
- An internal endpoint might require a field that a public endpoint must withhold.
- Annotations can be overridden by mixins/configurations or other serializers.
- Developers may add a new field without realizing it needs an annotation.
- Serialization of nested objects still requires review.

Do not treat `@JsonIgnore` as a replacement for response DTOs and field policies.

### 7.2. `@JsonView`

`@JsonView` can define distinct views, but you must guarantee the view is chosen by server-side policy and every endpoint selects the right view. If a controller defaults to a broad view or lets the client influence the view, sensitive fields can leak. Overlapping views also become hard to audit when role and tenant policies grow complex.

### 7.3. Custom serializers and response advice

Serializers/filters can help with cross-cutting concerns such as redaction or formatting. If used to enforce field authorization, ensure:

- Explicit policies that fail closed when access context is missing.
- No reliance on unverified role/tenant headers.
- Consistent handling across nested objects and collections.
- Testing across all endpoints, error paths, and API versions.
- No mutation of shared entities or response state across requests.

For most business APIs, use-case-specific DTOs/projections are easier to audit than serializing an entity and stripping fields at the end of the pipeline.

## 8. Caching, ETags, and response reuse

Even when the server builds the right response for one user, caching with the wrong key can deliver that response to another user. This is especially dangerous for fields displayed per role or tenant.

Check:

- Is a public response genuinely public?
- Do private responses carry appropriate `Cache-Control` directives?
- Can shared proxies/CDNs cache responses containing personal data?
- Does the cache key include all required dimensions such as tenant, locale, or permission version?
- Could an ETag accidentally confirm an object in another tenant or leak state?
- When permissions are revoked, are cached responses invalidated or expired quickly enough?
- Do service workers/mobile caches retain data after logout or account switch?

For responses containing sensitive data, `Cache-Control: private` or `no-store` is usually needed depending on the use case and threat model. Never rely on frontend cache clearing as the sole control; server/proxy and client storage policies must be designed together.

Never cache a superset response and leave the client to filter fields by role. The cache must store only the representation authorized for that cache key, or cache internal data on the server and build the principal-specific DTO on each response.

## 9. Logging, tracing, and error responses

After removing fields from primary responses, verify that data is not leaking through errors, logs, or traces.

- Do not log raw entities or full responses containing sensitive fields.
- Do not log tokens, password verifiers, API keys, bank data, or internal notes.
- Redact by schema/data classification, not solely by field name.
- Never return rejected entities or object dumps in error messages.
- Keep PII/secrets and nested objects out of trace attributes.
- Retain sufficient audit info for traceability, accessible only to authorized roles.
- Send only necessary fields to analytics with proper retention and access controls.

Insecure example:

~~~java
catch (Exception ex) {
    log.error("Failed to return employee: {}", employee, ex);
    throw ex;
}
~~~

If the entity's `toString()` includes sensitive fields, logs will create an extra copy of that data. Log controlled IDs/operation codes and appropriate exception classes/correlation IDs instead of dumping the entire entity.

## 10. Field masking is different from field authorization

Masking shows a partial value, such as email `a***@example.com` or only the last four digits of an account number. Masking can reduce exposure when a caller is authorized to see a limited representation. It does not replace authorization.

| Situation | Handling |
|---|---|
| Caller is not authorized to read the field | Omit the field or return the contract-defined representation |
| Caller is allowed to view but only needs partial identification | Server produces the masked value |
| Caller is authorized to view full value for purpose | Server returns full field via appropriate endpoint/DTO |
| Client masks the value after receiving it | Does not protect data already transmitted |

Never return both the raw value and the masked value hoping the client uses only the masked version. If the caller is not permitted to read the raw value, the raw value must never appear in the response.

## 11. Testing to prove sensitive fields are not serialized

Security tests must inspect raw HTTP response bodies, not merely component rendering. Create test fixtures with unique markers for sensitive fields to make leaks easy to detect.

Fixture example:

~~~text
displayName = TEST_EMPLOYEE_104
salary = SECRET_SALARY_MARKER_9F2
bankAccount = SECRET_BANK_MARKER_7C1
internalNote = SECRET_NOTE_MARKER_5D4
~~~

Then invoke the API with multiple principals and assert:

- Unauthorized users do not receive raw fields.
- Fields do not appear in nested objects, arrays, or metadata.
- Fields do not appear in error responses.
- Fields do not appear in log/trace test sinks.
- Response DTOs contain only properties published by the contract.
- Adding a new field to the entity does not cause the response to automatically include the property.

### 11.1. Actor and endpoint test matrix

| Endpoint/use case | Actor | Expected result |
|---|---|---|
| Directory list | Anonymous/public caller if endpoint is public | Public fields only |
| Directory detail | Regular employee | Directory fields, no salary/bank/internal note |
| Self profile | The employee themselves | Permitted self-service fields |
| Employee detail | Same-team manager | Only fields permitted by manager policy |
| Employee detail | Different-team manager | Deny or mask per policy |
| HR record | HR role | HR fields authorized for purpose |
| Payroll summary | Payroll service identity | Only payroll fields and authorized tenant/period |
| Admin endpoint | Regular user | Receives no admin-only fields |
| Cross-tenant lookup | Tenant A principal requests tenant B employee | No object or field disclosure |
| Search/export | Regular caller | No sensitive fields via alternate routes |

### 11.2. Assert absence, not just null values

Forbidden fields should ideally be absent from JSON. `salary: null` can still reveal schema, field existence, or mislead clients into thinking the field can be requested later. A contract may specify null in certain cases, but that must be an intentional decision.

Tests should distinguish between:

- Field absent from JSON.
- Field present with `null` value.
- Field present with masked value.
- Field present with real value.

Avoid overly broad assertions like "response does not contain the word salary" if that word could legitimately appear in public descriptions. Parse the JSON and verify exact property paths, including nested arrays.

### 11.3. Regression testing when entities change

Add a dummy sensitive field to an entity in a test fixture or mapping contract test to prove the DTO does not automatically serialize new fields. Check OpenAPI/schema snapshots or explicit property allowlists. This catches cases where adding a property to an entity silently widens an API response.

## 12. Spring Boot testing example

Using `MockMvc` to verify the response contract:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class EmployeeResponseSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "employee-104", authorities = "profile:read")
    void selfProfileDoesNotExposeInternalFields() throws Exception {
        mvc.perform(get("/v1/employees/emp-104"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.displayName").exists())
            .andExpect(jsonPath("$.department").exists())
            .andExpect(jsonPath("$.salary").doesNotExist())
            .andExpect(jsonPath("$.bankAccount").doesNotExist())
            .andExpect(jsonPath("$.internalNote").doesNotExist())
            .andExpect(jsonPath("$.admin").doesNotExist());
    }
}
~~~

`@WithMockUser` demonstrates supplying a principal/authority in tests; it does not verify that JWT signature, issuer, audience, or tenant claim mapping works. Add tests running through the resource server filter with properly signed test tokens. Object authorization tests must also use multi-tenant fixtures and verify repository/service scoping.

Allowlist mappers can be tested independently:

~~~java
@Test
void directoryMapperOnlyMapsApprovedFields() {
    Employee entity = employeeWithSensitiveMarkers();

    EmployeeDirectoryResponse response =
        mapper.toDirectoryResponse(entity);

    assertThat(response.displayName()).isEqualTo("TEST_EMPLOYEE_104");
    assertThat(objectMapper.valueToTree(response).toString())
        .doesNotContain("SECRET_SALARY_MARKER_9F2")
        .doesNotContain("SECRET_BANK_MARKER_7C1")
        .doesNotContain("SECRET_NOTE_MARKER_5D4");
}
~~~

Mapper tests do not replace full endpoint tests: you still must verify that the controller picks the right DTO, security filters run, and no alternate endpoints leak fields.

## 13. Related anti-patterns

| Anti-pattern | Why it is dangerous | Remediation |
|---|---|---|
| Returning JPA entities directly | New fields/relations can automatically appear in JSON | Allowlist response DTOs/projections |
| Returning a superset DTO to all roles | Roles may receive unauthorized fields | Per-use-case DTOs or server-side field policies |
| Hiding fields only via CSS/JavaScript | Raw responses still contain the data | Never serialize unauthorized fields |
| Relying on `@JsonIgnore` for all policies | Static annotations cannot express role/object/tenant rules | DTOs and authorization policies |
| Reusing request/response DTOs | Input and output fields have different permissions | Separate request models and response models |
| Serializing nested entity graphs | Leaks relationships, lazy data, or cross-tenant fields | Nested DTOs and relationship authorization |
| Returning raw entities in errors | Stack/error/logs may contain secrets and PII | Minimal error contract, controlled logging |
| Caching superset responses | Other callers may receive fields from a prior role | Cache exact representations or map per principal |
| Treating client-selected field lists as authorization | Callers can request sensitive fields directly | Server-side allowlists and authorization |
| Adding entity fields without API review | Data exposure happens silently | Contract diffs and serialization regression tests |

## 14. Response serialization review checklist

- [ ] Controllers never return persistence entities or ORM graphs directly.
- [ ] Every endpoint has a use-case-specific response DTO/projection.
- [ ] DTOs contain only fields permitted by the contract.
- [ ] Request DTOs and response DTOs are separated.
- [ ] Function, object, tenant, and field authorization run server-side before serialization.
- [ ] Principal, tenant, and roles come from a trusted security context, not arbitrary client fields/headers.
- [ ] Nested relationships are authorized and map only necessary summaries.
- [ ] Collections, pagination, depth, and response sizes are bounded.
- [ ] Secret/restricted fields are absent from public DTOs.
- [ ] Masking is generated server-side without also sending raw values.
- [ ] `@JsonIgnore`, `@JsonView`, or custom serializers are tested supporting mechanisms, not the sole policy.
- [ ] Cache keys, `Cache-Control`, ETags, and client storage match the data/role/tenant sensitivity.
- [ ] Logs, traces, analytics, and error responses do not dump entities or secrets.
- [ ] Raw HTTP responses are tested across multiple actors, roles, tenants, and API versions.
- [ ] Negative tests assert forbidden fields are absent from JSON, including nested paths.
- [ ] Tests verify database state and side effects when callers are denied.
- [ ] Contract/schema diffs catch newly exposed response fields before release.
- [ ] Regression tests prove adding an entity property does not automatically expand responses.

Serializing full entities and hiding fields on the client turns the persistence model into an unintended public contract. Once data is transmitted, the caller can read, store, or forward it regardless of whether the UI renders it. Secure design starts on the server: determine actor, tenant, object, and purpose; enforce field-level authorization; map to an allowlist DTO/projection; and verify raw responses, caches, logs, and nested relationships. This approach reduces data leakage, keeps API contracts stable, and ensures every endpoint discloses only the information the caller is authorized to receive.
