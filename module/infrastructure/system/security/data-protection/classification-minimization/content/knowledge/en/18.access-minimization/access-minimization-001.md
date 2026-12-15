# Provide Only Required Fields

## 1. Context: Record Read Permission Does Not Imply Permission to View Every Field

An online learning platform stores learner profiles with the fields `learner_id`, `full_name`, `email`, `phone`, `birth_date`, `course_id`, `progress`, `score`, `identity_document_ref`, `support_notes`, and `password_hash`. The system needs to serve multiple groups:

- Learners viewing **their own** progress and results.
- Instructors viewing learning status and scores for **assigned** classes.
- Support staff handling payment or access errors.
- Certification staff verifying specific attributes per business workflow.
- Analytics teams evaluating course completion rates.
- Accreditation partners needing approved metrics or evidence.

If an API returns the entire `LearnerEntity` object to all groups and only **hides columns in the UI**, unnecessary data is still transferred to the browser and may appear in the Network tab, application memory, logs, caches, observability tools, or exports. On mobile applications, extra fields may also enter offline storage.

**Providing only required fields (field-level access minimization)** is the principle that **for each subject, purpose, resource, and operation, only the necessary and authorized data fields may be read, transmitted, displayed, exported, or copied**. This reduces *data accessibility*, which is distinct from yet complementary to reducing *collection* or reducing *retention duration*.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson belongs to the **Access Minimization** chapter: linking data inventory and classification with processing purposes, sharing scope, masking, collection minimization, retention/deletion, and protecting copies in logs, caches, and test data.

**Core principle:** A user authorized to process *a record* is not necessarily authorized to receive *every attribute of that record*; the system must enforce this at a trusted layer before data leaves the control boundary.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **record-level authorization**, **field-level authorization**, **field projection**, **masking**, **data minimization at collection**, and **retention**.
2. Build a **purpose × role × data category × field × action** matrix to determine the allowed field set.
3. Design use-case-specific REST/GraphQL response contracts and DTOs instead of serializing full entities.
4. Enforce both record scope and field scope at the backend/SQL layer using trusted authorization context.
5. Apply data classification, sensitivity labels, ABAC, and conditions based on tenant, class, data ownership, and recipient.
6. Distinguish when to **omit a field**, when to **return a masked version**, and when aggregation is required.
7. Detect field leakage through nested objects, error responses, exports, logs, search, caches, traces, backups, and tests.
8. Verify through testing in both directions: **no forbidden fields exposed** and **sufficient information retained for authorized tasks**.

## 2. Where Does Field-Level Minimization Sit in the Data Lifecycle?

### 2.1. Four Distinct Questions

| Question | Objective | Example |
| --- | --- | --- |
| **Do we need to collect this field?** | Collection minimization | Do not ask for birth date if the course does not require it |
| **Do we need to store this field?** | Storage/retention minimization | Do not keep temporary export files after reconciliation |
| **Who may process which fields?** | Access minimization | Instructors view scores but do not see verification documents |
| **What must be provided when transferring externally?** | Disclosure/export minimization | Accreditors only receive counts checked for small-group risk |

A system may need to store an email address to communicate about an account, but that does not justify including the email in every API, dashboard, log, and report. Conversely, if the email does not need to be collected in the first place, hiding the email in the API does not solve over-collection.

### 2.2. Row, Column, Field, and Object

- **Row/record-level:** Instructors may only read results of learners enrolled in classes they are assigned to.
- **Field/column-level:** Within those records, instructors may only view learner name/code, submission status, and score, and must not receive national ID numbers or tokens.
- **Object-level:** A transcript PDF file has its own label, permissions, and sharing conditions; you cannot simply hide an HTML column once the entire file has been downloaded.
- **Action-level:** Being permitted to view certain fields online does not equate to permission for bulk export, editing, sharing, or link creation.

Both steps—**filtering the right records** and **filtering the right fields**—are mandatory if both dimensions contain restricted data.

### 2.3. Data Flow Requiring Control

```mermaid
flowchart LR
    ACTOR["User / service caller"] --> GATE["Authentication + purpose + policy"]
    GATE --> ROW["Row/tenant/ownership scope"]
    ROW --> COL["Field allowlist / projection"]
    COL --> MASK["Mask, redact, or aggregate when needed"]
    MASK --> RESP["Response per data contract"]
    RESP --> CLIENT["UI / app / partner"]
    RESP --> COPY["Cache / export / downstream"]
    GATE --> AUDIT["Minimal decision audit"]
```

This diagram emphasizes enforcing controls **before data leaves the backend**. Caches, exports, or downstream systems do not automatically preserve the security decisions of the original response; corresponding policies and lifecycle controls are required.

## 3. Determining Fields Based on Justified Need

### 3.1. Start with the Task, Not the Existing Field List

Consider the use case "Instructor grades assignments." Ask:

1. What outcome must the instructor produce? Grade and provide feedback on submissions for assigned classes.
2. Which fields are **mandatory** to complete it? Display learner code, authorized submission, rubric, status, score.
3. Which fields are merely "nice to have"? Email, phone, payment history, verification documents.
4. Is there a way to use a reference or backend action instead of returning raw data? For example, sending notifications via an API instead of returning email addresses for instructors to send manually.
5. Is the data permitted for this task? Purpose, assignment, contracts, or policies must be evaluated.

**Do not start from the entity and remove a few sensitive columns by intuition.** Start from the minimum set of information needed to complete the use case, then add fields with justification.

### 3.2. Example Purpose and Field Matrix

| Field | Learner viewing profile | Instructor grading | Account error support | Completion rate analytics |
| --- | --- | --- | --- | --- |
| `learner_id` | Yes, own record | Class code needed for grading | Case-specific reference | Usually no individual ID needed |
| `display_name` | Yes | Yes if grading by name | Per ticket if verification needed | No |
| `email` | Can view own email | No by default | Only when ticket requires and authorized | No |
| `phone` | Per profile feature | No | No unless approved verification flow | No |
| `course_id` | Enrolled courses | Assigned courses | Course related to ticket | Aggregated course/term |
| `progress` | Yes | Yes by class | Only if issue is related | Group metrics |
| `score` | Own score | Per grading/teaching task | No by default | Aggregated metrics |
| `identity_document_ref` | Per separate verification flow | No | No by default | No |
| `support_notes` | No by default | No | Assigned ticket only | No |
| `password_hash` | **No** | **No** | **No** | **No** |
| `credential_secret` | **No** | **No** | **No** | **No** |

"Yes" cells still depend on specific permissions, course, tenant, and record state. The matrix is an **illustrative learning example**, not a legal or authorization decision for a real system.

### 3.3. Purpose-to-Field Contract

For each use case, define a contract:

```yaml
field_access_contract:
  id: instructor-grade-view-v1
  owner: learning-operations
  purpose: grade_assigned_course_submissions
  resource: assessment_result
  action: READ_ONLINE
  requester_scope:
    authenticated: true
    role: assigned_instructor
    rows: assigned_courses_only
  allowed_fields:
    - learner_display_code
    - course_code
    - submission_status
    - score
    - feedback_summary
  denied_fields:
    - email
    - phone
    - identity_document_ref
    - support_notes
    - password_hash
    - authentication_secret
  retention_or_cache_policy_ref: limited-client-caching
  audit_policy_ref: assessment-access-audit
  review_triggers:
    - role_changed
    - field_schema_changed
    - purpose_changed
    - new_export_channel
```

This is an **illustrative** schema, not built-in Spring Security policy syntax. Every field in `allowed_fields` must be enforced at the API/query/serializer layer; a YAML file does not create a security mechanism on its own without enforcement.

### 3.4. Distinguishing Mandatory, Useful, and Curiosity

| Scenario | Decision |
| --- | --- |
| Instructor needs `score` to confirm results | May provide for the right class and action |
| Instructor wants every learner's email to send results manually | Prefer a backend notification feature if it satisfies the purpose |
| Support wants to view login tokens to troubleshoot | Do not provide tokens; use event codes, request refs, and appropriate verification mechanisms |
| Analyst wants all fields "for future use" | Not a specific purpose; design reports around defined metrics |
| Learner needs to check registered email | May provide their own email after appropriate authentication |

**Need-to-know** does not mean "this person works at the company so they should know"; it is access serving a defined task for a specific resource and point in time.

## 4. Classification and Labeling Down to the Field Level

### 4.1. Do Not Treat an Entire Table as One Uniform Data Type

A table may contain both low-sensitivity business metadata and highly restricted data:

| Field | Data category tag | Illustrative protection level | Concern |
| --- | --- | --- | --- |
| `course_code` | course_metadata | INTERNAL | Accuracy and course-scoped access |
| `learner_display_code` | pseudonymous_identifier | CONFIDENTIAL if linkable to a person | Joining with mapping table |
| `email` | personal_data/contact | CONFIDENTIAL | Personal data disclosure |
| `score` | assessment_result | CONFIDENTIAL | Confidentiality and integrity of results |
| `verification_document_ref` | identity_verification | RESTRICTED when tied to sensitive records | Pathway to verification documents |
| `password_hash` | authentication_data | RESTRICTED | Never a field returned to user APIs |
| `mfa_recovery_code` | authentication_secret | RESTRICTED | Not disclosed in ordinary use cases |

Labels/levels are **signals** for policy; actor, purpose, action, ownership, and context must still be evaluated. A `score` field may be provided to the owning learner, but not to other learners.

### 4.2. Tagging by Field, Record, Object, and Context

For example, the object `score_report.xlsx` contains learner codes, scores, and embedded verification documents. When column-level permissions cannot be separated within a file, the entire object must be protected commensurately with the sensitive portion, or a **separate export** containing only the required data must be generated. Field-level minimization in an API does not automatically strip hidden sheets and metadata from files.

### 4.3. Labels of Derived Data

An expression `COUNT(completed)` from a table containing PII produces derived data. Do not assume every aggregated output is `PUBLIC`:

- A group with only one person can reveal information.
- Multiple reports can be combined to infer underlying data.
- Statistical information may be subject to contractual obligations.
- Output may not be sensitive in terms of confidentiality, yet still require high integrity.

Therefore, **classify output after transformation** and preserve source/lineage to assess impact, rather than automatically downgrading source labels.

## 5. ABAC and the Principle of Field-Level Least Privilege

### 5.1. Attributes for Decision-Making

**Attribute-Based Access Control (ABAC)** allows decisions based on:

- **Subject:** user/service, role, tenant, unit, assigned courses, authentication state.
- **Object:** resource ID, owner, learner ID, course ID, label, tag, status.
- **Field:** field name, data category, classification level, and obligations.
- **Action:** READ_ONLINE, EDIT, EXPORT_SELECTED, EXPORT_BULK, SHARE_EXTERNAL.
- **Purpose:** grading, login troubleshooting, certificate verification, statistical reporting.
- **Context:** time, recipient, device, access location, or approval conditions when required.

A high label does not mean anyone with "high clearance" may view every field; only those with responsibility and a legitimate purpose may receive the necessary portion.

### 5.2. Decision Model

```text
ALLOW_FIELD(subject, resource, field, action, purpose, context)
    if authenticated(subject)
    AND permittedPurpose(subject, resource, purpose)
    AND authorizedRowScope(subject, resource)
    AND allowedAction(subject, resource, action)
    AND allowedFieldCategory(subject, field, purpose, action)
    AND conditionsSatisfied(context, resource, field)
    AND noBlockingObligation(resource, field, action)
otherwise DENY or REQUIRE_REVIEW
```

This is pseudocode, not directly executable logic. Authoritative sources are required for permissions and attributes; do not treat client-supplied role, tenant ID, or purpose as an approved decision.

### 5.3. Precedence Rules

1. Check **resource/row access** permission.
2. Check permission to perform the **action** on the resource.
3. Determine the **minimum field set** for the purpose.
4. Check labels, tags, constraints, or mandatory rules for each field.
5. Apply masking/aggregation when it is truly the appropriate output.
6. Return the result according to the response contract and handle cache/log/export separately.

If a rule prohibits exposing `password_hash` via API, an `admin_can_view_all` rule must not override it merely because the caller is an administrator.

### 5.4. Default Deny for New Fields

When a schema adds `health_note` or `verification_result_reason`, existing responses must not automatically include the new field. **Allowlist responses** keep new fields from appearing until responsible owners define their purpose and policy.

A blocklist like `@JsonIgnore(password)` can miss a new `mfa_recovery_code` field. Prefer use-case-specific DTOs/projections and contract tests to prevent leakage when the domain model changes.

## 6. Server Must Verify Both Record Scope and Field Scope

### 6.1. IDOR/BOLA and "Client-Side Filtering Mistakes"

Example endpoint:

```text
GET /api/courses/C-07/learners
```

If the client only hides out-of-class learners while the backend returns the entire list with emails/scores, that is still data leakage. Likewise, if a query filters the right columns without scoping by course/tenant, users can access others' data by changing IDs.

**BOLA/IDOR and field-level authorization must be checked simultaneously.** Do not rely on `courseId` or `learnerId` parameters from the URL to infer authorization.

### 6.2. "Filter Rows First, Then Select Columns" as a Mental Model

```mermaid
flowchart TD
    A["Authenticated subject and purpose"] --> B{"Authorized for course/record?"}
    B -->|"No"| DENY["DENY"]
    B -->|"Yes"| C["Compute row scope from assignment/ownership"]
    C --> D["Select allowed fields for action and purpose"]
    D --> E{"Any field prohibited by label/tag or policy?"}
    E -->|"Yes"| F["Drop field or mask per policy"]
    E -->|"No"| G["Build minimal projection"]
    F --> G
    G --> H["Serialize verified DTO"]
    H --> I["Scoped response, cache, and audit"]
```

Logical ordering can be optimized in SQL or a policy engine; the security requirement is that both **row constraints** and **field constraints** must be applied before unauthorized data reaches the caller.

### 6.3. Backend-Determined Filters

Unsafe:

```sql
-- Do not do this: course IDs taken directly from request without verification.
SELECT *
FROM assessment_results
WHERE course_id IN (:client_supplied_course_ids);
```

Conceptually better:

```sql
SELECT learner_display_code,
       course_code,
       submission_status,
       score
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND course_id IN (:server_authorized_course_ids)
  AND term_id = :approved_term_id
  AND finalized = TRUE;
```

In real implementations:

- `verified_tenant_id` comes from trusted identity/tenant membership.
- `server_authorized_course_ids` is computed from current assignments; an empty set must return empty results or deny, never drop the `IN` condition.
- `approved_term_id` must belong to the authorized use case scope.
- Field and schema names are illustrative; adapt to the real domain.
- Queries must still be protected against SQL injection via parameterization, never concatenating raw SQL from user input.

### 6.4. Column-Level and Row-Level DB Security

Some database management systems provide **column privileges**, **views**, or **Row-Level Security (RLS)**. These mechanisms can act as an additional defense layer for the application. Verify:

- What privileges does the application DB user have? Using a superuser account can bypass certain mechanisms.
- Is the session/tenant context set properly when connection pooling reuses connections?
- Do views accidentally join sensitive columns or allow querying the underlying source through another path?
- Do batch/export jobs use different roles and bypass field policies?

Do not assume every database implements RLS/column masking identically; check documentation and test on the actual product in use.

## 7. REST API: Use-Case-Specific DTOs, Never Return Raw Entities

### 7.1. Example of a Dangerous Endpoint

```java
// Example NOT recommended for sensitive APIs.
@GetMapping("/learners/{id}")
public LearnerEntity getLearner(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

If `LearnerEntity` contains email, national ID, credential metadata, and internal notes, the serializer may output unauthorized fields. Disabling serialization on a few fields with annotations today does not guarantee safety when new fields are added to the entity tomorrow.

### 7.2. Use-Case-Specific DTOs

```java
package com.example.learning.api;

public record LearnerProgressView(
        String courseCode,
        String lessonCode,
        int completionPercent,
        String progressStatus
) {}

public record InstructorGradeView(
        String learnerDisplayCode,
        String courseCode,
        Integer score,
        String submissionStatus
) {}

public record SupportTicketView(
        String ticketId,
        String safeErrorCode,
        String workflowStatus,
        String requestReference
) {}
```

These three DTOs serve three different purposes; none include `email`, `phone`, `passwordHash`, or `identityDocumentRef` because those use cases do not need them. The `learnerDisplayCode` field may still be linkable to an individual and requires appropriate authorization and retention.

### 7.3. Server-Side Service Must Validate Context

```java
package com.example.learning.application;

import com.example.learning.api.InstructorGradeView;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class InstructorGradeService {
    private final AssignmentAuthorization authorization;
    private final GradeProjectionRepository repository;

    public InstructorGradeService(
            AssignmentAuthorization authorization,
            GradeProjectionRepository repository) {
        this.authorization = authorization;
        this.repository = repository;
    }

    public List<InstructorGradeView> findGrades(
            AuthenticatedPrincipal principal,
            String courseId,
            String termId) {
        // Request must be checked against actual course/tenant.
        authorization.requireMayReadGrades(principal, courseId, termId);

        // Repository only returns columns matching the contract.
        return repository.findAuthorizedGradeViews(
                principal.tenantId(), courseId, termId);
    }
}
```

The types `AssignmentAuthorization`, `AuthenticatedPrincipal`, and `GradeProjectionRepository` are illustrative application components, not built-in Spring Boot classes. Do not construct `AuthenticatedPrincipal` from untrusted request parameters; retrieve it from the verified security context.

**Specifically:** `requireMayReadGrades` must verify that the caller is actually assigned to the course within the tenant, not merely check the `INSTRUCTOR` role.

### 7.4. Repository Projection via Spring Data JPA

Assuming the project's entity and field mappings match the names in the query:

```java
package com.example.learning.application;

import com.example.learning.api.InstructorGradeView;
import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface GradeProjectionRepository
        extends Repository<AssessmentResultEntity, Long> {

    @Query("""
        select new com.example.learning.api.InstructorGradeView(
            r.learnerDisplayCode,
            r.courseCode,
            r.score,
            r.submissionStatus
        )
        from AssessmentResultEntity r
        where r.tenantId = :tenantId
          and r.courseId = :courseId
          and r.termId = :termId
          and r.finalized = true
        """)
    List<InstructorGradeView> findAuthorizedGradeViews(
            @Param("tenantId") String tenantId,
            @Param("courseId") String courseId,
            @Param("termId") String termId);
}
```

This snippet is a **repository and projection layer example**, not a standalone runnable application: it requires entity mappings, Spring Data JPA dependencies, and matching project packages. The key point is that the query **selects only needed fields** and enforces the tenant/course/term verified by the service. Avoid fetching `SELECT *` or full entities just to map into DTOs when projection at the source is possible.

### 7.5. Do Not Confuse DTOs with Authorization

A DTO without `passwordHash` is good, but if the endpoint returns **every learner's** DTO to an unauthorized caller, the risk still exists. DTOs/projections and record-level checks are two layers that **must coexist**.

Similarly, `@JsonIgnore` or `@JsonView` can be useful in certain cases, but relying solely on entity annotations makes it hard to control how serializers handle nested objects or newly added fields. Dedicated DTOs and explicit contract tests are generally easier to govern.

## 8. Dynamic vs. Static: Handling Client-Requested Field Selection

### 8.1. Client Requests Fields, Server Decides Fields

An API has a parameter:

```text
GET /api/learners/L-101?fields=displayName,progress,email
```

Do not splice the client-sent field list directly into SQL or a serializer. The server must **check against the allowed field set for the actor, resource, action, purpose, and current state**.

### 8.2. Field Set Intersection

Define:

- `R`: set of fields requested by the client.
- `P`: set of fields permitted by policy for the actor/resource/purpose/action.
- `C`: set of fields conforming to the registered response contract.

When a request allows field selection, the resulting field set can be:

\[
F_{\text{output}} = R \cap P \cap C
\]

For contracts requiring technical identifier fields for the UI, explicitly define the required field set and include them only when they are **also permitted**; never silently return every attribute of the entity.

Some systems may **reject** requests containing unauthorized fields instead of silently dropping them, especially to detect schema probing. Choose clear behavior in the API contract and audit appropriately without accidentally leaking the existence of secret fields in error messages.

### 8.3. Pseudocode Example

```text
function resolveFields(requested, principal, resource, purpose, action):
    if not authorizedToAccessResource(principal, resource, action):
        return DENY

    contractFields = registeredFieldsForPurpose(purpose, action)
    policyFields = fieldPolicy.allowedFor(
        principal, resource, purpose, action
    )

    if requested contains unknown_or_forbidden_fields:
        return DENY_OR_VALIDATION_ERROR

    allowed = intersect(requested, contractFields, policyFields)
    if allowed is empty:
        return DENY

    return DATA_PROJECTION_WITH_AUTHORIZED_ROW_SCOPE(allowed)
