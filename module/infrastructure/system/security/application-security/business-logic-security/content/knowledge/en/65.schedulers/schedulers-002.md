# Schedule creation authorization

## 1. Creating a schedule is granting the ability to execute actions in the future

A scheduler triggers work at a defined time or interval: generating reports, sending notifications, expiring an offer, collecting recurring payments, or processing due objects. **Schedule creation authorization** is the decision of who is allowed to create a schedule, which actions that schedule is allowed to invoke, on which resources, and with what scope and duration.

A schedule is not merely a time expression. It persists business intent for another component to execute later, potentially many times and when the creator is no longer online. If authorization checks are superficial, this feature can become a bypass for reading cross-tenant data, sending data to arbitrary recipients, modifying prices, or skipping approval steps.

For example, a user who has permission to view a report does not inherently have permission to:

- Create a schedule that exports the entire underlying dataset of the report.
- Send the report periodically to an external address.
- Run the report with the worker's administrative permissions.
- Continue receiving data after being removed from the project.
- Create thousands of schedules to exceed data extraction quotas or cause overload.

In business logic security, schedule creation permission must be bound to the scheduled effect. The "Create schedule" button in the UI is only the starting point; the final decision rests on the server and must uphold invariants when requests are modified, resent, or executed concurrently.

## 2. Distinguishing three authorization control points

| Control point | Primary question | Example |
| --- | --- | --- |
| Schedule creation | Is the caller allowed to establish a schedule with this content? | Are they allowed to schedule sending project A's report to group B? |
| Modifying, re-enabling, cloning a schedule | Is the caller allowed to alter the granted capability? | Are they allowed to change recipients to external or increase frequency? |
| Execution | Is the current run still permitted to create the effect? | Are the recipients and data scope still valid right now? |

Checking at one point does not replace the other two.

If checks occur only at runtime, users can accumulate invalid schedules, consume quota, create misconfigured data, or exploit under-checked execution paths. If checks occur only at creation time, the schedule can continue exploiting stale permissions after users or resources change.

### 2.1. Choosing an explicit execution authorization model

Two common models:

1. **Subject's current permissions:** each run must verify that the subject still holds permissions under policy. Suitable for sensitive report export schedules where losing permissions must block new exports.
2. **Bounded durable delegation:** the system accepts a specific business commitment, approved or separately authorized, with explicit action, scope, limits, and duration. The creator losing a role does not necessarily cancel the commitment automatically; separate revocation rules are required.

Do not implicitly turn every schedule into an indefinite delegation. For report schedules in this lesson, assume the system uses the subject's current permissions and re-verifies recipients before each export.

For recurring payments, a dedicated consent model and financial invariants are required. The `schedule:create` permission does not replace payment authorization, account permissions, or amount limits.

## 3. Threat model and invariants to protect

### 3.1. Inputs a caller can tamper with

Do not validate only form data. Callers can craft requests to modify:

- `tenantId`, `projectId`, `reportId`, or target resource IDs.
- Action type, data filters, or report configuration version.
- Owner, run-as principal, service account, or approver identity.
- Recipients, recipient group list, or export destination.
- Frequency, start time, end time, and catch-up mode.
- `ACTIVE` status, authorization-bypass flags, or internal attributes absent from the UI.
- Idempotency keys and the number of concurrent schedule creation requests.

Treat the entire payload as a client request, not as proof of authorization.

### 3.2. Invariants

| Invariant | Design consequence |
| --- | --- |
| Every schedule belongs to the right permitted tenant | Tenant must be bound to the principal and checked against resource relationships |
| Never grant capabilities the creator is not permitted to grant | Check action, target object, parameters, and delegation permissions if any |
| Workers do not escalate a schedule's privileges | Workers execute in a bounded context and do not use admin rights to decide scope |
| Data recipients must be permitted | Check export/sharing policy, not only the creator's read permissions |
| Schedules do not bypass the business state machine | Subsequent runs still verify state and approval steps |
| Total workload stays within limits | Quotas and frequency are checked atomically upon creation |
| Request retries do not create unintended duplicate schedules | Idempotency binds to canonicalized content and the proper context |
| Permission-affecting changes are not applied silently | Updates, clones, resumes, and imports all pass through appropriate policies |
| Permission revocation has deterministic semantics | Defined checkpoints, mechanisms to block new runs, and handling for started work |

