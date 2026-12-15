# Field-level access: controlling read and write permissions for individual data fields

Field-level access determines which actions an identity or workload is permitted to perform on individual data fields of an object. An API may allow a user to view a profile without letting them read national ID numbers, salary, internal notes, or payment details. Similarly, a user may edit a contact address without being allowed to change `role`, `tenantId`, verification status, or credit limit.

Field-level access extends the authorization model from endpoints and objects down to properties/fields. If authorization checks only whether the caller may access `/accounts/123` without inspecting individual properties in responses and requests, the API can return excessive data or accept updates to sensitive fields. This class of risk is commonly known as **Broken Object Property Level Authorization (BOPLA)** in the OWASP API Security Top 10 2023; it encompasses issues previously described separately as excessive data exposure and mass assignment.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, data fields must be inventoried by sensitivity classification, owning subject, tenant, action, purpose, and access channel. The goal is to return only fields the caller is permitted to read, accept only fields the caller is permitted to modify, control indirect operations such as filtering/sorting/exporting, and ensure the same policy is enforced consistently across REST, GraphQL, batch jobs, events, caches, and internal interfaces.

## 1. What is field-level access?

Authorization can be enforced at multiple levels:

- **Function/endpoint-level:** is the caller allowed to invoke the function or endpoint?
- **Object-level:** is the caller allowed to access the specific record, resource, or object?
- **Field/property-level:** is the caller allowed to read, create, modify, delete, or use individual fields of the object?
- **Record/row-level:** is the caller allowed to access sets of records by tenant, owner, team, or relationship?

These levels complement one another. A user may open a customer profile yet view only name and email; a support agent may view masked phone numbers; finance staff may view balances; and only a separately controlled workflow may update KYC verification status.

Example of an account object:

~~~json
{
  "id": "acct-123",
  "tenantId": "tenant-a",
  "displayName": "Nguyen An",
  "email": "an@example.test",
  "phone": "+84-900-000-000",
  "balance": 25000000,
  "creditLimit": 50000000,
  "riskScore": 72,
  "internalNote": "Manual review required",
  "role": "customer",
  "verified": true
}
~~~

Not every caller permitted to read the account is allowed to read all of these properties. Nor is every field present in the JSON permitted to be sent back in updates. Fields such as `tenantId`, `role`, `riskScore`, and `verified` are typically managed by the system or privileged workflows; a personal information update form should accept only fields designed for that purpose.

### 1.1. Read and write are distinct permissions

Read and write permissions must be defined separately for each field.

| Field | Customer read | Customer update | Support read | Support update |
|---|---|---|---|---|
| `displayName` | Yes | Yes | Yes | Per procedure |
| `email` | Yes | Yes, via verification | May be masked | Not directly |
| `phone` | May be masked | Yes, via verification | May be masked | Not directly |
| `balance` | May view own balance | No | Per duty | No |
| `creditLimit` | No or only suitable limit display | No | Per role | Separate approval workflow |
| `riskScore` | No | No | Approved team only | Risk system |
| `internalNote` | No | No | Per duty | Per procedure |
| `role` | No | No | Unneeded in standard support flow | IAM/admin workflow |
| `verified` | Selected public state only | No | May view | KYC workflow |

Never infer write permission from read permission. A caller permitted to view a value does not inherently hold permission to change it; a caller permitted to edit one field does not automatically gain access to read all related data.

## 2. Why is field-level access an attack surface?

APIs commonly return objects or DTOs carrying numerous attributes. When authorization is checked only at the endpoint or object level, a response may include data the caller neither needs nor is allowed to see. On the write side, frameworks may automatically bind request JSON into entities/models; without property filtering, callers can inject extra fields outside the legitimate form.

~~~mermaid
flowchart TD
    Client["Client / user / service"] --> Endpoint["Endpoint authorization"]
    Endpoint --> Object["Object / tenant authorization"]
    Object --> FieldRead["Field read policy"]
    FieldRead --> Response["Explicit response DTO"]
    Client --> Request["JSON / GraphQL input / batch"]
    Request --> FieldWrite["Field write policy"]
    FieldWrite --> Validation["Validation and business rules"]
    Validation --> Persist["Persist allowed changes"]
    Response --> Cache["Cache / export / event"]
    Persist --> Cache
~~~

Trust boundaries to identify:

- Caller and API gateway.
- API endpoint and service layer.
- Object/tenant policy and field policy.
- Request payload and domain model/entity.
- Database rows/columns and serializer.
- GraphQL resolvers and nested objects.
- API responses and cache/CDN.
- Backend API and events/webhooks/exports.
- User interface and server-side authorization.
- Admin/support tooling and privileged data.

Field-level access is overlooked when teams review only routes, roles, or object ownership without inspecting which properties are actually read/written across every channel.

## 3. Common flaw patterns

### 3.1. Excessive data exposure

