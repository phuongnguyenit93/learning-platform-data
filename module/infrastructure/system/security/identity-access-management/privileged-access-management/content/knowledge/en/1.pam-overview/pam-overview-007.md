# Just-in-Time Access

## 1. Objectives and Context

In the **PAM Concepts** chapter, *just-in-time access* is a way to manage when privileges are active. Instead of leaving administrative accounts, service accounts, or workloads permanently holding high permissions, the system opens access only when a valid need arises, within a defined scope and timeframe.

For PAM, the goal is not merely granting permissions quickly. The goal is connecting **need → conditions → grant → usage → revocation → evidence**. This mechanism must work alongside least privilege, administrative operation limits, credential protection, session monitoring, and incident response processes.

After this lesson, you will be able to:

- Distinguish standing access, eligible access, and active access.
- Describe the lifecycle of a JIT request and identify when permissions truly end.
- Select time-bounding approaches suited to human accounts and service identities.
- Identify revocation failures, access paths bypassing JIT, and evidence to retain for audits.

## 2. What Is Just-in-Time Access?

**Just-in-time access (JIT access)** is a model in which access capability is granted or activated when business need and policy conditions are met, with a time limit, and then terminated via a designed mechanism.

Within PAM scope, the activated capability is typically permission to perform sensitive operations on a specific resource. For example: an engineer is activated to restart service A in production for 20 minutes to handle an incident.

This definition has three critical components:

1. **Conditional:** identity, task, resource, and related requirements must be checked.
2. **Bounded:** actions, target access, and duration are explicitly defined.
3. **Terminating:** permissions and related access mechanisms are handled upon expiration, cancellation, or policy mismatch.

The 20-minute limit in the example is an illustrative choice. Actual duration must fit the task, impact level, revocation capabilities, and target system mechanisms.

### 2.1. Three Permission States to Distinguish

| State | Meaning | Example |
| --- | --- | --- |
| Standing access | Permissions existing without needing a separate activation for the current task | Account permanently holds a production admin role |
| Eligible access | Identity can request or activate permissions when policy conditions are met | On-call engineer is eligible to request the operations role |
| Active access | Permissions are activated and usable within the allowed context | Operations role active until 09:25 on service A |

Eligibility itself is a sensitive permission requiring management. If a compromised account can activate a powerful role without proper constraints, removing standing privileges has not solved the whole problem.

Additionally, an identity may receive the same permission via multiple paths. Removing one JIT role does not remove equivalent rights obtained from another group, another policy, or another account that person still controls.

### 2.2. JIT Does Not Apply Only to Humans

For humans, the need may be incident handling or executing an approved change. For workloads, the need may be a deployment, a maintenance job, or a data processing task.

Both require clear identity, narrow scope, time limits, and evidence. Ways of validating need may differ: an engineer's request may require policy-based approval; an automated run may be authorized based on workload identity and pre-approved pipeline conditions.

## 3. What Problem Does JIT Solve?

Standing privileges create periods during which an account can use privileges even without a task needing them. When credentials leak, an account is compromised, or a user makes an error, those privileges are sitting ready to be used.

JIT reduces unnecessary active privilege windows and creates a checkpoint before granting access. It also helps tie a privileged use to a reason, an accountable person, and an approved scope.

However, JIT does not automatically guarantee actions taken are correct. Within the granted window, an account can still cause damage if permission scope is too broad or operation controls are missing. Thus, time limits must combine with execution capability limits.

| Control Question | Related Measure |
| --- | --- |
| Is this permission truly needed? | Privilege inventory, validating need and owner |
| What is strictly needed? | Least privilege and just-enough administration |
| When is it usable and for how long? | JIT and activation conditions |
| Through what means is access performed? | Appropriate identity, vault, credential, or broker |
| What was performed? | Session monitoring, API logs, and target evidence |
| Has access terminated? | Revocation, status checks, and handling remaining sessions |