A general condition can be expressed as follows:

~~~text
ALLOW_CREATE =
    actor is authenticated and active
    AND actor has permission to create this schedule type in this tenant
    AND actor is permitted to schedule the requested action
    AND actor holds required permissions on target resources
    AND parameters and destinations are within permitted scope
    AND delegation authority is valid if creating on behalf of another principal
    AND approval conditions are satisfied
    AND time, frequency, and quota limits are satisfied.
~~~

These are concurrent conditions, not a checklist from which to pick any single one.

## 4. Checking permissions by action, target object, and parameters

### 4.1. Schedule creation permission is not permission to do everything via the scheduler

Permissions can be defined according to product needs:

| Illustrative permission | What it allows | Additional checks needed |
| --- | --- | --- |
| `schedule:create` | Initiate a schedule creation request within granted scope | Action type, resources, recipients, and limits |
| `report:view` | View reports under policy | Are exporting, scheduled exporting, and sharing allowed? |
| `report:schedule-export` | Schedule an export of a report | Are the specific data and destination valid? |
| `schedule:create-on-behalf` | Create a schedule on behalf of a principal within granted scope | Which principal, which effect type, and on what delegation basis? |
| `schedule:manage` | Manage permitted schedules | Are changing recipients, principal, or action content permitted? |

These are illustrative permission names. A system may use role-based, attribute-based, or relationship-based models, but it must still express equivalent decisions.

Schedule management permission does not automatically imply permission to access data content. For example, operations staff may be permitted to pause a failing schedule without being allowed to read customer reports.

### 4.2. Object-level authorization: verify the entire relationship chain

A request to create a report-sending schedule containing `projectId` and `reportId` must check:

~~~text
actor belongs to the selected tenant;
project belongs to that tenant;
report belongs to the selected project;
actor is permitted to schedule exporting the report;
report configuration does not expand to resources outside granted scope;
recipients and export destination comply with sharing policies.
~~~

Do not merely check that the actor has permissions on the project and then trust an arbitrary `reportId`. Likewise, verifying that the report belongs to the tenant is insufficient if the actor only has access to part of the project.

If the report is based on a dynamic set of resources, explicitly define whether that set is evaluated against current permissions or a fixed scope. Do not store a "all tenant data" query and assume a valid report ID guarantees every run will stay authorized.

### 4.3. Parameter-level authorization: controlling content within a valid action

The same `REPORT_EXPORT` action can carry different risk levels:

| Parameter | Standard choice | Choice requiring additional permissions or conditions |
| --- | --- | --- |
| Data fields | Aggregated metrics | Personal information or transaction details |
| Recipients | Authorized internal users | External parties or groups containing out-of-scope members |
| Data range | Bounded time window | Entire history or multi-project data |
| Frequency | Within the report type's limits | Short intervals causing continuous data extraction |
| Format/destination | Managed formats and storage | Client-specified URLs or destinations |

Do not treat picking an action from an allowlist as the end of authorization. Parameters can change the nature of the effect an action produces.

## 5. Which identity is accountable for the schedule?

Distinguish:

| Identity | Role |
| --- | --- |
| Actor | The person actually sending the schedule creation or modification request |
| Owner | The person or unit managing the schedule under the product model |
| Authority subject | The principal whose permissions serve as the basis for execution |
| Execution principal | The technical account of the scheduler/worker |
| Approver | The person or approval mechanism when policy requires it |

These values may coincide in simple cases, but they should not be merged into a single `userId` field.

The actor comes from server-verified authentication details. The owner and authority subject must be derived or verified by the server under policy. The execution principal is the worker's identity, not a reason to allow it to access all data.

### 5.1. Creating schedules on behalf of others

If an API accepts `runAsUserId`, the server must separately verify on-behalf creation permission, delegation scope, target principal, and action type. Do not accept it merely because the actor has permission to create schedules for themselves.

For example, a project administrator might be allowed to create report schedules for that project's team; this does not allow selecting a tenant administrator as the authority subject to export extra data.

If on-behalf creation is not needed, remove this field from the public API. Do not let an internal field be automatically bound from JSON.

### 5.2. Creating schedules during an impersonation session

