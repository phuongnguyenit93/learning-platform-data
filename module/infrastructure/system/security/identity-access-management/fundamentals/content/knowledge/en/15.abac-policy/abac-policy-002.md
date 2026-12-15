# Subject Attributes — Subject Attributes in ABAC

## 1. What Are Subject Attributes?

In Attribute-Based Access Control, access decisions are based on attributes related to the subject, resource, action, and context. **Subject attributes** are properties describing the principal requesting to perform an action: identifier, subject type, account status, organization, tenant membership, or other characteristics that policies need to use.

A subject can be a user, service, workload, or another machine identity. Subject should not be equated with "an employee record": release pipelines and integrated applications also make access requests but have different identity models from interactive users.

For example, when a person requests to publish a course, a policy might need to know:

```text
subject.id                  = user-17
subject.type                = HUMAN
subject.accountState        = ACTIVE
subject.tenantMembership    = tenant-A
subject.departmentId        = CONTENT_REVIEW
subject.assignedCourseIds   = {course-301, course-302}
```

The attribute names above are an illustrative application schema. They are not mandatory OIDC claims or a universal ABAC standard. Values are meaningful only when they have clear definitions, provisioning sources, and usage rules.

NIST SP 800-162 describes ABAC as a method of evaluating attributes of subjects, objects, requested operations, and possibly environments against policies. This lesson focuses on the subject part of that model. Reference: [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

A condition like `departmentId == CONTENT_REVIEW` looks simple, but to use it safely, the system must also know who attests the department, for which subject, whether the data is fresh, and whether that department is sufficiently tied to the task. Attribute data quality is part of the authorization mechanism.

## 2. Common Subject Attribute Groups

| Group | Examples | Questions to clarify |
| --- | --- | --- |
| Identifier | Internal subject ID, issuer, and external subject ID | Is the data about the exact authenticated subject? |
| Subject type | Human, service, workload | Is the policy applying the right branch for this identity type? |
| Status | Active, suspended, terminated | Is the status still accurate at evaluation time? |
| Organization | Department, organization ID, employment type | Which source has authority to attest organizational relationships? |
| Membership and assignment | Tenant membership, project membership, assigned courses | Is the relationship currently active and properly scoped? |
| Competency or clearance | Professional certification, verified approval level | Is the certification unexpired and appropriate for the task? |
| Related role or entitlement | Activated role, local entitlement | Does the attribute reflect current grants and scope? |

This list represents design possibilities, not a requirement to collect every attribute on every request. If a policy only needs membership in one tenant, it should not by default load the subject's entire HR profile or every group.

Some facts describe a **session or authentication event**, such as authentication method, authentication time, or step-up context. They can be placed in a separate `authentication` or `requestContext` branch instead of mixing them into the subject's persistent profile. Grouping depends on the policy schema; what must be avoided is treating single-session info as a permanent account trait.

For instance, "completed step-up authentication for this session at 10:00" differs from "account has MFA enrolled." The second does not prove the current request underwent the authentication level required by the policy.

Roles can also be used as attributes in ABAC. That does not mean ABAC is just checking roles with a different syntax. Policies can combine roles with tenant, assignment, time, and resource data; RBAC and ABAC can complement each other in the same system.

## 3. Binding Attributes to the Right Identity

### 3.1. Another Person's Attributes Must Not Be Substituted

Before evaluating `departmentId` or `accountState`, it must be established that the attribute set belongs to the authenticated subject. If the caller logs in as account A but the request is allowed to specify `subjectId=B` to load B's attributes and decide, the system may evaluate permissions for the wrong person.

The identifier used as the key to load attributes should come from a verified authentication context or an explicit delegation mechanism. A `requestedBy` parameter sent by the client is just request data, not proof of identity.

### 3.2. Identifiers Need Explicit Domains

In federated identity systems, the string `sub=1234` from two different issuers does not automatically refer to the same person. Applications must manage identity keys by issuing domain and map them to appropriate internal identifiers.

OIDC specifies that the pair `iss` and `sub` is the stable identifier basis relying parties can depend on within the protocol context; fields like email do not carry the same guarantees of uniqueness and stability. Do not use display email as an implicit key to merge accounts or grant permissions while bypassing identity linking workflows. See [OpenID Connect Core — Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

One person may have different identifiers across applications or domains. When linking is needed, an evidence-based process must be used to avoid binding attributes and permissions of two accounts that do not belong to the same subject. Matching names or email addresses with the same domain suffix are insufficient proof of that relationship.

### 3.3. User Subject and Service Subject in Delegation Flows

When a service calls on behalf of a user, it may be necessary to distinguish the calling service's identity from the represented user. Policies must specify which conditions apply to which party.

Do not substitute a service's broad permissions for every caller's permissions. Nor accept a self-declared header "I am acting on behalf of user-17" without a mechanism to verify the delegation chain, target, and scope. Attributes must be bound to the proper role in the call chain.

## 4. Defining the Attribute Contract

An attribute used for authorization needs more than a name and value. Its contract should specify:

- Name or namespace and business meaning.
- Data type, valid value set, and how multi-valued data is represented.
- Subject or domain that the attribute describes.
- Authoritative source, loading method, and verification approach.
- Effective time window, required freshness, and change handling.
- Who may create, update, or revoke the attribute and how it is audited.
- Handling when missing, malformed, conflicting, or the source is unreadable.

NIST SP 800-205 presents attribute considerations in access control systems and standardizing attribute systems. It serves as foundational material for treating attribute governance as a distinct component to design. Reference: [NIST SP 800-205 — Attribute Considerations for Access Control Systems](https://csrc.nist.gov/pubs/sp/800/205/final).

### 4.1. Data Types Determine Evaluation Behavior

`active=true` is a boolean value and must not be confused with the string `"true"`, string `"false"`, or an empty value. A "field exists" check does not replace a "field equals true" check.

For multi-valued memberships, policies must use meaningful operations. If `tenantIds` is a set of IDs, the question is "does it contain the target tenant?", not comparing it with a comma-separated string or doing substring matching.

Do not blindly lowercase all IDs if the identifier contract is case-sensitive. Department labels can be normalized against a controlled catalog, but the same rule must not be applied to every kind of key.

### 4.2. Distinguishing Missing, False, and Unverifiable

For example, `accountState=ACTIVE`, `accountState=SUSPENDED`, missing `accountState`, and an account-state source failure are four distinct situations. Do not automatically turn the last three into ACTIVE to let the request proceed.

A policy engine can represent intermediate or error results differently. The enforcement point must follow the defined combining algorithm; an indeterminate result must never be treated as permit. Internal reasons can be distinguished for operations and investigation while returning appropriate external responses.

If default values exist, use them only when those defaults have clear, intentional meaning. For example, defaulting to no assignments to deny out-of-scope access differs from defaulting everyone to the same tenant.

### 4.3. Relational Attributes Must Preserve Scope

A person's department may depend on the organization; roles and tenant memberships are usually scoped. Do not store a global `department=ADMIN` field and apply it across every tenant.

For users belonging to multiple tenants, load attributes for the specific tenant being evaluated or use a structure that explicitly captures the tenant–membership–entitlement relationship. Do not combine tenant A's department with tenant B's membership to fabricate a set of conditions never granted in reality.

## 5. Attribute Sources and Trust Boundaries

### 5.1. Authority Often Differs per Attribute

An IdP may attest identity and authentication events. HR systems may manage organizational units. A directory manages account status or groups per organizational design. Business applications manage instructor-to-course assignments.

Do not assume a source is authoritative for every attribute just because you trust it for login. A federated identity partner may attest its users' identities without having authority to self-assign admin roles in a local tenant.

An illustrative source table:

| Attribute | Source chosen in the example | What needs to be controlled |
| --- | --- | --- |
| Internal subject ID | Local identity service | Accurate mapping of identity domain and authenticated subject |
| Account state | Account state store | Account lock updates and latency bounds |
| Department | Organizational management system | Edit permissions and effective dates of personnel changes |
| Tenant membership | Local membership service | Tenant, status, and expiration of the relationship |
| Assigned courses | Course management service | Active assignment, matching tenant |
| Workload owner | Controlled workload registry | Binding workload identity to accountable unit |

These are example choices. An organization may divide responsibilities differently, but must clearly know which source has authority for each fact a policy relies upon.

### 5.2. Signatures Protect Statements, Not Semantics

A token with a valid signature can protect claim integrity and help identify the issuer per verification mechanics. It does not by itself prove the issuer is authorized to assert every department, membership, or entitlement the application needs.

The application must verify the proper token type, issuer, audience, and relevant protocol conditions, then map accepted claims into the local schema. A token issued for a different service must not be treated as a valid attribute source just because it uses the same JWT format.

### 5.3. Self-Editable Attributes Can Become Self-Privilege Escalation Paths

If users can edit `profile.department` and policies grant access based on that very field, profile editing becomes self-granting permissions. This is an attribute-governance permissions issue, not merely an ABAC condition bug.

Separate user-self-reported profile data from data used for authorization decisions. Protect APIs, imports, directory syncs, and admin pages capable of changing sensitive fields; hiding fields in the UI alone is insufficient.

## 6. Flow for Loading and Using Subject Attributes

An illustrative flow:

```mermaid
flowchart TD
    A[Credential in request] --> B[Authenticate and identify local subject]
    B --> C[Select target tenant and resource to evaluate]
    C --> D[Load attributes from accepted sources]
    E[Directory and account state] --> D
    F[Organization and business assignment sources] --> D
    D --> G[Verify schema, subject, scope, and freshness]
    G --> H[Policy evaluates subject with resource, action, and context]
    H --> I[Enforcement point permits or denies]
```

The component loading attributes may be called an attribute resolver or serve as a policy information point in an ABAC architecture. The label does not replace verification and data management responsibilities.

An internal snapshot might look like:

```json
{
  "subjectId": "user-17",
  "subjectType": "HUMAN",
  "tenantId": "tenant-A",
  "accountState": "ACTIVE",
  "departmentId": "CONTENT_REVIEW",
  "assignedCourseIds": ["course-301", "course-302"],
  "validFrom": "2026-11-26T03:00:00Z",
  "validUntil": "2026-11-26T03:02:00Z",
  "sourceVersions": {
    "account": "account-v28",
    "membership": "membership-v11",
    "courseAssignments": "assignment-v57"
  }
}
```

This is an illustrative application schema and hypothetical data. Merely having a `sourceVersions` field does not mean the data is verified; the resolver must actually load and bind those versions to the values used for the decision.

The snapshot's validity window is a freshness management choice in the example. It does not guarantee the upstream state cannot change during those two minutes. If an account is locked after the snapshot is created, revocation bounds still depend on update mechanisms or checking current state.

When attributes have different freshness requirements, do not reset a single shared timestamp on every cache read and treat all data as fresh. Preserve relevant data ages or versions; an attribute bundle's expiration must respect all components required by the policy.

## 7. Translating Attributes into Access Conditions

Suppose the business allows a content reviewer to publish a course when all of the following conditions hold:

```text
The action under evaluation is course.publish.
The subject is authenticated and has a corresponding attribute snapshot.
The subject is an internal user under the policy's HUMAN branch.
Account is ACTIVE.
Department within the target tenant is CONTENT_REVIEW.
The subject is assigned to that exact course.
The course belongs to the same tenant and is approved for publishing.
Required attributes are verified and within their validity window.
```

Department is only one condition in the illustrative policy, not a license to read or edit every resource in the unit. Assignment relationships and resource data help scope access to specific objects.

Policies must use the action actually executed by the feature. Do not accept `action=read` sent by the client and then use that allow result to run a publish operation. Similarly, do not evaluate attributes for course-301 and then return data or write changes to course-302.

If the product also requires that authors cannot self-publish content, add an appropriate separation-of-duties condition. Subject membership in the right department does not prove that requirement. If recent step-up authentication is required, evaluate the request's authentication context properly; an HR field cannot substitute for it.

The examples in this lesson are policies chosen by an application, not a mandatory rule that every course publisher must belong to a specific department. Another design could use certifications, activated roles, or another reviewer relationship, provided sources and semantics are clearly governed.

## 8. Java Example: Evaluating Strongly Typed Subject Attributes

The code uses Java 17+ to illustrate a policy specifically for the course-publish action. Credentials were verified earlier; `authenticatedSubjectId` is the internal ID taken from the authentication context, not from the request body. The resolver has verified the sources of `SubjectAttributes` and normalized the data.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class CoursePublishPolicy {
    public enum SubjectType { HUMAN, WORKLOAD }
    public enum AccountState { ACTIVE, SUSPENDED }
    public enum Department { CONTENT_REVIEW, SUPPORT }
    public enum CourseState { DRAFT, APPROVED }

    public record SubjectAttributes(
            String subjectId,
            SubjectType type,
            String tenantId,
            AccountState accountState,
            Department department,
            Set<String> assignedCourseIds,
            Instant validFrom,
            Instant validUntil) {
        public SubjectAttributes {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(type);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(accountState);
            Objects.requireNonNull(department);
            assignedCourseIds = Set.copyOf(assignedCourseIds);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(validUntil);
            if (!validFrom.isBefore(validUntil)) {
                throw new IllegalArgumentException("Invalid attribute window");
            }
        }
    }

    public record Course(
            String courseId,
            String tenantId,
            CourseState state) {
        public Course {
            Objects.requireNonNull(courseId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(state);
        }
    }

    private final Clock clock;

    public CoursePublishPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean canPublish(
            String authenticatedSubjectId,
            SubjectAttributes subject,
            Course course) {
        if (authenticatedSubjectId == null || subject == null || course == null) {
            return false;
        }
        if (!authenticatedSubjectId.equals(subject.subjectId())
                || subject.type() != SubjectType.HUMAN
                || subject.accountState() != AccountState.ACTIVE) {
            return false;
        }

        Instant now = clock.instant();
        if (now.isBefore(subject.validFrom())
                || !now.isBefore(subject.validUntil())) {
            return false;
        }
        return subject.tenantId().equals(course.tenantId())
                && subject.department() == Department.CONTENT_REVIEW
                && subject.assignedCourseIds().contains(course.courseId())
                && course.state() == CourseState.APPROVED;
    }
}
```

Comparing `authenticatedSubjectId` with `subject.subjectId` prevents accidentally using another account's snapshot. Tenant checking preserves organizational scope; assignment checking preserves course scope. The WORKLOAD branch is denied in this user-focused policy and is not granted access by default due to missing HR fields.

The assignment set is copied into an unmodifiable set detached from the original collection. Enums constrain values understood by the example. With dynamic catalogs or systems having additional states, schema and policies must be extended intentionally; do not silently convert an unrecognized state to ACTIVE.

Snapshot expiration uses the half-open interval `[validFrom, validUntil)`: at exact `validUntil`, it is expired. `Clock` is server-managed. The record constructor validates input data, but does not prove the data came from a trusted source. This is why the authentication and resolver layers remain input prerequisites of the example.

If loading data fails or a valid snapshot cannot be built, the calling layer must not bypass the policy to proceed. Returning `false` is also effective only when the service actually blocks the operation and performs no data writes prior to the decision.

The example does not yet implement transactions during publishing, does not resolve concurrent assignment changes, and does not check additional conditions a product might require. An unexpired snapshot can still be stale relative to its source; rapid revocation cannot be guaranteed solely by time comparisons in this function.

## 9. Freshness, Attribute Changes, and Consistency

### 9.1. Attributes Change Across the Identity Lifecycle

A person transferring departments, ending a contract, or leaving a tenant may no longer satisfy a policy even though their username and credentials have not changed. Therefore, account and membership lifecycle management must have update paths reaching where attributes are evaluated.

Attributes should not be updated only when the user logs in again if the business requires revocation faster than session lifetime. Old tokens or sessions can continue carrying the department, role, or membership from before the change.

For workloads, similar changes include revoking identity, changing owning unit, ending a deployment, or changing trust policies. Having no HR record does not mean workloads do not need attribute lifecycles.

### 9.2. Choosing Loading Strategies by Attribute Type

Systems can read the current source on demand, cache with defined expiration, receive update events, or combine approaches. Each approach has different costs and consistency limits.

Persistent identifiers and display names do not necessarily need the same freshness as account lock status or temporary activated permissions. One global TTL that is too long slows revocation; one TTL that is too short for all attributes increases dependency on sources without meeting any further practical requirement.

When a source changes, know which caches are affected: subject attribute caches, per-tenant membership caches, and precomputed decision caches. Clearing a profile cache while keeping a stale allow decision can defeat revocation goals.

### 9.3. Cache Keys and Versions Must Preserve Domain

Caching only by email can merge accounts by mistake. Caching only by `sub` can confuse issuers. Caching subject attributes without tenant can apply one organization's department to another organization's request.

A suitable key usually needs the internal identifier or normalized identity domain, tenant/scope, and attribute set type. Decision caches also need resource, action, context, and relevant policy version depending on evaluation design.

Update events can arrive late or out of order. Do not let an older event overwrite a newer account-lock status. Attribute versions must be understood within their source domain; do not mechanically compare versions from two different providers as if they shared a global ordering.

### 9.4. Source Failures and Conflicting Data

If two sources return different departments, do not pick the value that permits the request just to keep things running. A source-precedence rule or a predefined conflict-resolution mechanism is required.

If a required source is unreachable, the system may need to deny the operation or use a snapshot still allowed by policy within defined limits. Do not automatically extend snapshot validity because of a network error. A feature not needing that attribute can be decided by its own policy, but that must not become a general bypass for sensitive features.

## 10. Subject Attributes for Workloads and Federated Parties

### 10.1. Workloads Need Attributes Suited to Machine Identities

A workload can be described by service ID, deployment identity, namespace, environment, owning organization, or verified trust relationships. These attributes must be bound to the credentials or identity-proof mechanism of the calling workload.

Do not grant production permissions merely because a request sends `environment=production` or a process sets an environment variable itself. The asserting source must have authority to attest the environment and be bound to the specific workload.

Resource labels editable by the deployer also need authority review. If the same person can both set qualifying labels and receive permissions based on those labels, the label management path itself can become an unintended privilege-granting path.

### 10.2. Do Not Simulate Users for Every Workload

A service without an HR department should not by default be assigned its creator's department to pass a HUMAN policy. A separate policy branch for workloads may be needed with appropriate conditions: accepted service, right environment, right tenant, right task, and right scope.

If a workload calls on behalf of a user, both the acting identity and the user's authorization must be checked per the chosen model. The workload owner's department does not automatically grant access to every customer's data the workload can process.

### 10.3. Cross-Domain Attribute Mapping

A partner may use `department=admin` in their internal administrative sense. A local tenant should not automatically map that value to local admin permissions. A managed mapping is needed, matching issuer, tenant, schema, and business meaning.

The existence of SSO does not create one unified attribute system across all applications. The same label can carry different meanings; the same person can have different relationships in each organization. Mappings must preserve distinctions needed for authorization decisions.

## 11. Protecting Attributes and Limiting Data Exposure

### 11.1. Authorization Attributes Are Also Data Requiring Authorization

Project lists, departments, employment status, or clearance levels can reveal sensitive information. Do not dump the entire subject profile into tokens, responses, or logs just because a policy engine could use them.

Load and share only attributes needed for the decision. If a service only needs to know "membership is active," it may not need the full reason for an HR status change. A derived outcome can be useful, provided the derivation source, meaning, and freshness are governed.

Do not copy credentials, password hashes, MFA seeds, or secrets into subject attributes meant for policies. Policies need verified facts about status or context, not copies of authentication secrets.

### 11.2. Controlling Attribute Modification Permissions

Operations that change department, add tenant membership, or assign tasks can change effective permissions even without editing policy files directly. Evaluate them as data-level permission-management operations.

An "edit profile" permission should not automatically include every field used for ABAC. Proper DTOs, field allowlists, and server checks are needed. Imports and syncs must also maintain this boundary; arriving via batch does not make data inherently more trustworthy.

### 11.3. Audits Need Enough to Explain, Without Copying the Whole Profile

A decision log might record:

```text
event_type=ABAC_DECISION
subject_id=user-17
tenant_id=tenant-A
action=course.publish
resource_id=course-301
decision=DENY
reason_code=SUBJECT_ATTRIBUTE_SNAPSHOT_EXPIRED
attribute_snapshot_reference=snapshot-583
policy_version=course-publish-v4
request_id=req-914
```

The fields are an illustrative application schema. References and versions only help investigations if the system retains the relevant history or evidence under appropriate retention policies. Do not log a version and immediately purge every way to identify the data used if the business needs to explain decisions later.

Internal reason codes should not necessarily be returned verbatim to clients. Overly detailed messages can reveal departments, memberships, or the existence of resources the caller is not allowed to know about. Audit read access and source data must also be governed.

## 12. Common Design Mistakes

| Practice | Problem | Remediation |
| --- | --- | --- |
| Using `X-Department` from client as official attribute | Caller can self-declare department | Load from authoritative source or verified context |
| Using `subjectId` in body to select who is evaluated | May evaluate permissions for the wrong subject | Bind to verified principal or delegation |
| Using email as a unique key across all issuers | Can collide, change, or be reassigned | Use domain-scoped identifiers and explicit local mapping |
| Trusting all claims because token has a signature | Fails to check issuer authority per fact | Verify token and apply attribute mapping/allowlists |
| Defaulting missing department to a privileged department | Missing data becomes an allow path | Deny condition requiring that attribute or handle error per policy |
| Combining B's membership with A's department | Loss of scoped relationship | Keep attributes scoped by tenant or full relationship |
| Refreshing timestamp on every cache read | Stale data looks fresh | Keep actual source timestamp and freshness limits |
| Changing HR profile without updating tokens/caches | Permissions continue relying on stale data | Design propagation and suitable revocation bounds |
| Workloads missing HR fields pass policy by default | Subject model confusion | Use explicit policy branches per identity type |
| Logging full tokens and profiles for debugging | Leaks credentials and unnecessary data | Log decisions and minimal references sufficient for investigation |

## 13. Practical Scenarios and Verification

Under the illustrative publish policy, Lan belongs to CONTENT_REVIEW of tenant A, is assigned course-301, and has an ACTIVE account. The course is APPROVED. Consider these cases:

| Case | Expected result |
| --- | --- |
| Snapshot belongs to Lan, matching tenant, unexpired, valid assignment | Can be permitted if all policy conditions are met |
| Logged-in user is Minh, but resolver returns Lan's snapshot | Deny due to subject mismatch |
| Lan has the same department but is not assigned course-302 | Deny publishing course-302 |
| Snapshot reaches exact `validUntil` | Deny due to expired snapshot |
| `accountState` unavailable due to source failure | Do not automatically treat as ACTIVE |
| Lan sends `departmentId=CONTENT_REVIEW` in body | Do not use self-declared data as permission basis |
| Tenant A membership used for a course belonging to B | Deny per tenant scope |
| Workload given a label matching Lan's department | Do not pass HUMAN branch based solely on label |
| Lan transfers departments, but an old token still carries old claim | Handle via designed freshness and revocation mechanisms, not just claim name |

During implementation, verify missing, wrong-type, multi-valued, wrong-source, and source-outage cases. A policy may work with clean data yet misbehave when a parser auto-coerces types or a resolver uses broader defaults than intended.

Design a set of subject attributes for three tasks: an instructor grading an assigned class, a support agent viewing diagnostics for an active ticket, and a workload exporting reports for a tenant. For each task, answer:

1. Is the subject a human, a workload, or both an acting party and a represented party?
2. Which attributes are truly needed, and what are their data types and scopes?
3. Which source has authority to attest each attribute, and who can modify that source?
4. How is the data bound to the exact authenticated subject?
5. Which attributes require rapid revocation, and where could stale data reside?
6. When sources are missing, conflicting, or failing, how is the decision handled?
7. What audit is sufficient to explain decisions without overexposing subject profiles?

Subject attributes are inputs to authorization decisions, not permissions created merely by the presence of a field. An ABAC design must preserve the link between the value, the subject, the attesting source, the scope, and the point in time at which that value is accepted for decision-making.