An account with full permissions for a few minutes can still cause major impact. JIT reduces exposure time; overall risk reduction also depends on granted permissions and other control layers.

## 4. Conceptual Ways to Implement JIT

There is no single technical mechanism representing every JIT deployment. Depending on the platform, systems may activate roles, issue temporary credentials, create short-lived accounts, or control an access path.

| Implementation Approach | What Is Temporarily Changed | What to Verify Upon Termination |
| --- | --- | --- |
| Role or group activation | Account receives a permission set for the allowed window | Effective permissions, sync delays, issued tokens and sessions |
| Issuing short-lived credentials | Identity receives time-bound authentication material | Whether target checks expiration and whether sessions survive |
| Creating temporary accounts | An account is created for the task or run | Disabling or deleting the right account, handling related sessions and resources |
| Allowing access via broker | A connection path or session opens per policy | Ending session, blocking reconnection, and controlling alternate paths |
| Opening time-bound network access | A source can reach a target for a limited window | Closing network path and checking handling of already-established connections |

These mechanisms protect different layers. Opening a time-bound network path does not automatically make database permissions minimal. Short-lived credentials also fail to represent full JIT if continuously issued to an identity with overly broad rights without checking task conditions.

A design may combine multiple layers, but must specify which layer decides grant timing, which enforces bounds, and which proves termination.

## 5. Lifecycle of a JIT Request

### 5.1. Predefine Scope and Request Eligibility

Before accepting requests, maintain a catalog of permitted functions and resources. Each scope should have an owner, eligibility criteria, duration limits, and revocation mechanisms.

For example, "operate service A in production" must be concretized into permitted operations. Using only an "admin" label can cause requesters and approvers to interpret actual permissions differently.

Eligibility must be reviewed when personnel change duties, services change owners, or workloads retire. Avoid letting eligible activation lists grow forever over time.

### 5.2. Submit a Request Tied to a Task

A useful request typically includes:

- Initiating human or workload identity.
- Function to perform, target resource, and environment.
- Business justification or incident, change, or run ID.
- Needed permission duration and expected usage window.
- Executing identity if different from the requester.

The justification field should not be an arbitrary unverified text box. For tasks following change management, the reference ID should point to work matching the requested resource and scope.

### 5.3. Check Conditions and Approvals

The system evaluates the request against policy. Depending on context, conditions may include step-up authentication, on-call status, device posture, resource ownership, or approval from an authorized person.

Manual approval is not mandatory for every JIT activation. Standardized tasks may be auto-approved if identity and conditions are clearly verified. High-impact operations may require an independent approver per organizational policy.

An approval decision must bind to **the exact content reviewed**: actions, resources, environment, and duration limits. If the request changes substantially after approval, the system must re-evaluate per policy rather than reusing old approval for a new scope.

### 5.4. Activate and Confirm Permissions at the Target

Approval does not mean permissions are active yet. The executor may need to call an identity system, configure roles, issue credentials, or open a brokered session.

Notify readiness only when suitable evidence confirms granting succeeded. A "grant command sent" notice does not equal confirming "permissions are active". If the platform has policy propagation delays, status must reflect that.

At activation time, re-check conditions that could have changed: is the request still valid, has it been cancelled, is duration still sufficient, and is the scope still accurate?

### 5.5. Use Within Permitted Bounds

While permissions are active, the system must correlate activity with the corresponding activation. Users should not need to know or hold shared credentials if access mechanisms can execute without exposing those credentials.

If a service identity executes on behalf of a user, record both the initiator and the executing identity. Recording only the service account at the target can break the accountability chain.

### 5.6. Terminate, Revoke, and Close the Request

Permissions can end via expiration, early user completion, authorized cancellation, or security events requiring immediate revocation.

Revocation must address related layers: roles, issued credentials, tokens, sessions, connections, or access paths. Not every platform can terminate everything instantaneously. Designs must describe limits and mechanisms reducing remaining access duration.

