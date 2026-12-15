# Department attribute — department attribute in IAM

An application lets employees view internal documents of their own department using the condition `user.department == document.department`. This short condition hides many questions: who confirms the department, do the two values share the same identifier system, which department does a dual-hatted person belong to, and when do old permissions end when an employee transfers departments?

A **department attribute** is an attribute describing the department with which an identity has an organizational relationship. In simple systems, the attribute may be a string such as `Finance`. In IAM, when the attribute participates in granting access, the system must manage its meaning, data source, organizational scope, and validity period of that relationship.

This lesson treats department as an input to identity and access management. From this input, a system can build ABAC policies, assign baseline organization-scoped permissions, and adjust permissions across personnel lifecycles. The department attribute does not by itself create business permissions or administrative privileges.

## 1. Objectives and scope

After this lesson, you can:

- Distinguish department from job title, access role, group, manager, and cost center.
- Design stable department identifiers with clear tenant or organizational scope.
- Identify authoritative sources and who may modify attributes used for authorization.
- Explain how department info is exchanged via SCIM and custom claims.
- Combine department with action permissions, identity status, and resource attributes.
- Analyze department transfers, secondary assignments, reorganizations, and unsynchronized data.

Examples assume the reader knows the difference between authentication and authorization. `tenant-a`, `dep-finance`, `user-an`, and the timestamps in this lesson are illustrative data and do not represent real accounts or organizations.

## 2. What does department describe?

### 2.1. An organizational relationship, not just a profile label

Suppose An's profile displays:

```text
Employee: An
Primary department: Finance
Job title: Analyst
Manager: Binh
Cost center: CC-120
```

Department answers which departmental unit An is placed in according to the organization's model. It does not directly answer whether An can approve expenses, view salaries, or administer accounts.

One person in Finance may only read general guidelines; another processes invoices; a few can approve expenditures within limits. Those permissions require corresponding policies or entitlements.

If a system has multiple relationship types, name them clearly: official HR department, secondary-assignment department, project-owning unit, or contractor-sponsoring unit. Do not merge everything into a single `department` string and let each application interpret it differently.

### 2.2. Distinguishing concepts often used interchangeably

| Concept | Primary meaning | Why it is not synonymous with department |
| --- | --- | --- |
| Department | Departmental unit in organizational structure | It is organizational-relationship data |
| Job title | Role title or job name | The same title can exist across multiple departments |
| Access role | Functional permission bundle | One department usually has multiple permission levels |
| Group | Collection of members | Can serve projects, notifications, or permission grants |
| Manager | Reporting relationship between identities | Management lines do not always match department boundaries |
| Cost center | Cost-accounting unit | May group or split differently from HR structure |
| Division | Enterprise unit tier | No single hierarchical relationship applies to all orgs |
| Tenant | Organizational or customer domain in the app | Multiple tenants can have the same department name |

For instance, group `invoice-approvers` may include members from both Finance and Operations. Department helps define part of the scope, while the approval group or entitlement determines ability to perform the action.

### 2.3. Intended usage determines required trust level

A department field used to look up colleagues has different requirements than one used to open a sensitive document store. Before bringing an attribute into policy, know:

1. Is the attribute for display only, or does it also decide permissions?
2. Which decisions will change when this value changes?
3. Who could gain access if the value is wrong or slow to update?
4. Does the system know whether the current value is still effective?

The fact that a field exists in a directory does not prove it is trustworthy enough for every security decision.

## 3. Department identifiers and display names

### 3.1. Avoid using names as policy keys

The following strings may refer to the same department, or they may be distinct units:

```text
Finance
FINANCE
Tài chính
Finance Operations
Finance - North
```

Simply lowercasing and trimming spaces does not resolve semantic differences. Two companies both have `Finance`; one company can also have two Finance departments across two legal entities or subsidiaries.

An internal department model might be:

```json
{
  "tenantId": "tenant-a",
  "departmentId": "dep-1042",
  "departmentCode": "FIN",
  "displayName": "Finance",
  "parentDepartmentId": "dep-corporate",
  "status": "active"
}
```