A support agent acting on behalf of a customer should not automatically be able to create a schedule that keeps running for months. Explicitly decide whether this action falls within support scope and whether separate consent is required.

If permitted, record the real actor, effective subject, authorization basis, and the permission subject used for runs. Ending the impersonation session does not by itself determine whether the schedule should continue or stop; policy must define and enforce that behavior.

Do not use schedule creation to convert short-term support access into long-term access that the system has not authorized.

## 6. Narrow request design and server-side checks

### 6.1. API example for a specific schedule type

An illustrative request:

~~~http
POST /projects/project-17/report-schedules
Authorization: Bearer <credential>
Idempotency-Key: create-report-schedule-901
Content-Type: application/json

{
  "reportId": "report-81",
  "recipientGroupId": "group-finance",
  "timing": {
    "type": "DAILY",
    "localTime": "08:00",
    "timeZone": "Asia/Ho_Chi_Minh"
  },
  "startsAt": "2026-12-01T00:00:00Z",
  "endsAt": "2026-12-31T23:59:59Z",
  "format": "SUMMARY_PDF"
}
~~~

The example uses timing and format supported by the product; it does not imply every system must allow daily schedules, PDFs, or use identical limits.

The request does not supply `createdBy`, `approvedBy`, `status`, a service account, an execution command, or an arbitrary data-receiving URL. The tenant is determined from the verified request context and resource relationships; if the API allows choosing a tenant, that choice must still be verified against membership permissions.

A general scheduler API may support multiple actions, but each action needs its own schema and policy. Do not pass an unconstrained `jobArguments` map straight down to the worker.

### 6.2. Verification layers

| Layer | Responsibility |
| --- | --- |
| Structural | Data types, required fields, lengths, supported schema, disallowed fields |
| Normalization | Time formatting, schedule type, identifiers, and defaults per explicit rules |
| Authentication | Valid principal, account, and access context meeting policy |
| Functional authorization | Is creating this schedule type and scheduling this action allowed? |
| Object authorization | Are tenant, project, report, and recipient group relationships valid? |
| Parameter authorization | Are format, filters, exported data, and destination permitted? |
| Limits | Frequency, duration, schedule count, and projected workload |
| Approval | Can it become active immediately or must it await approval? |
| Atomicity | Are permissions, quota, and schedule record consistent under concurrency? |

Normalization must not silently alter the meaning of a request. If the product does not support per-minute schedules, do not silently convert it to hourly without letting the caller know exactly what was accepted.

For internal fields such as `skipAuthorization` or `approved`, reject out-of-schema input rather than binding it into the entity. Crucially, they must have no ability to control server decisions.

### 6.3. Data destinations are resources requiring authorization

A syntactically valid recipient group is not necessarily security-valid. Check whether the group belongs to the tenant, is permitted to receive that data type, and whether group members fall within the sharing scope.

If using dynamic groups, membership can change after schedule creation. For the report example here, re-verify actual recipients at runtime rather than treating a once-accepted group as a permanently safe destination.

If the product allows webhooks, there should be a separately registered and authorized destination model. Besides data-sharing permissions, network destinations must be controlled to prevent using the scheduler to call internal addresses or exfiltrate data outside permitted scope.

## 7. Atomic schedule creation flow

### 7.1. General processing sequence

~~~mermaid
sequenceDiagram
    participant U as Caller
    participant API as Schedule API
    participant P as Authorization Policy
    participant DB as Database
    participant D as Schedule Registrar

    U->>API: Create schedule request and idempotency key
    API->>API: Authenticate, validate schema, normalize
    API->>DB: BEGIN, read data and acquire needed locks
    API->>P: Check action, resources, parameters, subject
    P-->>API: Allow with limits and approval requirement
    API->>DB: Claim idempotency, check and reserve quota
    API->>DB: Write schedule, audit, and outbox
    API->>DB: COMMIT
    DB-->>API: Committed
    API-->>U: ID, version, status, and accepted config
    D->>DB: Read committed outbox
    D->>D: Register per valid status and version
~~~

If the schedule is in `PENDING_APPROVAL`, the registrar must not activate it. The outbox saying "schedule record created" differs from "permitted to execute."