Close the request only after confirming revocation outcomes per committed mechanisms. If revocation fails, apply a dedicated error state, alert, and assign an accountable handler; never treat a failure as successful closure.

## 6. State and Time Models

### 6.1. Separate Business States from Technical States

The model below is an example for thinking about design, not a mandatory state machine for every product:

```text
REQUESTED -> APPROVED -> ACTIVATING -> ACTIVE
    |           |            |          |
    v           v            v          v
 REJECTED   CANCELLED    GRANT_FAILED  REVOKING -> CLOSED
                                        |
                                        v
                                  REVOKE_FAILED
```

Terminal states like `REJECTED` or `CANCELLED` are safe only when no in-flight grant or partially created permission remains. If cancellation races with granting, the system must verify and clean up granted artifacts.

Upon reaching the deadline, permissions **expire by policy**. The system can transition to revoking and await technical confirmation. An "expired" status line on a portal does not prove the target system rejected all access.

### 6.2. Choose Explicit Time Calculations

Specify where time starts counting: at request submission, at approval, or when permissions actually activate. These options yield different user experiences and active durations.

An illustrative approach:

```text
end_time = earliest_of(
    activation_time + approved_duration,
    approved_absolute_deadline,
    policy_maximum_cutoff
)
```

Besides end time, a deadline to begin activation may be needed. A request approved long ago should not remain usable at any arbitrary future time.

Example:

| Time | Event | Meaning |
| --- | --- | --- |
| 09:00 | Request submitted for 20 minutes | No permissions yet |
| 09:02 | Approved; unusable after 09:30 | Permitted to activate within approved limit |
| 09:05 | Confirmed permissions active | 20-minute usage window begins |
| 09:25 | Reached end time | Further use disallowed; expiration and revocation mechanisms must execute |
| After revocation check | Request closed | Evidence exists of permission termination outcome |

Extensions are also access decisions. They must be checked against policy, store justification, and set a new bound; do not auto-extend indefinitely simply because a session stays open.

### 6.3. Use Trustworthy Time

Expiration decisions should rely on time enforced by trusted systems, not clocks an applicant can arbitrarily alter. Across multiple components, account for clock skew and state propagation latency.

If target mechanisms cannot meet exact-second revocation requirements, adjust the design or explicitly state tolerable latency. Do not promise instant revocation when the platform supports expiration only after a delay.

## 7. Why Is Revocation the Hard Part?

### 7.1. Role Removed While Sessions Keep Running

One system may evaluate permissions at login or token issuance; another may re-evaluate on every request. Hence, removing a role can affect new access attempts without immediately impacting an existing session.

Questions to answer include:

- When do existing tokens or credentials expire?
- Does the target system re-check permissions mid-session?
- Is there a mechanism to revoke or terminate sessions?
- Can the session acquire new tokens or open other connections?
- Does termination at a broker block all permitted access paths?

You cannot deduce answers solely from a PAM portal displaying a countdown. Rely on the target system's authentication, authorization, and session mechanisms.

### 7.2. Rotating Credentials Does Not Equal Removing Permissions

Rotating passwords or secrets handles old authentication material. It does not remove roles assigned to an account, nor does it guarantee existing sessions terminate.

Conversely, removing permissions does not make an exposed credential harmless for other resources. When a credential is shared across places, incident response gets complex and can impact services outside the original JIT task.

Therefore, distinguish permission management, credential management, and session management; coordinate them along the same request lifecycle.

### 7.3. Concurrent Overlapping Requests

If multiple activations share one account and one role, ending one request may accidentally strip permissions needed by another request. Conversely, keeping the role for an active request may let an expired user continue using privileges if they share the same identity or session.

Design must clearly track which activation created which grant and who remains authorized to use it. Options include separate identities, individually bound sessions, or target mechanisms supporting per-grant scoping. A reference counter alone does not solve accountability if everyone still shares the same credential.

### 7.4. Network Errors and Incomplete Operations

