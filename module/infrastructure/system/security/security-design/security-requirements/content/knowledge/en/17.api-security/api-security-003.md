# API authorization

## 1. Objective and scope

API authorization is the process of deciding whether an identified principal is allowed to perform a specific action on a specific resource within the current context. This decision must be enforced on the side of the system providing the API; whether the UI displays a button is not a security boundary.

In security requirements design, the statement "the API must have authorization" is insufficient for implementation. Development teams need to know what permissions depend on, which data serves as the basis, where checks run, and how the system behaves when permissions cannot be determined. Testing teams need allowed and denied scenarios with observable outcomes.

After this lesson, learners can:

- Distinguish authentication from authorization in processing an API request.
- Specify permissions by function, object, tenant, data properties, and business state.
- Identify trustworthy data used for decision-making and where decisions must be enforced.
- Design a permission matrix with explicit allow conditions and deny-by-default behavior.
- Write acceptance criteria for horizontal access, vertical access, bulk operations, and permission revocation.

This lesson uses an example API managing security requirements across multiple organizations. Each organization is treated as a tenant; a security requirement has an author, status, and data version. The rules in the example are business choices to illustrate specification methods, not mandatory permission sets for every system.

## 2. Authentication identifies the principal; authorization determines allowed actions

A request with a valid access token only provides a basis for the system to identify the principal and certain related claims. It does not by itself prove the principal can read every resource or invoke every API operation.

Example:

```http
GET /api/requirements/req-108
Authorization: Bearer <access-token>
```

Questions to separate:

| Question | Decision type |
| --- | --- |
| Is the token accepted for this API? | Authentication and token verification per security contract |
| Which tenant is the principal operating in? | Establishing trusted context |
| Does the principal have permission to read security requirements? | Function-level authorization |
| Does `req-108` belong to the principal's permitted tenant and scope? | Object-level and scope authorization |
| Which fields in the result may the principal view? | Property-level authorization |

A token carrying a broad scope such as `requirements:read` may be a necessary condition for a read operation, yet remains insufficient if `req-108` belongs to another tenant or a scope not granted to the principal.

Similarly, someone with an `ADMIN` role in tenant A does not implicitly hold administrative permissions in tenant B. You must specify the scope in which that role is granted rather than treating a role name as system-wide authority.

## 3. Modeling an authorization decision

A decision can be described with four components:

```text
Principal + Action + Resource + Context → Allow or Deny
```

### 3.1. Principal

A principal may be a user, a service account, or a service acting under user delegation. Needed attributes may include identifier, selected and verified tenant, active status, granted permissions, and authorization data version.

Do not take `userId`, `role`, or `tenantId` self-declared in the request as truth just because those fields exist in JSON. If the client can choose a working tenant, the system must still verify the principal's membership in that tenant and build a verified context.

### 3.2. Action

Security actions should reflect business semantics, not just HTTP methods. All three may use POST, yet creating a draft, submitting for review, and approving are distinct actions.

```text
requirement.read
requirement.create
requirement.update-content
requirement.submit
requirement.approve
requirement.export
```

Clear action identifiers prevent permission specifications and test evidence from depending entirely on URL naming. If an API offers multiple paths performing the same action, those paths must satisfy the same governing policy.

### 3.3. Resource

A resource is not just an ID in the request. Policy may require the record's actual tenant, author, owning team, status, and data sensitivity.

These attributes need to come from the system's authoritative source. For example, when editing `req-108`, do not use an `authorId` field in the body to conclude the sender is the author. Cross-check against the stored author of `req-108`.

### 3.4. Context

Context may include workflow state, delegation scope, permission validity timestamps, and separation-of-duties requirements. Only include factors in policy that the system can establish and verify.

A condition such as "allow if the user is trusted" is not specific enough. A condition such as "principal has approval permission in the same tenant, requirement is in SUBMITTED state, and principal is not the author" can be implemented and tested.

## 4. Authorization dimensions to specify separately

### 4.1. Function-level authorization

The API must verify whether the principal is allowed to perform the action. Permission to view a list does not automatically include permission to export all data; permission to update content does not automatically include permission to approve.

A system that only hides the admin UI while allowing any account to invoke admin endpoints has a boundary defect at the function level. Changing a URL or calling the API directly must not create permissions the principal was never granted.

### 4.2. Object-level authorization

