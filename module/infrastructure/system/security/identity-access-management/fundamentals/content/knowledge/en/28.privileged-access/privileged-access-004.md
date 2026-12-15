# Just-in-Time Privilege: Granting Privileges Right When Needed

## 1. The Problem of Standing Privileges

An operations engineer may only need production administrative permissions for a short period to handle an incident. If those permissions are always active, compromising the account at any point can become a privileged access path.

**Just-in-time privilege**, often written as **JIT privilege**, is the practice of granting or activating permissions only when there is a valid need, within a defined scope and duration, and terminating the permissions once the need or time limit ends.

For example, Linh is on call for payment system operations. Linh's daily account can view basic operational information. When needing to restart a production service to resolve an incident, Linh requests temporary permission for that exact service and action. After the granted window, the temporary permission must no longer be accepted by the resource.

JIT reduces the duration a principal holds active privileges. It does not by itself guarantee the granted permissions are minimal, that actions are safe, or that the account cannot be abused while permissions are active. Therefore, designs must combine time limits with permission scope, activation conditions, and enforcement mechanisms at the resource.

## 2. How Does JIT Differ from Least Privilege and Temporary Permissions?

| Concept | Question addressed | Example |
| --- | --- | --- |
| Least privilege | Which actions and resources does the principal need? | Only allow restarting service A, not reading all secrets |
| JIT privilege | When are those permissions active and for how long? | Activate permission for one incident response for 20 minutes |
| Just-enough access | What operational scope suffices for the task? | Provide a narrow maintenance function instead of a full-host admin shell |
| Short-lived credential | How long is the authentication credential usable? | Token with a short lifetime |

System-wide administrative permissions existing for 20 minutes are still very broad during those 20 minutes. A rapidly expiring token does not create JIT either if the account can continuously obtain new tokens with standing administrative permissions without evaluating activation need.

Conversely, a JIT mechanism may use temporary group membership, a time-limited grant, a brokered administrative session, or credentials issued specifically for a task. Evaluate the actual outcomes of permission issuance and revocation, not merely the product's label.

## 3. Separating Eligibility from Active Permissions

In many models, a person is **eligible to activate** a role without yet holding active permissions for that role.

- **Eligibility:** policy defining which principals may request or be considered for activating a permission.
- **Activation or active grant:** a specific decision allowing permission usage within a given context and duration.

For example, Linh belongs to the operations on-call team and has eligibility for payment service maintenance permissions. When not activated, the account cannot invoke production maintenance functions. When a request is approved, the system creates a grant applying only to the service being handled.

Eligibility is also sensitive data because it opens the path to receiving privileges. It must be managed along with personnel lifecycles, on-call duties, and job scope. An employee who has transferred teams should not retain eligibility indefinitely just because no grant is currently active.

Removing eligibility and ending an active grant can be two separate operations. The system must specify how already-activated permissions are handled if a person loses eligibility mid-task.

## 4. Describing a JIT Permission Clearly

A request like "give me admin rights for a bit" is not specific enough to check or enforce. Specific components must be defined.

| Component | Meaning | Conceptual example |
| --- | --- | --- |
| Principal | Who will use the permission? | Linh's personal account |
| Role or action set | What can be done? | Restart service via a restricted maintenance function |
| Resource and environment | Where does the permission apply? | Service `payment-api`, production |
| Purpose | Why is the permission needed? | Handle incident `INC-204` |
| Validity window | When does it start and end? | From 14:00 until before 14:20 per trusted system clock |
| Conditions | What must be met upon grant and use? | Valid eligibility, appropriate step-up authentication, request approved |
| Permission termination | Which mechanism prevents use after expiration or revocation? | Resource policy checks grant and session state as designed |

A purpose or incident ID supports accountability, but does not prove a request is valid on its own. A user-entered incident ID must be verified through an appropriate workflow if the system uses it as a decision condition.

Role names alone are also insufficient to understand actual permissions. You must know which actions are included, what other inherited permissions exist, and whether it can create persistent access paths.

## 5. Lifecycle of an Activation

A general flow may include the following steps. This is a conceptual model, not a mandatory identical workflow for every product.