The API returns an entire entity or large object and relies on the frontend to hide fields. Users can call the API directly, tweak queries, inspect network responses, or use another client to read properties hidden on screen.

For example, a response includes `email`, `phone`, `riskScore`, and `internalNote`, while the UI renders only `displayName`. Not displaying fields in the UI does not stop the data from being transmitted to the client.

### 3.2. Mass assignment

The API accepts JSON and binds it directly onto an entity/model. Callers can include fields such as `role`, `tenantId`, `isAdmin`, `verified`, `ownerId`, or `creditLimit` even though the UI form lacks them.

Expected request example:

~~~json
{
  "displayName": "Nguyen An",
  "phone": "+84-900-000-000"
}
~~~

A tampered request may add:

~~~json
{
  "displayName": "Nguyen An",
  "phone": "+84-900-000-000",
  "role": "admin",
  "verified": true,
  "tenantId": "tenant-b"
}
~~~

If the server binds directly into the entity and persists all properties, the caller can alter state that only the server or privileged workflows should manage.

### 3.3. Field authorization applied to only one endpoint

A profile endpoint may mask phone numbers, while an export, search, GraphQL, report, mobile API, or internal endpoint returns them in full. A policy enforced on only one path fails to protect data if the same field is reachable through another path.

### 3.4. Checking role without checking context

A `SUPPORT` role may be allowed to view certain fields while handling an assigned ticket. Checking only the role without checking tenant, ticket assignment, purpose, time, or session state allows permissions to be exercised beyond assigned duties.

### 3.5. Sensitive fields inferred via side channels

Even when a field's value does not appear directly, callers can infer information through:

- Search filters allowed to query secret fields.
- Sorting by prohibited fields and observing result order.
- Total record counts, facets, or aggregations.
- Validation messages varying by secret values.
- Response timing, status codes, or differing errors.
- Shared cache keys and cached contents across users.

Therefore, field-level access must examine both direct reads and the ability to use fields for querying, classifying, or inferring values.

## 4. Field inventory and data classification

Before writing policies, you must know which fields exist, which objects own them, who owns them, where they are used, and how sensitive they are.

| Inventory field | Information to record |
|---|---|
| Resource/model | Object or aggregate containing the field |
| Field path | Field name and nested path, e.g., `customer.payment.cardLast4` |
| Data type | String, number, date, enum, object, collection, or binary |
| Classification | Public, internal, confidential, restricted, or org classification |
| Data subject | Related user, customer, employee, tenant, or organization |
| Owner | Data owner and application owner |
| Purpose | Purpose of collection, processing, and display |
| Read channels | REST, GraphQL, export, report, event, UI, or internal API |
| Write channels | Create, update, PATCH, bulk import, admin tool, or workflow |
| Query use | Filter, sort, search, group, aggregate, or join |
| Consumers | User, service, operator, support, analytics, or partner |
| Policy | Role, attribute, relationship, consent, and business conditions |
| Masking | Full value, partially masked, tokenized, or omitted |
| Retention | Retention duration and deletion requirements |
| Evidence | Schema, DTO, resolver, tests, audits, and policy version |

### 4.1. Data classification

A simple model:

- **Public:** cleared for broad publication, such as brand name or public office address.
- **Internal:** used only inside the organization, such as workflow codes or non-sensitive operational info.
- **Confidential:** personal data, customer information, business data, or contract details.
- **Restricted:** credentials, tokens, secret keys, highly sensitive financial data, authentication data, or high-impact data if leaked.

Classification must follow data policies and applicable laws/regulations. A field's classification can shift with context: a customer's name in a public directory may be public, whereas a name attached to transactions or investigative records may be confidential.

### 4.2. Field paths and nested relationships

Do not inventory only top-level fields. An object may contain nested objects, collections, or references:

~~~json
{
  "customer": {
    "profile": {
      "displayName": "Nguyen An",
      "dateOfBirth": "1990-01-01"
    },
    "paymentMethods": [
      {
        "brand": "VISA",
        "last4": "4242",
        "token": "opaque-payment-token"
      }
    ]
  }
}
~~~

Policies must define permissions separately for `customer.profile.dateOfBirth`, `customer.paymentMethods.last4`, and `customer.paymentMethods.token`. Permission to view the `customer` object does not equate to permission to view every field inside nested objects.

## 5. Authorization model by subject, resource, field, action, and context

A field-level access decision should evaluate at least five components:

1. **Subject:** which user or workload is requesting?
2. **Resource:** which object/record is being accessed?
3. **Field:** which property is requested?
4. **Action:** read, create, update, delete, filter, sort, export, or aggregate?
5. **Context:** tenant, owner, purpose, assignment, consent, environment, time, and business state.

A policy decision can be expressed as:

~~~text
allow(subject, resource, field, action, context)
    only when:
      subject is authenticated
      AND subject may access resource
      AND field classification is permitted
      AND action is allowed for this field
      AND tenant/relationship/purpose conditions match
      AND no explicit deny applies
~~~

The default should be deny. Permit only explicitly defined fields and actions. If the policy engine fails to respond, context is missing, or the service cannot fetch required attributes, fail closed for sensitive data.

### 5.1. RBAC

Role-Based Access Control grants permissions by role, such as `CUSTOMER`, `SUPPORT`, `FINANCE`, `HR`, or `SECURITY_ADMIN`.

RBAC helps when caller groups have stable responsibilities, though roles alone can be overly broad. A support agent does not necessarily need to view every customer profile; a finance clerk does not need to read HR notes.

### 5.2. ABAC

Attribute-Based Access Control evaluates attributes of the subject, resource, field, and context. Examples:

- Support staff view full phone numbers only while handling an assigned ticket.
- HR staff view salary fields only for employees in units they manage.
- Users read only profile fields belonging to their own account.
- Analytics services read only pseudonymized fields for an approved purpose.

ABAC expresses contextual policies well, yet requires managing attribute quality, data sources, freshness, and handling of missing attributes.

### 5.3. ReBAC

Relationship-Based Access Control relies on relationships between subject and resource, such as owner, member, manager, delegate, assigned agent, or project collaborator.

Field policies can require an appropriate relationship before evaluating fields. For example, a manager may view team members' contact details, while only HR may view compensation.

### 5.4. Combining policies

Systems commonly combine RBAC, ABAC, and ReBAC. Example:

| Condition | Policy |
|---|---|
| Caller is customer | Only profile fields belonging to the caller |
| Caller is support | Only fields supporting the assigned ticket |
| Caller is finance | Financial fields within assigned tenant/unit |
| Caller is analytics service | Only fields approved for analytics purpose |
| Caller is administrator | Privileged access per duty, with step-up and auditing |

Admin roles should never become unrestricted, indefinite read-all-fields privileges. Special privileges need scope, justification, duration, and appropriate auditing.

## 6. Permissions by action, not just by field

A single field can be used in multiple ways. Policies should define distinct actions:

- `read`: return value to the caller.
- `create`: allow setting value upon object creation.
- `update`: allow changing value.
- `delete`: allow deleting or clearing field.
- `filter/search`: allow using field in query conditions.
- `sort`: allow ordering results by field.
- `aggregate/group`: allow computing count, sum, average, min/max, or grouping by field.
- `export`: allow including field in files or reports.
- `subscribe`: allow receiving field changes via events/webhooks/streams.
- `delegate`: allow transferring permissions or sharing field with other callers.

For instance, a user may read `balance` without being allowed to filter by `riskScore`, export `internalNote`, or subscribe to webhooks carrying `dateOfBirth`. Permission to view a screen must not automatically open field usage across all queries and data channels.

## 7. Response design: return only permitted fields

### 7.1. Use explicit DTOs/view models

Never serialize JPA entities, ORM models, or full domain objects straight out of an API. Create response DTOs containing only fields needed for the use case, populating fields only after policy evaluation.

Java example:

~~~java
public record CustomerSummary(
    String id,
    String displayName,
    String maskedPhone
) {}

public CustomerSummary toSummary(Customer customer, AccessContext context) {
    String phone = fieldPolicy.canRead(
        context, customer, "phone"
    ) ? maskForRole(customer.getPhone(), context) : null;

    return new CustomerSummary(
        customer.getId(),
        customer.getDisplayName(),
        phone
    );
}
~~~

This is a conceptual example; in production systems, use dedicated response projections per use case and avoid returning `null` fields if `null` can blur the distinction between "no data" and "not permitted to view." Fields may be omitted from responses or structured deliberately per API contract.

### 7.2. Allowlist instead of denylist

If a serializer automatically outputs every field except a few excluded ones, new fields added to the model can accidentally appear in APIs. Allowlisted response DTOs prevent new fields from automatically becoming public data.

Do not rely on:

- Hiding fields in the frontend.
- CSS or components not rendering fields.
- Blocking a few property names in a generic serializer.
- Using entities as responses because "there are only a few fields right now."
- Relying on client-sent `fields=name,email` as an authorization mechanism.

Clients may request a field subset to optimize payload size, yet the server must still verify that the caller is permitted to read each field in that subset.

### 7.3. Masking and redaction

Masking helps when callers need partial data for recognition or support, such as showing only the last four digits. Masking does not replace authorization: if the caller is not permitted to know a field exists, omit the field rather than returning a masked value.

Approaches:

- Omit: do not return the field.
- Mask: return only part of the value.
- Tokenize: return a reference from which the original value cannot be derived without an authorized service.
- Aggregate: return controlled summary metrics.
- Redact: replace the value with a placeholder per contract.