Having permission to call an API does not mean having permission on every ID the API accepts. For example, an author may edit their own draft, but must not edit a colleague's draft merely by swapping `requirementId`.

Unpredictable IDs reduce the ability to guess identifiers, but do not replace permission checks. An ID can be learned via a shared link, activity history, or another valid response.

### 4.3. Tenant-level authorization

Tenant scope must be enforced on every access to related resources. Both the primary object and any related IDs in the request must be checked.

For instance, a security requirement in tenant A must not be linked to a `projectId` belonging to tenant B just because the principal is allowed to update the primary requirement. When creating a new resource that does not yet have a record for ownership checks, the system must still verify permissions on the tenant or parent resource where the object will be created.

A URL containing `/tenants/A/` is not proof the principal has permissions in A. A body declaring `tenantId=A` does not create that permission either.

### 4.4. Property-level authorization

Permission to read an object does not always mean permission to read every field of it. Permission to update an object does not always include permission to modify every attribute.

Example:

| Attribute | Author allowed to edit draft content | Approver |
| --- | --- | --- |
| `title`, `description` | Editable when the draft is within their scope | Per separately specified editorial policy |
| `tenantId`, `authorId` | Cannot reassign via content edit API | Cannot reassign via approval API |
| `status` | Changes only via authorized workflow actions | Changes only via authorized workflow actions |
| `approvalNote` | Cannot impersonate approver to write | Writable during valid approval operation |
| `internalRiskDetail` | Readable only if granted permission to view this data | Depends on granted permission scope |

Input DTOs and output DTOs need to be designed around the permission contract. Binding raw JSON directly into an entity or serializing the entire entity can expose or allow modifying out-of-scope fields.

### 4.5. State-based permissions and separation of duties

A principal may be allowed to edit content while a resource is DRAFT, yet disallowed from editing the same content after it becomes APPROVED. Approval permission may require the approver to be different from the author.

This is not merely a UI condition. State and the relationship between principal and resource must be verified in server-side execution flows, including when two requests race concurrently.

## 5. Building a verifiable permission matrix

Suppose the system has tenant-scoped permissions:

- `READ_OWN`: read requirements authored by oneself.
- `READ_ALL`: read requirements within the tenant where this permission is granted.
- `UPDATE_OWN`: edit draft content authored by oneself.
- `APPROVE`: approve submitted requirements, provided the caller is not the author.

A matrix for core actions might look like:

| Action | Permission condition | Resource condition | General condition |
| --- | --- | --- | --- |
| Read | `READ_ALL`, or `READ_OWN` when author | Resource belongs to verified tenant scope | Principal is active |
| Edit content | `UPDATE_OWN` | Same tenant, is author, status DRAFT | Only edit fields permitted by contract |
| Approve | `APPROVE` | Same tenant, status SUBMITTED, not author | Transition state and record approver in the same valid operation |

These permissions do not implicitly inherit from one another. Under this illustrative matrix, `APPROVE` does not automatically grant `READ_ALL`; if the review job requires read access, the business permission bundle must explicitly grant both. This avoids inferring implicit rights just because a role name sounds higher.

Default to deny if no defined allow rule matches. A new action or new state should not automatically be accepted simply because no handler branch exists.

The matrix needs to state role scope and how roles map to permissions. If `READ_ALL` is a permission within one tenant, a generic boolean such as `isAdmin` is insufficient to represent that scope safely.

## 6. Specifying API security requirements

### 6.1. Foundational requirement

```text
REQ-API-AUTHZ-01 — Server-side authorization decision

Before returning protected data or executing a business side effect,
the system must identify the principal from a verified context and evaluate
permissions for the action, resource, tenant, and relevant business conditions.

Execute the action only when a valid allow decision exists. Cases with
missing required attributes, no matching allow rule, or inability to determine
a decision must not result in granting access.
```

The final sentence preserves the security boundary when policy or authorization data fails. It does not mandate returning the exact same HTTP status for every error; error response formatting should be specified separately.

### 6.2. Requirements by boundary

