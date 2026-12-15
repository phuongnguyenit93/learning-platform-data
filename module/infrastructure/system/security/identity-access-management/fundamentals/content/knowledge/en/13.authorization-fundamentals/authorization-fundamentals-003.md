# Privilege — Granted Rights and Privileges in IAM

## 1. Privilege is the right to perform a permitted behavior

In the authorization context, a privilege is a right allowing a subject to perform a behavior on an object, resource, or state that is otherwise restricted. A subject may be a user, application, workload, or system process.

Privilege does not mean only “root access” or “administrator.” Reading a profile, exporting a learner list, or publishing content are all privileges that must be managed. For sensitive actions or those capable of controlling a system, people often refer to elevated privilege.

The NIST Glossary presents privilege according to different source contexts, including permitted subject behavior and rights over restricted resources. Reference [NIST — Privilege](https://csrc.nist.gov/glossary/term/privilege). When working with a specific product, read that product's model rather than assuming every system uses identical terminology.

After this lesson, learners can describe a privilege specifically enough, distinguish it from roles and grants, identify indirect privileges, and design privilege granting/revocation under the principle of least privilege.

Example in a learning platform: a user who has logged in successfully is not implicitly permitted to publish a course. The system must also check publishing permissions, course scope, tenant, the user's relationship to the resource, and required business state.

## 2. Distinguishing privilege, permission, role, grant, and scope

| Term | Role in the illustrative model |
| --- | --- |
| Permission | Describes a protected operation type, e.g., `course.publish` |
| Privilege | Action right a subject actually holds within a specific scope and set of conditions |
| Role | Group or organizational mechanism for permissions, e.g., `COURSE_EDITOR` |
| Grant / assignment | Record granting a permission or assigning a role to a subject |
| Entitlement | Access right/benefit managed in the system's catalog |
| Scope | Applicability range of a right; exact meaning depends on the model, especially in OAuth |

This is a distinction for lesson design, not a mandatory terminology rule for every vendor. Many products use permission and privilege almost synonymously. What matters is determining what a subject can do, where, and under what conditions.

### 2.1. A role is a granting mechanism, not the final decision

The `COURSE_EDITOR` role may contain `course.read` and `course.update`. It does not necessarily contain `course.publish`, `user.role.assign`, or permission to edit every course across every tenant.

A name like `ADMIN` also does not clarify scope on its own. It could mean administration of one classroom, one tenant, or the entire system. Missing scope makes role checks overly broad.

### 2.2. A grant is an event or record with a lifecycle

The `course.publish` permission may exist in the catalog even if no one holds it yet. When someone is assigned the permission, the grant record should state who granted it, the reason, scope, expiration, and status.

Do not ask only “does this permission exist,” but ask “which grant currently gives this subject authority over the requested resource?”.

### 2.3. OAuth scope does not replace all resource checks

An access token with scope `course.write` may allow a client to request a group of operations, but does not prove authority to edit courses of another tenant. The resource server must interpret the scope per the contract and combine it with resource permissions and policies.

RFC 6749 describes scope as the access range requested and granted for an access token. The meaning of each scope string is defined by the system. See [RFC 6749, Section 3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

## 3. A privilege needs more than an action name

Conceptual model:

```text
Effective privilege is evaluated from:
    subject + action + resource/scope
    + conditions + validity period + grant source
    + current state and policy rules
```

For example, “Lan may publish content” lacks crucial details. A clearer description is:

> Subject u-104 is permitted to perform `course.publish` on assigned courses in tenant-7, when the content is approved and the grant is active.

### 3.1. Components to specify

| Component | Example |
| --- | --- |
| Subject | User u-104 or workload content-publisher |
| Action | `course.publish`, `grade.read`, `identity.role.assign` |
| Resource | Course c-301, class l-22, or a specified group of objects |
| Tenant/domain | Tenant-7, production environment, or an organization |
| Conditions | Assigned, content approved, sufficiently recent authentication |
| Time | From approval until end of shift |
| Source | Role, group, direct grant, relationship, or delegation |
| Status | Active, expired, revoked, or pending activation |

### 3.2. Resource-type permissions vs. object-level permissions

Permission to call the content-publishing endpoint is a function-level control. Permission to publish course c-301 specifically is an object-level control. Someone can pass the first check yet still not be allowed for the specific object.

Similarly, being allowed to view a profile does not implicitly allow viewing every sensitive field. Field-level or data-group permissions may need separate modeling based on business requirements.

### 3.3. Conditions come from trustworthy sources

Do not take `isAdmin`, `tenantId`, `ownerId`, or approval state from the request and treat it as truth to grant access. The client may specify which resource it wants to access, but the server must resolve the subject, context, and relevant attributes from verified sources.

## 4. Effective privileges can come from multiple paths

In practice, someone can receive rights directly, through groups, inherited roles, or resource relationships. Inspecting a single grant is insufficient to know everything they can do.

```text
u-104
  → member of tenant-7 instructors group
  → role COURSE_EDITOR
  → course.update within assigned scope

u-104
  → temporary grant course.publish
  → only course c-301, only until expiration time
```

### 4.1. Do not assume simply summing all permissions yields the result

Policies may have conditions, limits, deny rules, or relationship constraints. How they combine depends on the specific model; there is no universal allow/deny precedence across all products.

The application must define clearly, when multiple permission sources exist, which sources apply, which conditions must hold simultaneously, and how conflicts are resolved. If policy cannot establish a valid permission, do not assume it should pass.

### 4.2. Revoking one path does not always remove all access

If Lan has `course.publish` from both a role and a direct grant, deleting the direct grant may still leave the right via the role. When handling revocation, inspect effective grant paths and remaining sources.

Likewise, removing someone from a group in an identity source does not guarantee downstream caches or tokens reflect the change immediately. Grant state and enforcement state must be properly linked.

### 4.3. Sessions or tokens holding snapshots can become stale

A token issued before role revocation may still carry old claims. Handling depends on the design: token lifetime, permission version checks, introspection, or querying current policy at the API.

Do not say “revoked” just because an assignment table was updated if the enforcement point still allows access based on an old snapshot for an unspecified period.

## 5. Privilege is not measured solely by write/delete capabilities

Sensitive privileges must be assessed by their consequences, data exposure, and follow-on permissions they unlock.

| Privilege | Why it may be sensitive |
| --- | --- |
| Bulk data read | Can disclose many profiles or private information |
| Read secrets or credentials | Can assume the identity of another component |
| Assign roles/permissions | Can alter one's own or others' privileges |
| Re-register authenticators | Can take over control of an account |
| Modify workload configuration | Can alter the program running under the workload identity |
| Edit or delete audit logs | Can destroy detection and traceability |
| Create long-lived credentials | Can maintain access after the current session ends |

### 5.1. Direct and indirect privileges

Someone without direct permission to read production data can still pose equivalent risk if they can modify a workload that has permission to read that data. This possibility depends on deployment boundaries and existing controls, so it must be evaluated as an indirect privilege path.

```mermaid
flowchart LR
    A[Permission to modify workload] --> B[Ability to influence running code]
    B --> C[Workload identity]
    C --> D[Workload's resource access rights]
    E[Permission to assign roles] --> F[Change a subject's privileges]
    F --> G[New sensitive privileges]
```

The diagram illustrates relationships for risk assessment; it does not assert that every workload-modification permission bypasses all controls. Examine deployment approvals, code boundaries, runtime identity, and where permissions are enforced.

### 5.2. Do not restrict assessment to role names

A role named `SUPPORT` may be low sensitivity if it only reads ticket status. But if it lets holders change recovery emails, reset MFA, and bypass approvals, the impact can be severe.

Classify privileges based on actual capabilities and blast radius, not on whether the role name contains “admin.”

## 6. Least privilege and additional boundaries

Least privilege means granting only the rights needed for a task within an appropriate scope and duration. It does not mean deliberately leaving everyone under-privileged to the point they resort to shared accounts or bypass paths.

NIST defines the principle of least privilege in terms of limiting privileges to those necessary for functions/tasks. Reference [NIST — Least Privilege](https://csrc.nist.gov/glossary/term/least_privilege).

### 6.1. Limit actions, scope, and duration

Instead of granting “administer all courses permanently,” grant `course.publish` for the exact set of courses during an approved shift. For a workload, permission to read only the required secret may be more appropriate than listing/reading the entire secret store.

### 6.2. Separate usage rights from delegation/granting rights

Someone allowed to publish a course is not implicitly allowed to grant publishing rights to others. Authority to manage grants or delegation is a separate privilege, with its own scope, conditions, and revocation rules to define.

If delegation exists, the delegate must not be able to expand actions, resources, or duration beyond what is permitted. Define how derived grants are handled when the root grant expires.

### 6.3. Separation of duties

A business rule may require that authors cannot self-approve their own content, or that privilege requesters cannot self-approve. This is a relational condition between subjects/actions, not merely adding a role.

Someone holding both permissions can still be denied on a specific transaction due to separation-of-duties rules. Separation of duties may be managed at role assignment time or at operation time, depending on design.

### 6.4. Eligible rights differ from active rights

An account may be eligible to request activation of a privilege while not currently holding active usage rights. Activation flows may require approval, justification, sufficiently fresh MFA, and an expiration time.

When activation expires, the enforcement point must reject operations requiring that privilege. Merely changing a status color in the UI does not revoke access capabilities of an already issued token.

## 7. Grant model and privilege lifecycle

A grant should hold enough data to explain why the right exists and when it can no longer be used. Internal record example:

```json
{
  "grantId": "grant-internal-id",
  "tenantId": "tenant-7",
  "subjectId": "u-104",
  "action": "course.publish",
  "resourceScope": {"courseIds": ["c-301"]},
  "state": "ACTIVE",
  "validFrom": "<server-assigned-start>",
  "validUntil": "<server-assigned-expiration>",
  "source": "APPROVED_TEMPORARY_ASSIGNMENT",
  "approvalReference": "approval-internal-id",
  "policyVersion": "course-publishing-v3"
}
```

This is a custom illustrative model, not a mandatory schema or a token a client can forge to obtain access. The server must verify the grantor, recipient subject, scope, and conditions.

### 7.1. Granting privileges

Privilege requests must tie to a task and resource. The approver must hold authority to approve that exact scope; a tenant administrator is not implicitly allowed to grant system privileges outside their tenant.

When assigning a role, examine all permissions and indirect privileges the role creates. Do not rely solely on the role name or accept a “read-only” description if the role can also read secrets or export sensitive data.

### 7.2. Using privileges

At usage time, verify that the grant is active, within its time window, matches the resource, and is not denied by policy conditions. Having a grant in a table does not mean every request is allowed.

A temporary grant whose start time has not arrived must not take effect early. Clocks and policy data must come from appropriate server sources, not browser-supplied timestamps.

### 7.3. Reviewing and revoking privileges

When users change tasks, transfer departments, finish projects, or leave the organization, privilege paths must be reviewed. Privileges accumulated across multiple role changes often cause privilege creep: accounts hold more and more rights no longer needed.

Revocation may need to affect direct grants, source groups/roles, derived grants, sessions, or tokens holding permission snapshots. Each case needs clarity on where enforcement occurs and the latency until changes take effect.

### 7.4. Emergency access

An emergency mechanism must be designed in advance: who may activate it, for which actions, for how long, with what authentication/approval, and how it is revoked. Never let “break glass” become a shared account or a non-expiring bypass privilege.

Scope and post-hoc review are supplemental controls; they do not replace verifying activation authority. Self-declared urgency by the requester is not sufficient to grant elevated privileges.

## 8. From privilege to per-operation authorization decisions

A conceptual control path:

```mermaid
flowchart LR
    A[Request and credentials] --> B[Verify identity and context]
    B --> C[Identify action and resource]
    C --> D[Read trusted grants, relationships, and policy]
    D --> E[Evaluate effective privilege]
    E --> F{Permitted?}
    F -- Yes --> G[Execute exact operation and scope]
    F -- No --> H[Deny per response contract]
```

### 8.1. Deny by default

If a new operation has no matching rule yet, do not leave it public or callable merely upon login. A grounded authorization is required. Policy error handling must also not default to allow.

OWASP recommends deny by default and checking permissions on every relevant request. Reference [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 8.2. Check where sufficient business data is available

A gateway can verify credentials and permission groups, but often does not know whether the caller may edit that exact course. The business layer or corresponding policy component must check the object, tenant, relationships, and state.

Hiding the “Publish” button is only UX. Clients can still send direct requests. Permission checks must live on the server, covering every entry point performing the same sensitive action.

### 8.3. Lists and searches also need scope

Do not protect only single-object read endpoints. List, export, analytics, and search APIs can expose out-of-scope resources if only a generic permission is checked.

Tenant/relationship conditions should be applied properly in queries or guaranteed filtering mechanisms. Total counts, pagination, and derived fields also need the same scope; filtering a few rows on the frontend is insufficient.

### 8.4. Check close to the actual action

An allow decision at resource-read time may no longer hold if state or grants change before write time. For sensitive operations, consistency rules are needed for the window between check and use.

Transactions, locks/resource versions, and condition checks at update time can be used. Locking a resource row does not automatically lock external grant sources; if policy is distributed, design additional handling for versions and state changes per risk requirements.

## 9. Java example: method-level permissions and business scope

Suppose the application uses Spring Security Method Security. First, enable the corresponding annotation mechanism:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodAuthorizationConfiguration {}
```

A course-publishing service can combine a general permission check with an object-level check:

```java
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CoursePublishingService {
    private final CourseRepository courses;
    private final CurrentActor actors;
    private final CoursePublishPolicy publishPolicy;

    public CoursePublishingService(
            CourseRepository courses,
            CurrentActor actors,
            CoursePublishPolicy publishPolicy) {
        this.courses = courses;
        this.actors = actors;
        this.publishPolicy = publishPolicy;
    }

    @PreAuthorize("hasAuthority('course.publish')")
    @Transactional
    public void publish(UUID courseId) {
        Actor actor = actors.requireAuthenticated();
        Course course = courses.findForUpdate(actor.tenantId(), courseId)
                .orElseThrow(() -> new AccessDeniedException("Access denied"));

        publishPolicy.requireAllowed(actor, course);
        course.publish();
        courses.save(course);
    }
}
```

`Actor`, `Course`, the repository, and the policy are illustrative domain types the project must define. `CurrentActor` obtains the subject from the authenticated context, not from a client-supplied body. `findForUpdate` must be implemented per the exact tenant and data-store transaction semantics.

In the example, the object policy may simultaneously require:

- The actor belongs to the right tenant and has an assigned scope covering the course.
- The publish grant is active at evaluation time.
- The content is in a business state eligible for publishing.
- Author/approver separation rules are satisfied if required by the product.
- The authentication context is sufficiently strong or fresh if the operation is classified as sensitive.

`hasAuthority('course.publish')` is only one check layer. It does not infer owner, tenant, or the actor's relationship to the course. Authorities must also be mapped from a trusted source, never accepted from the request as a self-declared list of rights.

In common default configurations, `hasRole` uses the role prefix convention whereas `hasAuthority` matches the exact specified authority. Avoid confusing `ROLE_EDITOR` with business permissions. See [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

Annotations rely on the framework's proxy/advisor mechanism. Directly calling a self-instantiated object or self-invoking within the same object may bypass the protection path unexpectedly. Do not assume every unannotated method is denied simply because Method Security is enabled; clear configuration and service boundaries are required.

The snippet does not by itself resolve concurrent permission revocation in a remote policy store. The course transaction protects the data the transaction actually manages; consistency with external grants must be designed separately.

## 10. Workload identity, delegation, and background jobs

### 10.1. Machine identities also have privileges

A service reading the course catalog should not implicitly use an administrative database account. A publishing pipeline may need write access to artifacts in a specific scope, without needing to read all learner data.

Short-lived credentials help manage lifecycle, but do not make an overly broad permission set safe. Restrict the workload identity, actions, resources, and trust relationships required to obtain credentials.

### 10.2. Distinguish caller permissions from service permissions

A service holding data access rights to perform its duties does not mean every caller of that service inherits all those rights. If a service uses its own privileges without checking the caller's request, it can be exploited to perform privilege escalation.

For example, an export endpoint may use a workload identity to read data, yet must still check which tenant/classes the actor is permitted to export. Do not take a client-sent `tenantId` and let the service read arbitrarily using its own broad rights.

### 10.3. Deferred tasks need clear permission semantics

A request submitted today may be processed by a worker minutes later. Define whether the task uses a decision recorded at intake time or must re-check permissions at execution time, per business nature.

For sensitive operations requiring fast revocation, design checks close to execution time. A message with `requestedBy=u-104` is not by itself proof of authorization; message origin, sender identity, and action scope must be verified.

Do not unnecessarily forward long-lived user credentials into queues. If separate delegation or capabilities are used, constrain the exact resource, lifetime, audience, and actions per the chosen model.

## 11. Privilege escalation and foundational flaws

### 11.1. Horizontal and vertical escalation

Horizontal privilege escalation is accessing another subject's resources outside permitted scope, such as a learner viewing another learner's submission. Vertical privilege escalation is performing higher-privilege functions, such as a learner self-assigning an instructor role.

The two can interact: horizontal access to a sensitive object can enable changing credentials or privileges. Never treat tenant/owner checks as less critical just because the action is only `read`.

### 11.2. Permissions that manage permissions

Role assignment, policy modification, API key creation, identity linking, and MFA resets must be analyzed as privileges capable of altering control. Do not assume “manage user profile” includes all of these operations.

Someone authorized to assign a role should only be allowed to assign roles and scopes within defined authority. Check both the recipient and the consequence of the grant, not merely whether the caller holds a permission named `role.assign`.

### 11.3. Accepting excessive data from clients

A profile update endpoint meant only to edit display names that binds the entire account object can inadvertently accept `roles`, `tenantId`, or `mfaBypass`. Use explicit DTOs/update scopes and server checks, rather than relying on the UI omitting those fields.

### 11.4. Separate authentication from authorization

A validly signed token, successful MFA, or successful SSO authentication provides identity/context basis per the respective mechanism. Those outcomes are not grants for every business operation.

Similarly, a role claim from an issuer untrusted for this tenant does not become a local authority. Mapping and binding must follow established trust relationships.

## 12. Auditing, review, and privilege operations

For sensitive grants, the chain should be traceable: who requested, who approved, what privilege, what scope, when effective, who used it, and when revoked.

Illustrative internal decision event:

```text
event_type=AUTHORIZATION_DECISION
tenant_id=tenant-7
subject_id=u-104
action=course.publish
resource_id=c-301
decision=DENY
reason_code=OUTSIDE_ASSIGNED_RESOURCE_SCOPE
policy_version=course-publishing-v3
request_id=req-internal-id
```

Internal reasons aid investigation, but public responses need not expose resource existence, sensitive role names, or policy contents. Choose the response contract according to context and recipient authority.

Do not log credentials, tokens, secrets, or entire sensitive resource payloads. Audit read and edit permissions must also be protected; holders of business privileges must not implicitly be able to delete traces of their own privilege usage.

Periodic reviews should cover both users and workloads, direct and group grants, temporary privileges that did not expire properly, and indirect privileges. A list of “who belongs to the admin role” is rarely enough to understand full control over the system.

Useful metrics include long-unused grants, grants lacking a valid owner/approval, privileges persisting after a task ends, and revocation latency at enforcement points. Non-usage is a signal for review, not by itself sole grounds to delete a necessary standby role's privileges.

## 13. Applied scenario and decision matrix

Lan has `course.publish` in tenant-7 and is assigned course c-301. Minh also holds that permission but is assigned only c-302. Both have logged in validly.

| Request | Expected decision under illustrative policy |
| --- | --- |
| Lan publishes approved c-301, grant valid | May allow if other conditions are met |
| Lan publishes unapproved c-301 | Deny due to business state |
| Minh publishes c-301 | Deny due to outside assigned scope |
| Lan publishes course in another tenant | Deny due to wrong tenant scope |
| Lan self-grants `course.publish` to someone else | Deny without separate delegation authority |
| Export workload reads all tenants due to DB connection | Deny unauthorized scope; connectivity is not a business grant |
| User's role is revoked while token holds old claims | Handled per current-permission mechanism and designed revocation bounds |

Describe the privileges needed for three tasks: an instructor editing an assigned course, an approver publishing content during a shift, and a workload exporting a single-tenant report. For each task, specify the action, resource, conditions, validity window, grant source, indirect privileges, and where revocation is enforced.

A good privilege model must explain why a request is permitted and where it is bounded. A role name or a standalone “logged in” flag does not adequately answer those two questions.
