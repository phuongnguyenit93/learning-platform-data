# Cloud JIT permission

## Lesson Objectives

In the Cloud PAM chapter of the Privileged Access Management (PAM) module, **Cloud JIT permission** is the mechanism for granting cloud permissions when a specific task requires them, within a defined scope and timeframe. JIT stands for Just-in-Time. The goal is reducing how long an identity holds permanent elevated privileges while retaining sufficient operational, auditing, and incident response capabilities.

JIT is not merely an "ask for admin for 30 minutes" button. A complete design must control who can request, which permissions are granted, how sessions are created, when access expires, the revocation path, and persistent changes a user can create during the permitted window.

This lesson uses a provider-neutral model. Role names, states, policies, and APIs are conceptual examples or pseudocode; they are not direct deployment configurations for a specific cloud service.

After this lesson, you can:

- Distinguish eligible access, active authorization, and session credentials.
- Design JIT requests by identity, actions, resources, purpose, and duration.
- Apply least privilege, JEA, approvals, and separation of duties to the cloud.
- Build a lifecycle for granting, expiring, revoking, and verifying permissions.
- Identify paths that extend privileges past expiry via sessions, roles, credentials, and IAM changes.
- Store sufficient evidence for reconciliation without exposing credentials.

## 1. From Standing Privilege to Task-Based Privilege

Suppose the operations team has production admin permissions to handle a handful of incidents per month. Outside those incidents, those permissions remain active. If an account is compromised on an ordinary day, an attacker can use admin rights immediately.

With JIT, team members can be designated eligible to request a set of operational permissions. When needed, they submit a request for a specific task. Once conditions are satisfied, the system grants temporary permissions or allows creating a scoped session. At expiration, access must end via the designed mechanism and be verified.

However, a short window cannot compensate for an overly broad permission scope. An organization-wide admin session lasting only minutes can still alter IAM, create new credentials, or disable logging.

Therefore, the design must combine:

- **Least privilege:** grant only the actions and resources genuinely needed.
- **JIT:** open permissions only within the approved timeframe.
- **JEA, Just Enough Administration:** constrain administrative actions to the task rather than opening every capability of a large role.
- **Evidence:** tie permissions and usages to a reconcilable request.

A task to "restart the payment service in production" should yield appropriate operational permissions on that service. It should not automatically grant IAM, network, datastore, and cloud-organization admin privileges.

## 2. Four Objects to Distinguish

One reason JIT deployments fail is calling all four objects below by the same word: "permission."

| Object | Meaning | What Must Not Be Inferred |
|---|---|---|
| Eligibility | Subject is qualified to request a type of permission | Being eligible does not mean access is currently active |
| Approval | A request with specific scope has been permitted | Approval is not a credential and does not imply arbitrary roles |
| Active authorization | Binding, grant, or granting path currently in effect | Deleting a binding does not guarantee issued sessions stop immediately |
| Session credential | Credential enabling a session to call cloud APIs | Credential expiration does not undo changes already created |

A person may be approved without yet having an active binding. A binding may be removed while already-issued sessions can still call APIs, depending on platform mechanics. A session may expire while new roles or credentials created earlier by the user still persist.

Hence, a report stating "JIT has ended" must specify what ended and what evidence proves it.

### Humans and Workloads

Humans typically request access for an operational task and may need step-up authentication and approval. Workloads should not impersonate humans using shared accounts through the same flow.

For workloads, design separate identities and function-based permissions. A special job can receive short-lived access tied to a job ID and target resources. Still, a workload having short-lived credentials does not prove its permissions are narrow or purposeful.

## 3. Modeling a Cloud JIT Request

A request can be modeled as follows:

```text
JIT request = (
  requester,
  eligible_role,
  requested_actions,
  resource_scope,
  cloud_boundary,
  business_purpose,
  requested_start,
  authorization_deadline,
  approval_requirements,
  execution_constraints
)
```

Fields must be clearly defined:

- **Requester:** authenticated identity, not an arbitrary email typed into a form.
- **Eligible role:** type of permission the person may request, not every role in the cloud.
- **Requested actions:** list of actions or an approved operation package.
- **Resource scope:** specific resources, resource groups, or deployment scopes.
- **Cloud boundary:** organization, account, project, subscription, or platform equivalent.
- **Business purpose:** incident, change, or task with an accountable owner.
- **Authorization deadline:** latest timestamp permissions are allowed to exist under the request.
- **Approval requirements:** people or mechanisms permitted to approve.
- **Execution constraints:** extra conditions such as access path, device, or runbook.

Avoid using resource display names as sole identifiers if the platform offers stabler IDs. Names can collide across environments, and parent-level role scopes can cover more resources than approvers expect.

### Approval Must Bind to an Unmodified Plan

An approved plan must lock down security-relevant values: target principal, role or actions, scope, timeframe, and execution constraints.

If the requester changes "a test project" to "production organization" after approval, the old approval must become invalid. Storing only a mutable `approved` flag on a changeable record is insufficient.

You can use an immutable plan version with an identifier or content-integrity check. The system must verify the executed version is the exact approved version.

## 4. Provisioning Approaches and Their Limits

Cloud JIT can be implemented via several mechanisms. Choices must rest on actual platform behavior, not feature names alone.

| Conceptual Implementation | How It Works | What to Verify |
|---|---|---|
| Time-conditioned binding or grant | Permission valid until a timestamp | Where the condition is checked, for which actions, and whether it covers existing sessions |
| Add then remove binding | Orchestrator adds permission and removes at expiry | If the orchestrator fails, does the permission remain? |
| Session via scoped role | Subject receives temporary credentials for the role | Who can create sessions, how long they live, and how to block active sessions |
| Task-executing broker | User invokes a controlled interface or runbook | Does the broker restrict actions and inputs, or merely forward broad rights? |
| Task-specific privileged job | Job receives needed permissions then exits | Who can edit the job, image, parameters, and job credentials? |

Approaches can be combined. For example, session creation rights open only while the request is valid, and sessions are capped so they do not exceed that deadline.

### Do Not Rely Solely on a Cleanup Job

If you add an indefinite binding and merely schedule deletion after 30 minutes, temporality depends on the cleanup job running successfully.

Prefer platform-enforced time bounds where available and suitable. When an orchestrator is needed to remove access, use durable queues, retries, reconciliation, and alerts on overdue removal. Never describe such a solution as "guaranteed auto-expiry" if the cloud does not independently enforce the deadline.

Even when a time condition exists, verify its effect on issued credentials, inherited permissions, and alternate access paths.

### Orchestrator Permissions Are Also Privileged

A component able to grant roles to others is a privileged account. Do not grant it permission to assign any role in any scope just because it is "the JIT system."

Designs should restrict:

- List of assignable roles or permission packages.
- Managed resource scopes.
- Target identities eligible to receive access.
- Allowed condition templates and durations.
- Paths to modify orchestrator configuration and source code.

If cloud APIs lack sufficiently granular restrictions, add appropriate compensating controls and document the limitation. A check living solely inside a compromised process provides a weaker boundary than an independent platform limit.

## 5. JIT, Session Duration, and Access Termination Deadlines

Suppose a request is approved until 10:30. The user starts a session at 10:29. If the system issues credentials valid for another 30 minutes, the user can keep calling APIs past the request deadline.

Design around a clear hard deadline, not just a per-session duration.

```text
request.deadline = 10:30
session.created_at = 10:29

session.expiry <= request.deadline
```

A conceptual calculation:

```text
remaining = request.deadline - trustedNow

if remaining <= 0:
    denyNewSession()

sessionDuration = min(
    requestedSessionDuration,
    configuredSessionLimit,
    remaining
)
```

This formula only means something if the platform actually accepts and enforces that duration. If a provider has minimum duration limits or session-issuance behavior causing credentials to outlast the deadline, choose another mechanism, block session creation in the remaining tail window, or state the limit transparently in the control design.

Do not create a false sense of security by setting an `expiresAt` field in a database while cloud credentials are not bound to that field.

### Separate Timestamps