This is an illustrative application schema. `departmentId` is a stable identifier within the tenant; `displayName` serves humans; `departmentCode` may follow business rules. Do not assume codes are immutable or globally unique unless the organizational source guarantees it.

Policies should compare canonical identifiers within the corresponding scope. Renaming Finance to Corporate Finance should not automatically revoke or expand permissions while the department entity remains the same entity.

### 3.2. Tenant scope must accompany the identifier

A model-safe comparison key can be the pair:

```text
(tenantId, departmentId)
```

Do not compare `departmentId` alone if the system permits the same code across multiple tenants. Nor should tenant checks be skipped just because IDs are currently UUIDs; low collision probability of IDs does not replace organizational boundary semantics in policy.

When ingesting federated identities, which organization the issuer belongs to and which tenant it maps into must be defined beforehand. A claim `department=Finance` from a partner identity provider does not automatically equal your enterprise's `dep-1042`.

### 3.3. Mapping external data

If a source sends only names, an owned mapping rule is needed, such as:

| Source and organization | Source value | Canonical identifier |
| --- | --- | --- |
| HR-A, company A | `Finance` | `tenant-a/dep-1042` |
| HR-A, company A | `Tài chính` | `tenant-a/dep-1042` |
| HR-B, company B | `Finance` | `tenant-b/dep-7780` |

Unknown values or values mapping to multiple departments must be marked unresolved. Do not guess by fuzzy string matching when the result can grant permissions.

Compatibility alias lists must be managed during renames or reorganizations. An old alias must not be reused for a new department if doing so causes historical records to be interpreted as a different entity.

## 4. Modeling a person belonging to multiple departments

### 4.1. Primary department does not represent every work scope

One person may have a primary department for HR reporting and a secondary assignment in another unit. Picking the first value in a list or joining into a string `Finance, Risk` makes it hard for policies to determine which relationship applies to which action.

A relationship model with explicit validity intervals is clearer:

```json
{
  "subjectId": "user-an",
  "tenantId": "tenant-a",
  "primaryDepartmentId": "dep-1042",
  "assignments": [
    {
      "assignmentId": "assignment-901",
      "departmentId": "dep-1042",
      "kind": "primary-employment",
      "validFrom": "2026-01-05T02:00:00Z",
      "validUntil": null,
      "source": "hr-a"
    },
    {
      "assignmentId": "assignment-902",
      "departmentId": "dep-2088",
      "kind": "approved-secondment",
      "validFrom": "2026-11-01T02:00:00Z",
      "validUntil": "2026-12-01T02:00:00Z",
      "source": "approved-assignment-workflow"
    }
  ]
}
```

`null` in `validUntil` in this illustrative schema means no end time is scheduled yet, not that revocation can be ignored. These fields are choices of the internal model, not standard SCIM department fields.

### 4.2. Which organizational relationships are used to grant permissions?

Not every assignment may open the same class of data. A project-support stint may grant read access to project documents without granting access to the host department's HR records.

The authorization-context builder must select the relationships accepted by the specific policy. For example, an `authorizedDepartmentIds` set can be built from primary employment and approved secondments for that document type.

This set name is only meaningful when the data-construction contract is governed. Never rename a self-declared list to `authorizedDepartmentIds` and treat it as trustworthy.

### 4.3. Parent–child structure does not implicitly propagate permissions

If Risk sits under Corporate, Corporate members are not automatically allowed to read all Risk documents. The reverse is not automatically true either.

Policies may allow permissions along an organizational tree, but they must state inheritance direction, resource types, actions, and exception branches. When the org tree changes, permissions derived from the tree must also be recomputed.

Paths like `Corporate/Finance/Payroll` are convenient for display, yet using them as IDs causes moving one branch to break identifiers in bulk. Parent–child relationships should be managed separately from each unit's identifier.

## 5. Authoritative sources and attribute edit permissions

### 5.1. Authorizing writers of department data