Authorization decisions must use state consistent with the schedule creation data under the chosen semantics. If permissions or memberships live outside the database, there must be versioning, revocation, and runtime checks; an internal transaction cannot lock an external authorization service on its own.

### 7.2. Java pseudocode

The following pseudocode illustrates an API that only creates report export schedules. It is not tied to a specific framework.

~~~java
ScheduleResponse createReportSchedule(
        AuthenticatedPrincipal principal,
        ProjectId projectId,
        CreateReportScheduleRequest request,
        IdempotencyKey key) {

    // Only validate/normalize input; do not treat the request as authorized yet.
    NormalizedReportSchedule proposal = normalizeAndValidate(request);
    TrustedTenantContext tenant = tenantResolver.requireAllowed(principal);

    return database.transaction(tx -> {
        Project project = projects.requireInTenant(
                tx, tenant.id(), projectId);

        Report report = reports.requireInProject(
                tx, tenant.id(), project.id(), proposal.reportId());

        RecipientGroup recipients = groups.requireInTenant(
                tx, tenant.id(), proposal.recipientGroupId());

        CreationDecision decision = authorization.requireCreateReportSchedule(
                tx, principal, tenant, project, report, recipients, proposal);

        // Claim has a unique constraint and a fingerprint of canonicalized content.
        IdempotencyClaim claim = idempotency.claimOrLoad(
                tx, tenant.id(), principal.id(),
                "CREATE_REPORT_SCHEDULE", key,
                fingerprint(project.id(), proposal));

        if (claim.isCompleted()) {
            Schedule existing = schedules.requireById(
                    tx, tenant.id(), claim.scheduleId());
            authorization.requireCanReadCreationResult(principal, existing);
            return ScheduleResponse.from(existing);
        }

        // Use server time; evaluate both frequency and validity window.
        TimingPlan plan = timingPolicy.validateAndPlan(
                proposal.timing(), proposal.startsAt(),
                proposal.endsAt(), decision, clock.instant());

        ScheduleQuota quota = quotas.lockForUpdate(
                tx, tenant.id(), "REPORT_EXPORT");

        quota.requireFits(plan, decision);
        quota.reserveForCreation(plan);

        // Actor/authority subject/status are established by the server.
        Schedule schedule = Schedule.createReportExport(
                tenant.id(),
                principal.id(),
                decision.authoritySubject(),
                project.id(),
                report.id(),
                recipients.id(),
                proposal.format(),
                plan,
                decision.initialState(),
                decision.policyReference());

        schedules.insert(tx, schedule);
        quotas.save(tx, quota);
        auditOutbox.append(tx, ScheduleCreated.from(schedule, decision));
        idempotency.complete(tx, claim, schedule.id());

        return ScheduleResponse.from(schedule);
    });
}
~~~

Assumptions to uphold when implementing:

1. `requireCreateReportSchedule` checks schedule creation permission as well as action, target object, and parameters; not merely a single role.
2. Data affecting permissions and creation conditions must be protected at the defined consistency level, such as locks, versions, or pre-commit change checks.
3. The idempotency claim has a unique constraint and is written in the same transaction. Handle contention, rollback, and fingerprint mismatches.
4. Quota is checked and reserved atomically. The branch returning an existing result must not reserve quota again.
5. Initial state is chosen by the server. Clients cannot set `ACTIVE` or supply an approver themselves.
6. Audit/outbox is written alongside the schedule record. Failure to record mandatory evidence or reserve quota rolls back the transaction.
7. `database.transaction` returns success only after the commit completes.
8. Outbox consumers and dispatchers read authoritative state/version, never trusting an old payload as perpetual execution authority.

The pseudocode only illustrates the flow for a constrained schedule type. If the system allows creating on behalf of others or multiple action types, those choices must be verified and included in the canonicalized content, fingerprint, and authorization decision.

### 7.3. TOCTOU: permissions changing between check and use

A potential gap looks like:

~~~text
T1: API verifies actor still has report export permission.
T2: Administrator revokes the permission.
T3: API commits an ACTIVE schedule based on the stale result.
~~~

The effective boundary must be defined. One can use locks or versions of permission data when it shares a consistent source, or accept a well-defined authorization checkpoint and re-verify before execution.

Do not cache an "allow" decision indefinitely. If revocation must block promptly, the design needs corresponding invalidation and verification mechanisms.

