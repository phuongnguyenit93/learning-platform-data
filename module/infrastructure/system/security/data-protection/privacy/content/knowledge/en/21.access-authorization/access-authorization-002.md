# Least privilege for personal data

> **Chapter:** Access and Authorization  
> **Scope:** Designing, implementing, and verifying **least privilege access** for personal data across applications, APIs, databases, internal systems, analytics platforms, and vendor relationships. Connects access management with Privacy by Design, Privacy by Default, data minimization, purpose limitation, transparency, sharing, retention, deletion, subject rights, and privacy risk assessment.

## Learning Objectives

After this lesson, learners can:

1. Define **least privilege**, and distinguish **authentication**, **authorization**, **consent**, **business approval**, and **lawful basis**.
2. Explain why granting an `ADMIN` or `SUPPORT` role alone is insufficient to protect personal data; access must be constrained by **object, record, field, action, purpose, context, and time**.
3. Compare **RBAC, ABAC, ReBAC**, tenant-scoped access, object-level authorization, field-level restrictions, and temporary permissions.
4. Build an **actor → task/purpose → resource → fields → operation → conditions → expiry** matrix for an application with multiple departments and vendors.
5. Identify IDOR/BOLA, BFLA, overfetching, mass assignment, role escalation, service account over-privilege, bulk export, and cross-tenant access flaws.
6. Design multi-layer controls: API gateway, Spring Security, service, repository/query, PostgreSQL Row-Level Security, DTOs, data contracts, and auditing.
7. Handle temporary permissions, emergency support (**break-glass**), vendor access, machine accounts, offboarding, and periodic access reviews.
8. Integrate least privilege with **privacy notices, data subject rights fulfillment, retention, PIA/DPIA**, and reducing out-of-purpose data use.
9. Write positive/negative tests proving users see only the exact information needed for their task, even when attempting to tamper with IDs, tenants, or JSON.

## 1. What is least privilege?

**Least privilege** requires that every person, service, application, and process hold only the **permissions necessary to perform an authorized task**, with scope and duration no broader than actual need.

For **personal data**, two layers must be evaluated simultaneously:

- **Access limits:** who can view/edit/export data, which records, which fields, when, and from where.
- **Processing limits:** why they need the data, which purpose the data is permitted for, which processing conditions apply, and whether the action is proportionate to the task.

For example, a support agent needs to view **transaction status** and an **appropriate contact channel** to handle a ticket. That does not mean they need to view every transaction record, health data, government ID numbers, or a customer's entire advertising history.

### 1.1. Practical question

> "If we remove this permission or drop a data field, can the person or service still complete the approved task? If yes, why are we still granting that access?"

This connects least privilege directly to **data minimization**: not only minimizing collected data, but also minimizing data **viewed, copied, exported, analyzed, and shared**.

### 1.2. Does not mean "block everything"

Fewer permissions are not always better if they prevent users from receiving essential services or stall rights fulfillment workflows. The goal is **just enough access for valid purposes**, not zero permissions.

For example, a ticket delivery service needs to email tickets to registered attendees; it may be permitted to use email within exact scope. However, an advertising service does not automatically inherit ticket-sending permissions.

## 2. Why is least privilege critical for privacy?

This principle reduces both the **likelihood of incidents** and the **blast radius**:

| Scenario | Overbroad permissions | With least privilege |
| --- | --- | --- |
| Curious employee | Can browse profiles of acquaintances or VIPs | Sees only assigned profiles and exact fields |
| Compromised account | Attacker downloads the entire database | Access scope is bounded by task/tenant |
| Endpoint bug | IDOR exposes other users' data | Object/tenant checks enforced at server and data layer |
| Out-of-purpose data use | Analyst exports both emails and personal scores | Data mart holds only needed metrics; separate export rights |
| Leaked service key | Token can read/write across all systems | Narrow scope, short TTL, and key rotation |
| Mailing partner | Receives full customer profiles | Receives only email and needed message content |
| Restore/backup | Ops staff can view raw data | Restore permission separated from content read permission |
| Offboarded vendor | Can still log in and export | Permissions revoked on time with reconciliation |

Overbroad permissions do not necessarily cause an immediate breach. However, they create a **risk surface**: data can be used or disclosed beyond expectations even without a hacker.

### 2.1. Privacy risk can exist even when a system is "secure"

Suppose Support staff are granted valid access to all learner profiles. They use that access to rank learners based on personal details, even though the organization has no corresponding purpose or processing condition.

There is no authentication bug or external attack, yet a **privacy risk arises from processing that is technically authorized but out of purpose**. Therefore, least privilege must work alongside **purpose limitation and governance**, not replace them.

## 3. Distinguishing authentication, authorization, and lawful processing

These concepts are frequently conflated in API design.

| Component | Question | Example |
| --- | --- | --- |
| **Authentication (AuthN)** | Who is the calling person/service? | JWT/session/mTLS verifies the principal |
| **Authorization (AuthZ)** | What can the principal do on which resource? | Learner views only their own progress |
| **Least privilege** | Is the granted permission set the minimum reasonable for the task? | Support reads only fields needed for the ticket |
| **Purpose limitation** | For which defined purpose is the data being used? | Do not use security logs for marketing |
| **Lawful basis/processing conditions** | Have applicable legal conditions for processing been met? | Reviewed by Privacy/Legal per activity |
| **Consent/preference** | When processing requires consent/choice, is the status valid and in scope? | Optional newsletter stops after withdrawal |
| **Privacy notice** | How are subjects informed of activities and rights? | Describes purposes, data categories, recipients |
| **Audit/accountability** | Is there evidence the action was permitted and occurred within scope? | Actor, purpose, action, scope, decision |

**Successful AuthN does not mean successful AuthZ. Successful AuthZ does not prove the processing is lawful. Valid consent for one purpose does not automatically grant access across all records.**

### 3.1. Three typical reasoning fallacies

- "The user is logged in, so they can call `GET /users/{id}`." **False** if the ID belongs to someone else.
- "The service account has `SELECT`, so it can export to a new partner." **False** if the purpose or recipient has not been evaluated.
- "There is a consent checkbox, so engineers can view all data." **False** because subject choices do not replace task, authority, and purpose controls.

## 4. Context-complete access decision model

A least-privilege decision can be described as:

```text
Principal + Action + Resource + Relationship
+ Purpose/Task + Fields + Context + Time
+ Applicable Conditions  ->  Permit / Deny / Review
```

| Dimension | Question | Example |
| --- | --- | --- |
| Principal | Who or which service acts? | Learner, assigned instructor, Support, worker |
| Action | Read, update, export, delete, share, or grant? | `READ_SUMMARY`, `UPDATE_PHONE`, `EXPORT` |
| Resource | Which profile/ticket/order/record? | `progressId` of learner A |
| Relationship | How is the principal linked to the resource? | Self, teacher of the class, agent assigned to ticket |
| Purpose/task | What is the specific task? | Resolving ticket #123, ticket delivery, statistical reporting |
| Fields | Which attributes are needed? | Status, order ID, excluding medical notes |
| Context | Tenant, department, status, channel, access region? | Tenant X, open ticket |
| Time | Until when is access valid? | Until ticket closes or 30 minutes elapse |
| Condition | Processing conditions and extra safeguards? | Review, choice where required, sharing controls |