The authoritative source may be an HR system, an approved organizational directory, or a partner-management workflow. The choice depends on identity type and enterprise model; not every account goes through the same HR source.

Separately specify:

- Who defines and creates department entities.
- Who confirms a user's relationship to a department.
- Who may edit mappings between external sources and internal IDs.
- Who may approve cross-department access exceptions.

If users can edit `department` on their own profile screen and that field determines permissions, profile editing can become a self-privilege-escalation path. Self-declared display fields should be separated from verified attributes used by policies.

### 5.2. Do not use last-writer-wins blindly

A downstream application editing a department name and syncing back up to the directory can overwrite HR information. Two connectors writing simultaneously can also create a loop, each side continuously overwriting the other.

There should be a per-field contract: which source is master, which is read-only, which fields allow time-bound overrides, and how conflicts resolve. Provisioning accounts may only edit attributes and objects within their granted scope.

A useful provenance record can store `sourceSystem`, source record ID, source version, effective time, and confirmation timestamp. Having a secured connection does not by itself prove source data reflects the latest HR change.

### 5.3. Distinguishing timestamps

| Timestamp | Question it answers |
| --- | --- |
| `effectiveAt` | When does the change take business effect? |
| `receivedAt` | When did the system receive the message? |
| `sourceConfirmedAt` | When was the data last confirmed by the authoritative source? |
| `snapshotCreatedAt` | When was the current context or replica created? |
| `validUntil` | Until when is this context or relationship accepted? |

Reading an old directory copy at a new point in time does not make the HR data inside it fresh. Never reset `sourceConfirmedAt` merely because a cache was just refreshed from an unsynchronized replica.

## 6. Department in SCIM and OpenID Connect

### 6.1. The department field in SCIM Enterprise User

SCIM defines `department` in the enterprise extension of User with schema URI:

```text
urn:ietf:params:scim:schemas:extension:enterprise:2.0:User
```

An illustrative resource:

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "id": "scim-user-901",
  "userName": "an@example.com",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "E-901",
    "organization": "Example A",
    "division": "Corporate Services",
    "department": "Finance",
    "costCenter": "CC-120"
  }
}
```

In this standard schema, `department` is a single-valued, optional string describing a department name with no uniqueness constraint. It does not natively represent multiple assignments or stable department IDs. [Source: RFC 7643, Enterprise User and enterprise schema](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.3).

When multiple relationships or department codes are needed, both sides must agree on an extension or another exchange model. Do not unilaterally turn the standard string value into an array of objects and expect every connector to understand it.

A schema marking a field writable does not mean every user has permission to modify it. The service provider must still control which callers can alter the attribute and whether changes feed into authorization flows.

### 6.2. Example update using SCIM PATCH

```http
PATCH /scim/v2/Users/scim-user-901 HTTP/1.1
Host: iam.example.com
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json
If-Match: W/"user-version-73"

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department",
      "value": "Risk"
    }
  ]
}
```

This request illustrates exchanging a department name change; it does not prove permissions were revoked in every application. The `If-Match` header is meaningful only when the server supports versioning/ETag and the value came from a previously read resource. When the precondition no longer holds, the connector must handle the conflict rather than overwriting with stale data. [Source: RFC 7644, PATCH and Versioning Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.5.2).

An ETag is a version for controlling resource updates, not a timestamp guaranteeing HR sources are synchronized. Updating the department field also does not mean derived groups, caches, or active sessions have changed accordingly.

### 6.3. Department is not an OIDC Core Standard Claim

OpenID Connect Core's Standard Claims list does not define a `department` claim. Two systems wishing to exchange this info must agree on an extension claim, its semantics, and trust rules; the specification recommends collision-resistant claim names when using additional claims. [Source: OpenID Connect Core, Standard Claims and Additional Claims](https://openid.net/specs/openid-connect-core-1_0.html#AdditionalClaims).

Example excerpt of custom claims under an internal contract:

```json
{
  "https://iam.example.com/claims/tenant_id": "tenant-a",
  "https://iam.example.com/claims/department_ids": ["dep-1042"],
  "https://iam.example.com/claims/identity_version": 74
}
```

This is not a complete token or a standard claim shared across all providers. ID tokens serve clients verifying login info; do not use one as an access token for an API just because it holds a department claim. APIs must verify token type, issuer, audience, expiration, and permissions per their contracts.

A valid signature proves claims came from the issuer and were not tampered with per the corresponding verification mechanism; it does not prove the employee has not transferred departments since the token was issued. Signed data can still be stale.

## 7. Using department in authorization policies

### 7.1. Combining subject and resource attributes

In ABAC, permissions are evaluated from subject, resource, action, and environmental attributes against policies. Department is commonly a subject attribute and can also be a resource ownership attribute. [Source: NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

Example policy for reading internal departmental documents:

```text
permit(subject, "document:read", document, context) =
    subject is authenticated and active
    AND subject.tenantId == document.tenantId
    AND holds permission "department-document:read" in evaluated tenant
    AND department relationship data is sufficiently trusted and valid
    AND document.departmentId is in subject.authorizedDepartmentIds
    AND document.classification == "department-internal"