For a schedule already created but not yet executed, the dispatcher/worker must reject new runs once permissions no longer hold under the schedule's model. Earlier successful schedule creation does not override a subsequent effective revocation decision.

## 8. Frequency, duration, and quota are part of the allow decision

### 8.1. A syntactically valid schedule can still be prohibited

Checks needed per action type:

- Minimum interval between runs.
- Projected number of runs within a time window.
- Validity duration and mandatory end date if policy requires.
- Number of resources and recipients per run.
- Number of active, pending-approval, or quota-holding schedules.
- Catch-up mode when the system is down.
- Whether running immediately upon creation or selecting past timestamps is permitted.

Illustrative example: a report type may run at most four times per day and only allow internal recipients. Even if the parser understands a per-minute schedule, the user still must not be allowed to create it.

### 8.2. Account for fan-out

Suppose a configuration permits:

~~~text
50 schedules
x 4 runs per hour
x 24 hours
= 4,800 runs per day

4,800 runs
x 10 recipients
= 48,000 report deliveries per day
~~~

Counting schedules alone does not reflect cost or exported data volume. Approximate or set conservative limits across critical dimensions, then continue enforcing at runtime.

If filters or group memberships are dynamic, workload can grow after creation day. The creation decision does not replace runtime size and fan-out limits.

### 8.3. Quota must resist concurrent requests

The following pattern has a race condition:

~~~text
If current schedule count < 10:
    create new schedule
~~~

Two requests can both observe nine schedules and each create another. Use locks/conditional counters or an equivalent mechanism to check and reserve quota atomically.

Quotas can apply per actor, tenant, action, and resource. Limiting only by actor can be bypassed with multiple accounts; limiting only by tenant can let one user consume the entire team's share.

Schedules awaiting approval also consume data and may hold quota. Policies are needed for expiration, releasing quota, and capping pending requests. Releasing or transferring quota across states must be safe under repeated processing.

### 8.4. Time must be interpreted in business terms

A schedule for "08:00 daily in the chosen time zone" differs from "every 24 hours from the previous run." Store both the recurrence rule and the time zone, instead of converting only the first run to UTC and losing the original intent.

In time zones with seasonal clock changes, local times can repeat or not exist. The system needs explicit rules for those cases and a way to preview projected runs.

The server must use a trusted time source when checking past-due or start times. Do not rely on a `clientNow` field to allow creating an already-expired schedule.

Catch-up also needs a policy. After a week of downtime, do not automatically fire all missed runs as a burst of data exports or payments that the creator was never authorized to trigger.

## 9. Approval and activation must bind to the exact schedule version

### 9.1. Illustrative state machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: Approval required
    [*] --> ACTIVE: Policy allows direct activation
    PENDING_APPROVAL --> ACTIVE: Approve exact version and re-verify
    PENDING_APPROVAL --> REJECTED: Reject
    PENDING_APPROVAL --> EXPIRED: Approval wait timed out
    PENDING_APPROVAL --> REVOKED: Revoke
    ACTIVE --> PAUSED: Pause
    PAUSED --> ACTIVE: Sufficient permissions and conditions on resume
    ACTIVE --> REVOKED: Revoke
    PAUSED --> REVOKED: Revoke
    ACTIVE --> EXPIRED: Expired
    PAUSED --> EXPIRED: Expired
~~~

Not every schedule requires a separate human approver. However, if policy requires approval, it must be enforced on the server and not bypassed via another endpoint.

### 9.2. Approval must bind to content

Approval evidence should reference:

~~~text
schedule_id
schedule_version
action
authority_subject
resource_scope
destination_scope
timing and duration
relevant business limits
fingerprint of the content needing approval
approver or automatic policy basis
decision expiration
~~~

If approval was granted to send a weekly summary report to an internal group, and it is later changed to a detailed hourly report to an external destination, the old approval no longer applies to the new content.

When enforcing separation of creator and approver, check the real actor of both actions. Two different login sessions of the same person do not constitute two independent individuals.

Approval permission must also be bound to tenant and action type. Someone authorized to approve schedules in project A must not approve a schedule belonging to project B merely by swapping IDs.

### 9.3. Activation must re-verify conditions that may have changed