| Timestamp | Meaning |
|---|---|
| Request deadline | Latest time permissions under the request are allowed to exist |
| Latest session creation time | Latest time a session can be created per design |
| Credential expiry | Time a specific credential stops being accepted under its mechanism |
| Revocation verification time | Time evidence exists that target permissions or sessions are blocked |
| Cleanup completion time | Time bindings, grants, and temporary objects are cleaned within scope |

Timestamps can differ. The system should record those differences instead of a single "expired" field.

### Extension Is a Privilege Change

Never extend deadlines automatically when a user refreshes a browser, a job retries, or a new session starts. If more time is needed, treat it as a new request version and reapply appropriate approval rules.

For high-risk permissions, extensions may require fresh step-up authentication or a new approver. Policy must be clear so chained extensions do not turn JIT access into standing access.

## 6. Grant and Revocation Lifecycle

A usable state model:

```text
REQUESTED --> APPROVED --> PROVISIONING --> ACTIVE
    |             |             |             |
    v             v             v             v
 DENIED        CANCELLED      FAILED      REVOKING
                                              |
                                   +----------+----------+
                                   |                     |
                                   v                     v
                            REVOKED_VERIFIED     REVOCATION_PENDING
```

Expiration is an event ending policy eligibility to keep using the request and triggering teardown. It does not prove all technical effects are handled.

You can store separately:

```text
authorization_state: EXPIRED
enforcement_state: REVOCATION_PENDING
```

These two values say the request has expired in policy terms, while the system still must verify actual access blocking.

### Criteria to Mark ACTIVE

Do not mark `ACTIVE` immediately upon sending an add-permission command. Confirm the operation succeeded and target config matches the plan: principal, role, scope, conditions, request version, and deadline.

Reading back configuration shows config state. It might not prove all call paths share the same effective state if the platform has propagation lag. Verification must fit the mechanism used.

### Criteria to Mark REVOKED_VERIFIED

Require appropriate evidence that:

1. New privileged sessions cannot be created under the old request.
2. Bindings or grants owned by that request are properly revoked.
3. Issued sessions are handled per platform revocation capabilities.
4. If live sessions cannot be stopped, remaining duration and compensating controls are identified.
5. No unresolved cleanup errors alter the conclusion.

While evidence is incomplete, keep a pending-verification state and alert. Never turn an API error into "revoked" just to close a ticket.

## 7. Safe Provisioning Under Retries and Concurrency

Cloud operations can time out. A grant command may have applied while the response was lost. Blind retries can create duplicate grants or desynchronize local and cloud state.

The orchestrator needs clear identifiers for operations and managed objects:

```text
request_id: jit-742
request_revision: 3
grant_owner: jit-controller
managed_grant_id: grant-742-r3
principal_id: user-ops-18
role_package: service-restart
resource_scope: production/payment-service
deadline: approved timestamp
```

Every retry must reconcile using identifiers and actual state. If the API supports idempotency keys or conditional updates, use those mechanisms. Otherwise, document duplicate-creation possibilities and how they are detected and resolved.

### Do Not Accidentally Delete a Newer Request's Access

Suppose the cleanup job for revision 2 runs slowly. Meanwhile, revision 3 was approved and is active. If the old job only knows "delete this user's role," it could wipe valid access from the newer revision or another request.

Verify ownership and version of the permission object being cleaned. Prefer dedicated permission objects with distinct IDs. If multiple requests share one binding, use reference tracking and reconciliation; never delete a shared binding simply because one request expired.

A version check in a local database does not guarantee an in-flight cloud API call stops in time. For concurrent operations, add platform conditional updates if available, proper serialization, and post-change reconciliation.

### Transaction Note Between Local and Cloud

The broker's database and cloud IAM rarely participate in a single atomic transaction. Record intent before executing, track outcomes, and run a reconciliation loop if a process stops mid-flight.

Never treat "committed local state" as proof the cloud accepted the change, nor treat a response error as proof the cloud stayed untouched.

## 8. Preventing Temporary Access from Creating Persistent Privilege

JIT limits how long granted permissions are usable. It does not limit the lifetime of objects a principal can create during that window.

For instance, if a temporary role allows IAM edits, a user can create another principal, grant it permissions, and use the new principal after the initial session expires. If the role allows reading secrets of a stronger service account, the user can grab a credential living outside the JIT lifecycle.