Avoid inconsistent masking across endpoints. If a field is masked in the profile API yet appears in full in exports or GraphQL, the policy remains broken.

## 8. Request control and mass assignment

### 8.1. Use dedicated input DTOs

Request DTOs should declare only fields the caller is permitted to submit for that use case. Never bind request bodies directly into entities or objects carrying administrative fields.

Example:

~~~java
public record UpdateContactRequest(
    @NotBlank String displayName,
    @Pattern(regexp = "^\\+?[0-9 -]{7,20}$") String phone
) {}

public void updateContact(
    Customer customer,
    UpdateContactRequest request,
    AccessContext context
) {
    fieldPolicy.requireWrite(context, customer, "displayName");
    fieldPolicy.requireWrite(context, customer, "phone");

    customer.setDisplayName(request.displayName());
    customer.setPhone(request.phone());
}
~~~

This example updates only the two defined fields. `role`, `tenantId`, `verified`, `riskScore`, and `creditLimit` are absent from this request DTO and therefore cannot be updated through the contact update use case.

### 8.2. Handling disallowed fields

When a request contains out-of-contract fields, an organization can:

- Reject the entire request with a validation error.
- Ignore unsupported fields per a clearly documented contract.
- Reject specifically prohibited fields and persist no changes.

For sensitive or privileged fields, explicit rejection helps detect anomalous behavior. Do not silently accept a payload while dropping certain fields if the client needs to know whether updates were applied.

### 8.3. PATCH and distinguishing absent vs. null

PATCH can carry distinct meanings:

- Field absent: caller is not requesting a change.
- Field present with a value: caller requests setting the value.
- Field present with `null`: caller requests clearing/deleting the value, if allowed by contract.

If a framework maps absent and `null` to the same state, authorization bugs or unintended data overwrites can happen. Use a patch model distinguishing all three states, validate fields against policy, and enforce business rules before persisting.

### 8.4. Never trust hidden fields or client-side validation

Hidden HTML/JSON values, disabled inputs, mobile app models, and client-side schemas can all be modified. The server must determine which fields are writable per caller and per use case. Client validation improves user experience, not security boundaries.

## 9. Field-level access in REST APIs

REST APIs can return one resource or many. Enforce field policies on responses and requests across:

- GET detail/list.
- POST create.
- PUT replace.
- PATCH partial update.
- DELETE and soft delete.
- Bulk import/export.
- Search/filter/sort.
- Nested resources and relationship endpoints.
- Report downloads or attachment metadata.

### 9.1. Field selection

Some APIs allow clients to request specific fields via query parameters, e.g., `fields=id,name,email`. This is payload optimization, not authorization. The server must intersect requested fields with the allowlist for the caller, resource, and action.

If a client requests an unauthorized field, enforce a clear contract: reject the request, drop the field and audit, or return a field-specific error. Never return a forbidden field merely because the client knows its property name.

### 9.2. Nested resources

For example, `/customers/123/orders` may return orders alongside customer contact details, payment details, and internal notes. Permission to view orders does not automatically permit viewing every field of linked customer or payment objects.

For each nested object, check:

- Does the caller have permission to access the child object?
- Are child fields permitted for the purpose?
- Do relationships belong to the same tenant/owner?
- Are any fields derived from another object?
- Does pagination/expansion leak additional data?

### 9.3. Bulk endpoints

Bulk APIs can process many records and many fields in one request. Verify permissions for every record and every field, not just once at the start of the request. Define partial success, atomicity, and auditing clearly to prevent unintended partial writes.

## 10. Field-level access in GraphQL

GraphQL lets clients choose fields, nest deep relationships, use fragments and aliases, and query many objects in a single request. This creates a broad surface if authorization runs only at root resolvers.

### 10.1. Resolver-level authorization

Every sensitive field requires a policy at its resolver or in a policy layer invoked by the resolver. Never assume that if a caller can access `customer`, they can access every nested field.

Schema example:

~~~graphql
type Customer {
  id: ID!
  displayName: String!
  email: String
  phone: String
  riskScore: Int
  internalNote: String
}
~~~

The resolver may return `displayName` to the customer, `email` per consent, and `riskScore` only to authorized fraud/risk teams. Sensitive fields must check permissions based on caller, customer object, field, and purpose.

### 10.2. Fragments, aliases, and nested queries

Authorization testing must cover:

- Fields requested directly.
- Fields inside fragments.
- Field aliases.
- Deeply nested relationships.
- Multi-root queries.
- Batching/DataLoaders.
- Subscription fields.
- Field resolvers reused across multiple schema paths.

If policy sits only on a root resolver, fragments or nested resolvers can traverse unprotected paths.

### 10.3. Query complexity and data exposure

GraphQL queries can request many nested fields and objects. Limit depth, complexity, alias count, batch size, and response size. However, complexity limits do not replace field authorization; a tiny query can still request a secret field.