```mermaid
flowchart TD
    A[Request permission with specific principal and scope] --> B[Check eligibility and policy]
    B --> C{Eligible?}
    C -->|No| D[Deny and log reason]
    C -->|Yes| E[Step-up authentication or approval if required by policy]
    E --> F{Approved?}
    F -->|No| D
    F -->|Yes| G[Activate bounded grant]
    G --> H[Resource authenticates and checks permission]
    H --> I[Expire or revoke early]
    I --> J[Terminate effectiveness and handle related sessions]
    J --> K[Verify and store evidence]
```

### 5.1. Request

Requests must tie to the principal that will use the permission, role, resource, environment, and duration. The system should not trust a self-declared username field when the actual authenticated identity is someone else.

If a service submits a request on behalf of a user, keep the intermediary service identity and the represented user distinct. This prevents callers from arbitrarily requesting permissions for another principal.

### 5.2. Evaluation and Acceptance

Policies may use eligibility, on-call duties, device state, authentication level, resource type, and action risk. Depending on the case, decisions may be automated or require review by an authorized person.

Manual approval is not a mandatory defining property of JIT. What is mandatory by design is that the grant decision has a clear basis and is enforced within the exact scope. For sensitive permissions, separating requester from approver helps reduce conflicts of duty.

### 5.3. Activation

After acceptance, the system applies the grant or opens a session per the chosen mechanism. Approval time and the time permissions actually become active may differ; the design must state from where the duration is calculated.

If a request was approved for read permission on resource A, changing the request content to administrative permission on resource B must invalidate the old decision or force re-evaluation. Approvals must bind to the accepted content, not merely a generic request ID.

### 5.4. Usage and Termination

Resources still need to verify identity and permissions when processing actions. When a grant expires or is revoked early, the system must terminate usability per the stated objective and verify effectiveness at relevant points.

Moving an orchestration record to an expired status is insufficient if the resource still accepts previously created credentials or sessions.

## 6. Implementation Approaches and Accompanying Conditions

| Approach | How permissions activate | Issues to check |
| --- | --- | --- |
| Temporary membership or role assignment | Add principal to group or role, then remove at deadline | Sync latency, caches, and credentials holding permissions captured at issuance |
| Time-limited grant at authorization point | Resource or decision engine checks grant during handling | Clocks, availability, caches, and whether all access paths go through checks |
| Brokered administrative session | Open a session with controlled scope and duration | Direct access paths that could bypass; how sessions and related processes terminate |
| Temporary credential | Issue credential following JIT decision | Scope, re-issuance capability, lifetime, and early revocation |

No single approach fits all resources. A system may combine approaches, such as a time-limited grant at the IAM layer and a restricted brokered administrative session.

What matters is identifying the final enforcement point. If the user still holds a standing administrative key to access the same resource directly, closing a JIT session does not remove that access path.

## 7. Time Limits Must Take Effect at the Resource

### 7.1. Use Time from a Trusted Source

Start and end times of permissions must be determined or verified by the enforcing system. The requester's browser clock is not an authoritative source for deciding whether a grant remains valid.

An illustrative rule might be:

```text
Permission is active only if:
  grant has been activated
  grant has not been revoked
  start_time <= current_time < end_time
  principal, action, and resource all match the grant
  other mandatory conditions remain satisfied per policy
```

The rule above illustrates logic only. The system must also handle clock skew, update propagation delays, and time-zone representation. Users should see understandable deadlines, while enforcement decisions must use consistently interpreted timestamps.

### 7.2. Tokens Can Retain Traces of Old Permissions

Suppose a grant is valid from 14:00 to 14:20. A token is issued at 14:19 with permissions captured inside the token and a lifetime until 15:19. If the resource only checks the signature and token expiration without rechecking the grant or revocation status, permissions may continue to be accepted after 14:20.

In that model, an appropriate design is needed to bind credential validity to the grant or have the resource re-evaluate permissions. You cannot conclude permissions ended solely because the role assignment was removed at 14:20.

Conversely, a resource checking the current grant for every action may behave differently. Understand the actual mechanism rather than assuming all tokens or all role mechanisms share the same revocation behavior.

### 7.3. Existing Sessions Also Need a Policy

A shell session, database connection, or administrative channel may have been established while permissions were active. When the JIT window ends, the system must define whether to close the session, block new commands, re-evaluate permissions, or apply another mechanism.