A grant command may have succeeded at the target while the response was lost. If the system retries without reconciling state, it can create duplicate grants or lose track of what to revoke.

A reliable design needs correlation IDs per grant, idempotent retryable operations, and actual state reconciliation. When granting partially succeeds, record what was created and handle revocation accordingly.

If the revocation system is failing, keep tracking and retrying per policy alongside alerting and handling mechanisms. Silently extending permissions to hide errors defeats the purpose of the original time limit.

## 8. Example: JIT for Service Incident Resolution

### 8.1. Need

An on-call engineer needs to restart service A in production. The work does not require reading service B's secrets, modifying admin groups, or editing vault policies.

An illustrative request:

| Attribute | Value |
| --- | --- |
| Initiator | On-call engineer, using personal account |
| Function | Restart service A |
| Target | Service A, production environment |
| Reason | Active incident ID |
| Duration | 20 minutes, per scenario policy |
| Execution path | Operations portal invoking pre-constrained job |
| Termination condition | Early completion, expiration, or cancellation |

### 8.2. Executing Scoped Permissions

The operations portal checks identity, on-call eligibility, and approval contents. The job identity only has capability to perform the defined operation on service A. Parameters must be constrained so the request cannot turn into arbitrary command execution.

The pseudocode below describes logic, not configuration for a product:

```text
on_activate(request):
    verify identity, scope, approval_and_duration
    reject if request_cancelled or no_longer_valid
    grant permissions for exact action and resource
    confirm grant_result
    record grant_id and end_time

on_execute(grant, operation):
    verify grant is_still_valid
    verify operation matches_approved_scope
    execute using designated_identity
    log initiator, target, and outcome

on_terminate(grant):
    stop_accepting new_operations under grant
    revoke related permissions_and_access_mechanisms
    reconcile state_at_target
    close if confirmed_success
    if_error: record error_state, alert, and continue_handling
```

Portal logic controls only operations passing through the portal. If the engineer still has a direct login path via a standing account with the same permissions, address that path in the PAM design.

### 8.3. Termination and Investigation

After finishing, the engineer can end access early. The system saves operation outcomes, end timestamp, and revocation evidence. If an action still occurs after expiration, data must help distinguish causes: unclosed old session, still-accepted token, time misconfiguration, or another access path.

Thus, investigation does not stop at "who logged in?", but pinpoints which grant authorized which action and why it remained valid.

## 9. JIT for Service Accounts and Workloads

For a deployment pipeline, requiring human approval for every credential retrieval may not fit operations. Instead, the system can verify workload identity and conditions of a pre-authorized run.

For example, a run is allowed to deploy app A to a defined environment. The run's identity receives temporary credentials sufficient only for that action. Duration must suit the job, and extensions must face the same boundary policies.

Items to specify include:

- Owner accountable for the workload's identity and permission needs.
- Evidence showing the run originates from an authorized source and process.
- Binding between credentials, run, resource, and environment.
- How one job is prevented from using permissions of another job or environment.
- What happens to credentials, tokens, and sessions if a job is cancelled or finishes.
- Who can modify pipeline configurations or workload credential issuance policies.

Short-lived credentials reduce how long an exposed value stays useful, yet if any workload can keep requesting high-privilege credentials again, the authorization issue remains. Issuance and renewal must meaningfully check identity and scope.

## 10. Evidence for Auditing and Incident Response

A JIT evidence chain must connect the request with actual permissions and target actions.

| Evidence Group | Information to Retain |
| --- | --- |
| Need | Request ID, reason, incident or change reference |
| Identity | Initiating human or workload; executing identity |
| Decision | Applied policy, checked conditions, approver if any |
| Scope | Function, resource, environment, duration, and end deadline |
| Granting | Grant ID, request and confirmation timestamps, target outcome |
| Usage | Action, actual target, outcome, appropriate session or API data |
| Termination | Termination reason, performed revocations, confirmation timestamp, and remaining errors |

