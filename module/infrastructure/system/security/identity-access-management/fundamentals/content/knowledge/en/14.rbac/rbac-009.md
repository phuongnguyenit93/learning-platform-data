# Temporary role — Time-bound roles in RBAC

## 1. What is a temporary role?

In RBAC, a role is a set of permissions representing a group of duties. **Temporary role** generally refers to a subject being permitted to use a role during a bounded time window or limited activation period. Once time conditions or business conditions are no longer met, that temporary grant path must no longer permit access.

For example, an instructor normally only edits drafts. During a release shift, that person activates the `COURSE_RELEASE_OPERATOR` role for a specific course for 30 minutes. After the end time, new requests relying on this activation must be denied.

It is not necessary to create and delete a new role definition for every usage. The temporary aspect usually sits on the **subject–role assignment** or the **activation of that assignment**, while the role definition remains stably managed in the catalog. Editing the permission set of a shared role to temporarily grant access to one person can accidentally open that permission to every other member of the role.

Temporary roles reduce standing privilege lifetime and tie privileges to concrete needs. However, "only valid for 30 minutes" does not make an overly broad permission set appropriate. You still need to select the right actions, tenant, resources, usage conditions, and grantee.

In an IAM platform, this design connects directly to authentication at activation, session management, account lifecycle, RBAC, privilege governance, workload identities, and auditing. The value of a time limit depends on where permissions are enforced, not solely on a countdown timer in an admin UI.

## 2. Distinguishing role, assignment, eligibility, and activation

The following objects can exist independently in an IAM design:

| Concept | Meaning | Example |
| --- | --- | --- |
| Role definition | Permission set and business meaning of a role | `COURSE_RELEASE_OPERATOR` has publish rights in a defined scope |
| Assignment | Relationship granting a role to a subject in a scope | Lan is assigned the role in tenant A |
| Eligibility | Condition or entitlement to request activating a role | Lan is permitted to request activation during on-call week |
| Activation | A session-scoped or time-bounded allowance to use the role after passing policy | Usage window from 10:00 to 10:30 |
| Credential/session | Medium carrying identity or access context | Access token, application session, or workload credential |

Someone who is **eligible** does not necessarily hold usable permissions yet. They may need step-up authentication, a justification, approval, and activation. Conversely, a time-bound active assignment may be usable within its given window without a separate activation step, depending on the product model.

Microsoft Entra PIM is a product example distinguishing eligible from active assignments, alongside time-bound assignments and time-bound activations. Exact terminology and capabilities depend on the vendor; this lesson uses them to explain design models without assuming every IAM has identical APIs or states. Reference: [Microsoft Learn — What is Privileged Identity Management?](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure).

Two time windows must be distinguished:

```text
Eligibility window:   during what period may activation be requested?
Activation window:    during what period may permissions actually be used?
```

For example, Lan is eligible for one week, yet each activation is capped at 30 minutes. Do not use the one-week window as the lifetime of an access token carrying the privilege, nor treat eligibility as equivalent to being active all week.

Products may differ regarding activations started near the end of an eligibility window. In this lesson's illustrative design, an activation must not extend past the end of eligibility; that is a policy choice that must be explicitly enforced.

## 3. Temporary access must bound both time and scope

A request for a temporary role should be able to specify:

```text
Subject:          user-17, active account
Role:             COURSE_RELEASE_OPERATOR
Tenant:           tenant-A
Resource:         course-301
Task:             publish approved course version
Active window:    from server-confirmed start up to at most 30 minutes
Conditions:       task remains valid, satisfies activation policy
Early revocation: permitted if task is cancelled or anomalies appear
```

These IDs and durations are examples only. No single 30-minute number fits all operations. Durations should derive from sensitivity, time needed for the task, revocation capability, and credential usage.

Effective scope can be understood as the intersection of relevant bounds:

```text
Actual permissions during activation
    = capabilities allowed by the role
      bounded by granted assignment and scope
      bounded by time and current state
      bounded by object policy and business constraints
```