Closing a connection does not guarantee all launched jobs are rolled back or terminated. For example, a background task started by the user may continue per the target host's mechanism. Managing spawned processes or jobs must be examined separately when the objective requires it.

## 8. Example: Maintenance Permission on a Production Service

Linh needs to restart `payment-api` to resolve an incident. Suppose the system has a dedicated maintenance function designed to allow only restarting the selected service. It does not provide permission to modify all deployment configurations or an administrative shell.

A conceptual grant can be described as follows:

```yaml
subject: human:linh
action: service.restart
resource: production/payment-api
purpose: INC-204
startsAt: '14:00'
endsAt: '14:20'
```

This is an illustrative description, not configuration for a specific platform. An actual system must have dates, time zones or full timestamps, and verified identifiers; the hour values above are only to make the scenario easy to follow.

Expected results:

| Scenario | Decision per illustrative grant |
| --- | --- |
| Linh requests restarting `payment-api` at 14:05, all other conditions met | May be allowed |
| Linh requests restarting another service | Denied because out of resource scope |
| Linh requests reading secrets or editing IAM policies | Denied because out of action scope |
| Another person copies the grant ID and calls | Not treated as Linh merely by knowing the grant ID |
| Linh calls after the end time | Not accepted under this grant |
| Grant is revoked early due to detected risk | Handled per designed and verified revocation mechanism |

If the platform only has a very broad configuration-editing permission, renaming that permission to `service.restart` does not make it narrower. A mechanism that genuinely restricts the operation is needed, or the actual permission scope must be acknowledged when assessing risk.

After usage, logs must correlate the JIT request, grant decision, grant, actions at the resource, and termination of effectiveness. Only then can you distinguish what Linh was granted from what Linh actually did.

## 9. Step-Up Authentication and Approval Must Bind to the Exact Request

JIT often accompanies step-up authentication for privileged actions, yet authentication and authorization remain two separate decisions. A strongly authenticated user may still be ineligible to receive a specific administrative role.

If policy requires authentication close to activation time, the system must verify appropriate authentication evidence. A client-sent string like `mfa=true` cannot replace results confirmed by a trusted source.

Similarly, approvers need to know which principal, which action, which resource, and for what duration they are approving. If they see only a generic "Approve admin access" prompt, scope assessment easily becomes inaccurate.

Several principles to enforce per policy include:

- Approvers have authority for the right resource type and scope.
- Modifying approved content while keeping the old decision is not allowed.
- Old decisions cannot be replayed to create a new grant outside permitted conditions.
- Users cannot self-increase duration or switch to a broader role through a request parameter.

Extension is also a permission-granting decision. Refreshing a login session or reopening a browser should not automatically restart the privileged window. If the work needs more time, policy must state extension conditions and total time limits, if any.

## 10. Reducing Active Permission Time Without Leaving Persistent Permissions

A grant lasting only a few minutes can still be used to create a long-lived access path if its scope is too broad. For instance, a permission allowing key creation, access policy changes, or creation of another administrative account can leave effects after the initial grant expires.

Therefore, consider both **direct permissions** and **capabilities to create derived permissions or access mechanisms**. JIT limits the usage window of the initial grant; it does not automatically delete objects or changes created during that window.

When designing permissions for a task, ask:

1. Can the principal further delegate or grant permissions to another identity?
2. Can the principal create long-lived credentials or retrieve another secret?
3. Can the principal modify audit mechanisms or permission enforcement paths?
4. Can the task be performed with a narrower function?

Not every administrative permission can be completely split into tiny pieces. When broad permissions must be granted for practical work, know that scope and track resulting changes rather than treating short duration as sufficient to eliminate all long-term impacts.

## 11. JIT for Workloads and Automated Tasks

JIT privilege does not apply only to humans. A deployment pipeline may need permission to modify a production service for the duration of a single deployment, then terminate the permission when the job completes.

Workloads usually cannot wait for interactive MFA on each API call. Grant decisions can rely on evidence and policies of the automated system: pipeline identity, execution environment, job context, and approved deployment scope.