| ID | Requirement description | Acceptance evidence |
| --- | --- | --- |
| REQ-API-AUTHZ-02 | Every protected action must have explicit allow rules and applicable scope; unmapped actions must be denied | Action catalog and permission matrix |
| REQ-API-AUTHZ-03 | Every operation accepting an ID must verify permissions on the actual object; do not check only the caller's role | ID-swapping scenarios within the same tenant and across tenants |
| REQ-API-AUTHZ-04 | Tenant and decision attributes must come from verified sources; self-declared request data must not escalate privileges | Subject context construction and resource loading flow |
| REQ-API-AUTHZ-05 | The API must maintain allowlists of accepted input and returned output fields by permission; protected fields must not auto-bind from requests | DTOs, mappings, and results of requests containing unauthorized fields |
| REQ-API-AUTHZ-06 | State and separation-of-duties conditions must be enforced together with the business operation they protect | Valid, rejected, and concurrent state transition results |
| REQ-API-AUTHZ-07 | Read, search, statistics, export, and batch variants must enforce corresponding permission scopes | Results across every access path |
| REQ-API-AUTHZ-08 | When the decision component fails or lacks sufficient data, the system must not use a default-allow branch | Policy failure, timeout, and missing data scenarios |

A good requirement includes both success conditions and denial conditions. For example, "author successfully edits their own draft" must be paired with "the same author cannot edit an approved requirement" and "another user with the same role cannot edit this draft."

### 6.3. Defining intentional exceptions

Public endpoints can still exist, but must be explicitly marked per the product contract. Do not infer public access merely because an endpoint lacks an authorization configuration.

If a system-wide administrative role exists, separately describe the conditions of use, granted actions, tenant scope, and audit evidence. Do not create a broad exception like "admin bypasses all checks" and expect every team to interpret it identically.

## 7. Java example: representing policy explicitly

The following example uses Java record syntax to illustrate a pure policy. It represents only the three actions in the matrix above; caller authentication, data loading, transaction protection, and API error mapping belong to the integration flow.

```java
import java.util.Objects;
import java.util.Set;

public final class RequirementAuthorization {

    public enum Action {
        READ, UPDATE_CONTENT, APPROVE
    }

    public enum Permission {
        READ_OWN, READ_ALL, UPDATE_OWN, APPROVE
    }

    public enum Status {
        DRAFT, SUBMITTED, APPROVED
    }

    public record Subject(
            String userId,
            String tenantId,
            boolean active,
            Set<Permission> permissions) {

        public Subject {
            Objects.requireNonNull(userId);
            Objects.requireNonNull(tenantId);
            permissions = Set.copyOf(permissions);
        }
    }

    public record Requirement(
            String id,
            String tenantId,
            String authorId,
            Status status,
            long version) {

        public Requirement {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(authorId);
            Objects.requireNonNull(status);
        }
    }

    public boolean isAllowed(
            Subject subject,
            Action action,
            Requirement resource) {

        if (subject == null || action == null || resource == null) {
            return false;
        }

        if (!subject.active()) {
            return false;
        }

        if (!subject.tenantId().equals(resource.tenantId())) {
            return false;
        }

        boolean isAuthor = subject.userId().equals(resource.authorId());
        Set<Permission> permissions = subject.permissions();

        switch (action) {
            case READ:
                return permissions.contains(Permission.READ_ALL)
                        || (isAuthor
                            && permissions.contains(Permission.READ_OWN));

            case UPDATE_CONTENT:
                return isAuthor
                        && permissions.contains(Permission.UPDATE_OWN)
                        && resource.status() == Status.DRAFT;

            case APPROVE:
                return !isAuthor
                        && permissions.contains(Permission.APPROVE)
                        && resource.status() == Status.SUBMITTED;

            default:
                return false;
        }
    }
}
```

Security-relevant details:

- The same-tenant rule is evaluated before any allow branch in the example.
- Permissions are evaluated alongside object relationship and state; not just checking a role string.
- The permission set is defensively copied to prevent direct mutation via the record.
- Actions not matching an allow branch do not get granted by default.
- `version` is present in the data, though the policy does not solve concurrency by itself; the write flow must handle resource changes occurring after evaluation.

The `Subject` object must be constructed by a trusted component from verified identification and authorization data. If a controller binds client JSON directly into `Subject`, every check above could rely on caller-supplied data.

Similarly, the `Requirement` used for evaluation must reflect the actual stored record. Do not build it from tenant, author, or status fields in the request and then call the policy to "prove" the request is valid.

## 8. Enforcing decisions at the right boundary

### 8.1. The gateway lacks all resource attributes