This is a design interpretation, not a standard policy-combining algorithm for every engine. If the system also has explicit denies, organizational conditions, or ACLs, apply the defined combining semantics.

Do not grant all of `PLATFORM_ADMIN` for one hour just to troubleshoot an error in one course. Narrowly scoped functional roles and resource-narrow scopes reduce blast radius if the account or credential is abused during the active window.

Temporary permission to publish also does not automatically include creating API keys, modifying roles, resetting MFA for others, or creating an account with standing privileges. Those capabilities can turn short-lived access into persistent backdoors outlasting the activation.

## 4. Lifecycle of a temporary role grant

A workflow may pass through the following stages:

```mermaid
flowchart TD
    A[Eligible to request role] --> B[Submit request with scope and duration]
    B --> C[Check policy and approval if needed]
    C --> D{Approved?}
    D -- No --> E[Reject request]
    D -- Yes --> F[Prepare or schedule activation]
    F --> G[Enable use when validFrom arrives and conditions hold]
    G --> H[Perform task within scope]
    H --> I[Expire or proactively deactivate]
    G --> J[Revoke early]
    F --> K[Cancel before taking effect]
```

### 4.1. Request and approval

The client may propose a role, resource, and duration. The server must check that the requester holds appropriate eligibility, the requested role falls within requestable scope, and duration does not exceed policy.

If approval is required, the approver must hold authority for that exact role and scope. Plausible-sounding justification text is not proof of authorization. Under separation-of-duties rules, the requester must not self-approve using another role contrary to policy intent.

Approval decisions should bind to the approved content: subject, role, tenant, scope, time window, and relevant policy version. If the request is modified after approval, do not reuse the old approval for the new scope.

### 4.2. Approved does not mean already active

A request approved at 09:00 might only be scheduled to start at 10:00. If a service sees `approved=true` and allows access immediately, it has bypassed the validity window.

Activation can also depend on an active account, an uncancelled task, and policy authentication checks. Design must distinguish "approved," "provisioned/ready," and "currently usable right now."

### 4.3. Expiration must not depend on a cron job running to the second

A background job may update stored status from `ENABLED` to `EXPIRED` for cleanup and display. Yet enforcement points still need to check validity timestamps when evaluating permissions.

If cron lags by five minutes while the API checks only the `ENABLED` flag, temporary privileges can linger unintendedly. Once `now >= validUntil`, that grant path must cease to be effective per policy time conventions, even if the background job has not renamed the state yet.

Do not delete all assignment records upon expiration. History may need to be preserved to explain who held access during which windows; operational state and audit retention policies must be managed separately.

## 5. Data model and time semantics

An illustrative internal record:

```json
{
  "assignmentId": "temp-role-842",
  "subjectId": "user-17",
  "tenantId": "tenant-A",
  "roleId": "COURSE_RELEASE_OPERATOR",
  "resourceScope": { "courseIds": ["course-301"] },
  "validFrom": "2026-11-26T03:00:00Z",
  "validUntil": "2026-11-26T03:30:00Z",
  "state": "ENABLED",
  "requestReference": "request-503",
  "approvalReference": "approval-291",
  "policyVersion": "release-activation-v4"
}
```

This is hypothetical data for illustration, not a real issued grant. 03:00 UTC corresponds to 10:00 in UTC+07:00. APIs can accept timestamps with offsets and normalize them to an absolute instant; avoid storing bare strings like "10 AM" lacking date or timezone.

### 5.1. Use half-open intervals

An easy-to-enforce convention is `[validFrom, validUntil)`: inclusive of start time, exclusive of end time.

| Server time, UTC | Validity under this example's time condition alone |
| --- | --- |
| 02:59:59 | Not yet effective |
| 03:00:00 | Becomes effective |
| 03:29:59 | Still within validity window |
| 03:30:00 | Expired |