```

Do not trust a caller-supplied `purpose` value; the server must determine the valid use case from the route/role and policy source. Fields may require additional checks for specific cases such as children's data or records with special protection obligations.

### 8.4. Avoid Schema Enumeration via Responses

An API should not respond with `field identityDocumentRef exists but forbidden for learner L-102` if the caller is not authorized to know about that asset. Error handling must balance debuggability with not exposing sensitive metadata. Avoid printing secret field names into public logs or messages shown to unauthorized callers.

## 9. GraphQL and Field Selection Do Not Automatically Create Security

### 9.1. A Selection Set Is a Request, Not Authorization

GraphQL lets clients select fields:

```graphql
query {
  learner(id: "L-101") {
    displayName
    progress
    email
    verificationDocuments {
      storageUrl
    }
  }
}
```

The server must check permissions on `learner` by record/tenant as well as permissions for **each sensitive field and nested relationship**. A client requesting only `displayName` and `progress` reduces the response, but a malicious client can request additional fields if the schema exposes them and resolvers lack authorization checks.

### 9.2. Areas Requiring Protection

- Sensitive field resolvers have real authorization, not just the root query.
- Nested relationships and lists have appropriate row scope and depth/complexity limits.
- DataLoader/caches do not reuse data resolved under another user's permissions.
- Introspection is a separate concern; disabling introspection **does not replace authorization**.
- Errors do not reflect data or exceptions containing PII.
- Mutations return properly field-filtered responses, not full entities.
- Subscriptions only push events and fields within the recipient's scope as each event is emitted.

GraphQL also needs protection against expensive queries; complexity and rate limits complement field policies and cannot replace access control.

## 10. Field-Level Masking, Redaction, Pseudonymization, and Aggregation

### 10.1. When to Return a Field vs. Not Return It

There are three common options:

1. **Omit the field:** when the use case does not need it or the actor is not authorized. This is usually the preferred option.
2. **Return a transformed version:** when the task needs part of a value, such as the last four characters of a reference number, or only a verified status.
3. **Return aggregated results:** when only counts/averages/group statistics are needed rather than individual records.

Masking does not justify returning an **unnecessary** field. If an instructor does not need `phone`, it is best to exclude `phone` from the response rather than sending `phone="***0001"`.

### 10.2. Technique Comparison

| Technique | Output | Limitations |
| --- | --- | --- |
| Omit field | Property absent from response | Client must handle schema properly |
| Null/placeholder | Key present without full value | May reveal field existence/state |
| Partial masking | Shows a few characters of data | Can be guessed or linked with other sources |
| Redaction | Completely removes content from output | Must check metadata, hidden files, text layer |
| Tokenization | Replaces value with a token | Mapping store still carries risk; token remains linkable |
| Pseudonymization | Replaces direct identifier with a code | Not equivalent to anonymization; linkability must be assessed |
| Aggregation | Group metrics | Small groups/cross-filtering can re-identify |
| View-only access | Viewed via controlled application | Does not prevent screenshots or manual copying |

### 10.3. Example of Returning Status Instead of Raw Data

Support staff need to know whether an email is verified to troubleshoot a notification failure. Instead of returning the learner's email, the API can return:

```json
{
  "ticketId": "T-2007",
  "accountStatus": "ACTIVE",
  "emailVerificationStatus": "VERIFIED",
  "notificationLastAttempt": "FAILED",
  "safeFailureCode": "MAIL_DELIVERY_TIMEOUT"
}
```

If staff need to resend the notification, the backend can implement a `resendNotification(ticketId)` command after checking permissions, instead of returning the address for manual handling. **Returning the capability to perform a task** is sometimes safer than returning all the data the task uses internally.

### 10.4. Masking Tailored to the Recipient

One field can have multiple views:

| Actor and purpose | Appropriate representation |
| --- | --- |
| Owning user viewing profile | Their own contact value after authentication check |
| Staff needing to verify target phone number | Last few digits, if sufficient |
| Instructor grading | No phone number |
| Course KPI report | Aggregated metrics, no identifiers |

Decision order: **verify permission and purpose → choose minimal representation → serialize**. Do not mask only in React or HTML templates while the API still returns raw data.

## 11. Null, Omit, and Permission-Distinguishing Errors

### 11.1. Three Distinct States

A response might return:

```json
{
  "learnerCode": "L-101",
  "score": null
}
```

A `null` value could mean ungraded, restricted, nonexistent, or a loading error. Conflating these cases causes clients and users to misinterpret the state.

Define the API contract clearly:

- **Omitted:** not part of the response contract or not authorized for the use case.
- **Null:** valid value not yet present or allowed to be represented as empty per schema.
- **Explicit status:** when business logic needs to know a reason such as `PENDING_GRADE`, provided that reason is also authorized to be disclosed.

Do not use overly detailed differentiating messages that let unauthorized users infer whether a sensitive record exists.

### 11.2. Do Not Leak Extra Fields in Metadata

Even when the body is filtered, other channels can leak fields:

- Response headers containing emails or internal IDs.
- Error details containing customer names or query text.
- Pagination links containing PII query parameters.
- ETags/cache keys built from sensitive data.
- `debug` or `rawObject` JSON metadata accidentally embedding entities.
- OpenAPI examples containing real data or out-of-contract fields.

Minimization must apply to the **entire response and transport path**, not only primary JSON properties.

## 12. Cache and Frontend: Do Not Store Data Users Do Not Need

### 12.1. What the API Does Not Return, the Client Cannot Easily Leak

Poor design:

1. Backend sends full learner profile.
2. Frontend only renders `displayName` and `progress`.
3. State management stores the full entity in memory.
4. Browser devtools, local storage, crash capture, or analytics SDKs also see `email`, `phone`, and verification details.

Better design:

1. Backend validates purpose and permissions.
2. Query retrieves only fields serving the use case.
3. Response DTO contains strictly authorized fields.
4. Client caches only the DTO and for the required duration.
5. UI needs no logic to hide data it never received.

### 12.2. Cache Keys Must Bind to Authorization

A cache storing a response filtered for an admin and serving the same URL to a learner is a critical bug. If caching authorization-dependent data, determine:

- Partitioning by actor/tenant/purpose/entitlement or equivalent safe mechanism.
- Invalidation policy when permissions or labels change.
- Whether sensitive responses are appropriate for CDN/shared caches at all.
- Whether client state/cache is cleared when a user logs out or switches accounts.
- Whether fragments or nested responses can be reused across recipients.

Do not rely solely on `Cache-Control` without verifying actual CDN/proxy/app cache behavior. A system may have multiple cache layers with different keying strategies.

### 12.3. Search, Autocomplete, and Previews

A search index may store fields not displayed in the UI and expose them through snippets, suggestions, or highlights. Someone only authorized to view course titles should not receive autocomplete suggestions based on learner emails or support notes.

Note especially: `0 matches`, counts, sort order, or facets can reveal information via inference. Field-level security and row-level security must apply to **search queries, snippets, facets, previews, and exports**.

## 13. Do Not Allow Exports to Exceed Field Read Permissions

### 13.1. Exports Create Copies with Their Own Lifecycle

A user might see only three columns in a UI table while the CSV export API runs `SELECT *`. A downloaded file may contain hidden columns, hidden sheets, metadata, or data joined from other sources.

**Export permissions** must be checked separately from `READ_ONLINE`:

| Action | Controls |
| --- | --- |
| View list | Record and field scope per purpose |
| Download single record | Is creating a local copy with required fields permitted? |
| Bulk export | Volume, recipient, label, columns, purpose, approval when required |
| External share | Specific recipient, expiration, onward processing conditions |
| Generate aggregate report | Small-group checks, lineage, output label, and integrity |

### 13.2. Example of a Safer Export API

```text
Request:
  POST /api/course-reports/export
  purpose = "external_completion_review"
  period = "2026-Q4"
  requestedFormat = "CSV"