If an API checks only `ROLE_SUPPORT` while ignoring `Resource`, `Relationship`, and `Fields`, access is usually overbroad.

### 4.1. Illustrative example

**Request:** Support Agent C wants to view order #987 status.

- C authenticated with a corporate account.
- Ticket #456 is assigned to C and linked to order #987.
- Purpose: delivery status support.
- Only needs `orderStatus`, `deliveryWindow`, `lastCarrierUpdate`.
- Does not need `paymentToken`, `healthNote`, `otherOrders`.
- Access remains valid while the ticket is assigned and open.

A `PERMIT` decision must restrict to **those exact fields and records**. It is insufficient if the backend reads the full entity and returns a huge JSON payload with all attributes.

## 5. Access control models

### 5.1. Role-Based Access Control (RBAC)

**RBAC** assigns permissions by role such as `LEARNER`, `TEACHER`, `SUPPORT`, `ANALYST`, `ADMIN`.

Advantages:

- Easy to manage stable permission groups.
- Useful for system-level functions: who can use a dashboard or manage metadata.
- Integrates easily with IAM/SSO and role provisioning/revocation workflows.

Limitations:

- Roles do not tell which learner belongs to which teacher.
- `SUPPORT` does not indicate which agent is assigned to which ticket.
- `ANALYST` does not specify permitted fields or purposes.
- Role explosion when creating hundreds of role names to model every situation.

**Conclusion:** RBAC is a foundational layer, **not the entirety of a personal data access policy**.

### 5.2. Attribute-Based Access Control (ABAC)

**ABAC** uses attributes of principal, resource, action, and context.

Example:

```text
permit when:
  actor.department == "Support"
  AND ticket.assignedAgentId == actor.id
  AND ticket.status == "OPEN"
  AND requestedFields subsetOf supportApprovedFields
```

ABAC helps constrain by attributes, with caveats:

- Attributes must come from **trusted** sources.
- Never let clients self-declare `department=Support` or `assigned=true`.
- Attributes must update when transferring teams, closing tickets, or changing roles.
- Complex rules must be tested for conflicts and validity.

### 5.3. Relationship-Based Access Control (ReBAC)

**ReBAC** relies on relationships, for example:

- Learner is the owner of the progress record.
- Instructor is teaching the class containing that learner.
- Support agent is assigned to a ticket.
- Guardian holds a verified relationship under relevant regulations.

Relationships change: teachers switch classes, employees leave teams, parents/representatives change status. Legacy permissions must not linger after relationships end.

### 5.4. Combining models

In real systems:

```text
RBAC: "TEACHER" is allowed to use classroom features
ABAC: tenant matches, class active, resource in valid state
ReBAC: teacher is actually assigned to the learner's class
Field control: only progress needed for instruction
Purpose control: learning support, not exported for advertising
```

A policy engine can combine these conditions or use service-level checks. The key is that **policy reflects actual tasks**, not just technology buzzwords.

## 6. Object-level authorization: barrier against IDOR/BOLA

IDOR (Insecure Direct Object Reference) and BOLA (Broken Object Level Authorization) typically happen when an endpoint accepts an ID without verifying the caller has rights to **that specific record**.

Example:

```http
GET /api/progress/1001
Authorization: Bearer <token-of-learner-A>
```

Caller swaps the ID:

```http
GET /api/progress/1002
Authorization: Bearer <token-of-learner-A>
```

If ID 1002 belongs to learner B and the server only checks "is logged in", B's data may be disclosed.

### 6.1. Do not rely on unpredictable IDs

UUID v4 makes guessing IDs harder, yet **does not replace object-level authorization**. Links from logs, emails, or browser history can leak; if knowing an ID exposes data, an authorization flaw still exists.

### 6.2. Scope right in the query

Instead of:

```java
// Wrong if only authentication is checked.
return progressRepository.findById(progressId)
    .orElseThrow(NotFoundException::new);
```

Query by authenticated principal and tenant:

```java
return progressRepository
    .findByIdAndLearnerIdAndTenantId(
        progressId, authenticatedLearnerId, trustedTenantId)
    .orElseThrow(NotFoundException::new);
```

In Spring Data JPA, the method name above is an example of an **application-defined repository method matching the actual entity**. Ensure `authenticatedLearnerId` and `trustedTenantId` are never arbitrarily pulled from client-controlled queries/headers.

### 6.3. Do not disclose resource existence

For unauthorized requests, many applications return `404` instead of `403` to avoid disclosing whether a record exists, depending on API contract and context. However, status codes are **not the primary authorization control**; database queries and services must block returning data.

Check response times, error bodies, counts, and exports to mitigate side-channel leaks where risk is significant.

## 7. Field-level least privilege and data minimization

Permission to read a record does not mean permission to read **every field of the record**.

For example, `StudentEntity` contains:

```text
studentId
displayName
email
courseId
completionStatus
assessmentScore
specialSupportNote
deviceFingerprint
internalFraudFlag
```

Different consumers have different needs:

| Consumer | Fields evaluated for purpose | Fields not automatically needed |
| --- | --- | --- |
| Learner themselves | Lessons, status, scores within appropriate rights | Fingerprints and internal notes outside return scope |
| Assigned teacher | Progress info needed to support assigned class | Security logs, info from other classes |
| Support by ticket | ID, error status, appropriate contact channel | Full scores, unrelated special notes |
| Aggregate reporting | `courseId`, week, completion count | Email, name, individual scores |
| Security | Event metadata needed for investigation | Submission contents when unnecessary |
| Email vendor | Email and required message content | Support notes, full academic record |
| New AI vendor | Only data for evaluated and approved use case | Never receive full entity automatically |

### 7.1. Prevent overfetching and mass assignment

**Overfetching:** API returns more fields than the recipient needs. **Mass assignment:** endpoint accepts JSON and binds sensitive fields the caller is unauthorized to modify.

For instance, a controller must not accept a `StudentEntity` containing `role`, `tenantId`, `privacyFlags`, `internalRiskScore` and persist it directly:

```java
// Anti-pattern: client can attempt to set unauthorized fields.
@PostMapping("/profiles")
public StudentEntity update(@RequestBody StudentEntity entity) {
    return repository.save(entity);
}
```

Replace with a **request DTO allowlist**, authorize per operation, and specify updatable fields explicitly. Inferred or separately stored data requires dedicated access paths with owners and purposes.

### 7.2. Masking does not replace authorization

Displaying `***1234` for a contact number reduces UI exposure, yet is insufficient if the backend still sends the full number in JSON. **Omit unauthorized fields from responses** or strictly govern when fields are released per task.

## 8. Scope by tenant, organization, and relationship

In multi-tenant platforms, a `ROLE_ADMIN` may administer only **tenant A**, not all tenants.

**Minimum guarantees:**

- Resource tenant is fetched from the data store or trusted source.
- Actor tenant is resolved from verified identity and active membership.
- Every list, detail, export, count, and update query is scoped to the exact tenant.
- APIs do not trust client-sent `X-Tenant-Id` without verifying membership.
- Multi-tenant workers never reuse stale context from one tenant for the next.
- Isolate caches, indexes, object storage keys, and exports by appropriate scope.
- Grant temporary access when admins assist another tenant, with task justification and audit.