Paths to review include:

| Capability in JIT Window | Persistence Path That Can Emerge | How to Restrict by Task |
|---|---|---|
| Create or modify roles, trusts, bindings | Permanent permissions granted to another principal | Exclude from routine ops roles; govern IAM changes separately |
| Create long-lived access keys, tokens, secrets | Credential used after JIT session | Block unneeded actions; manage credentials separately |
| Switch roles or delegate further | Create another session outside initial scope | Restrict trusts, delegation, and identity-switching paths |
| Attach strong identity to machine or job | Execute code under another identity | Control identity attachment and workload modification rights |
| Modify privileged pipelines, images, scripts | Malicious code runs in later deployment | Separate deployment rights, enforce change review, protect artifacts |
| Modify logging or evidence destinations | Reduce abuse detection | Separate evidence governance and protect logging config |
| Read secrets or cleartext data | Retain copy after expiry | Grant only when task requires; restrict export paths and log scope |

JEA helps reduce these paths. A runbook that only restarts one service cuts escalation risk compared to a shell or broad admin role. Still, validate runbook inputs too: callers must not alter commands, images, or execution identities to turn a narrow action into arbitrary code execution.

### Ending Access Differs from Reverting Changes

An engineer permitted to scale up instance counts during JIT may leave behind a change that persists after expiry. That may be the intended outcome of the task.

Do not automatically revert all cloud changes upon expiry unless part of the plan. Separate:

- **Revoking access:** stopping the ability to keep performing operations.
- **Cleaning temporary objects:** removing resources explicitly flagged temporary.
- **Business rollback:** returning configuration to prior state via a separate plan.
- **Persistence investigation:** finding changes creating unauthorized access paths.

A solid JIT plan states which changes persist, which objects must be cleaned up, and who verifies.

## 9. Authentication, Approval, and Separation of Duties

### Authentication Must Be Meaningful at Activation Time

An old sign-in session is not always sufficient for a new privileged task. Depending on risk, require step-up authentication before activating access and verify assurance levels from a trusted identity source.

Never accept a client parameter like `mfa=true` as proof. Authentication claims or signals must be verified for issuer, audience, freshness, and intended meaning in the system.

Approval records also must not rely solely on a display name or approver address entered by the requester.

### Who May Approve?

Approvers need authority over the right environment and operation type. Someone owning a test environment is not automatically authorized to approve production access.

High-risk requests may need two independent parties, such as system owner and security reviewer per organizational workflow. Two roles that one person can assume individually do not provide independent control.

Approvers must see:

- Requester identity.
- Justification and incident or change ID.
- Actual role or actions.
- Resource scope and parent levels that may be affected.
- Start time, deadline, and closure mechanism.
- Sensitive rights like editing IAM, reading secrets, or disabling logging.
- Differences from the previous request if extending.

### Not Every Request Needs the Same Approval Level

An organization can allow self-activation for narrow, low-risk tasks under predefined conditions. That still requires eligibility, authentication, permission limits, time bounds, and evidence.

Avoid rubber-stamp manual approvals for everything while granting the same admin role. Control rigor must tie to actual blast radius and action constraints.

## 10. Illustrative Orchestration Flow

The pseudocode below shows activating permissions under an approved plan:

```text
function activateJit(session, requestId):
    actor = authenticate(session)
    request = loadRequest(requestId)
    plan = loadImmutableApprovedPlan(request.approvedPlanId)

    require actor.id == plan.requesterId
    require eligible(actor, plan.rolePackage, plan.resourceScope)
    require approvalValidFor(plan)
    require requiredAuthenticationSatisfied(actor, plan)
    require trustedNow() < plan.deadline

    intent = reserveProvisioningIntentAtomically(
        requestId = request.id,
        revision = plan.revision,
        expectedState = "APPROVED",
        target = exactGrantTarget(plan)
    )

    result = provisionOrReconcileManagedGrant(
        operationId = intent.id,
        owner = intent.owner,
        principal = plan.principalId,
        permissions = plan.permissions,
        scope = plan.resourceScope,
        deadline = plan.deadline
    )

    observed = readManagedGrant(result.grantId)
    require observed.matchesApprovedPlan(plan)

    markActiveIfRevisionStillCurrent(
        requestId = request.id,
        revision = plan.revision,
        grantId = observed.id,
        evidence = observed.metadata
    )
```