Timestamps and correlation IDs must be consistent to cross-reference across the PAM portal, identity system, vault, and target systems. Storing approval evidence without usage or revocation evidence leaves the chain incomplete.

Do not write credentials, tokens, or secret contents into logs. Record secret identifiers or issued credential IDs, receiving identity, and processing results without copying authentication values.

Logs must also be protected via appropriate access controls and retention policies. If privileged users can modify or delete all evidence of their own activity, auditability degrades.

## 11. Common Design Flaws and How to Spot Them

| Flaw | Symptom | Remediation |
| --- | --- | --- |
| JIT is just a timer in the UI | Deadline passes yet targets still allow access beyond stated terms | Define enforcement mechanisms for duration, sessions, and revocation confirmation |
| Overly broad grants | Small task receives full administrative rights | Constrain functions, resources, and parameters |
| Approval not bound to content | Target or role changes post-approval without re-evaluation | Bind decisions to specific scope and manage request changes |
| Unreviewed eligibility | People who changed duties can still activate permissions | Review owners and request-eligibility lifecycles |
| Unlimited extensions | "Temporary" permissions actually run continuously | Set limits, re-verify need, and monitor extension chains |
| Access paths bypassing JIT | Other accounts or credentials still hold equivalent standing rights | Inventory privilege sources and equivalent access paths |
| Cancelling job but forgetting rights | Pipeline stopped, yet credentials or roles stay usable | Tie job termination to revocation and error handling |
| Closing request despite revocation error | Reporting completion based solely on portal status | Keep error state, reconcile targets, and track until resolved |
| Shared identity without session binding | Unclear who still uses access after one request ends | Separate identities or sessions and keep per-grant links |

When approval or granting services are down, handling for new requests must be pre-defined. Avoid turning an operational outage into standing privileges. If emergency access is needed, maintain a dedicated mechanism with usage conditions, accountability, and evidence; handle privilege and credential cleanup afterward.

## 12. Evaluating a JIT Implementation

These questions help check design at a conceptual level:

1. Which permissions remain standing, and why must they stay?
2. Who is eligible to request; who can modify that eligibility?
3. Does one activation strictly bind action, resource, environment, and duration?
4. At which points are approvals and conditions checked?
5. How does the system confirm permissions are active and terminated?
6. How are tokens, sessions, connections, and alternate access paths handled?
7. If granting or revoking partially fails, who tracks and resolves it?
8. Does evidence link need, decision, execution, and termination?

Operational metrics that can assist include activation wait time, grant success rate, active permission duration, extension counts, revocation failure counts, and revocation confirmation latency. Read metrics together: fast activation with many broad grants or unreliable revocation does not demonstrate sound JIT.

Reducing active permission time also does not translate directly into a fixed percentage of risk reduction. Risk still depends on identities, scope, resources, and control enforcement capability.

## 13. Applied Exercise

A team claims they use JIT because admin roles automatically detach after 30 minutes. However, sessions created within that window can keep running; a shared service account still holds equivalent rights; and extensions are auto-accepted as long as the user has not closed their work window.

Analyze:

- Which permissions are standing, which are eligible, and which are active?
- At which layer did the system limit time, and which layers were missed?
- Why does removing the role fail to prove access has ended?
- How should extension conditions change?
- What evidence must be added to confirm revocation?

**Answer Guidance:** examine permission mechanisms of active sessions and how post-deadline access is blocked; address equivalent access paths via the service account; replace open-window extensions with need re-evaluation and explicit limits. Revocation results must rely on enforcement mechanisms and target state, linked to each grant.

## 14. Takeaways

JIT access places privileges into a conditional, time-bound lifecycle. It adds value when permissions are granted on time, within the right scope, used traceably, and terminated via an evidence-backed mechanism.

To apply in PAM, manage request permissions, execution permissions, credentials, sessions, and access paths simultaneously. Time bounds must accompany least privilege, JEA, monitoring, and revocation handling; a standalone displayed timer does not represent the entire mechanism.