These attributes must come from appropriately trusted sources. If a pipeline merely self-declares `environment=production` or `approved=true`, the system lacks grounds to grant production privileges. Anyone permitted to edit the pipeline or spoof the runtime environment can also affect the permission path, so administration permissions over automation infrastructure must be reviewed alongside JIT design.

A sound model must keep the executing workload identity separate from the trail of the human or process that approved the deployment. After the job finishes, halting new issuance and handling still-valid credentials must be clearly defined.

## 12. When Granting or Revocation Fails

JIT depends on components that evaluate, grant, and enforce permissions. Both activation failures and permission-termination failures must be handled.

| Situation | What needs to be defined |
| --- | --- |
| Activation request times out | Was the grant created or not; avoid duplicate creation on retry |
| Issuer created grant but resource has not synced | When permissions take effect and what information the user receives |
| Permission removal job fails | Where the grant remains usable; how to detect and handle |
| Resource uses stale decision cache | Latency bounds and early revocation capability |
| Approval system is unavailable | How to maintain operations per policy without auto-granting broad rights to all requests |

An expiration mechanism at the enforcement point can reduce reliance on a background cleanup job running on time, but actual deployment still needs verification. If permissions only expire when a background schedule removes membership, failures in that schedule can extend the privilege window unexpectedly.

Emergency access, often called break-glass, needs a separate design with scope, eligible users, credential protection, logging, and post-use review. This is not a reason for everyone to keep an unmanaged standing administrative key outside the JIT mechanism.

## 13. Auditing and Verifying Effectiveness

Events that must be linkable include request, condition check results, step-up authentication if applicable, acceptance decision, activation timestamp, actions at resource, extensions, and termination of effectiveness.

A conceptual record might include:

```text
request_id: jit-684
subject: human:linh
resource: production/payment-api
action: service.restart
decision: approved
grant_id: grant-915
policy_version: maintenance-policy-8
activation_result: active
termination_verification: recorded_separately
```

Tokens, passwords, or private keys do not need to be logged to achieve traceability. Retain enough identifiers and decision info to reconcile events without exposing credentials.

Evaluating a JIT mechanism should test actual behavior, such as:

- Prior to activation, the principal cannot perform the privileged action.
- During the window, only the exact principal and granted scope are accepted.
- Altering approved content or replaying decisions does not grant unintended permissions.
- After expiration or revocation, related access paths no longer accept the permission per design goals.
- Credentials, sessions, and derived changes are handled per published policy.

The count of approved requests does not by itself measure privilege-reduction effectiveness. More useful data includes how long permissions are actually active, scope of granted permissions, lingering grants, revocation latency, frequency of emergency path usage, and instances where temporary permissions created persistent permissions.

## 14. Mistakes to Avoid

| Mistake | Problem created | Remediation approach |
| --- | --- | --- |
| Granting broad admin rights for a few minutes and calling it least privilege | Impact scope remains massive during that window | Combine JIT with just-enough permissions for actions and resources |
| Placing time limits only in the request UI | Resources may not enforce those limits | Check time and state at appropriate enforcement points |
| Tokens or sessions far outlive grant deadline | Permissions continue to be accepted after record expires | Bind validity or re-evaluate permissions per actual mechanism |
| Keeping direct admin paths outside JIT | Principals can bypass activation workflows | Manage all privileged access paths comprehensively |
| Removing eligibility and assuming current grant is gone | Active permissions may remain unrevoked | Handle eligibility and active grants explicitly |
| Allowing resource edits after approval | Old decision can be applied to another target | Bind decision to request content and recheck on change |
| Allowing infinite extensions without re-evaluation | Temporary privilege becomes standing in practice | Define extension conditions and track usage duration |
| Logging only permission grants without verifying termination | Unknown whether permissions actually lost effectiveness | Retain revocation evidence and behavior at resources |

## 15. Key Takeaways

JIT privilege reduces standing privileges by binding active permissions to specific needs, scopes, and time limits. Eligibility, activation decisions, credentials, and effectiveness at resources are distinct layers that must be separated and properly linked.

A JIT mechanism is valuable when the principal has no permission before it is needed, can use only appropriate permissions within the approved window, and retains no unintended access path after the window ends. Time limits must accompany least privilege, session management, and auditing across the entire grant lifecycle.