```

The policy restricts to a specific document class. Payroll documents or investigation files with a different classification cannot be read merely for sharing a department. Write, approve, share, or bulk export permissions require separate decisions.

### 7.2. Resource-side department must also be trustworthy

If document creators can freely change `document.departmentId`, they could move a document into a scope recipients are not permitted to see, or cause others to lose access. Moving resources between departments is a scope-changing operation requiring separate permissions and proper auditing.

Do not automatically bind a document to the author's current department via a dynamic join. When an author transfers from Finance to Risk, old finance documents should not automatically move to Risk unless business logic requires it.

Clearly define which department owns a resource, at what point in time, and who has authority to transfer management responsibility. Subject department attributes and resource department attributes have different lifecycles.

### 7.3. Exceptions need their own scope

Auditors may be permitted to read documents across multiple departments during an audit cycle. This support relationship does not need to be modeled by editing their HR department.

A separately approved permission or relationship can be used, specifying the resource/department list, actions, and expiration. Policy then combines regular scope with exceptions while retaining tenant and mandatory security conditions.

A department manager also does not implicitly hold privileges for every action. Approval rights must consider transaction type, value limits, and separation-of-duties rules, such as never self-approving a request they created.

## 8. Java example: evaluating department document read access

The following example accepts a snapshot created by a trusted IAM layer. `departmentIds` contains only current relationships accepted by this document policy. `permissions` are already computed for the exact `tenantId`. Do not bind these records directly from client-sent payloads.

`sourceConfirmedAt` reflects when data was confirmed per the source contract, while `validUntil` limits snapshot usage duration. If a future department transfer is already known, snapshot expiration should end no later than that relevant change time.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class DepartmentDocumentPolicy {
    public enum Effect { PERMIT, DENY, INDETERMINATE }

    public record Decision(Effect effect, String reason) {}

    public record IdentitySnapshot(
            String subjectId,
            String tenantId,
            boolean active,
            Set<String> permissions,
            Set<String> departmentIds,
            Instant sourceConfirmedAt,
            Instant validUntil) {
        public IdentitySnapshot {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
            permissions = Set.copyOf(permissions);
            departmentIds = Set.copyOf(departmentIds);
            Objects.requireNonNull(sourceConfirmedAt);
            Objects.requireNonNull(validUntil);
        }
    }

    public record Document(
            String tenantId,
            String departmentId,
            String classification) {
        public Document {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(departmentId);
            Objects.requireNonNull(classification);
        }
    }

    public static Decision mayRead(
            IdentitySnapshot subject,
            Document document,
            Instant now,
            Duration maxAttributeAge) {
        if (subject == null || document == null || now == null
                || maxAttributeAge == null
                || maxAttributeAge.isNegative()
                || maxAttributeAge.isZero()) {
            return new Decision(Effect.INDETERMINATE, "INVALID_CONTEXT");
        }

        if (!subject.active()) {
            return new Decision(Effect.DENY, "SUBJECT_INACTIVE");
        }

        if (now.isBefore(subject.sourceConfirmedAt())
                || !now.isBefore(subject.validUntil())
                || !now.isBefore(
                    subject.sourceConfirmedAt().plus(maxAttributeAge))) {
            return new Decision(Effect.INDETERMINATE, "ATTRIBUTES_NOT_CURRENT");
        }

        if (!subject.tenantId().equals(document.tenantId())) {
            return new Decision(Effect.DENY, "TENANT_MISMATCH");
        }

        if (!subject.permissions().contains("department-document:read")) {
            return new Decision(Effect.DENY, "MISSING_ACTION_PERMISSION");
        }

        if (!"department-internal".equals(document.classification())) {
            return new Decision(Effect.DENY, "CLASSIFICATION_OUT_OF_SCOPE");
        }

        if (!subject.departmentIds().contains(document.departmentId())) {
            return new Decision(Effect.DENY, "DEPARTMENT_MISMATCH");
        }

        return new Decision(Effect.PERMIT, "DEPARTMENT_READ_ALLOWED");
    }
}
```