A gateway can validate tokens, routes, and certain broad permissions. However, many decisions require business data such as the actual author, current state, and project scope known only to the resource-owning service.

A flow can be structured as follows:

```text
Establish verified subject context
    → determine request action
    → load resource within appropriate tenant scope
    → evaluate policy with actual attributes
    → execute operation or build response within permitted scope
```

If the gateway forms part of the trust boundary, backend services need assurance that principal information is protected from tampering in transit. Arbitrarily accepting `X-User-Id` or `X-Role` headers from any source does not create a trusted subject context.

Internal entry points must also be evaluated. An API must not lose permission checks simply because a request arrives from an internal network or another service rather than a browser.

### 8.2. Scope queries to permitted boundaries

When reading an object, the repository can query using both ID and verified tenant:

```sql
SELECT id, tenant_id, author_id, status, version
FROM security_requirement
WHERE id = :requirement_id
  AND tenant_id = :verified_tenant_id;
```

This limits the dataset loaded by the service. However, the same-tenant condition alone does not prove author, permission, or state rules. The remaining policy conditions must still be enforced.

Conversely, if an API is designed for a principal with multi-tenant permissions, the query scope must reflect the actual granted list or relationships. Do not hardcode a single tenant and add a branch skipping all checks when encountering an admin account.

### 8.3. Keep authorization conditions valid through write time

A defect can arise in the following sequence:

```text
Request A reads resource in DRAFT status and is allowed to edit.
Request B transitions resource to SUBMITTED.
Request A writes content without re-checking status or version.
```

The initial policy check may have been correct, yet the actual write operation no longer satisfies "edit draft only." This is a gap between time of check and time of use.

Write flows need transactions and an appropriate concurrency strategy. For example, a content update operation can include status, author, tenant, and version conditions:

```sql
UPDATE security_requirement
SET title = :title,
    description = :description,
    version = version + 1
WHERE id = :requirement_id
  AND tenant_id = :verified_tenant_id
  AND author_id = :verified_user_id
  AND status = 'DRAFT'
  AND version = :expected_version;
```

The SQL statement illustrates keeping resource conditions intact through write time. It does not itself verify whether the principal holds `UPDATE_OWN`; the business layer still needs to evaluate valid permissions.

If the updated row count is 0, it must not report success. The integration flow must classify the failure per the error contract without leaking out-of-scope data, while avoiding assuming all 0-row cases share the same cause.

For approvals, checking status, applying the transition, recording the approver, and creating business audit data need appropriate consistency. If the operation fails, do not leave the resource in a half-approved state or emit a success event as if approval completed.

### 8.4. Constrain input data

The content update API should only accept fields belonging to the content update contract:

```json
{
  "title": "Access control requirement",
  "description": "Updated description",
  "expectedVersion": 7
}
```

The system must not take `tenantId`, `authorId`, `approvedBy`, or `status` from the body to update the entity through this same path. API policy needs to state whether out-of-contract fields are rejected or ignored; in either approach, those fields must not alter protected data.

The client-sent expected version is an input for conflict detection, not proof the client holds permission. The caller must still be authorized on the actual resource.

## 9. Lists, batch, export, and aggregation APIs

### 9.1. Lists are not arbitrary repeated reads

A list endpoint needs to restrict the dataset by permission before constructing the returned result. Fetching a page of tenant-wide data and filtering out unauthorized records after pagination can yield incomplete pages or incorrect pagination metadata.

Fields such as total record count, counts by status, or search suggestions must also reflect only the permitted scope. Returning a filtered list while still including the system-wide total can disclose out-of-scope information.

Enforcement may live in the query, an access-oriented data model, or a suitable policy layer. Requirements need to specify observable permitted outcomes rather than forcing one technique before architecture is decided.

### 9.2. Batch operations require authorization for every element involved

Example:

```json
{
  "requirementIds": ["req-108", "req-109", "req-902"]
}
```

A principal with permission on `req-108` is not thereby authorized to operate on all three IDs. The system must evaluate permission for each object or for the entire scope according to a clearly defined rule.

The batch contract needs to select a behavior:

- Atomic rejection of the entire batch if any element is unauthorized, producing no partial effects.
- Or independent per-element processing, with each element's result and impact clearly documented.

Do not let behavior vary depending on whether the unauthorized object appears first or last in the list. If partial effects are allowed, per-item error reporting must also avoid leaking data about out-of-scope elements.