Do not rely on hiding fields in introspection as the primary control. If a public schema should not reveal fields, separate schemas per consumer or restrict introspection by policy, while resolvers/servers still enforce actual permissions.

## 11. Field-level access in databases and data layers

Some systems enforce policies at the service layer; others use database row-level security, column privileges, views, or stored procedures. Identify where policy is enforced and eliminate paths bypassing that layer.

### 11.1. Column-level privileges and views

Databases can restrict read/write access by column or provide views containing only needed fields. This works well for service accounts, reporting, and stable data access scopes.

However:

- A single database role shared across all users erases caller context.
- Views are insufficient if services still query base tables with another credential.
- Stored procedures require parameter validation, execution privileges, and definer/invoker scrutiny.
- Dynamic queries can select unintended columns if privileges are unconstrained.
- ORM lazy loading can fetch fields/relationships outside projections.

### 11.2. Combining row-level and field-level controls

Row-level security determines which records a caller may access. Field-level policy determines which properties of those records the caller may read/write. Both layers must be enforced together.

Example: an employee may access HR profiles within their team, while only HR may view salaries and only the payroll service may update payout accounts.

### 11.3. Projections and query shaping

Querying only the columns needed for a use case reduces sensitive data in memory, logs, and serializers. Projections also avoid unnecessary lazy loading and reduce field leakage risks from entity serialization.

Query shaping does not replace policy. Callers prohibited from reading a field must still be blocked if another endpoint or query could retrieve that field.

## 12. Filtering, sorting, searching, aggregating, and side channels

Field-level authorization must cover how fields are used in queries, not just response bodies.

For example, a caller prohibited from seeing `riskScore` might pass `sort=riskScore` and observe record ordering. Or a caller barred from viewing `salary` might filter `salary>100000000` and infer which employees match.

Controls:

- Allowlist fields permitted for filter/search/sort/group.
- Validate fields and operators before building queries.
- Restrict aggregations on sensitive fields.
- Assess whether counts/facets disclose membership.
- Avoid overly granular error messages tied to secret values.
- Rate-limit inferential queries.
- Apply minimum thresholds/aggregation policies or privacy-preserving methods where appropriate.
- Audit sensitive queries and large exports.

If an API allows filtering on a field without returning it, evaluate whether filter behavior discloses out-of-purpose data. In cases where an internal system filters on a field to return only aggregates, apply dedicated policies and query limits.

## 13. Caches, CDNs, and filtered data

Field-level authorization can break if responses filtered for one caller are cached and served to another caller.

Risks:

- Cache keys omitting tenant, identity, or permission context.
- CDNs caching private responses due to missing `Cache-Control` headers.
- Shared application caches holding full objects and returning them directly.
- Caches not invalidated when roles, consents, or relationships change.
- GraphQL DataLoader caching by object ID without caller/context.
- Fragments or partial responses assembled from caches with differing privilege levels.

Controls:

- Never cache sensitive responses in shared caches without safe partitioning.
- Cache keys must reflect all factors influencing policy outcomes.
- Prefer caching raw data in the backend and applying authorization before responding.
- Never store responses filtered for user A to serve user B.
- Set TTLs and invalidation aligned with permission changes.
- Verify `Cache-Control`, `Vary`, and CDN behavior.
- Partition DataLoaders/caches per request or security context when required.

Do not use caches to store long-lived authorization decisions if permissions can change within short intervals.

## 14. Exports, reports, events, and webhooks

Fields can be emitted outside ordinary API responses via:

- CSV/XLSX/PDF exports.
- Scheduled reports and dashboards.
- Email notifications.
- Webhooks and event buses.
- CDC/data warehouse pipelines.
- Search indexes.
- Audit logs and support bundles.
- Mobile push notifications or integration partners.

An API that filters fields properly still suffers data exposure if an export job pulls the full entity. Policies must apply where data is generated and where recipients are permitted to consume it.

Controls:

- Maintain dedicated export schemas per purpose and role.
- Check permissions per field and per record before generating files.
- Restrict recipients, tenants, scope, and download expirations.
- Exclude restricted fields from events unless consumers need them.
- Use versioned event contracts and data minimization.
- Audit who created, downloaded, and received exports.
- Encrypt files, enforce retention, and purge temporary files.
- Review whether search indexes and data warehouses retain fields hidden at the API.

When permissions are revoked, assess previously exported data or emitted events. Revoking API access does not automatically erase copies already received by consumers.

## 15. Masking, tokenization, and data minimization

Masking reduces returned information, yet is not a universal fix for every field.

Examples:

- Emails may be partially displayed for account confirmation.
- Phone numbers may reveal only the last four digits.
- Payment cards return only brand and `last4`; never PAN or internal tokens.
- National identifiers may show only trailing characters as permitted by regulation.
- Salaries or risk scores may be completely omitted from user-facing APIs.