Passing the time condition does not mean the entire request is allowed. The assignment may be revoked, the account locked, or the resource out of scope.

### 5.2. The server decides grant instants and upper bounds

Do not treat the browser clock as sufficient basis for permission checks. The server needs a managed time source, and distributed components need clock-skew tolerances compatible with system requirements.

In the illustrative design, the end time can be capped by:

```text
activationEnd = min(
    activationStart + approvedDuration,
    activationStart + policyMaximumDuration,
    eligibilityEnd,
    assignmentEnd,
    taskDeadline if policy uses this limit
)
```

Apply only limits that actually exist in your model. The resulting window must be valid with positive duration; if approval arrives after the deadline, do not issue an already-expired activation.

Any clock-skew tolerance, if used, must be treated as part of time semantics. Arbitrarily adding a few minutes to every request can extend actual privilege duration beyond what approvers and users understood.

### 5.3. Role changes during an active window

If a role definition receives an extra permission while a temporary assignment is active, should the active user receive the new permission? There are at least two design options: use the current definition, or bind activation to an approved version/permission set.

There is no universal answer for every product. Choose semantics explicitly, assess impact, and enforce consistently. If approval rested on an initially narrow permission set, silently expanding the role can exceed approved scope.

## 6. Controls at activation time

A system may require supplemental authentication or sufficiently fresh authentication when activating privileges. Authentication results must bind to the right subject and context; an `mfaDone=true` flag in the request is not proof.

MFA does not replace eligibility, tenant, scope, or approval checks. Someone who completed MFA can still request an unauthorized role or request access to another tenant's resources.

To prevent duplicate grants on retries, the activation API can use an appropriately scoped idempotency mechanism. Resubmitting the same request should not accidentally create multiple activations with different windows or stack durations. That mechanism must still verify the actor and request contents, never treating a client-provided key as proof of permission.

If concurrent activation limits or conflicting-role activation bans exist, checking and creating activations must be protected from race conditions. Two simultaneous requests must not both pass checks against stale state and create a forbidden combination.

A created activation also needs its own identifier for auditing and targeted revocation. Do not use a bare role name to delete all assignments when the goal is ending a single person's activation.

## 7. Java example: checking a temporary assignment