### 8.1. Dangerous example

```sql
-- Wrong if called from a single-tenant admin endpoint:
SELECT * FROM learner_profile;
```

```sql
-- More appropriate approach:
SELECT learner_id, display_name
FROM learner_profile
WHERE tenant_id = :trusted_tenant_id
  AND learner_id IN (:authorized_learner_ids);
```

This is a query illustration; production requires an authoritative source of authorized IDs and proper query strategies, never building lists directly from client parameters.

## 9. Least privilege for staff, contractors, and support

Human permissions change with jobs. An employee moving from Support to Marketing should not keep old ticket read access. A contractor finishing an engagement should not keep an active account.

### 9.1. Joiner–Mover–Leaver (JML)

- **Joiner:** grant permissions based on verified role and task; do not clone permissions from highly privileged peers.
- **Mover:** review all permissions when switching positions, teams, classes, or projects; revoke obsolete permissions.
- **Leaver:** disable identities, sessions, tokens, keys, vendor accounts, and remote access per procedure.
- **Periodic access review:** owners verify permissions still match right people, tasks, and scope; track revocation completion.

### 9.2. Restrict export and bulk access rights

An employee permitted to **view one profile** is not automatically permitted to **export one million profiles**.

Operations warranting separate permissions:

- View single record.
- View masked field.
- View unmasked sensitive field.
- Bulk search.
- Export CSV/Excel.
- Print/download attachments.
- Change privacy preferences.
- Grant permissions.
- Access raw production database.
- Decrypt/manage encryption keys.
- Impersonate/support another account.

Granting `ROLE_SUPPORT` all of the above is typically **overbroad**, especially with sensitive personal data.

### 9.3. Support by ticket, not by curiosity

For support use cases, specify:

> "Agent C can read fields A/B/C only for customers with open tickets assigned to C; permissions expire when the ticket closes or is reassigned; bulk exports and sensitive info access require a separate workflow."

Verify the ticket-to-customer relationship **on the server**, never relying solely on client-supplied `ticketId=...`.

## 10. Service accounts and machine-to-machine permissions

Not only humans need least privilege. **Service accounts** and machine tokens often carry broad scope, run continuously, and receive less scrutiny.

Examples:

- `ticket-email-sender` only needs to read emails, ticket codes, and send via an approved provider.
- `learning-report-worker` only needs aggregate counts, not raw identifier tables.
- `retention-disposer` needs policy-driven deletion/restriction and audit rights, not export rights.
- `backup-operator` needs controlled backup/restore rights, not plaintext content viewing by default.
- `analytics-sdk` must abide by dedicated purpose/recipient limits and choice conditions.

### 10.1. Principles

1. Each service has a **separate identity**; never share `root` or `admin` accounts.
2. Permissions cover only the **operations, tables/topics, tenants, and scopes** the service needs.
3. Secrets/tokens have **lifecycles and rotation**; never hardcode in repositories.
4. Restrict tokens by **audience, issuer, expiry, mTLS, and resource scope** where possible.
5. Do not let services self-elevate or impersonate arbitrary users without controlled requirements.
6. Separate read, write, export, delete, schema admin, and grant permissions.
7. Workers must check **policy state and permissions at execution time** when needed; queued jobs do not confer perpetual access.
8. Audit machine actions by service identity, policy version, and correlation reference, avoiding full payloads.

A compromised machine account can have greater impact than a user account if it holds permissions across the entire database and all vendors.

## 11. Least privilege in vendor and SDK sharing

Engaging a vendor **does not make them an automatic recipient of all data**.

| Scenario | Potentially needed permissions | Not permitted by default |
| --- | --- | --- |
| Ticket email provider | Target email, registered ticket content/code | Full customer profile, academic scores, transaction history |
| Delivery carrier | Shipping info for assigned orders | Full customer list or other orders |
| Analytics provider | Events/attributes evaluated for purpose | Auto-collecting all user object attributes |
| Tech support vendor | Scoped by ticket/incident and time-bound | Permanent system-wide admin accounts |
| AI provider | Data matching approved use case and contract | Secondary use to train proprietary models without assessment |

### 11.1. Recipient-scoped data contracts

A solid data contract specifies:

- Recipient/service ID and actual legal/functional role.
- Purpose and permitted operations.
- Data categories, **field allowlist**, row/tenant scope, and transmission timing.
- Processing conditions, contracts, subprocessors, and processing regions where relevant.
- Security requirements and recipient retention limits.
- How to halt sharing, fulfill rights, delete/return data, and verify.
- Owner, review triggers, and payload drift detection.

**HTTPS** protects data in transit; it **does not prove transmitted fields are necessary**. A successful API call does not prove sharing satisfies privacy obligations.

### 11.2. Client-side SDKs are also data flows

An SDK can transmit `device_id`, URLs, hashed emails, GPS, or events directly to third parties. Backend RBAC **cannot block this** if the SDK initializes before processing conditions are met.

Inspect network calls, event configurations, privacy gates for conditional purposes, and SDK versions—do not look solely at DB permissions.

## 12. Temporary permissions, JIT, and break-glass

**Just-in-Time (JIT) access** grants short-lived permissions for an approved task. **Break-glass** is a controlled emergency access path when standard mechanisms cannot address a real crisis.

### 12.1. Temporary access request sample

```yaml
request_id: access-example-024
principal: support-agent-ref
resource_scope:
  tenant: tenant-a
  ticket: ticket-456
  customer_reference: customer-987
operations:
  - READ_SUPPORT_SUMMARY
allowed_fields:
  - order_status
  - delivery_window
purpose: resolve_assigned_ticket
justification: ticket_is_open_and_assigned
requested_until: "2026-12-01T06:00:00Z"
approval_state: PENDING
approved_by: null
evidence_reference: null
```

This is an **illustrative unapproved form**, not an active entitlement. In real environments:

- Expiration must be **enforced at runtime**, not merely recorded in YAML.
- Scope must not auto-expand if the ticket is reassigned.
- Require strong authentication and authorized approval where needed.
- Access must be revoked when the task finishes, even before `requested_until`.
- Define post-expiry handling and downstream systems (caches, sessions, tokens) still holding grants.

### 12.2. Break-glass is not "permanent superpower"

An emergency procedure typically requires:

1. Narrow eligibility criteria, such as resolving incidents affecting safety or essential services.
2. Strong identity, justification, and incident reference.
3. Approval or post-event review commensurate with the emergency.
4. Access limited to minimal system, data type, task, and duration.
5. Protected/audited activity with alerts to accountable owners.
6. Automatic expiration and revocation.
7. Independent post-use review to detect misuse.
8. Checking applicable legal obligations; **internal break-glass creates no blanket legal exemption**.

A manager may approve temporary access under governance, yet cannot waive mandatory data processing conditions via an `override=true` button.

## 13. Separation of duties: preventing self-grant and self-use

**Separation of Duties (SoD)** separates conflicting operations to prevent misuse or concealment.

Examples:

- Export requesters do not self-approve sensitive exports outside authorized scope.
- IAM policy authors do not self-certify all their own permissions as necessary.
- Backup grantors do not arbitrarily decrypt and read backup contents.
- DSAR handlers do not self-mark `COMPLETED` without evidence from systems/recipients.
- DPO or statutory oversight roles must be positioned to preserve independence and avoid conflicts of interest where applicable.