### 9.3. Export is an action requiring explicit authorization

Permission to open a list page does not automatically mean permission to download all data or sensitive fields in an export file. Export APIs need to enforce both row scope and property-level scope.

When generating files asynchronously, specify who can create the job, the data scope the job may read, and who can download the result. A job ID or file path must not become a way to bypass data read policies.

### 9.4. Aggregation APIs must preserve permission provenance

An endpoint may combine data from multiple services. If a caller may view security requirements but not detailed HR profiles, fetching HR data via a service account does not grant permission to return it to the caller.

Aggregation services must preserve principal context or an appropriate delegation scope for downstream components. Avoid using broad service account permissions to accidentally perform actions on behalf of callers who are forbidden from doing them.

## 10. Permission revocation, caching, and asynchronous tasks

### 10.1. Permissions have a lifecycle

A permission can be revoked, a user can leave a tenant, or a resource can change scope. Checking permissions only at login fails requirements if sessions or tokens outlive the allowed revocation window.

Specify the maximum time for a permission change to take effect across relevant APIs. The following example is a sample decision, not a universal number:

```text
REQ-API-AUTHZ-09 — Permission revocation latency

After a revocation operation is confirmed successful by the system, new requests
relying on the revoked permission must be rejected within at most 30 seconds.

This limit encompasses decision caches and permission caches across all components
serving the protected API group. Behavior of already-started tasks must be
specified separately per task type.
```

Numbers must derive from risk, architecture, and operational capability. If an API requires near-instant revocation, you cannot use a permission cache expiring after several minutes and simply claim permissions were checked.

### 10.2. Caches must reflect all decision conditions

A cache key consisting only of `userId` and `role` can return wrong results for a different tenant, action, or object. Decision caches need to consider all attributes capable of changing the outcome, or cache only data the architecture can keep accurate.

Depending on policy, relevant factors may include principal, tenant, action, resource, state, permission version, and resource version. Time-based conditions or dynamic context must also be accounted for.

Do not use an expired allow decision when the policy source is unreachable, unless a clearly defined cached-data policy exists and still satisfies validity conditions. Timeout handling branches must not silently grant broader access than the contract.

### 10.3. Jobs must maintain a clear authorization model

A job may be enqueued while a user still holds permission, yet begin executing after permission is revoked. Specify whether the job runs under the initiator's current permissions, a time-bounded delegation, or another approved business rule.

For re-check-at-execution models, the business worker needs to restore principal context from a trusted source and re-evaluate resource scope before reading or causing side effects. Storing `requestedBy` merely for history display is not equivalent to executing under that user's current permissions.

For task-delegation grant models, action scope, resources, lifetime, and cancellation conditions need to be defined. Do not turn queueing into an indefinite right to access data later.

### 10.4. Authorization component failures

When using a separate policy service, decision points and enforcement points may be separated. The enforcement point must validate a proper result and must not ignore connection errors or incomplete data.

Operational requirements can define timeouts, fallback mechanisms, and error responses. Whichever approach is chosen, security requirements must confirm that an outage does not result in default-allow access.

## 11. Error responses and auditing

### 11.1. Distinguish identification errors from permission errors

APIs need a consistent response contract. Typically, requests lacking valid authentication receive 401; identified requests lacking permission may receive 403. Some APIs choose to hide resource existence with 404 for predefined scenarios.

Decisions to mask with 404 must be applied consistently between nonexistent resources and out-of-scope resources the API intends to hide. Do not let response bodies, extra fields, or alternate code paths accidentally re-disclose masked information.

Policy service errors can be mapped to service errors per the API contract; do not pretend they are normal authorization decisions. The mandatory rule is never returning data or creating side effects without a valid allow decision.

### 11.2. Denial responses must accompany zero side effects

An API returning 403 after already updating data, enqueuing an email, or publishing a success event still fails authorization requirements.

Acceptance criteria must observe resource state and related side effects, not just HTTP status codes. For denied operations, explicitly specify which side effects are prohibited; audit events recording the denial may still be intentional designed behavior.

### 11.3. Audits sufficient for investigation

A decision record may include principal identifier, verified tenant, action, resource identifier per logging policy, outcome, reason code, timestamp, and request correlation ID. For systems using versioned policies, logging the version helps explain why a request was allowed at that point in time.