This function assumes permission checks, versioning, and intent recording are properly designed. It does not solve all failures with a single API call.

If request status changes to cancelled while the cloud is provisioning, the reconciliation loop must detect and revoke the newly created grant. Do not leave the grant standing just because marking `ACTIVE` failed.

A closure flow can look like:

```text
function endJit(requestId, revision):
    intent = reserveRevocationIntent(requestId, revision)
    blockNewSessionIssuance(intent.requestId, intent.revision)

    grant = findManagedGrantByExactIdentity(intent.grantIdentity)
    if grant exists and grant.ownedBy(intent.owner, intent.revision):
        removeOrDisableExactGrant(grant)

    sessions = findSessionsAssociatedWith(intent.requestId, intent.revision)
    sessionResult = revokeOrTrackRemainingSessions(sessions)

    observation = verifyRelevantAccessPaths(intent, sessionResult)

    if observation.provesRequiredAccessEnded:
        markRevokedVerified(intent, observation)
    else:
        markRevocationPending(intent, observation)
        alertResponsibleOperator(intent, observation)
```

Not every platform allows locating or revoking individual sessions. Where that capability is missing, record accurately what can be verified, cap session lifetimes upfront, and prepare compensating handling. Never call a function named `revokeSessions` and assume all cloud services offer those semantics.

### Handle Evidence System Failures Too

If the system cannot save mandatory evidence, whether to continue granting access must follow a predefined risk policy.

For routine sensitive access, avoid granting new access when the required evidence chain cannot be maintained. For emergency paths, provide backup evidence mechanisms and post-recovery reconciliation. Never dump tokens or credentials into a debug file as a substitute.

## 11. Verifying Revocation and Reconciling Permissions

### Reading Back Configuration Is Necessary but Insufficient

An IAM read showing the binding disappeared may still leave unanswered:

- Whether the user holds another binding at a parent level.
- Whether another group still grants the same permissions.
- Whether already-issued sessions are still accepted.
- Whether the user already pivoted to another identity.
- Whether a resource policy or other delegation path still allows access.

Thus, effective-access evaluation must inspect relevant grant paths. Do not equate "the request's grant was deleted" with "the principal holds no access."

Also distinguish pre-existing access from JIT-created access. If the principal already holds equivalent permanent permissions, a JIT request fails to deliver its intended privilege reduction.

### Verification Proportionate to Risk

You can combine:

1. Reading back system-managed permission objects.
2. Analyzing related policies and inherited rights.
3. Checking whether new sessions can be created.
4. Testing a safe, narrowly scoped action to verify the access path if suitable.
5. Reconciling logs past the expiration timestamp.

One read API succeeding does not prove write APIs are permitted. One API being denied does not prove all elevated rights are blocked. Verification scripts must clarify what was proven and evidence limits.

Never test a destructive production action just to prove access was revoked.

### Independent Reconciliation Loop

Beyond provisioning and revocation workers, run a reconciliation loop detecting:

- JIT-managed grants lacking valid requests.
- Expired requests whose bindings or sessions still need handling.
- Actual permissions broader than the plan.
- Modified deadlines or missing conditions.
- Duplicate grants caused by retries.
- Mislabeled managed objects or unclear ownership.

Reconciliation must not blindly delete any permission that "looks temporary." Only remediate objects with verified scope and ownership per approved policy.

## 12. Operating During Incidents

### Granting Orchestrator Outage

If the cloud enforces time bounds independently, understand under which conditions checks end and how issued sessions are affected.

If the system relies on binding-removal jobs, recover queues, run reconciliation, and alert on overdue permissions. Restarting a broker must not drop the list of permissions queued for revocation.

### Identity Provider or PAM Unavailable

Design break-glass paths in advance with appropriate identities, scopes, access steps, and evidence. Do not spawn an indefinite shared admin account mid-incident without tracking accountability.