**SoD does not mean every request needs multiple signatures.** Apply by risk, impact scope, authority, and practical obligations; overly rigid workflows encourage unmonitored workarounds.

## 14. Defense-in-depth architecture: multiple enforcement gates

```mermaid
flowchart TD
    CLIENT[Browser / Mobile / Service] --> AUTHN[Identity Authentication]
    AUTHN --> EDGE[API Gateway: coarse scope/rate limit]
    EDGE --> PEP[Service: policy enforcement]
    PEP --> PDP[Policy Decision: actor + purpose + resource + fields]
    PDP -->|Permit scoped| DATA[Query/Repository with tenant and owner filter]
    PDP -->|Deny or review| BLOCK[No data returned, no operation run]
    DATA --> RLS[(PostgreSQL RLS by tenant where appropriate)]
    RLS --> DTO[DTO/Projection: field allowlist]
    DTO --> RESPONSE[User / Approved Recipient]
    PEP --> AUDIT[Minimal Access Decision Audit]
    CATALOG[Purpose Registry + Data Catalog] -.-> PDP
    IAM[Role/Group/Assignment Registry] -.-> PDP
    CHOICE[Choice/Consent when needed] -.-> PDP
    RIGHTS[Retention/DSAR/Policy Changes] -.-> PEP
    AUDIT --> REVIEW[Owner Review + Security + Privacy]
```

Layers mitigate single-point failures, yet are **effective only if policies remain consistent**. If a service checks tenant while an analytics job connects directly using an account with `BYPASSRLS`, data can still leak.

### 14.1. Policy Enforcement Point and Decision Point

- **PDP (Policy Decision Point):** returns `PERMIT`, `DENY`, or `REVIEW_REQUIRED` plus contextual constraints.
- **PEP (Policy Enforcement Point):** enforces the decision and filters data at the exact point of access.
- **Policy registry:** stores rules with owners, versions, statuses, and validity periods.

A `PERMIT` applies **within the evaluated scope**, never serving as a token to read all fields of other resources. A `DRAFT`, expired, or unreviewed policy must not authorize a new data flow.

## 15. Java 17 / Spring Security: preventing cross-learner reads

The code snippets below are **illustrative architectural patterns**, not a complete project. Interfaces, entities, authentication, and exceptions must be defined in the real application.

### 15.1. DTOs never carry full entities

```java
import java.util.UUID;

public record MyLearningProgressResponse(
    UUID lessonId,
    String lessonTitle,
    String completionStatus
) {}
```

The DTO omits email, location, private notes, or internal risk flags when the purpose is solely viewing learning status. **Object authorization is still required**: a three-field DTO belonging to another person is still a personal data leak.

### 15.2. Authorizing from verified principal

```java
import java.util.UUID;

public record AuthenticatedLearner(
    UUID learnerId,
    UUID tenantId
) {}
```

`AuthenticatedLearner` is derived from a **trusted authentication layer**, never constructed directly from client-supplied `learnerId` or `tenantId`.

### 15.3. Repository scopes right at query time

```java
import java.util.Optional;
import java.util.UUID;

public interface LearningProgressRepository {
    Optional<LearningProgressProjection>
        findForLearnerAndTenantAndLesson(
            UUID learnerId,
            UUID tenantId,
            UUID lessonId
        );
}

public interface LearningProgressProjection {
    UUID lessonId();
    String lessonTitle();
    String completionStatus();
}
```

This example uses a **custom repository interface**, not assuming Spring Data auto-generates methods with these exact names and return types. In real builds, implement queries/query adapters filtering by `learner_id`, `tenant_id`, `lesson_id` with exact projections.

### 15.4. Service enforces exact scope

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class LearningProgressService {
    private final LearningProgressRepository repository;

    public LearningProgressService(
            LearningProgressRepository repository) {
        this.repository = repository;
    }

    public MyLearningProgressResponse readOwn(
            AuthenticatedLearner learner,
            UUID lessonId) {

        var row = repository
            .findForLearnerAndTenantAndLesson(
                learner.learnerId(),
                learner.tenantId(),
                lessonId)
            .orElseThrow(ResourceNotFoundException::new);

        return new MyLearningProgressResponse(
            row.lessonId(),
            row.lessonTitle(),
            row.completionStatus());
    }
}
```

The service takes no `learnerId` from the URL, instead reading it from the verified identity. This fits a **"view my progress"** endpoint; do not reuse the same service method for teachers if teachers require class assignments and different fields.

### 15.5. Controller enforces AuthN without skipping AuthZ

```java
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/learning-progress")
public class MyLearningProgressController {
    private final LearningProgressService service;

    public MyLearningProgressController(
            LearningProgressService service) {
        this.service = service;
    }