Do not log raw access tokens or full sensitive request data just to prove a permission check occurred. Access rights to audit logs and retention periods also need design suited to the data contained within.

Detailed reason codes can serve internal investigation while clients receive a generic message per the error contract. Not every detail needed by operations should be returned to the caller.

## 12. Acceptance matrix for API authorization

### 12.1. Combining allowed and denied scenarios

Suppose tenant A has authors An and Binh; tenant B has author Chi. Approver Dung has `APPROVE` permission in tenant A and is not the author of the reviewed resource.

| Scenario | Outcome under sample policy | What to observe |
| --- | --- | --- |
| An has `READ_OWN`, reads requirement created by An in A | Allow | Returns only fields An is permitted to view |
| An has `READ_OWN`, swaps ID to Binh's requirement in A | Deny or mask per contract | Does not return Binh's data |
| An has `READ_ALL` in A, reads Chi's requirement in B | Deny or mask per contract | Permissions in A do not extend to B |
| An has `UPDATE_OWN`, edits own draft | Allow | Only content fields are modified |
| An has `UPDATE_OWN`, edits own APPROVED requirement | Deny operation per contract | Content and version unchanged by denied operation |
| Author with `APPROVE` self-approves own requirement | Deny | Separation-of-duties rule remains intact |
| Dung approves SUBMITTED requirement in A not created by Dung | Allow | Consistent status and approver recording |
| Caller adds `tenantId`, `authorId`, `status` to content edit API | Disallow changing these fields | Body must not turn into permissions |
| Caller lacks export permission but has list permission | Deny export | No export file or successful export job created |
| Policy component times out before decision | Do not grant permission | No protected data or side effects |

Test accounts must have clearly defined permissions, not just similar role names. If a test account accidentally has broader rights, results can be misread as policy malfunction.

### 12.2. Criteria for a denied operation

```text
Given:
  An has UPDATE_OWN in tenant A.
  req-109 is a draft in A created by Binh.
  Pre-request data and version of req-109 are known.

When:
  An calls the content edit API with ID req-109.

Then:
  The API returns a denial or resource-masking response per the chosen contract.
  No protected content of req-109 is returned to An.
  Content, author, tenant, and version do not change from this operation.
  No success events or follow-up tasks assuming successful edit are triggered.
  Audit evidence exists matching logging policy.
```

### 12.3. Criteria for concurrency and batch

For concurrency, verify that a request evaluated while DRAFT cannot illegally overwrite after the resource transitions state. Outcomes must follow the chosen concurrency strategy, not merely a favorable ordering in one trial run.

For batch, use at least one set containing both allowed and out-of-scope objects. If the contract requires all-or-nothing, confirm no element is changed when one element is unauthorized. If the contract permits partial processing, observe exact per-item results without leaking out-of-scope data.

### 12.4. Criteria for permission revocation

Perform a successful action before revocation to confirm the account genuinely held permission. Then revoke the permission, record the timestamp of system confirmation, and test new requests across the specified effective window.

If multiple instances or cache layers exist, evidence needs to cover all serving paths. A request denied on one instance does not prove every instance has received the change.

These tests are criteria for product requirements. They do not replace reviewing policy correctness and do not prove uninventoried actions are protected.

## 13. Sample requirement profile and key takeaways

A short profile for the content edit API can be written as:

```text
Action: requirement.update-content.
Asset: integrity of security requirements and data isolation between tenants.
Principal: active user within a verified tenant.
Required permission: UPDATE_OWN within that tenant.

Resource conditions:
  - Record belongs to the permitted tenant.
  - Principal is the actual author of the record.
  - Status at write time is still DRAFT.

Permitted inputs:
  - title, description, and expected version per API contract.
  - Disallow self-changing tenant, author, approver, or workflow status.

Enforcement:
  - Evaluate policy using attributes loaded from authoritative source.
  - Preserve state and concurrency conditions through update time.
  - Produce no success side effects if decision is denied or absent.

Evidence:
  - Permission matrix; policy enforcement points; input data mapping.
  - Allowed, different author, different tenant, wrong status cases.
  - Concurrent request and authorization component failure cases.
```

API authorization achieves its goal when each action executes strictly within its granted scope and privileges cannot be expanded by changing IDs, tenants, properties, or access paths. Security requirements need to connect principal, action, resource, business conditions, enforcement location, and acceptance evidence into one clear contract.