Server-side:
  resolve authenticated actor and approved recipient
  check purpose and export permission
  derive authorized course scope
  choose approved aggregate projection
  validate suppression/group-size policy
  label output and set artifact retention/expiry
  deliver through authorized download gateway
```

Do not allow callers to pass `requestedFields=["email","identity_document_ref"]` to bypass the contract. For asynchronous jobs, re-evaluate permissions/labels before execution and at artifact download time if policy requires.

### 13.3. Securing CSV/PDF/XLSX

- CSV requires proper serialization and protection against formula injection when opened in spreadsheets.
- XLSX may contain hidden sheets, formulas, pivot caches, and comments.
- PDF requires real redaction, not merely drawing colored boxes over text.
- JSON may contain nested objects or new fields added by serializers.
- ZIP may contain uninspected subfiles or files with incompatible labels.

**SQL field projection alone does not guarantee the final file is safe** if the serializer or pipeline injects additional data. Inspect the artifact against the contract and actual label before distribution.

## 14. Telemetry and Audit: Returning Fewer Fields Does Not Mean Logging Fewer Fields

### 14.1. A Common Vulnerability

The API returns `InstructorGradeView` with only four fields, yet middleware logs:

```java
// Do not do this: logging full DTO/entity or raw response.
log.info("loaded learner = {}", learnerEntity);
```

An entity's `toString()` or an exception may log emails, password verifiers, identity documents, bearer tokens, or submission contents. **Access minimization is incomplete if logs/APM receive the full entity before the response is filtered**.

### 14.2. Events Needed for Operations

Example minimal audit/log event:

```json
{
  "event": "grades_view_accessed",
  "actorRef": "authorized-instructor-ref",
  "courseRef": "C-07",
  "action": "READ_ONLINE",
  "purposeRef": "grade_assigned_submissions",
  "outcome": "ALLOWED",
  "requestRef": "req-412"
}
```

This example contains no email, score, or full response. References may still link to people/assets, so **audit permissions and retention** are required. In some security audit cases, exact actor/action/time are needed for investigation; minimization does not mean discarding required evidence.

### 14.3. Traces and Exceptions

Span names and request URLs should be normalized such as `GET /learners/{learnerId}/progress`, rather than embedding emails, personal IDs, or query tokens. Do not put JSON bodies or forbidden field lists into span attributes, baggage, or exception messages.

Security/operational logging must be designed for its own purpose, not become a "bypass path" sending every field blocked at the API into a broadly accessible log store.

## 15. Data Lineage: Where Do Fields Go After Being Permitted for Read?

### 15.1. Field Selection Is a Data Flow Decision

Example:

```mermaid
flowchart LR
    DB[("learner_records: email, score, progress, document_ref")]
    API["Instructor API: score, progress, display_code"]
    SELF["Self-service API: contact, progress"]
    AGG["Analytics: aggregate counts"]
    VIEW["Authorized Instructor UI / cache"]
    ME["Learner UI"]
    REPORT["Course completion report"]
    DB -->|"row scope + field projection"| API --> VIEW
    DB -->|"ownership check + selected fields"| SELF --> ME
    DB -->|"aggregate + disclosure review"| AGG --> REPORT