    @GetMapping("/{lessonId}")
    public MyLearningProgressResponse get(
            @PathVariable UUID lessonId,
            @CurrentLearner AuthenticatedLearner learner) {
        return service.readOwn(learner, lessonId);
    }
}
```

`@CurrentLearner` and `ResourceNotFoundException` are illustrative application-defined components. Spring Security must be configured to **protect the endpoint**, resolve identity securely, and return appropriate 401/403/404 responses. Controllers must never construct `AuthenticatedLearner` from query parameters.

### 15.6. Separating teacher role from class relationship

Suppose a teacher wants to view progress of a learner in their class. The following check is **insufficient**:

```java
// Insufficient: TEACHER could view any learner in the system.
@PreAuthorize("hasRole('TEACHER')")
public ProgressDto getStudentProgress(UUID studentId) {
    return service.findStudentProgress(studentId);
}
```

Verify the active relationship between principal, class, and learner:

```java
@PreAuthorize(
  "hasRole('TEACHER') and " +
  "@classAccess.canViewLearner(authentication, #studentId)"
)
public TeacherProgressResponse getStudentProgress(UUID studentId) {
    return service.readProgressForAuthorizedTeacher(studentId);
}
```

`classAccess` is an application-defined bean; it must verify **tenant, assigned class, resource, timing, and scope** from trusted sources. Even when the expression returns true, data queries must still constrain records/fields in case other code paths call broad repository methods.

## 16. Spring Security: defense layers must not be conflated

A Spring architecture typically requires:

- **Authentication filter/Resource Server:** verifies token, issuer, audience, expiration, and principal.
- **Endpoint security:** blocks unauthenticated callers and out-of-role operations.
- **Method security:** checks business/resource permissions; ensure corresponding configuration is enabled.
- **Service authorization:** checks conditions inexpressible by role name alone.
- **Repository scoping:** enforces tenant and resource-owner filtering in queries.
- **Output shaping:** DTOs/projections tailored by purpose, field, and consumer.
- **Audit:** records useful access events without duplicating full PII.

### 16.1. Why `@PreAuthorize` alone is not enough

- Other paths may invoke the service from batch/worker jobs bypassing the controller.
- Method security can be bypassed by self-invocation within the same object or misconfigured proxies.
- Repositories may be invoked elsewhere with unscoped queries.
- JSON serializers may leak unintended fields even on authorized records.
- A service account may hold excessive database privileges.
- Permissions can change between check and use (**TOCTOU**) in sensitive flows.

The answer is not a magic annotation, but **defense-in-depth**, scoped queries, transactions, cache invalidation, and cross-path testing.

## 17. PostgreSQL Row-Level Security (RLS) for multi-tenant data

**RLS** lets the database enforce policies on accessible rows. It provides an additional risk-reduction layer in multi-tenant apps, yet **does not replace** object-level authorization and field-level controls in services.

### 17.1. Sample schema

```sql
CREATE TABLE learner_progress (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    lesson_id UUID NOT NULL,
    completion_status TEXT NOT NULL
);
```

### 17.2. Enable and force RLS for table owners where appropriate

```sql
ALTER TABLE learner_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE learner_progress FORCE ROW LEVEL SECURITY;
```

`FORCE ROW LEVEL SECURITY` subjects the table owner to policies as well, under applicable conditions. However, **superusers and roles with `BYPASSRLS`** still bypass RLS; restrict database privileges and separate runtime/migration/DBA roles.

### 17.3. Tenant policy from backend-set context

```sql
CREATE POLICY tenant_read_scope
ON learner_progress
FOR SELECT
USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
);
```

If `app.tenant_id` is unset, comparison with `NULL` never evaluates to true and zero rows are returned, provided no other permissive policy or bypass role applies.

**Critical warning:** `app.tenant_id` is a **session/transaction setting**, not a PostgreSQL identity authentication mechanism. A connection can set the variable arbitrarily; if an attacker executes SQL or has unchecked context-setting access, they can spoof tenants. **Never use this RLS example as the sole trust boundary.** Ensure the app derives tenant from verified identity, prevents SQL injection, restricts DB roles, and separates trust boundaries.

### 17.4. Transaction-local context with connection pools

```sql
BEGIN;
SELECT set_config(
  'app.tenant_id',
  '11111111-1111-4111-8111-111111111111',
  true
);
SELECT id, lesson_id, completion_status
FROM learner_progress;
COMMIT;
```

The third argument `true` in `set_config` scopes the value to the current transaction. In production, the tenant ID must come from **server-side authenticated context**, never copied from client input. Ensure every query runs inside a transaction with context properly set, avoiding cross-request leakage in connection pools or async execution.

### 17.5. RLS does not control fields or purposes

Someone passing tenant RLS is still **not entitled to read every row in the tenant** or sensitive fields. Add:

- Resource ownership/assignment checks.
- Role- and purpose-based permissions.
- Field-level views/projections.
- Operation/bulk export limits.
- Appropriate `INSERT/UPDATE/DELETE` policies.
- Audits of bypass roles and backup/export connections.

A `SELECT *` query on tenant A can still violate least privilege if the caller only needs one record and three fields.

## 18. SQL privileges, views, and export restrictions

Database roles should not share identical privileges across services.

Example reporting view:

```sql
CREATE VIEW course_completion_summary AS
SELECT tenant_id,
       course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completion_count
FROM lesson_completion
WHERE completed_at IS NOT NULL
GROUP BY tenant_id, course_id,
         DATE_TRUNC('week', completed_at);
```

**Note on PostgreSQL views/RLS:** standard views may execute with the view owner's privileges and interact specifically with RLS; do not assume they automatically preserve the caller's permissions. On PostgreSQL versions supporting `security_invoker`, appropriate views or dedicated controls can be configured; verify database version and owner privileges rather than adding `WHERE tenant_id` and assuming safety.

Reports should omit `learner_id` and email if only completion counts are needed. Still, very small groups carry re-identification risk when shared; evaluate statistics and recipients.

### 18.1. Schema privileges differ from data privileges

- `CREATE/ALTER/DROP` are not default app runtime privileges.
- Runtimes reading aggregates do not need `SELECT` on every PII table.
- Retention deletion workers do not need `CREATE ROLE`.
- Admins running migrations should not automatically run business reports containing personal data.
- Backup jobs do not automatically gain plaintext export permissions for analysts.

Separating database roles and credentials per service limits the impact if a single component is compromised.

## 19. When users exercise rights: what role does least privilege play?

Data subject requests (DSAR/DSR) may require **locating and processing data across multiple systems**, yet this does not turn request handlers into "admins of all data".

### 19.1. Scoped workflow

```mermaid
sequenceDiagram
    participant Subject as Data Subject
    participant Intake as Privacy/DSAR Intake
    participant Owner as Data Owner
    participant Gate as Authorization Service
    participant Store as Data Custodian
    participant Vendor as Recipient
    Subject->>Intake: Request access/correction/deletion under applicable rights
    Intake->>Intake: Proportionate identity verification, classify request
    Intake->>Owner: Identify datasets, purposes, exceptions
    Owner-->>Intake: Approved catalog and scope
    Intake->>Gate: Grant task scope for verified record
    Gate-->>Store: Action restricted by subject and dataset
    Store-->>Intake: Results and internal processing evidence
    Store->>Vendor: Scoped request per applicable obligations
    Vendor-->>Intake: Confirmation or incomplete parts
    Intake-->>Subject: Accurate status and scoped response
```

**Pitfalls to avoid:**

- Granting permanent `ROLE_SUPERADMIN` to the entire DSAR team.
- Allowing users to enter someone else's email and download data without proper authority verification.
- Returning third-party personal data inside an export package.
- Marking `COMPLETED` immediately upon enqueuing a vendor job.
- Neglecting copies in archives, search, queues, and backups.
- Retaining DSAR verification documents longer than necessary without a distinct purpose and retention rule.

### 19.2. Rights do not override retention obligations—and vice versa

Data may have to be retained within a verified legal obligation, yet **access permissions for marketing or analytics may need to stop**. Least privilege enables restricting **use and access** even when deleting a set of records is not yet permitted.

## 20. Access tied to purpose, not merely technical validity

Least privilege governs **permission scope**, while purpose limitation evaluates the **reason for data use**. A strong policy combines:

```text
Permit(action, data) only when:
  principal is authenticated
  AND task/purpose is approved and active
  AND principal has rights to the specific resource
  AND fields are within the approved minimal scope
  AND tenant/relationship matches
  AND point-in-time processing conditions are satisfied
  AND recipient/operation/expiry match