After recovery, reconcile all emergency access, live sessions, and IAM changes. Closing emergency paths is part of incident response.

### Account Holding JIT Access Is Compromised

Do not rely on waiting for expiration as the sole response. You may need to:

- Block new session creation and temporarily suspend eligibility.
- Revoke relevant grants, sessions, and credentials per platform capabilities.
- Isolate compromised workloads or access paths.
- Inspect roles, trusts, secrets, and objects created during the access window.
- Protect logs and preserve investigation evidence.
- Verify revocation effectiveness and residual risk.

If another principal's credentials were read, ending the initial JIT session does not neutralize those credentials. Response scope must follow the actual data and permissions reached.

### Cloud Operations Delayed Past Expiry

A task accepted by the platform before expiry may keep running after credentials expire, depending on service semantics. Determine whether authorization is checked only at submission or also during execution.

Permission expiration is not a promise that all long-running initiated operations automatically cancel. If business policy requires halting the task, separate cancellation mechanisms and evidence are needed.

## 13. Evidence and Operational Metrics

An evidence chain should connect:

```text
Request
  --> approved plan
  --> activation decision
  --> actual grant or binding
  --> session and cloud activity
  --> access termination
  --> verification and reconciliation
```

| Evidence Group | Typical Data Fields |
|---|---|
| Request | Request ID, revision, requester, purpose, scope, deadline |
| Authentication & approval | Identity, timestamps, assurance level, approved plan |
| Provisioning | Grant ID, target principal, role or actions, actual scope |
| Usage | Session reference, cloud principal, API, resource, outcome |
| Termination | Reason, timestamp blocking new sessions, revocation actions |
| Verification | Method, observations, timestamp, conclusion limits |
| Exceptions | Errors, retries, overdue duration, handler |

Never store access tokens, private keys, session credentials, or secrets in evidence. A session reference used for correlation must never become a reusable credential.

Evidence needs proper read permissions, retention, and protection. Someone actively using JIT access should not be able to erase all traces of themselves.

### Useful Metrics

- Count of principals still holding permanent elevated privileges vs. design target.
- Count of requests in `ACTIVE`, expired awaiting revocation verification, and provisioning-failed states.
- Lag from deadline to revocation verification timestamp.
- Count of grants provisioned broader than approved scope.
- Percentage of granted access never used.
- Count of sessions or grants uncorrelated to a request.
- Break-glass usage count and time to complete reconciliation.

Without an actual access verification method, a "revoked in one second" metric may merely measure a database update. Specify start point, end point, and measurement source.

## 14. Illustrative Scenario: Restarting a Production Service

### Context

An engineer must restart the payment service to handle an incident. They have no permanent production admin permissions.

The defined request:

```text
Requester: engineer-18
Task: restart payment-service
Environment: production
Scope: exact selected service identifier
Permission package: service-restart
Duration: incident-approved window
Exclusions: edit IAM, read secrets, change image, change workload identity
```

### Execution Flow

The approver checks the incident and scope. The system requires appropriate authentication and activates the permission package. The engineer operates through a constrained interface or runbook.

If the platform lacks a corresponding narrow "restart" permission, evaluate actual actions needed and how the broker or runbook enforces limits. Never call a broad deployment admin set "restart-only" merely because a UI button says Restart.

After the operation, the system records APIs, resources, outcomes, and session reference. Access closes early upon task completion or expires at the approved deadline, whichever comes first.

### What to Verify

- User cannot affect other services.
- Cannot swap images or execution identities to run out-of-scope code.
- Cannot self-grant IAM permissions or read secrets.
- Cannot create sessions past the deadline.
- System retries do not duplicate grants.
- Revocation commands affect only this request's grant.
- Calls after closure are handled per designed permission and session mechanics.

The service remaining up after access ends is normal. Do not stop the service merely because the engineer no longer has operational permissions.

## 15. Lab Practice in a Test Environment

Use a test cloud boundary, resources containing no real data, and identities created for the exercise. This lesson does not require running these operations in production.

### Step 1: Define a Narrow Task

Choose a safely verifiable task, such as reading one telemetry type or performing a constrained administrative action on a test resource.