```

Each arrow should have:

- Purpose and subject/access path.
- Fields actually transmitted.
- Transformations (projection, masking, aggregation).
- Labels, owner, and derived data.
- Retention period and destination.

If the `email` field suddenly appears in a response that previously contained only scores, that change must be treated as a **data flow change**, not merely a harmless DTO change.

### 15.2. Copies, Syncs, Indexes, and Backups

Even when an API outputs few fields, the source still holds the other fields. Sources, backups, and test data require appropriate classification and retention. Derived exports also require separate governance:

| Copy | Question |
| --- | --- |
| UI/browser state | Does it store unnecessary fields or retain them after logout? |
| CDN/app cache | Does it share responses across users/tenants? |
| BI/search index | Do indexes/snippets contain fields forbidden in views? |
| CSV/PDF export | Are there hidden columns, sheets, metadata, or objects? |
| Queue/event | Does it send full entities instead of minimal event DTOs? |
| Logs/APM | Does it serialize requests/entities/responses before masking? |
| Backup/snapshot | Does restoring bring back old permission/label states? |
| Test/dev data | Is full production copied just to test one field? |

Do not assume that a request returning three fields means the system has removed all other fields from every copy.

## 16. Retention and Purpose-Based Deletion Rights

### 16.1. A Field May Need to Be Stored Without Being Distributed

Identity verification documents may need to be stored for a justified verification workflow; **other systems only need a `VERIFIED/NOT_VERIFIED` status**. Once the purpose ends or the retention period expires, both originals and derived copies must be evaluated for disposition per policy.

A `retention_policy_ref` field does not execute actual deletion; it requires:

1. Start trigger for the retention period.
2. Purpose-completion event.
3. Valid retention rules or authorized exceptions if applicable.
4. Locations holding copies, versions, trash, caches, logs, and backups.
5. Execution status/verification.

### 16.2. Which Data to Retain for Accountability?

An audit event may need to keep `actor_ref`, `action`, `resource_ref`, and `timestamp` to prove authorized usage; it does not necessarily need to store the exact email, document, or score that was read. When a user submits a valid deletion request, audit retention and related obligations must be evaluated separately—neither blindly deleting nor indefinitely retaining everything.

### 16.3. Test Data

When testing an endpoint that only returns `score` and `progress`, there is no need to copy the entire production learner database containing documents and secrets. Prefer synthetic fixtures, simulated data for roles/tenants, and test field controls with non-real canary values.

In exceptional cases requiring real data, appropriate purpose, scope, access controls, transformations, retention, and approval are required; **labeling data `test` does not make it less sensitive**.

## 17. Field-Level Minimization in Microservices and Event-Driven Architectures

### 17.1. Do Not Send Full Entities Between Services

Suppose `assessment-service` needs to notify that a submission has been graded. A bad event:

```json
{
  "event": "assessment_graded",
  "entireLearnerProfile": {
    "email": "learner@example.test",
    "phone": "0900000001",
    "identityDocument": "document-ref",
    "passwordHash": "do-not-send"
  },
  "score": 88
}
```

This event pushes excess data into the message broker, DLQs, retries, consumer logs, and auxiliary systems. A better event for status updates:

```json
{
  "eventType": "assessment_graded",
  "schemaVersion": 1,
  "assessmentRef": "A-718",
  "courseRef": "C-07",
  "gradingState": "FINALIZED"
}
```

A consumer that genuinely needs to send a notification can invoke a controlled notification capability rather than using raw email addresses replicated across every event.

### 17.2. Schema Registry, Consumer Scope, and Message Keys

- Define event contracts per purpose/consumer, field allowlists, and schema versions.
- Check whether new fields have contracts and classifications before adding them.
- Do not use email or identity document numbers as message keys to avoid leakage via broker metadata.
- Dead-letter queues and retry topics still retain event payloads; they require protection and retention controls.
- Avoid a generic `full_user_updated` event to "ensure every service has enough data" when each consumer only needs a few fields.
- If a consumer needs new information, require a purpose review and controlled schema update.

### 17.3. Field Policy When Data Is Inferred Indirectly

An API returning only `isScholarshipEligible=true` can reveal a sensitive inference if eligibility depends on financial or health records. Omitting raw fields is necessary but insufficient; **derived fields must also be classified by their meaning and inference potential**, rather than treating every boolean as harmless.

## 18. Field Minimization and Search/AI Tools

### 18.1. Search and RAG

An internal assistant retrieving learner documents from a search index might inadvertently include `support_notes` or `identity_document_ref` in context even when the query only asks for course progress.

The design should:

1. Index only content appropriate to the purpose and permissions.
2. Apply row/document-level authorization before placing results into context.
3. Restrict retrieved fields/snippets per use case.
4. Do not send sensitive fields to unauthorized models/providers.
5. Control prompt/response logs, embeddings, caches, and retention.
6. Check whether outputs could infer or expose others' information.

Do not treat a model "instructed not to disclose PII" as an adequate authorization mechanism. **Permissions must be enforced during retrieval and data preparation**, not merely in the chatbot's system prompt.

### 18.2. Whitelist-Based Prompt Construction

For example, a course tutoring assistant only needs:

```json
{
  "courseCode": "C-07",
  "lessonTopic": "Spring Boot security basics",
  "completionPercent": 60,
  "currentLearningGoal": "review access-control concepts"
}
```

Do not include email, phone number, verification documents, raw support notes, or payment history in the prompt when the task is recommending lessons. If deeper personalization is needed, evaluate the purpose and required fields separately rather than injecting the full profile into context.

## 19. Process for Enforcing Field Policies

### 19.1. Six Operational Steps

```mermaid
flowchart TD
    INV["Inventory tables, APIs, fields, and copies"] --> PURPOSE["Define use case, actor, purpose, action"]
    PURPOSE --> LABEL["Assign category/label to fields and derived data"]
    LABEL --> CONTRACT["Define allowlist and row scope"]
    CONTRACT --> IMPLEMENT["Enforce in query + DTO + export + downstream"]
    IMPLEMENT --> VERIFY["Negative/positive tests, audit, and observability"]
    VERIFY --> REVIEW{"Field, permission, or purpose changed?"}
    REVIEW -->|"Yes"| PURPOSE
    REVIEW -->|"No"| VERIFY
```

**Step 1 — Inventory:** List schemas, fields, endpoints, consumers, export files, logs, caches, and indexes.

**Step 2 — Purpose:** Describe the task and outcome, users, and access conditions.

**Step 3 — Classification:** Identify sensitive fields, sources, inference potential, and obligations.

**Step 4 — Contract:** Create explicit DTO/projection/field policies per use case; default-deny new fields.

**Step 5 — Enforcement:** Apply row scope, field scope, action, and format at trusted layers; do not rely on the UI.

**Step 6 — Verification:** Test with authorized and unauthorized users; inspect actual responses, logs, exports, search, and caches; review after schema changes.

### 19.2. Responsibility Owners

| Role | Responsibility |
| --- | --- |
| Data owner | Approve purpose, recipients, and business-required fields |
| Data steward/privacy | Maintain taxonomy, field tags, minimization requirements, and reviews |
| Security/authorization | Design actor/resource/action/context policies and audits |
| Backend engineering | Build DTOs, projections, row scope, serializers, and tests |
| Frontend engineering | Do not store/display out-of-use-case data; manage client cache |
| Analytics/BI | Use minimal/aggregated data only and protect drill-downs |
| SRE/platform | Control logs, traces, caches, backups, search, and exports |
| QA/reviewer | Run positive/negative tests and verify effectiveness |

Each role need not be a separate team, but **decisions to lower protection levels or add sensitive fields to an API** must have appropriate authority and evidence.

### 19.3. Reviewing Schema Changes

When adding `identity_verification_reason`, the review should ask:

- What feature does the field serve, and who needs it?
- What category/label does it belong to; does it contain personal data or sensitive inferences?
- Which APIs/DTOs/GraphQL/serializations could return it?
- Which caches/indexes/exports/logs/events might automatically carry it?
- Do tests, policies, retention, or internal notices need updating?

Do not treat adding a DB column as a persistence-only change. **Schema drift** can cause response drift if systems serialize automatically.

## 20. Case Study: Role-Based Field Restriction in a Learning Platform

### 20.1. Initial System

The system has REST APIs:

```text
GET /api/learner-records/{learnerId}
GET /api/courses/{courseId}/grades
GET /api/support/tickets/{ticketId}
POST /api/reports/export
```

Endpoints read from `LearnerEntity`, `AssessmentResultEntity`, and `SupportTicketEntity` with multiple JPA relationships. Developers used a single "full learner profile" DTO across all APIs. The client hid certain fields based on role.

### 20.2. Risks

| API | Potential flaw | Impact |
| --- | --- | --- |
| Learner profile | Changing `learnerId` fetches others' records | BOLA/IDOR |
| Grade list | Returns email, phone, documents, and notes | Field-level data leakage |
| Support ticket | Automatically opens full learner profile for debugging | Over-purpose access |
| Report export | `SELECT *` and sends file to partners | Bulk disclosure |
| Request/response logs | Logs full entity, including UI-hidden data | Copies in telemetry |
| Cache | Caches full-entity response by shared URL | Cross-user/tenant leakage |
| Search | Indexes identifying info and snippets | Leakage via autocomplete/facets |

### 20.3. New Contract Design

| Use case | Row scope | Fields or representation |
| --- | --- | --- |
| Learner viewing progress | Own records only | `course_code`, `lesson_code`, `progress`, `status` |
| Instructor viewing grades | Assigned courses/classes | `learner_display_code`, `score`, `submission_status` |
| Support viewing contact status | Assigned ticket and related account | `account_status`, `verification_status`, `safe_error_code` |
| Certificate issuance | Records in approved verification flow | Verification status or minimal documents per task |
| Accreditor | Reviewed courses/terms and contract scope | `course_code`, `period`, `completed_count` after review |
| Security investigation team | Approved case, timeframe, and actor scope | Audit references, events under investigation, no secrets |

### 20.4. Better Response Examples

Instructor receives:

```json
{
  "courseCode": "C-07",
  "term": "2026-Q4",
  "rows": [
    {
      "learnerDisplayCode": "L-101",
      "score": 88,
      "submissionStatus": "FINALIZED"
    },
    {
      "learnerDisplayCode": "L-102",
      "score": 94,
      "submissionStatus": "FINALIZED"
    }
  ]
}
```

It is still necessary to verify that the instructor actually teaches `C-07` and is authorized for that term. Learner display codes may be linkable to identities inside the institution, so the file/response is not automatically public data.

Accreditor may receive:

```json
{
  "period": "2026-Q4",
  "metricDefinition": "course_completion_v2",
  "rows": [
    {"courseCode": "C-07", "completedCount": 138},
    {"courseCode": "C-12", "completedCount": 92}
  ]
}
```

Values are simulated. Define "completion," prevent double-counting, assess group sizes, and review disclosure scope before sharing. If an accreditor has a valid need for specific records, use a separate workflow instead of expanding fields in the aggregate report for everyone.

### 20.5. Reviewing Data Paths After API Fixes

After changing DTOs, the QA team checks:

1. Learner A cannot read Learner B's profile even by modifying the URL ID.
2. Instructor A cannot view courses assigned to Instructor B.
3. Responses do not contain `email`, `phone`, `identity_document_ref`, `support_notes`, or `password_hash`.
4. Nested JSON or error responses do not return forbidden fields.
5. Export tools do not query more fields than the data contract specifies.
6. Search/previews/caches do not expose blocked fields.
7. Logs/traces do not record full entities or request bodies.
8. Test data uses canary values and simulated accounts rather than production copies.
9. Newly added entity fields do not automatically appear in existing APIs.
10. When permissions change, old cached responses and signed links are handled per policy.

**Only after verifying actual behavior across every access path** is there evidence that the solution has reduced the exposed data scope.

## 21. Test Matrix: What Permissions Grant Which Fields?

### 21.1. Access Testing

| Test | Objective | Expected |
| --- | --- | --- |
| Learner GET own profile | Owner access | Only fields in self-service contract |
| Learner GET another's profile | Row-level authorization | Deny, no sensitive metadata leaked |
| Instructor GET assigned course grades | Row/field policy | Only grades and necessary class data |
| Instructor GET other course grades | Course assignment | Deny |
| Support GET unassigned ticket | Ticket scope | Deny |
| Support GET assigned ticket | Field minimization | Only status and info needed to resolve |
| Admin tries GET password hash | Special field deny | No password hash in response |
| Request `fields=email,documentRef` | Dynamic field allowlist | Reject or omit per contract, never return raw |
| GraphQL query nested sensitive field | Nested field authorization | Deny field if unauthorized |
| Shared GraphQL DataLoader cache | Cache isolation | Never return another actor's data |
| Export after permission revocation | Revalidate | Cannot download under old permissions |
| Serializer adds new entity field | Schema drift | Existing DTOs do not auto-emit field |
| Exception when record does not exist | Error minimization | Do not print raw entity or secret |
| Statistical query on single-person group | Inference control | Review/suppress per policy |
| Cache response for higher-privileged role | Cache authorization | Never reuse for lower-privileged role |
| Security audit and operational logs | Signal minimization | Sufficient required events, no sensitive payload |
| Results from RAG/search | Retrieval field filter | Forbidden fields excluded from context and snippets |
| Test data containing canary secrets | End-to-end leak test | Absent from unauthorized API/log/export |

### 21.2. Negative and Positive Assertions

**Negative tests** assert that prohibited fields do not appear:

```text
response = GET /api/courses/C-07/grades as instructor_A