The following code uses Java 17 or later to illustrate a time-bound role check gate. Each assignment applies to exactly one resource. Actor, assignment, and resource metadata are loaded by the server from trusted sources; `requiredRoleId` is selected by the feature's policy.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class TemporaryRoleGate {
    public enum State {
        PENDING,
        ENABLED,
        REVOKED,
        CANCELLED
    }

    public record Actor(String subjectId, boolean active) {
        public Actor {
            Objects.requireNonNull(subjectId);
        }
    }

    public record Resource(String tenantId, String resourceId) {
        public Resource {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(resourceId);
        }
    }

    public record Assignment(
            String assignmentId,
            String subjectId,
            String tenantId,
            String roleId,
            String resourceId,
            Instant validFrom,
            Instant validUntil,
            State state) {
        public Assignment {
            Objects.requireNonNull(assignmentId);
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(roleId);
            Objects.requireNonNull(resourceId);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(validUntil);
            Objects.requireNonNull(state);
            if (!validFrom.isBefore(validUntil)) {
                throw new IllegalArgumentException("Invalid validity range");
            }
        }
    }

    private final Clock clock;

    public TemporaryRoleGate(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean canUseRole(
            Actor actor,
            Resource target,
            String requiredRoleId,
            Assignment assignment) {
        if (actor == null || target == null
                || requiredRoleId == null || assignment == null) {
            return false;
        }
        if (!actor.active() || assignment.state() != State.ENABLED) {
            return false;
        }
        if (!actor.subjectId().equals(assignment.subjectId())
                || !target.tenantId().equals(assignment.tenantId())
                || !target.resourceId().equals(assignment.resourceId())
                || !requiredRoleId.equals(assignment.roleId())) {
            return false;
        }

        Instant now = clock.instant();
        return !now.isBefore(assignment.validFrom())
                && now.isBefore(assignment.validUntil());
    }
}
```

`State.ENABLED` in the example means the activation is provisioned to allow use during its time window. It does not mean current time is always valid. The final check still denies exactly at `validUntil`, even if the stored state has not transitioned to an expired state yet.

`Clock` is a server-controlled dependency. In tests, a fixed clock can verify before, at, and after both boundaries without actually waiting 30 minutes. Never pass a browser-asserted timestamp into permission evaluation.

The code only checks whether a role can be used from one specific assignment. It does not check whether the role definition contains the permission for the action being performed, does not execute approvals, and does not cover business constraints on the resource. The calling layer must combine those checks and actually halt processing if the result is `false`.

Never take JSON with matching fields from a request to construct an `Assignment` as proof of permission. The record only represents data; its constructor checks nulls and time ordering, not whether the issuer had authority to grant the role.

Comparisons inside the function rely on the passed-in snapshot. If the assignment store changed to `REVOKED` while the service still holds a stale `ENABLED` snapshot, the function cannot know that change on its own. Accurate early revocation also depends on state loading, cache invalidation, and system consistency bounds.

## 8. Role lifetime and credential lifetime are two separate things

### 8.1. A valid token does not guarantee the role is still effective

Suppose an activation ends at 10:30, yet an access token is valid until 11:00 and carries the temporary role's authority. If the resource server only checks signature and token expiration, the privilege may continue working until 11:00.

Two common design directions exist:

- Tokens carrying privileges are bounded in lifetime not to exceed the role window, combined with other necessary checks.
- Tokens identify the subject/session, while the resource server evaluates current assignments or permission context when performing operations.

Both directions can be combined. Bounding token lifetime to the role handles scheduled expiration, yet does not solve early revocation at 10:10. If fast revocation is needed, a corresponding mechanism at the enforcement point is required.

Do not assume every user token must terminate when a temporary role ends. The user may still need to use normal functions. Designs can separate the baseline session from privileged context or recompute current authorities, depending on architecture.

### 8.2. Refreshing must not resurrect privileges

An active refresh token or SSO session does not mean an activation is still active. When issuing a new credential, the system must re-evaluate necessary conditions before embedding privileges in that credential.

If role claims are blindly copied from the old token to the new token, temporary permissions can be extended endlessly through refresh chains. Similarly, token exchange or obtaining a derived credential must not drop scope bounds, time limits, or delegation provenance that policy must preserve.

An ID token used for sign-in should also not be treated as a general pass to call every privileged API. Applications must specify exact credential types and verification contracts for accessed resources.

### 8.3. Long-lived role definitions can still issue short-lived credentials

In cloud models, role definitions can stay stable while sessions using the role receive time-limited credentials. This is why "temporary role" should not be equated with "deleting the role after 30 minutes."

AWS describes temporary credentials issued by STS as having a limited lifetime and becoming unusable after expiration; obtaining new credentials still depends on permission to request them. This is an example of short-lived credentials, not proof that every application role automatically revokes the same way. See [AWS IAM — Temporary security credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html).

## 9. Early revocation, deactivation, and caching

### 9.1. Expiration, deactivation, and revocation

These three events can have different causes and handling paths:

| Event | Meaning in illustrative design |
| --- | --- |
| Expiration | Validity window ended on schedule |
| Deactivation | Usage period proactively ended before deadline |
| Revocation | Authorized party revoked access due to changing need or risk |

State names and organization may vary across products. What matters is knowing which event blocks continued permission use, where blocking takes effect, and after how long.

Locking an account because an employee left must also be reflected in authorization decisions. An unexpired assignment must never become an exception for an account no longer permitted to operate.

### 9.2. Updating only one admin record is not enough

A revocation operation may need to update the assignment, block new activations, notify policy caches, and handle related privileged sessions. If the goal is revoking one specific window, use the assignment/activation ID to avoid accidentally terminating other independent grants.

Decision caches need sufficient context: subject, tenant, resource, action or role, assignment, and related policy version. The TTL of an allow decision must not arbitrarily exceed `validUntil`; early revocation before that instant must still be handled.

If a system tolerates a maximum delay, that delay must be specified and verified along real access paths. The UI displaying "revoked" does not prove every resource server has stopped accepting the permission.

### 9.3. Revoking one grant path may not remove all permissions

A person can receive the same permission from both a temporary role and another standing role. When the temporary assignment expires, the permission persists via the standing path. This is not necessarily a timer bug; it may reflect overlapping permission grants.

When investigating why someone still has access, check direct roles, hierarchy, groups, supplemental grants, token snapshots, and the enforcement point itself. Distinguish "assignment A is no longer effective" from "the user no longer has any grant path for this action."

## 10. Open sessions and long-running tasks

### 10.1. Expiration does not automatically close all connections

An admin session, WebSocket, or long-lived connection may check permissions at open time. If the system never re-evaluates afterward, an expired role may not terminate the connection or block new commands over that connection.

Design needs to specify when to re-check, whether privileged session termination signals exist, and how to block new actions past expiration. Keeping a browser tab open should not keep privileges alive indefinitely.

Conversely, logging out the user's entire baseline session after every temporary role stint is not always required. You can terminate only the privileged context if architecture and policy allow.

### 10.2. Already-started operations need clear semantics

Suppose an export job starts at 10:29 and activation expires at 10:30. The system may check permissions at submission time, at job execution time, at sensitive read steps, or at artifact download time, depending on business rules.

Do not let these semantics emerge accidentally from how code happened to be written. For tasks requiring active rights throughout execution, jobs must have mechanisms to stop or re-check at appropriate checkpoints. For tasks allowed to finish after valid initiation, grant an explicit task-scoped authorization with clear bounds.

Cancelling a job also does not automatically roll back side effects that already occurred. Data recovery belongs to transaction design or compensating business logic, not an automatic property of temporary roles.

### 10.3. Artifacts have their own lifecycle

Downloaded files, exported reports, created credentials, or temporary download URLs can outlive the activation. Revoking a role does not erase information the user already received.

If a temporary role is used to produce sensitive artifacts, control download ability, storage lifetime, sharing, and derived privileges. In particular, never allow a short-term duty role to quietly create a long-lived credential capable of continuing the same privileges.

## 11. Renewal, re-granting, and workload identity

### 11.1. Renewal is a new authorization decision

If a task is incomplete, the user may need to request renewal. Renewal must re-verify required policy grounds, including account, task, scope, eligibility, cumulative duration, and approval if applicable.

Do not treat "about to expire" as automatic justification for extension. Unlimited auto-renewal can turn temporary access into standing access in a harder-to-spot form.

Extending before termination and re-granting after expiration can be distinguished. Even if both create a new activation, preserve links to the original request and history to explain actual usage duration. Do not overwrite history and erase milestones of previously effective access.

### 11.2. Workloads can also receive task-scoped roles

A release pipeline can receive a narrow role for the exact project or artifact during a run. The broker or credential issuer must verify workload identity, execution source, target, and matching delegation conditions.

Do not grant permissions solely because of a self-declared environment variable `environment=production`. Attributes used to grant roles must come from a source the system has grounds to trust for that purpose.

Self-rotating credentials do not make access disappear. If a workload can keep obtaining fresh credentials after the task ends, the access path persists even though each credential is short-lived. Terminate the right to obtain or refresh credentials alongside the task lifecycle.

### 11.3. Avoid delegation chains outliving original limits

A workload or user may spawn jobs or call downstream services while a role is active. If the target service uses its own permissions, verify the request is permitted under the delegation model rather than letting every caller inherit all of the service's rights.

When policy requires derived permissions not to exceed original limits, pass or retrieve original bounds and control subsequent credential/task issuance. Setting short lifetimes only at the outer layer while ignoring downstream layers does not enforce end-to-end limits.

## 12. Auditing and role lifecycle explainability

Audits must connect events: request, approval, activation, usage, renewal, expiration, or revocation. Logging only "added user to role" is insufficient to explain a temporary access window.

An illustrative event:

```text
event_type=TEMPORARY_ROLE_ACTIVATED
assignment_id=temp-role-842
subject_id=user-17
tenant_id=tenant-A
role_id=COURSE_RELEASE_OPERATOR
resource_id=course-301
valid_from=2026-11-26T03:00:00Z
valid_until=2026-11-26T03:30:00Z
approval_reference=approval-291
policy_version=release-activation-v4
request_id=req-960
```

When using the role, decision or business events should correlate to the justifying activation. On revocation, record who revoked, why, when, and which scope was processed.

Do not write tokens, credentials, or secrets into logs. Audits also need appropriate access controls and retention. Someone activating a temporary role for business tasks does not automatically gain permission to erase their own usage history.

Useful operational signals include: activations lacking valid linked tasks, temporary rights renewed repeatedly, usage past intended deadlines, revocation latency exceeding limits, and derived privileges persisting post-task. Investigate signals against system semantics; do not draw conclusions from a single UI flag.

## 13. Verification scenario matrix for implementation

Suppose policy requires an enabled assignment, matching subject, matching tenant, matching resource, active account, and current time within `[validFrom, validUntil)`.

| Scenario | Expected outcome for this temporary grant path |
| --- | --- |
| Eligible but activation not yet completed | Not yet permitted to use role |
| Approved but still before `validFrom` | Denied |
| Exactly at `validFrom`, other conditions met | Permitted to use role at assignment check layer |
| Exactly at `validUntil` | Denied even if stored state is still `ENABLED` |
| Within window but assignment was revoked | Denied once revocation state is enforced |
| Within window but account is locked | Denied per account policy |
| Role active in tenant A, request targets resource in B | Denied |
| Grant only for course-301, request targets course-302 | Denied |
| Token unexpired while activation ended | Do not use token as basis to extend temporary role |
| Refresh after activation ends | Do not copy expired privileges without fresh grounds |
| Temporary role expires while another standing role still grants permission | Evaluate remaining path; do not infer all permissions vanished |
| Background job runs after activation deadline | Handle per defined policy for execution time and job delegation |

Beyond normal cases, test when expiration jobs lag, cache invalidation messages arrive late, or two activation requests run concurrently. The goal is knowing whether the system preserves intended semantics across real execution paths.

## 14. Design exercise

Lan normally holds an editor role in tenant A. During an on-call shift, Lan is granted `COURSE_RELEASE_OPERATOR` for course-301 from 10:00 to 10:30. The publish API accepts tokens valid until 11:00; the system refreshes permission caches every five minutes.

Answer the following:

1. If the API only checks the role claim inside the token, can Lan continue publishing after 10:30? What enforcement changes are needed to match the granted bound?
2. If activation is revoked at 10:10, does the five-minute cache limit meet product requirements? What places besides this cache might still retain privileged context?
3. If status is only updated by a cron job every minute, what happens between 10:30:00 and the next cron run?
4. Lan requests a 30-minute renewal, yet eligibility ends at 10:40. Under this lesson's policy, how must the new activation's end time be capped?
5. If the role definition gains an API-key creation permission at 10:15, what semantics ensure the activation does not exceed the approved permission set?
6. An export is started at 10:29 and the file becomes ready at 10:35. Who may download the file, for how long, and under which authorization?
7. When activation ends, how do you determine whether Lan still holds publishing rights through another role or grant?

Temporary roles must be designed as a permission lifecycle with clear scope, states, and time bounds. Those bounds are meaningful only when related requests, sessions, credentials, and tasks are all handled under defined usage policies.