Between submitting for approval and approving, the report's scope may have changed, the recipient group may have gained new members, the actor may have lost permissions, or quota may have changed.

Upon activation, check that policy-required conditions still hold. Do not merely set `status = ACTIVE` because an approval row exists in the database.

If quota was reserved when creating the request, the activation step confirms the reservation is still valid and transitions state appropriately without reserving quota a second time. If the reservation expired, reallocate under policy before activating.

### 9.4. Do not modify active content before approval

For changes requiring approval, create a new version in a pending state, separate from the active version. Policy determines whether the old version continues running while awaiting approval or must be paused.

Do not directly overwrite recipients or the action in the active record and then create an approval request. During the wait for approval, the dispatcher could already execute the unauthorized content.

Workers must know which version they are running and verify that version's validity. A stale message must not trigger a revoked version.

## 10. Paths that must enforce the same policy

### 10.1. Edit, clone, import, and resume

| Operation path | Risk if only the creation endpoint is checked |
| --- | --- |
| Edit recipients | Switch to an external destination without checking sharing permissions |
| Edit frequency or duration | Increase workload beyond permissions or make the schedule live indefinitely |
| Edit action or resources | Turn a low-risk schedule into a sensitive effect |
| Clone schedule | Copy an authority subject or approval the cloner does not hold |
| Import configuration | Inject internal fields such as status, service account, or bypass flags |
| Resume old schedule | Reuse lost permissions or conditions no longer valid |
| Transfer owner | Implicitly change authority subject and data scope |
| Batch API | Create many schedules without checking each object and total quota |

An authorization helper called only in the create-schedule controller will not protect other paths. Place the rules in a shared business layer while still maintaining permission checks at appropriate access boundaries.

Cloning creates a new schedule that must be evaluated against the current actor, content, and new quota. Do not copy approval markers as decorative attributes.

### 10.2. Idempotency for schedule creation requests

When a client times out and retries a request, the same creation intent should not spawn unintended extra schedules.

An illustrative key scope:

~~~text
tenant_id + actor_id + operation_type + idempotency_key
~~~

The fingerprint must include inputs that alter meaning: project, report, recipients, authority subject if selectable, format, supported filters, timing rules, time zone, and validity range.

The same key with different content must be rejected. A valid retry branch returns the created schedule per current access permissions, without recreating the schedule or reserving quota again.

Idempotency does not prevent a user from intentionally sending a new key. If the product prohibits multiple schedules for the same business purpose, add appropriate constraints. Do not automatically apply a unique constraint across all identical configurations when separate identical schedules are legitimately permitted by the product.

### 10.3. A valid schedule does not bypass per-run invariants

A sensitive action still requires object-level authorization, state machine checks, transactions, and idempotency at runtime. For example:

- A refund schedule must not refund an already-refunded request.
- Two payment schedules must not both pay an invoice beyond its remaining obligation.
- A price update schedule must not modify a locked price version if policy forbids it.
- A report export schedule must not include data outside the subject's scope.

Effect locks may need to bind to the target object and business period, not just the schedule ID. Two different schedules targeting the same invoice must not produce two payments merely because each schedule has its own lock.

Similarly, changing the schedule version does not automatically grant permission to re-execute an already-completed effect for the same business obligation.

## 11. Auditing and revocation must preserve accountability

### 11.1. What to record when creating a schedule

A schedule creation event may include:

| Group | Illustrative information |
| --- | --- |
| Identifiers | Event ID, schedule ID, version, request ID, and creation operation ID |
| Identities | Real actor, owner, authority subject, and tenant |
| Content | Action, resources, data scope, and destination reference |
| Timing | Accepted timing rule, time zone, start, and end |
| Decision | Policy/policy version, outcome, limits, and reason |
| Approval | Pending status, approval reference, and approver if any |
| Outcome | Committed schedule record, initial status, and related quota |

There is no need to store full report contents, credentials, or execution tokens in audit logs. Recipient references and accepted scope are typically more useful than duplicating sensitive data.

Do not store the creator's short-lived access token as a substitute for a long-term permission model. If external integration requires credentials, use appropriate secrets management and delegation mechanisms; never embed credentials in schedule configs, URLs, or queue payloads.

A `schedule.created` event only asserts that the schedule was durably created. It does not assert that all future runs are authorized or have succeeded.