assert status(response) == 200
assert keys(response.rows[0])
    subsetOf {"learnerDisplayCode", "score", "submissionStatus"}

assert not containsKeyDeep(response, "email")
assert not containsKeyDeep(response, "phone")
assert not containsKeyDeep(response, "passwordHash")
assert not containsKeyDeep(response, "identityDocumentRef")

as learner_B:
  assert GET /api/learner-records/learner_A is not authorized
```

**Positive tests** ensure necessary data still reaches authorized users: instructors view grades for assigned courses, learners view their own progress, and support staff receive sufficient error codes to resolve tickets. Avoid "minimization" by returning empty responses that break business functionality.

### 21.3. Field Fuzzing and Schema Change Tests

Tests can be written with synthetic field names like `secretValue`, `internalNote`, `credentialMaterial`, or by adding a new field to an entity and verifying DTOs remain unchanged. Also test:

- Nested field paths.
- GraphQL aliases/fragments.
- Requests selecting duplicate fields or nonexistent fields.
- Case variations, special characters, or query parameters.
- Queries on different routes sharing a repository/serializer.
- Bulk APIs and async jobs running with broader privileges than regular requests.

Real data is unnecessary; synthetic fixtures detect field leakage paths better than copying thousands of production records.

## 22. Operational Metrics and Controls

| Metric | Meaning |
| --- | --- |
| % of APIs with purpose-specific response contracts/DTOs | Minimization design coverage |
| % of sensitive fields with owner/tag/label | Data inventory maturity |
| Number of endpoints returning raw persistence entities | Schema drift risk surface |
| Number of field requests denied by policy | Ability to detect over-reach |
| Number of unnecessary fields removed from DTOs/exports | Verifiable minimization outcomes |
| Number of BOLA/field-level bugs found in testing | Quality of record and field controls |
| % of permission-scoped caches tested | Cache leakage risk |
| Incidents of PII or secrets detected in logs/traces | Telemetry copy risk |
| % of new fields reviewed before deployment | Schema change control |
| % of exports with recipient/purpose/TTL | Derived copy governance |
| Time to revoke permissions after role changes | Real-time permission effectiveness |
| Number of small-group/inference cases needing review | Impact of aggregated data |

**Do not evaluate solely by raw bytes reduced.** A small response containing a bearer token is still dangerous; a response containing a few extra bytes of business codes may be operationally required. The goal is **right fields, right person, right purpose**.

### 22.1. Handling Detected Improper Field Exposure

1. **Contain:** Block the endpoint/field or narrow permissions based on severity to stop further distribution.
2. **Identify:** Determine field types, resources, actors who could access them, application versions, and time window.
3. **Trace:** Inspect logs, caches, exports, browsers/clients, indexes, queues, partners, and related copies.
4. **Assess:** Distinguish potential accessibility from observed access; do not claim no exposure occurred merely due to missing logs.
5. **Correct:** Fix queries/DTOs/policies, invalidate caches, handle exposed tokens or credentials, and revoke links as needed.
6. **Verify:** Run regression tests for both row and field scope, verifying actual responses and recipients.
7. **Govern:** Assess relevant notification/remediation obligations, update inventory, and share lessons learned with engineering teams.

Do not merely "remove the field from the UI" and close the incident. Investigate where data was already transmitted prior to the fix.

## 23. Common Misconceptions

| Misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| "The frontend hides it, so the data is safe." | Network payloads/caches still contain the field | Block at query/API layer |
| "The ADMIN role can read every field." | Action permissions and purpose differ from clearance | Policy by subject, resource, field, purpose |
| "The record belongs to my class, so all fields are allowed." | Row-level does not replace field-level | Apply both controls |
| "Not returning plaintext passwords is enough." | Hashes, secrets, and recovery codes are also sensitive | Do not expose credential material via regular APIs |
| "`@JsonIgnore` is all we need." | New fields/nested objects/other serializers can leak | DTOs/projections, allowlists, contract tests |
| "GraphQL only returns requested fields, so it's safe." | Clients can query other fields; resolvers lack authz | Field resolver and row-level authorization |
| "Masked email is anonymous data." | Still linkable or inferable | Evaluate purpose and re-identification risk |
| "Null means no data exists." | Could mean restricted or not yet present | Clear API contract and avoid info leakage |
| "`SELECT *` mapped to DTO equals projection." | DB/app still reads excess data; logs/caches may touch it | Select only needed fields when possible |
| "Having field-level controls means logs need no protection." | Logging may capture full entity before filtering | Collect minimal telemetry from source |
| "Export files have low labels because they're just reports." | May contain small groups, hidden sheets, or metadata | Assess output and derived labels |
| "Hashed user ID is anonymous and safe." | Still linkable and remains an identifier | Access, purpose, retention for pseudonymous IDs |
| "Caches only improve speed." | Wrong cache keys cause cross-permission leakage | Scope and invalidate by actor/tenant/policy |
| "Reducing fields reduces retention." | Source data and copies still exist | Govern collection, access, and retention/deletion separately |
| "Only add tests for the new field in the UI." | APIs/exports/GraphQL/search/logs may leak | End-to-end and negative field tests |

## 24. Practical Exercise

An organization builds a training platform with tables `learners`, `courses`, `assessment_results`, `verification_documents`, and `support_tickets`. An endpoint `GET /api/learner/{id}` currently returns the entire entity. The company must support four features: learners viewing progress, instructors viewing graded work, support staff resolving tickets, and accreditors viewing completion metrics. The platform has REST, GraphQL, an event bus, BI exports, and caching.

### Requirements

1. List fields needing classification, including contact fields, scores, documents, authentication codes, and notes.
2. Create an actor–purpose–resource–field–action matrix for the four features.
3. Indicate which fields should be **omitted from responses**, which need masking, and where aggregation suffices.
4. Design row scope so instructors cannot view learners from other courses.
5. Write a SQL projection for grades using only server-authorized tenant/course values.
6. Design two distinct Java DTOs for the progress page and the grading page.
7. Explain why modifying `learnerId` in the URL must be validated on the backend.
8. For `fields=email,score,phone`, describe how to intersect with the caller's allowlist.
9. Propose policies for `password_hash`, `mfa_recovery_code`, and `verification_document_ref`.
10. Identify where GraphQL could leak fields via nested resolvers or subscriptions.
11. Design cache keys/invalidation scoped by permissions and user.
12. Explain how to prevent BI exports from returning raw fields behind summary charts.
13. Identify what data might remain in logs, traces, search indexes, and exports after fixing the API.
14. Write a test verifying that adding a `sensitiveComment` field to the entity does not expose it in old APIs.
15. Design a grading-status event without email, phone number, or full user profile.
16. Build a response flow when discovering an API version exposed `identity_document_ref` to instructors.
17. List metrics to measure reduction in excess fields while preserving grading and progress-tracking functionality.

### Reference Guidance

A sound solution does not merely pick a field list and filter it in the UI. It must **verify which records the caller may view, which actions they may perform, and which fields belong to that purpose**, return minimal DTOs/projections, and protect secondary paths such as exports, errors, logs, caches, search, and events.

If instructors only need learner code, score, and submission status, email, phone number, verification documents, and credential material must not be provided. If accreditors only need quarterly completion counts, evaluate aggregated output and small-group limits instead of exporting the entire learners table.

### Implementation Checklist for "Provide Only Required Fields"

- [ ] Inventoried schemas, fields, APIs, files, logs, caches, search, events, and exports.
- [ ] Assigned data owners, purposes, and categories/labels for sensitive fields.
- [ ] Separated row-level, field-level, and action-level authorization.
- [ ] Derived permissions from trusted identity/sources, not raw caller-supplied role/purpose/tenant.
- [ ] Defined explicit **allowed fields** per use case, with new fields excluded by default.
- [ ] Evaluated whether fields can avoid being **collected or stored** from the outset.
- [ ] Used dedicated SQL projections/DTOs instead of serializing full entities where possible.
- [ ] Did not rely solely on hiding fields in the frontend or scattered annotations.
- [ ] Enforced field and resource scope in nested JSON/GraphQL resolvers.
- [ ] Constrained dynamic field selection by contract and policy.
- [ ] Used status, operations, or aggregates instead of returning raw fields when originals are unneeded.
- [ ] Evaluated masking, redaction, and pseudonymization for linkability and purpose.
- [ ] Ensured API errors, headers, pagination, and logs/traces do not expose forbidden fields.
- [ ] Ensured caches, CDNs, search, autocomplete, and previews respect permissions and invalidation.
- [ ] Ensured events/queues/DLQs do not carry full entities outside approved purposes.
- [ ] Enforced field allowlists, derived labels, recipients, and TTLs on CSV/PDF/XLSX exports.
- [ ] Recorded data lineage covering sources, field selection transformations, and key copy destinations.
- [ ] Addressed retention/deletion for source data, derived copies, backups, and test environments.
- [ ] Included negative tests preventing field leakage and positive tests ensuring usability.
- [ ] Included schema drift tests ensuring adding entity fields does not auto-expand responses.
- [ ] Established a review process when roles, policies, purposes, data categories, or endpoints change.
- [ ] Investigated actual copies and effective permissions rather than only patching the UI upon leak discovery.

## 25. Key Takeaways

**Providing only required fields** is the practice of access minimization at the granularity of individual attributes. It answers: **What job is this person doing, which records may they operate on, and which exact fields do they need to complete that job?** The right field set must be determined from purpose, role/assignment, data labels, and action; the backend enforces it before data leaves the trust boundary.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, combine **inventory and classification → purpose–field contract → row scope + field allowlist → DTO/SQL projection → masking/aggregation when needed → controls across API, export, event, cache, and log → retention/deletion, copies, and testing**. Success means **providing enough information for authorized tasks without creating opportunities to access data beyond the intended purpose**.

**Reference Guidance:** OWASP API Security Top 10 (especially Broken Object Level Authorization and Broken Object Property Level Authorization); OWASP Authorization Cheat Sheet, REST Security Cheat Sheet, and Logging Cheat Sheet; NIST SP 800-53 on least privilege and access control; NIST Privacy Framework on data minimization; official documentation of Spring Security, Spring Data JPA, and the GraphQL/DB platforms in use to verify authorization and projection semantics. Code snippets, matrices, and schemas in this lesson are for educational purposes and do not replace policies, security designs, or applicable obligations of a real system.