Write down the principal, actions, resources, duration, approver, and revocation path. Explicitly list excluded capabilities—especially editing IAM, creating credentials, and altering logging.

### Step 2: Choose the Provisioning Mechanism

Specify:

- Whether access is created via binding, role session, or broker.
- Which component enforces the deadline.
- How long issued credentials live.
- Whether live sessions can be blocked or only new sessions.
- How timeouts on grant or revoke APIs are handled.
- How grant ownership is determined.
- How residual access is detected if the broker goes down.

If you cannot answer a question, flag it as a limitation to verify rather than guessing from feature names.

### Step 3: Test the Cases

| Scenario | Expected Result |
|---|---|
| Ineligible user submits request | Denied |
| Eligible user requests outside permitted scope | Denied |
| Requester self-approves case needing independence | Denied |
| Modifying resources after approval | Old approval invalid |
| Activating valid plan within deadline | Grants only approved permissions |
| Calling action outside task package | Blocked per design |
| Creating session near deadline | Does not yield access past allowed cutoff |
| Refreshing UI after deadline | Does not auto-extend |
| Retrying after provisioning timeout | Reconciles without creating extra grants |
| Old revision cleanup runs after new revision exists | Does not delete newer revision's access |
| Orchestrator stops before expiry | Time bound or recovery works as stated |
| Revocation API returns error | Stays pending and triggers alert |
| Revoking binding while session exists | Handles or tracks session per verified capability |
| Principal holds other inherited permissions | Detected; does not claim all access gone solely from JIT grant deletion |
| Grant appears without valid request | Reconciliation loop detects and handles per ownership |
| Checking logs | Links request, grant, session, and closure; no credential leaks |

Tests must fit the capabilities of the platform in use. Results limited by sessions or latency must be reported accurately, not skipped to make the report look nicer.

### Step 4: Finalize the Practice Record

The record should include permission model, state diagram, one successful grant-and-closure, one revocation failure, one version-race scenario, and reconciliation evidence.

No real credentials belong in the report. Use placeholder identifiers where full infrastructure or identity details need not appear.

## 16. Common Design Mistakes

**Reducing credential lifetime while leaving session-creation paths indefinite.** Users can repeatedly fetch new credentials. Limit eligibility or activation rights, check deadlines on every session creation, and evaluate all issuance paths.

**Granting an admin role for every task.** JIT shrinks duration without adequately shrinking blast radius. Design task-based permission packages and restrict escalation paths.

**Treating ticket approval as proof of correct cloud permissions.** Read back actual principal, scope, conditions, and permission objects; bind them to the plan version.

**Marking revoked immediately upon calling the API.** Reconcile results, inherited rights, sessions, and enforcement limits before concluding.

**Deleting shared bindings without knowing ownership.** One ending request can disrupt another request. Identify grants per request or manage shared access with versioning and reconciliation.

**Allowing sessions to create new credentials or roles outside the task.** Temporary access can spawn long-term privilege. Restrict actions and monitor access-creating changes.

**Hiding limitations under an EXPIRED status.** Request expiry does not prove sessions are blocked. Store policy state and enforcement state separately.

**Placing granting, approval, and log-deletion rights in one principal.** Compromising that principal breaks the whole control chain. Separate duties and protect evidence at suitable boundaries.

## 17. Questions Before Operationalizing Cloud JIT

A design must answer:

1. Which principals may request which permission types, and what is the maximum scope?
2. Are approvers reviewing actual permissions or just a cryptic role name?
3. Who can modify plans, the orchestrator, and granting policies?
4. What is the hard deadline permissions may exist?
5. Can sessions created near the end outlast that deadline?
6. What ends permissions when the broker or cleanup schedule fails?
7. Are revoked grants distinguished from live sessions and persisting changes?
8. Does the principal have paths to create standing rights, switch identities, or fetch other credentials?
9. Can retries and stale jobs create duplicates or delete wrong access?
10. Which evidence proves provisioning and closure matched scope?

Cloud JIT permission achieves its goal when permissions are bound to a specific task, effective only within approved scope, and backed by a verifiable termination path. Short duration is one piece of the design; bounding authority and reconciling effective access determine the level of control PAM delivers.