This illustrates one policy, not a complete authentication, source-verification, or document-retrieval system. Records and constructors do not create trust on their own; the calling layer must check ID formats, source contracts, relationship states, and token provenance before constructing snapshots.

Enforcement points return data only when `effect == PERMIT`. `DENY` means conditions do not allow access; `INDETERMINATE` means there is insufficient trustworthy data to decide allow. Neither opens access, but distinguishing reasons helps troubleshoot sync failures or malformed contexts.

`maxAttributeAge` is configured per application and action requirements; there is no single default suitable for all systems. Setting a shorter limit is meaningful only when data is genuinely confirmed from the right source; never use cache read time as proof of fresh source data.

The example evaluates only document reading. Never reuse this outcome directly to permit editing, bulk repository downloads, membership management, or administrative privileges.

## 9. Department in joiner, mover, leaver lifecycles

### 9.1. Joiner — new arrivals

At account creation time, department information may be incomplete. Systems need to distinguish pending confirmation from a confirmed empty relationship set.

Do not assign a broad default department just so provisioning does not error. Users can be given general functions granted independently, while department-dependent permissions await authoritative confirmation.

When the relationship activates, grant only baseline permissions approved for that relationship. Administrative rights, high-value approvals, or sensitive record access may need additional workflows.

### 9.2. Mover — department transfer

Suppose An transfers from `dep-1042` to `dep-2088` at time T. A workflow must handle both granting new permissions and revoking old permissions:

| Time | State to manage |
| --- | --- |
| Before T | Old relationship still active; new relationship may be pending |
| T effective | Old relationship ends, new relationship begins per approved decision |
| After T | Policies, derived groups, caches, and applications receive the change |
| After allowed propagation window | Old permissions no longer accepted at relevant enforcement points |

Do not automatically keep both scopes to avoid disruption without an approved overlap rule. If a handover period is needed, represent it via an additional relationship or permission with an end date.

A permission-revocation check must cover actual access paths: auto-generated groups, directly assigned permissions, SaaS rights, cloud roles, sessions, permission caches, and background jobs. Updating the department string in a directory is not enough to finish a mover flow.

### 9.3. Leaver — departure or end of engagement

Removing a department from a profile does not replace disabling the identity and revoking system access. Policies must check identity state independently of department relationships.

Old department relationships can be kept in history for data explanation or audits. That history must never be mixed into the current relationship set when computing permissions.

### 9.4. Department reorganizations

Renames, mergers, splits, and dissolutions have different impacts. Renaming the same entity usually preserves ID; mergers or splits require decisions on successor entities, resources, and corresponding permissions.

Do not assume all members of two merged departments may read all of each other's historical data. Moving people and moving resources are two processes that may need separate decisions.

When a department is dissolved, stop new grants, resolve active assignments, and review policies still referencing the old ID. Never reuse a closed department ID for a new unit to avoid confusing history and residual permissions.