### 11.2. Recording rejected requests

Internal reason codes can distinguish:

~~~text
SCHEDULE_CREATE_NOT_ALLOWED
SCHEDULE_ACTION_NOT_ALLOWED
RESOURCE_SCOPE_DENIED
RECIPIENT_SCOPE_DENIED
DELEGATION_NOT_ALLOWED
TIMING_POLICY_VIOLATION
SCHEDULE_QUOTA_EXCEEDED
APPROVAL_REQUIRED
~~~

`APPROVAL_REQUIRED` may be a pending-approval outcome rather than an error, depending on the API. The contract must state clearly what state the schedule was saved in.

Messages returned to the client should not leak the existence or details of out-of-scope resources. The system can return appropriate external messages while storing detailed reasons in access-controlled audit logs.

A rejection event written inside a transaction that then rolls back will also vanish. If these attempts must be recorded durably, use an appropriate independent write path; failure to log must not turn a deny decision into an allow.

### 11.3. Permission revocation and schedules that have already spawned work

When permissions are lost, the system may need to:

1. Prevent new runs from being generated.
2. Invalidate pending messages that have not yet created effects, per policy.
3. Evaluate operations that have already been accepted or started.
4. Record the stop, the reason, and the effects that already occurred.

Do not promise that revoking a schedule will reverse already-sent reports or transferred funds. For the report example using current permissions, the worker checks permissions and recipients before a new export; revoked permissions must block new effects per the defined effective boundary.

If races between revocation and run startup must also be blocked, there must be appropriate versioning, locking, or fencing at the effect-decision point. Checking only a flag in the schedule management UI is insufficient.

### 11.4. Signals to monitor

- Repeated schedule creation rejections across different reports or tenants.
- Unusual spikes in schedule counts, frequencies, or recipient counts.
- Repeated changes from internal destinations to higher-risk destinations.
- Active schedules missing an allow decision or version-matching approval.
- Principals who no longer hold permissions still producing new policy-violating exports.
- Actual quota mismatching the number of quota-holding schedules.
- Messages from a revoked version still creating effects.

These are signals for investigation and do not by themselves prove malicious intent by an actor. Correlate them with authorization decisions, committed configurations, and actual effects.

## 12. End-to-end example: creating a revenue report schedule

Suppose a tenant's policy has these illustrative rules:

- The creator must have permission to create schedules and schedule report exports in the project.
- Only summaries may be sent to permitted internal groups.
- Each schedule runs at most once per day and has an end date.
- Recipients and the authority subject's permissions are re-checked before each run.
- Schedules exceeding normal scope must go through a separate workflow; this endpoint does not escalate privileges.

A valid flow:

1. `user-42` requests creating a schedule for `report-81` belonging to `project-17` in `tenant-a`.
2. The server authenticates the actor, resolves the tenant, and loads the report via the project–tenant relationship.
3. The server checks schedule creation permission, summary report export permission, and `group-finance`.
4. The server checks timing, duration, frequency, and quota.
5. Actor and authority subject are set by the server, not taken from self-declared fields.
6. The server writes schedule version 1, quota reservation, idempotency, and audit/outbox in the same transaction.
7. The response returns the ID, version, status, and accepted schedule.
8. On each run, the dispatcher/worker enforces current permissions, verifies recipients, and applies execution limits.

Tampered requests must be handled properly:

| Caller modification | Expected result |
| --- | --- |
| Change `reportId` to a report in another tenant | Schedule is not created |
| Pick a report in the same tenant but outside granted projects | Schedule is not created |
| Change recipient group to a group not permitted for data sharing | Schedule is not created |
| Send `runAsUserId` set to an administrator | Identity is not used for authorization; rejected per schema/policy |
| Send `status: ACTIVE` or `approvedBy` | Status or approval evidence cannot be controlled |
| Change frequency to every minute | Out-of-policy configuration is rejected |
| Retry with the same key and same content after timeout | Returns existing schedule per current permissions; does not reserve quota again |
| Send multiple new keys to exceed maximum schedule count | Atomic quota blocks schedules beyond the limit |
| Clone a schedule belonging to someone with broader permissions | Re-evaluated against the cloning actor's permissions; broad permissions are not copied |