Choose handling per purpose and classification:

| Handling | When appropriate | Notes |
|---|---|---|
| Omit | Caller has no need to know the field | Minimizes disclosure of both value and existence |
| Mask | Caller needs partial recognition | Avoid reversible masks or brute-forceable values |
| Tokenize | Consumer needs a reference | Protect token vault and mappings |
| Aggregate | Statistical requirements | Assess small-group and inference risks |
| Encrypt | Confidential storage/transmission needed | Encryption does not replace authorization after decryption |
| Redact | Logs/reports do not need the value | Apply consistently across all sinks |

Data minimization should begin at the schema and data-flow level. Do not collect or emit fields unnecessary for the use case.

## 16. Admin, support, and break-glass access

Admins and support staff often need broader field access than regular users. While needed for certain duties, broad access introduces insider and account-compromise risks.

Controls:

- Separate support, finance, HR, security admin, and platform admin roles.
- Scope by tenant, team, ticket, case, or purpose.
- Use just-in-time elevation for restricted fields.
- Require MFA/step-up authentication before sensitive actions.
- Mandate access justification linked to tickets/cases where appropriate.
- Audit field/action/resource/principal without logging sensitive field values.
- Require two-person approval for exceptional actions.
- Auto-expire permissions and perform periodic access reviews.
- Alert on bulk access or off-hours/off-baseline activity.

Break-glass requires provisioning procedures, monitoring, expirations, revocation, and post-incident reviews. Never use shared admin accounts or indefinite read-all-fields privileges.

## 17. Multi-tenant and field-level access

In multi-tenant systems, policies must verify the tenant before evaluating fields. Never trust client-sent `tenantId` to define data scope.

Examples:

- Tenant A may view contract fields belonging strictly to tenant A.
- Users in tenant A view profile data per membership/relationship.
- Finance roles in tenant A read invoice fields; customer support views only ticket-relevant fields.
- Platform support may access certain fields tied to an approved case and duration.

Controls:

- Derive tenant context from verified authenticated identities or trusted gateway claims.
- Verify objects belong to the tenant before returning fields.
- Disallow clients from overriding tenant IDs in requests.
- Include tenant/security context in queries, caches, and DataLoaders.
- Test combined IDOR/BOLA and BOPLA across tenants.
- Verify exports, events, search indexes, and background jobs preserve tenant boundaries.

Field-level policy cannot compensate for row-level/tenant isolation bugs. If a caller accesses the wrong object, checking fields inside that object is insufficient to protect another tenant's data.

## 18. Logging, telemetry, and auditing for field access

Audits must show who accessed which fields, what action they took, on which resource, under which policy, and in what context. Never log sensitive field values merely to prove access occurred.

Events to log:

- Principal/service identity and tenant context.
- Resource type/ID or pseudonymized reference.
- Field path or classification group.
- Action: read, update, export, filter, aggregate, or subscribe.
- Decision: allow/deny and policy version.
- Purpose/ticket/approval reference, if applicable.
- Timestamp, request ID, source service, and client channel.
- Bulk/export size and record count.
- Admin elevation, policy changes, and exceptions.

Avoid logging:

- Passwords, tokens, private keys, or sessions.
- Full values of PII/financial/restricted fields.
- Raw request/response payloads containing sensitive data.
- Heap dumps, export files, or attachments.

Monitor signals:

- A user reading large volumes of restricted fields.
- A support account accessing many tenants or unassigned cases.
- Requests repeatedly probing disallowed fields.
- Large exports containing sensitive fields.
- Role/policy changes immediately preceding data access.
- New fields appearing in responses after schema/model changes.
- Caches returning fields unsuitable for the caller.
- GraphQL queries using aliases/fragments to reach restricted fields.

## 19. Testing field-level authorization

Testing needs both positive and negative cases across actions and channels. A user permitted to read one field must not automatically read all other fields or modify that field.

### 19.1. Test matrix

Create test principals across roles, tenants, relationships, and purposes:

| Principal | Resource | Field | Action | Expected result |
|---|---|---|---|---|
| Customer A | Profile A | `displayName` | read | Allow |
| Customer A | Profile A | `internalNote` | read | Deny/omit |
| Customer A | Profile A | `role` | update | Deny |
| Customer A | Profile B | `email` | read | Deny at object/tenant layer |
| Support A with ticket | Profile A | `phone` | read | Allow per policy, audited |
| Support A without ticket | Profile A | `phone` | read | Deny |
| Finance A | Invoice A | `amount` | read | Allow |
| Finance A | Profile A | `riskScore` | read | Deny if outside duty |
| Analytics service | Profile A | `email` | export | Deny or tokenized value only |

### 19.2. Request tampering tests