## 10. Synchronization, stale tokens, and permission revocation time

### 10.1. A change chain has multiple lag points

```mermaid
flowchart LR
    H[Authoritative org source] --> M[Normalize and determine validity]
    M --> I[Identity and relationship store]
    I --> G[Derived groups and permissions]
    I --> T[Claims or access context]
    G --> P[Policy enforcement point]
    T --> P
    P --> A[Decision and audit]
```

An may have transferred in HR while the directory has not received it; the directory has received it while an old token is still accepted by the API; the new token is correct while directly assigned permissions in another app have not been revoked.

Therefore, token lifetime is not total revocation time. A newly issued token from a stale directory can still carry the old department. To commit to a revocation window, manage source-detection lag, propagation lag, and how long enforcement points still accept stale state.

### 10.2. Choosing mechanisms by action type

| Mechanism | What does it help with? | Limits to know |
| --- | --- | --- |
| Short-lived tokens | Limits acceptance window of a token snapshot | Does not fix stale source data |
| Read current attributes at decision time | Can reflect changes close to enforcement point | Depends on source availability and freshness |
| Identity/permission version | Detects stale snapshot when compared against current version | Version in token alone cannot self-verify |
| Cache invalidation events | Reduces time spent using stale decisions or data | Must handle lost, duplicate, and out-of-order events |
| Periodic reconciliation | Detects drift between source and target | Does not achieve instant revocation alone |

An application may combine mechanisms. General document reading and administrative actions may need different freshness levels, yet how to behave when data is insufficiently trusted must be defined beforehand.

If the attribute source is unreachable, never assume the subject belongs to all departments. For department-dependent features, deny or use a snapshot within an approved limit; that choice must be part of policy and operational requirements.

### 10.3. Idempotency, event ordering, and future effective dates

Connectors must recognize an already-processed change so they do not repeatedly grant or revoke unintentionally. A late-arriving stale event must not overwrite newer state just because it arrived later.

Versions need a clear scope, such as per source record or per subject change stream. Never compare two version numbers from two independent systems and conclude the larger number is newer.

Events with future effective dates must be stored and applied at the right time. "Change received" differs from "permissions started." Reconciliation is also needed to catch canceled or modified scheduled changes.

Reconciliation must inspect actual target values and related derived permissions. An HTTP-successful SCIM call does not prove all downstream authorization mechanisms have completed.

## 11. Groups and roles derived from department

### 11.1. Tracking grant basis

A rule might state that members of `dep-1042` join the Finance internal documents group. When the department relationship ends, IAM needs to know which memberships were created by that rule in order to revoke them accurately.

A grant-basis record could contain:

```text
subject: user-an
entitlement: finance-internal-documents
grantSource: department-rule
ruleId: dept-docs-v3
assignmentId: assignment-901
validUntil: defined expiration time
```

If the same entitlement is also granted from an approved special duty, revocation must account for the model combining grant bases. Do not blindly delete every entitlement with the same name if their grant bases differ, yet do not keep old entitlements forever because the system lost track of where they came from.

### 11.2. Avoid treating same department as a privileged role

A rule `department == IT => system-admin` grants overly broad rights without additional workflows. Working in the technical department does not prove every person needs admin privileges across all systems.

Department is suitable for providing context, scoping boundaries, or acting as a small condition in a granting workflow. Strong privileges need owners, business justification, expiration, and approval mechanisms matched to the action's risk.

## 12. External identities and workloads

### 12.1. Contractors and partners

A contractor without an employee HR department may have a sponsoring unit or a separately managed engagement assignment. Do not assign them to an internal department just to satisfy a granting rule if the actual relationship differs.

If a partner sends a department via federated identity, control which source may confirm which relationship types. A partner organization's department name does not automatically generate rights in an internal tenant.

### 12.2. Workloads do not have HR departments in the same sense

A service account may have an owning unit responsible for operations. An `owningDepartmentId` attribute helps manage lifecycles, contacts, and audits, yet it should not automatically inherit all permissions of employees in that department.