A week later, if `user-42` is removed from the project, new exports must stop under the chosen permission model. The schedule must not continue merely because creation was once valid.

If an ineligible member is added to the recipient group, the system handles it per the defined policy, such as blocking the export or delivering only to permitted recipients. Data must never be silently delivered to unauthorized users.

## 13. Testing schedule creation authorization

Testing must observe the response, schedule record, quota, idempotency, audit, and whether the dispatcher can generate jobs. A rejected response that still leaves an active schedule or corrupts quota remains a bug.

| Scenario | What to verify |
| --- | --- |
| Unauthenticated call to create API | No schedule created, no jobs dispatched |
| Has report read permission but lacks schedule creation permission | Rejected per policy; automation permission is not implicitly granted |
| Has schedule creation permission but lacks report export permission | Data export schedule is not created |
| Change tenant or project ID | Cannot bypass membership constraints and resource relationships |
| Report in same tenant but outside actor's scope | Object-level authorization blocks request |
| Mismatched report ID and project ID | Do not trust individually valid IDs in isolation |
| Choose recipient destination not allowed for data sharing | Schedule not created even if actor can view the report themselves |
| Client sets actor, owner, or authority subject | Server-established identities cannot be altered without authorization |
| Support agent creates schedule beyond impersonation scope | Rejected; real actor is preserved in evidence |
| Send internal fields `approved`, `skipAuthorization`, `status` | No influence on server decisions |
| Create schedule requiring approval then call activate endpoint directly | Approval is not bypassed |
| Self-approve in a model forbidding self-approval | Blocked based on the real actor |
| Edit recipients after approval | Old approval does not apply to the new content |
| Permission revoked concurrently with schedule creation | Result matches defined effective boundary; no unauthorized new runs |
| Two requests competing for the last quota slot | Quota is not exceeded |
| Two concurrent requests with the same idempotency key | One creation outcome; quota is not reserved twice |
| Same key but different report, recipients, or timing | Rejected as content conflict |
| Failure between writing schedule and writing quota/outbox | Transaction leaves no partial state |
| Commit succeeded but response lost | Retry does not create an extra schedule |
| Pending approval expires | Does not become active and releases quota per policy, even under repeated processing |
| Clone, import, or batch request | Per-schedule permissions and total relevant limits apply |
| Resume after losing permissions or expiring | Cannot re-enable using stale permissions |
| Frequency too short or duration too long | Blocked per action policy |
| Repeated/non-existent local time | Result matches defined timing rules; no unintended extra runs |
| Multiple catch-up runs after downtime | Does not exceed granted catch-up mode and limits |
| Recipient group membership changes after creation | New run does not send to unauthorized recipients |
| Report adds fields or expands scope | Does not silently expand the schedule's export scope |
| Old message of a revoked version is redelivered | Does not reactivate invalidated content |
| Two schedules targeting the same financial effect | Business invariants still block duplicate effects |

For race conditions, use synchronization points to control the order of permission checks, quota reservation, and commit. Running two requests sequentially does not verify concurrency.

For transactions, read committed state back from an independent connection. Check both outbox and quota, not only schedule row counts.

For permissions, test both allowed and denied paths for the same action. A system that rejects every request could pass all negative tests while failing functional requirements.

For timing, use a controllable clock and boundary cases for starts/ends, time zones, and catch-up. Do not rely on whatever time a test happens to run to conclude a policy is correct.

## 14. Design completion criteria

A schedule creation authorization design should answer:

- Who are the actor, owner, authority subject, and execution principal?
- Which actions, on which resources, and with which parameters and recipients is the creator allowed to schedule?
- Does the schedule use current permissions or a bounded durable delegation?
- How are frequency, duration, fan-out, quota, and catch-up controlled?
- Which version and content is approval bound to; what changes require re-evaluation?
- Do edit, clone, import, resume, and on-behalf creation paths enforce the same policies?
- Are permissions, quota, idempotency, schedule records, and audit consistent under failures or contention?
- Upon permission revocation, what is blocked immediately, what was already accepted, and what is irreversible?
- Do runs continue to enforce object-level permissions, state machines, and business invariants?

The decision to allow creating a schedule must describe a specific, bounded execution capability. Only when identity, content, resources, recipients, and timing are explicitly constrained can the scheduler support automation while upholding the system's business rules.