- Inject privileged fields into POST/PUT/PATCH.
- Send nested fields absent from DTOs.
- Attempt modifying owner ID, tenant ID, role, and status.
- Send `null`, empty strings, zeros, or other enum values to test semantics.
- Send prohibited fields in bulk updates.
- Send field names with altered casing or aliases if supported by parsers.
- Send unknown fields and verify server adheres to contract.

### 19.3. Response tampering and channel coverage tests

- Call APIs directly instead of through the UI.
- Test `fields`, `expand`, and nested resource parameters.
- Test GraphQL fragments, aliases, nested queries, and batches.
- Inspect exports, reports, search, webhooks, and events.
- Test caching across two principals holding different permissions.
- Test filtering/sorting/aggregating on prohibited fields.
- Check whether errors and response timing leak values.

### 19.4. Policy regression tests

When adding a new field to a model/schema:

- Does the field have a classification and owner?
- Is the field denied/omitted by default?
- Do DTOs automatically serialize the new field?
- Do GraphQL schemas/resolvers expose the new field?
- Do exports/events/caches include the field unintentionally?
- Does the test matrix include corresponding allow/deny cases?

New fields must be denied/omitted until explicit policies exist. This reduces the risk of model evolution accidentally expanding the attack surface.

## 20. Practical example: updating a customer profile

A CRM application exposes `PATCH /customers/{id}`. Users may update their own display name and phone number. Support staff may view full phone numbers when handling assigned tickets. KYC manages verification status; the risk system manages risk scores; IAM manages roles.

### 20.1. Policy design

| Field | Customer | Support with ticket | KYC | Risk service | IAM |
|---|---|---|---|---|---|
| `displayName` read | Own | Assigned case | Per duty | Unneeded | Unneeded |
| `displayName` update | Own | Per procedure | Per procedure | No | No |
| `phone` read | Masked/own | Full per ticket | Per duty | Unneeded | Unneeded |
| `phone` update | Own, via verification | Not directly | Per procedure | No | No |
| `verified` update | No | No | Yes | No | No |
| `riskScore` read | No | No | Per duty | Yes | No |
| `riskScore` update | No | No | No | Yes per service policy | No |
| `role` update | No | No | No | No | Yes via IAM workflow |
| `internalNote` read | No | Per ticket/purpose | Per duty | Unneeded | Unneeded |

### 20.2. Safe update flow

1. Authenticate caller and derive subject/tenant context from verified identity.
2. Load customer by ID while enforcing row-level/tenant ownership.
3. Parse request into `UpdateContactRequest` containing only `displayName` and `phone`.
4. Verify field-level write policy for each field.
5. Verify phone verification and business rules.
6. Apply only the two permitted changes.
7. Persist and audit field/action/resource/policy decision.
8. Construct response DTO per caller's field-level read policy.
9. Ensure caches/events carry only fields required by their respective consumers.

If a caller injects `verified`, `riskScore`, `role`, or `tenantId`, the request must be rejected per contract. Never bind payloads into entities and hope the database or UI blocks changes.

## 21. Security baseline for field-level access

| Domain | Recommended baseline |
|---|---|
| Inventory | Every field has classification, owner, purpose, and usage channels |
| Default | Deny/omit new fields until policy is defined |
| Read | Allowlisted response DTOs/projections per caller context |
| Write | Dedicated input DTOs per use case; no direct entity binding |
| Object/tenant | Verify object and tenant before field policies |
| Policy | Subject + resource + field + action + context; RBAC/ABAC/ReBAC as needed |
| Nested data | Policies apply to every field path and child relationship |
| Query | Constrain filter, search, sort, aggregate, and count |
| GraphQL | Authorization at field resolvers, including nested/alias/fragment/subscription |
| PATCH | Distinguish absent, `null`, and explicit values |
| Masking | Use omit/mask/tokenize/aggregate per classification and purpose |
| Cache | Partition by security context or apply authorization before returning |
| Export/event | Minimal schemas, checking fields/records and recipients |
| Admin | JIT, step-up, purpose, approval, and auditing |
| Logging | Record decision metadata without sensitive values |
| Testing | Positive/negative matrix across role, tenant, field, action, and channel |
| Lifecycle | Review whenever schemas, DTOs, resolvers, models, or policies change |

Exceptions require an owner, purpose, specific fields, actions, resource scope, duration, and compensating controls. Never grant long-lived read-all-fields rights solely to address short-term support needs.

## 22. Controlled review procedure for field-level access

A review can follow this sequence:

1. **Lock scope:** service, API, object, tenant, user types, environment, and channels.
2. **Build field inventory:** field paths, classification, owner, purpose, read/write, and usage locations.
3. **Trace data flow:** request -> API -> policy -> data layer -> response/cache/export/event.
4. **Define policy context:** subject, resource, relationship, tenant, purpose, consent, and business state.
5. **Verify object authorization:** can the caller access the right record before field checks?
6. **Inspect read paths:** serializers, DTOs, projections, GraphQL resolvers, and nested objects.
7. **Inspect write paths:** input DTOs, mass assignment, PATCH semantics, bulk imports, and workflows.
8. **Inspect query usage:** filters, sorts, search, aggregations, counts, and side channels.
9. **Inspect secondary channels:** caches, CDNs, exports, reports, webhooks, events, logs, and data warehouses.
10. **Verify policy enforcement:** default deny, policy failures, attribute freshness, and service-to-service identity.
11. **Execute test matrix:** principal x resource x field x action x channel.
12. **Model attack paths:** caller -> object access -> field resolver/mapper -> sensitive field -> cache/export/consumer.
13. **Remediate:** separate DTOs, policies, projections, cache partitions, and schema contracts.
14. **Re-verify:** test permitted and forbidden fields across all in-scope channels.

Test only on APIs, tenants, accounts, and environments within approved scope. Use synthetic data and test identities; never read or modify real customers' sensitive fields to prove a flaw.

## 23. Testing checklist

| Scenario | Expected result |
|---|---|
| User reads public fields of own object | Allow |
| User reads restricted fields of own object | Deny/omit/mask per policy |
| User reads object of another tenant | Deny at object/tenant layer |
| User sends `role`/`tenantId`/`verified` in PATCH | Request rejected per contract |
| User sends disallowed nested field | Deny; no unintended partial changes |
| New field added to entity | Does not appear automatically in responses |
| Client requests forbidden field via `fields` parameter | Field not returned |
| GraphQL alias/fragment requests restricted field | Resolver still denies |
| GraphQL nested relation crosses tenant boundary | Deny |
| User sorts/filters by secret field | Deny or handle under dedicated policy |
| Export generates file for caller | Contains only permitted fields and records |
| Emitted event/webhook | Contains only fields consumer needs and is authorized for |
| User A's cached response requested by User B | Does not serve data under A's permissions |
| Support accesses field for ticket | Allow only with valid assignment/purpose |
| Support accesses outside ticket | Deny and audit |
| PATCH sends `null` | Clear semantics applied and delete permission checked |
| Bulk update contains one forbidden field | Forbidden field not written; atomicity/partial result per contract |
| Policy service error or missing context | Fail closed for sensitive fields |
| Admin elevation expires | Special field permissions revoked |
| Field access audit | Contains principal/resource/field/action/decision without sensitive values |

Record test identity, tenant, resource reference, field path, action, channel, policy version, outcome, and timestamp. Never put PII values, secrets, or full payloads in reports.

## 24. Common mistakes

- **Checking only the endpoint:** callers may call the API without being allowed to read every field.
- **Checking only object ownership:** owning an object does not grant view or edit rights on every attribute.
- **Hiding fields on the frontend:** data already sent in the response remains readable.
- **Serializing entities directly:** new model fields can automatically leak into APIs.
- **Binding requests to entities:** callers can mass-assign roles, tenants, statuses, or admin fields.
- **Using one DTO for all callers:** different use cases have different needs and policies.
- **Treating read permission as write permission:** a field may be viewable without being editable.
- **Checking only top-level fields:** nested objects, collections, and relations can leak data.
- **Protecting only REST:** GraphQL, exports, events, webhooks, and reports can still return forbidden fields.
- **Not controlling filters/sorts:** callers infer data even when responses omit the value.
- **Caching without security context:** responses filtered for one user get served to another.
- **Treating admin as an unlimited exception:** broad access needs purpose, scope, duration, and auditing.
- **Failing to distinguish absent vs. `null`:** PATCH may unintentionally wipe or overwrite fields.
- **Testing only positive cases:** lacking deny tests allows silent policy expansion.
- **Not reviewing on schema changes:** new fields or resolvers can expand the attack surface.

## 25. Self-check

1. How does field-level access differ from endpoint-level and object-level authorization?
2. Along which paths can excessive data exposure and mass assignment occur?
3. Why must read and write permissions be defined separately for each field?
4. Which subject, resource, field, action, and context elements does a field-level policy need?
5. How can RBAC, ABAC, and ReBAC be combined?
6. Why must response DTOs and input DTOs be separated from domain entities?
7. How must PATCH distinguish absent, `null`, and explicit values?
8. What bypass paths can GraphQL fragments, aliases, and nested resolvers create?
9. How can filtering, sorting, aggregating, and counting disclose forbidden fields?
10. How must caches, exports, events, and webhooks enforce field policies?
11. Why should new fields default to deny/omit until policies exist?
12. When support needs access to restricted fields, what conditions and auditing are required?

When you can answer these questions, you can design policies for individual fields and actions, protect both read and write paths, govern secondary data channels, and test permissions by principal, resource, field, action, and context. Thorough field-level access ensures APIs disclose only required data and permit attribute changes strictly aligned with the caller's duties.