Workload permissions must come from the work the service is allowed to perform, its resources, and its corresponding tenant/scope. When a service owner transfers departments, the system must re-establish administrative responsibility rather than expanding the service's runtime permissions to match all assignments of the new manager.

## 13. Auditing, privacy, and practice matrix

### 13.1. Explaining decisions

An access decision can record subject, tenant, action, resource, relevant department IDs, attribute source/version, policy version, outcome, and evaluation time. This data helps answer why An could read a document at a specific time.

You do not need to log entire HR profiles or tokens to explain a department comparison. Department names and org relationships can be restricted-distribution information; pass only needed claims to receiving apps and control log read access.

Retaining history for investigations or reporting does not mean ordinary applications may read all past assignments. Storage and access scope for history must follow the defined purpose.

### 13.2. Scenario matrix

Suppose document D1 belongs to `tenant-a/dep-1042` with classification `department-internal`. The scenarios below are expectations for learners to verify against the illustrative policy, not a report that a real system was tested.

| Scenario | Expected outcome | Meaning |
| --- | --- | --- |
| An same tenant, right dept relationship, read permission, valid snapshot | Permit | All applicable conditions satisfied |
| An right dept but lacks action permission | Deny | Department does not replace entitlement |
| An same tenant but only belongs to another dept | Deny | Enforces department scope |
| Someone in tenant B with same Finance dept name | Deny | Matching name does not cross tenants |
| Document D1 changes classification to another restricted type | This policy denies | Same-department permission does not cover all data |
| Self-declared department from profile form | Not used to grant permissions | Enforces authoritative source |
| Secondment relationship has not reached start date | New scope not granted yet | Business effective time differs from receipt time |
| Secondment relationship has expired | No longer in allowed department set | Time-based revocation |
| Department renamed while keeping same ID and relationship | Scope unchanged solely by new label | Separates name and identifier |
| Snapshot exceeds freshness limit | Not permitted from that snapshot | Avoids using stale attributes |
| Token still unexpired after employee transfers dept | Evaluated per designed revocation mechanism | Token lifetime alone does not prove current relationship |
| Account disabled while department remains | Deny | Identity state checked independently |
| Source record missing department due to sync error | Does not assign default department | Missing data does not expand permissions |
| Old transfer event arrives after new event | Does not restore old permissions | Version and ordering management |
| Author transfers departments | Does not automatically transfer document owning dept | Distinguishes subject and resource |

Practice further by changing one condition at a time: tenant, action permission, department set, expiration, subject status, or document classification. Predict the outcome before calling the evaluator to identify which condition actually decides access.

## 14. Case analysis: transferred department yet still holds permissions

An transfers from Finance to Risk. HR updates correctly, the directory displays correctly, and a new token already carries Risk. Yet An can still download Finance's shared folder.

The operations team discovers the provisioning rule only adds members to the `finance-internal-documents` group when department is Finance, without a revocation branch when department changes. The storage app only checks groups and never reads department directly.

The bug lies in the lifecycle of derived permissions. Fixing claims or shortening token lifetime does not remove the old membership. The workflow must track group grant reasons, terminate the reason tied to the old assignment, recompute effective memberships, and verify the result in the target application.

If An needs handover access for three days, the workflow can grant an approved time-bound exception. That exception must be kept separate from baseline department permissions; once expired, it must be revoked as well.

This case shows an attribute can be accurate at the source while actual permissions remain wrong at the enforcement point. Managing department in IAM includes managing its authorization consequences.

## 15. Key takeaways

Department is data about an identity's organizational relationship. When used for authorization, it requires stable identifiers, clear tenant scope, authoritative sources, and managed validity periods.

Display names, primary departments, and department sets allowed for a policy are distinct concepts. Sharing a department does not automatically grant action permissions, admin privileges, or access to every class of resource.

Department changes must propagate to derived permissions, groups, claims, caches, and enforcing applications. Retain history to explain the past while keeping a clear boundary between historical relationships and relationships currently accepted for granting permissions.