```

This is a **logical model**, not a legal formula applicable to every activity. Some conditions live in governance workflows rather than per-request checks; when conditions change, runtime enforcement must update.

### 20.1. Do not use consent to replace all authorization

If a learner consents to receive newsletters, that does not grant Marketing permission to view their medical records. Consent may be **one condition** for one purpose; it does not replace necessity, role, resource, and field restrictions.

Conversely, an activity with an independent lawful basis should not halt solely because a user declines marketing. Access controls must be **separated by purpose**.

## 21. Access auditing: proving accountability without creating a new data store

Audits can record:

| Field | Example | Note |
| --- | --- | --- |
| `actor_ref` | Managed user/service ID | May itself constitute personal data |
| `purpose_id` | `resolve_assigned_ticket` | Never let clients pick preferred purpose |
| `operation` | `READ_SUMMARY`, `EXPORT` | Distinguish single record from bulk |
| `resource_scope_ref` | Resource group or ticket ref | Do not copy full ticket contents |
| `policy_version` | Active policy version | Must match runtime |
| `decision` | `PERMIT`, `DENY`, `REVIEW_REQUIRED` | Do not conflate deny with mere login error |
| `reason_code` | `OUT_OF_SCOPE` | Avoid leaking secrets into general logs |
| `timestamp` | Check timestamp | Requires clock sync and retention |
| `correlation_ref` | Controlled trace ID | Never use token/session secrets |

**Never log full requests, responses, passwords, tokens, or sensitive data** solely for "audit evidence".

### 21.1. Illustrative SQL schema

```sql
CREATE TABLE privacy_access_decision (
    event_id UUID PRIMARY KEY,
    actor_reference TEXT NOT NULL,
    purpose_id TEXT,
    operation_name TEXT NOT NULL,
    resource_scope_reference TEXT,
    policy_version TEXT,
    decision TEXT NOT NULL CHECK (
        decision IN ('PERMIT', 'DENY', 'REVIEW_REQUIRED')
    ),
    reason_code TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

This schema is only a starting point. Production requires audit access control, tamper resistance, integrity protection, retention, tenant/namespace isolation, alerting, controlled querying, and policies governing who can read logs.

### 21.2. Auditing is not unlimited employee surveillance

Logging employee access may be needed to detect misuse and incidents, yet it also reflects personal behavior. Define purpose, processing conditions, viewer scope, retention, and secondary-use controls. Do not automatically repurpose security audit logs for productivity scoring or employee profiling.

## 22. Access review and revocation (access recertification)

An access table accurate on day one becomes wrong months later as employees change teams, projects stop, or users revoke sharing.

### 22.1. Triggers to watch

- Employee onboarding, team transfer, or departure.
- Ticket/order/class owner change.
- Role or guardianship relationship changes where applicable.
- Vendor contract termination, subprocessor change, or region change.
- Service repurposed, split into microservices, or losing its owner.
- Purpose, privacy notice, legal conditions, or retention changes.
- Adding sensitive fields, bulk exports, public profiles, or AI integrations.
- Discovering IDOR/BOLA, leaked secrets, credential misuse, or policy violations.
- Data deleted/restricted or subject choices updated.

### 22.2. Reviews must be need-based, not just account checklists

An owner should ask:

1. Does the principal still exist and actively perform this task?
2. Does current scope exceed necessary record/tenant counts?
3. Are sensitive operations like `EXPORT` or `IMPERSONATE` held unnecessarily?
4. Have new fields/data categories made old permissions overbroad?
5. Where do permissions come from: direct, groups, inheritance, tokens, secrets, or vendors?
6. Have durations or purposes changed?
7. Have permissions been revoked **in runtime and tokens/sessions**, not just on spreadsheets?
8. Where are review evidence, owners, and remediation deadlines?

Do not rely solely on a fixed calendar cycle while ignoring event-driven triggers. Privileged access or sensitive data typically warrants deeper review by risk and applicable requirements.

## 23. Integrating least privilege with Privacy by Default

Privacy by Default means that out of the box, systems should **restrict processed and accessible data to what is necessary**.

Verifiable defaults include:

- New accounts do not auto-publish learning profiles.
- New employees do not start with customer-list download permissions.
- New services are not granted `SELECT *` on all production tables.
- New vendors receive no data before corresponding reviews pass.
- New dashboards default to **aggregates**, hiding identifying data.
- Instructors see only assigned classes, not the entire school.
- If a user does not enable optional features, choice-dependent activities do not run.
- Temporary permissions auto-expire rather than waiting for manual memory.

**Defaults do not mean no path to access.** Given valid purpose and conditions, authorized staff can request access through a fast, clear, time-bound workflow.

## 24. Privacy risks and PIA/DPIA for broad permissions

A change that "just grants extra permissions" can introduce greater privacy risk than a schema change. Examples:

- Letting Support view all records containing sensitive info.
- Enabling bulk export endpoints for hundreds of staff.
- Adding an AI vendor onto minor learners' data.
- Permitting cross-tenant access for "shared support".
- Adding user session impersonation.
- Opening access to re-identifiable analytics tables.
- Using security logs for behavioral analytics or staff evaluation.

### 24.1. Assessment questions

- **Who** is impacted if the permission is misused or misconfigured?
- **Which data categories** could be exposed, including inferred and linked data?
- How many **records, tenants, individuals, and time ranges** does the permission cover?
- Are vulnerable groups, children, or sensitive data involved?
- Could impacts include surveillance, stigma, safety loss, financial harm, or loss of autonomy?
- Are there **lower-privilege alternatives**, DTOs/aggregates, or task-bound approvals?
- Which controls are implemented and **backed by test evidence**?
- Do statutory/PIA/DPIA duties or specialized reviews apply?
- If mis-granted, how are permissions detected, revoked, and mitigated?
- Once the purpose ends, which permissions and copies must cease?

**PIA/DPIA** triggers depend on statutory conditions under the applicable framework, not arbitrarily exceeding an internal risk score. IAM approval of a permission also does not legitimize an unassessed processing purpose.

## 25. Spring Security/JUnit exercise: verifying scope via tests

The unit tests below illustrate verifying **principal binding and repository scope**, not full system testing.

### 25.1. Unit test for scoped learner service

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class LearningProgressServiceTest {
    @Test
    void readsOnlyWithinAuthenticatedLearnerAndTenant() {
        var repository = mock(LearningProgressRepository.class);
        var service = new LearningProgressService(repository);

        UUID learnerId = UUID.randomUUID();
        UUID tenantId = UUID.randomUUID();
        UUID lessonId = UUID.randomUUID();

        LearningProgressProjection row =
            mock(LearningProgressProjection.class);
        when(row.lessonId()).thenReturn(lessonId);
        when(row.lessonTitle()).thenReturn("Security Basics");
        when(row.completionStatus()).thenReturn("DONE");

        when(repository.findForLearnerAndTenantAndLesson(
                learnerId, tenantId, lessonId))
            .thenReturn(Optional.of(row));

        var result = service.readOwn(
            new AuthenticatedLearner(learnerId, tenantId),
            lessonId);

        assertEquals(lessonId, result.lessonId());
        verify(repository).findForLearnerAndTenantAndLesson(
            learnerId, tenantId, lessonId);
        verifyNoMoreInteractions(repository);
    }

    @Test
    void missingAuthorizedRowDoesNotReturnAnotherLearner() {
        var repository = mock(LearningProgressRepository.class);
        var service = new LearningProgressService(repository);

        UUID learnerId = UUID.randomUUID();
        UUID tenantId = UUID.randomUUID();
        UUID lessonId = UUID.randomUUID();

        when(repository.findForLearnerAndTenantAndLesson(
                learnerId, tenantId, lessonId))
            .thenReturn(Optional.empty());

        assertThrows(ResourceNotFoundException.class,
            () -> service.readOwn(
                new AuthenticatedLearner(learnerId, tenantId),
                lessonId));
    }
}
```

**Unit test limitation:** mocking the repository does not prove the real SQL query includes `WHERE tenant_id` and `WHERE learner_id`. Integration tests against a database with synthetic users/tenants across API/worker paths are required.

### 25.2. Essential negative test table

| Test | Expectation |
| --- | --- |
| Unauthenticated call to private API | No info returned; handled with 401 per contract |
| User A changes progress ID to B's | B's content not returned |
| Tenant A admin calls tenant B resource | Denied despite Admin role |
| Teacher not assigned to class | Cannot view that class's data |
| Support without open ticket | Cannot view profile out of curiosity |
| Support with ticket requests `healthNote` | Out-of-scope field not disclosed |
| Analyst calls `/export-all` | Requires dedicated operation permission; blocked if missing |
| Attempt to modify `role`, `tenantId`, `privacyFlag` in JSON | Mass assignment prevented |
| Service account uses expired token | Rejected |
| Worker runs tenant A task for tenant B | No data leakage via context/cache |
| RLS connection without tenant context set | Returns no rows per policy |
| DB role `BYPASSRLS` assigned to app | Flagged by configuration review |
| JIT permission expired | Cannot access using old token/session |
| Agent removed from ticket | Cannot continue viewing via cache |
| SDK sends unapproved data | Flow blocked per conditions and caught via network tests |
| Vendor contract ended | Permissions/tokens/API paths revoked |
| DSAR export | Only right subject's data and permission scope |
| Backup restore | Does not re-enable previously revoked permissions |

### 25.3. Exact-field response testing

If an API contract publishes a DTO with only `lessonId`, `lessonTitle`, `completionStatus`, verify JSON contains **no** `email`, `deviceId`, `internalNote`, or `riskScore`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class MyLearningProgressResponseTest {
    @Test
    void responseHasOnlyApprovedFields() throws Exception {
        var response = new MyLearningProgressResponse(
            UUID.randomUUID(), "Lesson A", "DONE");

        var mapper = new ObjectMapper();
        var root = mapper.readTree(
            mapper.writeValueAsString(response));

        Set<String> fields = new HashSet<>();
        root.fieldNames().forEachRemaining(fields::add);

        assertEquals(Set.of(
            "lessonId", "lessonTitle", "completionStatus"), fields);
    }
}
```

DTO tests **do not prove permission to view a record**. Combine them with IDOR/BOLA tests, role/resource checks, row filters, and purpose checks where required.

## 26. Common mistakes and remediations

| Mistake | Why risky | Remediation |
| --- | --- | --- |
| "Logged in means can view any ID" | IDOR/BOLA | Object authorization in service/query |
| "ROLE_ADMIN means admin of every tenant" | Cross-organization data leak | Tenant binding + scoped query + DB controls |
| `SELECT *` permissions for all services | Large exposure surface | Database roles, views, projections, and purposes |
| Returning raw entities in responses | Overfetching and auto-leaking new fields | DTO allowlists + exact-field tests |
| Binding raw entities on update | Mass assignment, tampering roles/flags | Input DTOs, operation and field checks |
| Hiding UI buttons only | Backend remains callable | Server-side enforcement |
| Using unpredictable UUIDs as AuthZ | Anyone knowing ID can access | Check subject/resource relationship |
| `SUPPORT` role views all profiles | Snooping out of curiosity | Ticket assignment, scope, expiry |
| Service tokens with wildcard scope | Token leak leads to mass exposure | Dedicated service identities, short-lived tokens |
| Trusting client-sent `X-Tenant-Id` | Caller picks another tenant | Tenant from verified identity/membership |
| RLS using untrusted session variables | Tenant spoofing or pool bleed | Trusted context, `SET LOCAL`/transaction, DB roles |
| App connects as superuser/`BYPASSRLS` | RLS rendered ineffective | Dedicated least-privilege runtime role |
| Granting export alongside read | Bulk disclosure risk | Separate export permission, scope/approval |
| JIT permissions never expire | Temporary access becomes permanent | Runtime TTL, revocation, and review |
| Break-glass lacks review | Emergency privilege abuse | Auditing, alerts, post-review |
| Marking "revoked" only in registry | Tokens and caches stay valid | Runtime and session checks |
| Treating marketing consent as AuthZ | Grants unneeded internal access | Separate purpose, role, resource, and choice |
| Backup admins read all plaintext | Widens data access surface | Duty separation and encryption controls |
| Audits store full record contents | Creates secondary PII store | Minimal metadata and retention |
| Expecting DPO/Privacy Owner to do everything | Missing execution ownership | RACI across Data/Engineering/Security/Privacy |
| Treating RLS as sufficient | Doesn't limit fields, purposes, or vendors | Defense-in-depth |
| Leaving an `APPROVED` control static forever | Scope/law/recipients change | Versioning, review triggers, recertification |
| Granting access "because AI needs it" | Undefined purpose, excess PII | AI/data use review, aggregation, minimization |

## 27. Governance workflow for an access request

```mermaid
flowchart TD
    REQUEST[Actor requests access] --> WHY[Define specific task and purpose]
    WHY --> SCOPE[Specify resource, tenant, fields, operations, duration]
    SCOPE --> OWNER[Data Owner checks necessity and minimization]
    OWNER --> PRIV[Privacy/Legal/Security review by risk and conditions]
    PRIV --> OK{Conditions met and authorized?}
    OK -->|No| DENY[Deny or request redesign]
    OK -->|Yes| GRANT[Grant exact scope, expiry, and evidence]
    GRANT --> TEST[Verify runtime and object-level permissions]
    TEST --> MONITOR[Audit and detect anomalies]
    MONITOR --> CHANGE{Task/purpose/relationship still valid?}
    CHANGE -->|No| REVOKE[Revoke, invalidate tokens/caches as needed]
    CHANGE -->|Yes| REVIEW[Periodic and event-driven review]
    REVIEW --> CHANGE
```

### 27.1. RACI for access lifecycle

| Task | Data/Business Owner | Privacy Owner | IAM/Security | Engineering/Custodian | Legal/DPO as applicable |
| --- | --- | --- | --- | --- | --- |
| Define tasks and needed fields | **A/R** | C | C | C | C if needed |
| Review privacy purpose/basis | R actual description | **A/R** review workflow | C | C | C expertise |
| Design role/resource/field policy | C | C | **A** security baseline | **R** implementation | I |
| Provision user access | C approve need | I/C | **A/R** IAM workflow | R when needed | I |
| Enforce tenant/object/DTO checks | C | C | R | **A/R** | I |
| Temporary access and break-glass | R task | C privacy impact | **A/R** policy/monitoring | R implementation | C if special conditions |
| Periodic access review | **A/R** continuing need | C | R inventory | R evidence | I |
| Revoke on role/vendor exit | R confirm scope | C | **A/R** IAM | R tokens/DB/endpoints | I |
| Misuse access incident | R identify data | R privacy impact | **A/R** technical | R remediation | C obligations |
| DSAR third-party data restriction | R sources and datasets | **A/R** rights coordination | C | R scoped export | C when exceptions exist |

This is an **illustrative RACI**, to be adapted per reality, approval levels, and applicable law. **Do not treat Data Owners as "legal owners" of personal data**, or expect Privacy Owners/DPOs to shoulder all organizational obligations alone.

## 28. Case study exercises

### Exercise 1 — Swapping IDs to read another's profile

**Context:** `GET /api/learners/{id}/progress` checks only `authenticated()`. Learner A replaces the ID with learner B's and receives JSON.

**Task:** Identify the flaw, write object/tenant check rules, propose a DTO, and write at least four tests.

*Hint:* Do not trust URLs, do not rely on UUIDs, use trusted principal and scoped queries.

### Exercise 2 — Support wants to export all profiles

**Context:** A Support agent is assigned 10 customer tickets yet wants to export data for 100,000 customers "to see if there's a system bug".

**Task:** Distinguish single-ticket read from bulk export, identify lower-data alternatives, specify approval tiers and auditing.

*Hint:* Aggregate stats or incident-cohort queries, separate export operation, and time limits.

### Exercise 3 — Tenant A admin accesses Tenant B

**Context:** A Tenant A admin knows an account ID in Tenant B. Endpoint `/admin/users/{id}` checks only `ROLE_ADMIN`.

**Task:** Propose RBAC + ABAC/tenant binding, queries, and cross-tenant tests.

*Hint:* Admin role must bind to tenant scope; client-sent tenant headers are insufficient.

### Exercise 4 — Ticket email vendor receives overbroad data

**Context:** `TicketEmailVendor` receives the entire `CustomerEntity` including email, phone number, payment history, and support notes.

**Task:** Write a data contract, allowlist DTO, responsibility mapping, and exact-field test.

*Hint:* Vendor receives only email and truly needed ticket data; do not auto-add fields when entities change.

### Exercise 5 — JIT access turns permanent

**Context:** An engineer was granted sensitive log access for two hours to debug an issue. Six months later, the access still works.

**Task:** Design TTL, approval, revocation, audit, and token/cache verification.

*Hint:* An `expiresAt` database column is insufficient if runtime does not enforce it.

### Exercise 6 — RLS insufficient for protection

**Context:** An app enables per-tenant RLS via `app.tenant_id`, yet the service connects using a role with `BYPASSRLS` and lets clients pass tenant ID in a header.

**Task:** Identify every flaw and design a new trust boundary.

*Hint:* Dedicated DB runtime role, trusted identity, transaction-local context, connection pool bleed tests, object/field checks.

### Exercise 7 — Instructor switches classes

**Context:** A teacher moves to another class yet still views results of the old class via cache and legacy API routes.

**Task:** Specify ReBAC, revocation triggers, relationship synchronization, and testing.

*Hint:* Class relationships must be currently valid and checked at access time, not only at role assignment.

### Exercise 8 — Analyst receives excessive permissions

**Context:** An analyst needs only weekly lesson completion counts yet has `SELECT` on all personal data in the warehouse.

**Task:** Propose aggregate views/projections, DB roles, export limits, and small-group re-identification assessments.

*Hint:* `SELECT *` followed by frontend filtering is not data minimization.

### Exercise 9 — Privacy request spans multiple systems

**Context:** A data subject requests a data copy; records live in the DB, Support, analytics, logs, and a vendor. DSAR staff share a single generic account.

**Task:** Design task-scoped access, subject verification, owner coordination, third-party protection, audit, and post-processing revocation.

*Hint:* Do not use long-lived `SUPERADMIN`; track status across each system and recipient.

### Exercise 10 — Permissions for an AI model

**Context:** An AI team wants a service account with `SELECT` on all production tables to send data to an external model "for behavioral analysis".

**Task:** Analyze purpose, processing conditions, permissions, field minimization, vendor, retention, and PIA/DPIA screening.

*Hint:* Separate training/inference purposes, use synthetic/aggregated data where sufficient, dedicated service account, no wildcards.

## 29. Checklist for designing least privilege for personal data

- [ ] Defined **specific purpose and task** for each access type.
- [ ] Actors use trusted identities; never rely on client-declared role/tenant/subject.
- [ ] Permissions evaluate **role, resource, relationship, tenant, operation, field, and context**.
- [ ] Single-record read permissions are separated from bulk search and export.
- [ ] Every endpoint enforces object-level authorization; never rely on unpredictable UUIDs.
- [ ] List, detail, count, update, export, and background job APIs are all scoped.
- [ ] Services query by principal/tenant/actual resource, avoiding unconditional `findAll()`.
- [ ] Responses/DTOs contain only fields needed per purpose, never freely serializing JPA entities.
- [ ] Request DTOs block mass assignment of roles, tenants, flags, or internal fields.
- [ ] Instructors, Support, and admins see only data for assigned classes/tickets/tenants.
- [ ] Sensitive fields carry dedicated policies where appropriate.
- [ ] Service accounts are separate with narrow operation and table/topic scopes, never shared root.
- [ ] Secrets/tokens carry appropriate audience, expiry/rotation, and protection.
- [ ] Runtime database roles lack `SUPERUSER`, `BYPASSRLS`, or schema admin unless needed.
- [ ] Where RLS is used, verified **trust boundaries, bypass roles, transaction pooling, and all operation policies**.
- [ ] Temporary/JIT permissions have expiration, auto-revocation, and audit; break-glass has post-review.
- [ ] Vendors/SDKs receive only reviewed fields, records, purposes, and durations.
- [ ] Access limits extend to logs/APM, caches, queues, analytics, archives, and backups.
- [ ] Required consent/choice is not replaced by roles or AuthN; independent purposes are separated.
- [ ] When permissions/relationships change, tokens/sessions/caches/workers are reviewed and revoked accordingly.
- [ ] DSAR uses task-scoped permissions, subject verification, and protects third parties.
- [ ] Retention and legal holds do not become unlimited data-usage licenses.
- [ ] Test evidence exists for IDOR/BOLA, tenant isolation, field allowlists, mass assignment, and exports.
- [ ] Tested permissions for service accounts, background jobs, SDKs, and vendor integrations.
- [ ] Audits log minimal metadata with proper access control/retention, never storing full payloads.
- [ ] Access is reviewed on onboarding/transfer/departure, vendor changes, or purpose completion.
- [ ] Owners exist for granting, approving, enforcing, testing, monitoring, and revoking access.
- [ ] Processes exist to detect/respond to improper access and assess privacy impact on individuals.
- [ ] PIA/DPIA or specialized review performed where law/risk requires.
- [ ] An `APPROVED` label or internal signature never overrides mandatory legal conditions.

## 30. Summary

1. **Least privilege restricts who can access what, perform which actions, on which data, for which task, and for how long.** For personal data, processing purpose and impact on subjects must also be evaluated.
2. **Authentication differs from authorization; authorization differs from lawful basis and consent.** Never substitute one layer for another.
3. **Roles are only a starting point.** Combine RBAC with ABAC/ReBAC, tenant, object, field, operation, purpose, and time scopes where appropriate.
4. **Queries must restrict records; DTOs must restrict fields.** Read-authorized APIs must never return full entities by default.
5. **JIT, service accounts, and vendors also need least privilege:** separate identities, access limits, field allowlists, revocation, and evidence.
6. **PostgreSQL RLS is an extra layer**, not a replacement for trust boundaries, object-level checks, or legal/privacy rules.
7. **Permissions have a lifecycle:** grant when needed, review on events, revoke when tasks end, and verify across tokens/caches/jobs.
8. **Enforcement evidence matters more than an "authorized" label:** tests across cross-tenant, DTOs, exports, SDKs, backups, and vendors prove whether permissions are truly minimal.

> **Closing question:** "If this account is compromised or an employee uses valid technical permissions outside their task, **which personal data, of how many people, for how long, and for what purpose** can they view, export, alter, or share—and which tested control layers limit that scope?"
