# Role activation period

A person assigned a role is not necessarily permitted to use every permission of that role at all times. An employee may hold a long-term approval role assignment, yet be allowed to activate it only within a specific session, after meeting prerequisites, and for a bounded time window.

If the system checks only at login and keeps the role list in the session for hours, the user can keep approving after the activation period expires. A background task, stale token, or cached result can also extend permissions beyond the granted boundary if temporal semantics are not preserved.

This lesson belongs to the **Role Design** chapter of business logic security. The focus is on defining, granting, and enforcing role activation periods; protecting object-level permissions, state, and business invariants across expiration, revocation, concurrency, and retries.

## 1. Distinguishing types of time boundaries

The following boundaries may coexist, yet they do not replace one another:

| Concept | Meaning |
|---|---|
| Role assignment period | During which window the user is assigned or eligible to use the role |
| Role activation period | During which window the role is brought into the usable permission set in a session or context |
| Session lifetime | How long an authenticated session remains accepted |
| Token lifetime | During which window a token can be accepted under the authentication contract |
| Operating schedule | Role or action may only be used during defined shifts, days, or schedule windows |
| Execution deadline | Before which milestone an accepted command must start or complete |

For example:

```text
APPROVER role assignment:   09:00 → 17:00
Activation in session S:    10:15 → 10:30
Session S:                  08:00 → 18:00
Active token:               10:10 → 10:25

Window usable via this token:
                            10:15 → 10:25
```

A still-valid token does not extend an activation. A still-valid activation also does not make an expired token valid.

### 1.1. An active role is not permission on every object

An active `APPROVER` role can provide a baseline capability. When approving a specific order, checks are still required for:

- Matching granted tenant, unit, or scope.
- Matching target object and action type.
- Sufficient approver limit.
- Content and state permitting a decision.
- No self-approval or separation-of-duties violation.
- No duplicate decision or business side effect.

The activation period is an additional boundary. It does not remove the remaining conditions.

### 1.2. An expired role does not necessarily lock all other permissions

A person may be both a regular employee and able to activate an approval role. When the approval activation expires, they may still edit their own drafts using another valid grant.

The system must filter out grants that are no longer eligible for the evaluated action, then combine remaining grants per policy. Do not assume an expired activation forbids unrelated operations.

Conversely, an action requiring an active approval role must never fall back to another role lacking equivalent authority.

## 2. Defining the activation contract before implementation

An activation policy must clearly answer:

| Question | Example decision needed |
|---|---|
| Who may activate? | Users with an active assignment in the tenant |
| Where is it activated? | A session, device, or identified context per model |
| What prerequisites are needed? | Step-up confirmation, reason, approval, or risk conditions per policy |
| When does it start? | Immediately upon grant or an allowed future timestamp |
| What is the maximum duration? | Duration defined by policy and bounded by related deadlines |
| Does it auto-extend? | Only if explicit policy exists; user activity does not implicitly extend permissions |
| What does revocation affect? | New commands, other sessions, old tokens, and pending executions |
| What is the check milestone? | At command acceptance, before external effect, or multiple milestones |
| May conflicting roles be active together? | According to separation-of-duties constraints |

Numbers like 10 or 30 minutes are meaningful only when tied to defined needs and risk. There is no universal duration suitable for every role.

### 2.1. Activation scope must be stored explicitly

A record might include:

```text
activationId
tenantId
subjectId
roleId
assignmentId
sessionId or executionContextId
notBefore
expiresAt
status or revocation timestamp
assignmentVersion
activationVersion
policyVersion
supporting confirmation or approval basis if any
```

Do not store just `user.activeRole = APPROVER` if the goal is scoping to a single session. A global flag can leave the role unintentionally active in another browser or another application used by the same person.

The client may send `activationId` to select context. The server must still load and verify that the record belongs to the exact user, tenant, role, and current session.

### 2.2. Requested duration is unauthoritative input

A user can propose a duration, but the server must cap it against policy and the current assignment.

For example, the user requests activation until 10:45 while the assignment ends at 10:20. The API may reject or grant a shorter window per contract; it must never extend the assignment to satisfy the request.

If the system narrows the window, the response must state the timestamps actually granted. The UI must not keep displaying the requested duration as if it were granted permission.

## 3. Time and state model

### 3.1. Use half-open intervals

An easily verifiable convention:

```text
notBefore <= decisionTime < expiresAt
```

At exact `notBefore`, activation becomes usable. At exact `expiresAt`, a new usage is no longer valid.

The convention must be consistent across API, database, cache, workers, and tests. Avoid one layer using `<= expiresAt` while another uses `< expiresAt`.

An interval where start equals end or start is after end is not a valid-duration activation.

### 3.2. Intersect mandatory intervals

For continuous intervals sharing the same semantics:

```text
effectiveStart = max(
    assignmentStart,
    activationStart,
    sessionStart,
    tokenStart,
    applicableScheduleStart
)

effectiveEnd = min(
    assignmentEnd,
    activationEnd,
    sessionEnd,
    tokenEnd,
    applicableScheduleEnd
)
```

A usable window exists only if `effectiveStart < effectiveEnd` and the check timestamp falls inside that window.

Non-applicable layers must be explicitly determined by policy. Missing time-limit data due to a load failure never implicitly means infinite.

If a schedule permits multiple disjoint intervals, retain the set of intervals. Never take the earliest start and latest end and accidentally allow the break between shifts.

### 3.3. Status labels do not replace time checks

A model might include:

| Label | Meaning |
|---|---|
| REQUESTED | Requested, not yet usable |
| SCHEDULED | Granted, start timestamp not yet reached |
| ACTIVE | Granted for use; time and boundaries must still be checked |
| REVOKED | Revoked |
| EXPIRED | Time validity expired per model |

Some labels can be derived from data rather than updated by a job. Either way, requests arriving after `expiresAt` must be blocked even if the status column still says `ACTIVE`.

A background job can clean up data or update UI state. It should not be the sole source deciding whether permissions have expired.

## 4. Granting and extending activations under control

An activation flow might include:

1. Authenticate caller, session, and tenant.
2. Load authoritative assignment for the exact role.
3. Verify caller eligibility to activate and satisfaction of additional requirements.
4. Check whether currently active roles conflict per policy.
5. Compute actual granted window from request and all relevant bounds.
6. Persist activation, basis, audit, and idempotency result within a consistency boundary.
7. Return `activationId` and actual granted timestamps after commit.

Authority to submit an activation command must be defined separately. Do not require users to already hold the active privileged role in order to request activating it, yet never let an arbitrary user pick a `roleId` and self-grant an assignment.

### 4.1. Role assignment and activation are two distinct decisions

If the assignment was revoked or expired, the activation endpoint must never re-grant the assignment.

If policy requires prior approval, creating an activation request does not grant permissions yet. Distinguish requested state from a validly issued activation.

Roles and limits come from server-side policy. Client-sent fields such as `approved=true`, `role=SUPER_ADMIN`, or `expiresAt` never become authoritative facts.

### 4.2. Concurrent activation of conflicting roles

If policy forbids two roles concurrently in one session, two activation commands must coordinate over the same session scope so both do not observe “no conflicting role yet.”

If forbidden per person across all sessions, locking only a single session is insufficient. Coordination must cover the exact subject and scope defined by the rule.

Even if an order-preparation role can be turned off and an approval role turned on, action history on the transaction must still be evaluated. Switching activations does not erase that the person prepared the content and does not allow self-approving their own transaction.

### 4.3. Renewal is not an ordinary request

A permission-using request must not auto-extend `expiresAt` unless policy allows it.

If renewal is supported, re-check assignment, session, additional conditions, conflicts, and time limits. A sliding-expiration mechanism also needs an absolute cap if continuous activity must not hold permissions indefinitely.

A new activation can be created or a versioned, audited change recorded per model. Never let two concurrent renewal requests push the deadline past the limit each request checked individually.

Retrying the same activation or renewal command must return the stored result, rather than recomputing the end time from retry time and granting extra duration.

## 5. Java example: checking the effective window

The snippets use Java time types to illustrate rules and do not form a complete application.

```java
record TimeWindow(
        Instant fromInclusive,
        Instant untilExclusive) {

    TimeWindow {
        Objects.requireNonNull(fromInclusive);
        Objects.requireNonNull(untilExclusive);

        if (!fromInclusive.isBefore(untilExclusive)) {
            throw new IllegalArgumentException("INVALID_TIME_WINDOW");
        }
    }

    boolean contains(Instant instant) {
        return !instant.isBefore(fromInclusive)
                && instant.isBefore(untilExclusive);
    }

    static Optional<TimeWindow> intersect(
            List<TimeWindow> requiredWindows) {

        if (requiredWindows.isEmpty()) {
            throw new IllegalArgumentException("MISSING_TIME_BOUNDARIES");
        }

        Instant start = requiredWindows.get(0).fromInclusive();
        Instant end = requiredWindows.get(0).untilExclusive();

        for (TimeWindow window : requiredWindows) {
            if (window.fromInclusive().isAfter(start)) {
                start = window.fromInclusive();
            }
            if (window.untilExclusive().isBefore(end)) {
                end = window.untilExclusive();
            }
        }

        if (!start.isBefore(end)) {
            return Optional.empty();
        }

        return Optional.of(new TimeWindow(start, end));
    }
}
```

Required classes live in `java.time` and `java.util`. Logic does not depend on display timezones because timestamps are normalized to exact instants.

The function accepts only properly selected mandatory continuous intervals. It does not decide which layers to skip, handle multi-shift schedules, or verify authoritative input data.

An assignment with no time limit needs a representation explicitly permitted by policy. Never turn any null field or data-loading error into an infinite window.

### 5.1. Checking activation in the right context

Pseudocode at the authorization boundary:

```java
ActivatedRoleEvidence requireActiveRole(
        RoleUseContext context,
        RoleAssignment assignment,
        RoleActivation activation) {

    bindings.requireMatch(
            context, assignment, activation);

    assignment.requireIssuedAndNotRevoked();
    activation.requireIssuedAndNotRevoked();

    rolePolicy.requireAcceptedPolicyContext(
            assignment, activation, context);

    // Builder confirms all required boundaries for this flow are present.
    List<TimeWindow> windows = timeBoundaries.requiredFor(
            context, assignment, activation);

    TimeWindow effective = TimeWindow.intersect(windows)
            .orElseThrow(() ->
                    new RoleUnavailable("NO_EFFECTIVE_ACTIVATION_WINDOW"));

    Instant decisionTime = authoritativeClock.instant();

    if (!effective.contains(decisionTime)) {
        throw new RoleUnavailable("ROLE_NOT_ACTIVE_AT_DECISION_TIME");
    }

    return new ActivatedRoleEvidence(
            activation.id(),
            assignment.id(),
            context.identity(),
            decisionTime,
            effective.untilExclusive());
}
```

Implementation contract:

- `bindings` verifies tenant, subject, role, assignment, session or context, and appropriate representation relationships.
- Identity, session, and token in `context` are already verified; request body cannot select another person to check.
- “Issued and not revoked” confirms the permission was validly issued and has not been revoked. Time is still checked separately, independent of any label-transition job.
- `requiredFor` confirms all necessary layers are included, not merely returning any non-empty list.
- `authoritativeClock` is the system time source chosen for consistency requirements, never taken from browser time or client headers.
- Loaded data must be protected or verified under required consistency boundaries. Pure functions do not solve concurrent revocation.
- Evidence binds to context and evaluation timestamp; it is not a new client-modifiable permission usable indefinitely.

For disjoint schedules, the schedule selector must identify an allowed interval containing the evaluated instant or reject if none matches. If schedule selection and verification occur far enough apart to cross a boundary, re-evaluate appropriately rather than keeping a stale conclusion.

## 6. Checking at the point of permission use

Checking only at login or activation creation misses requests arriving after expiration.

An approval command might follow this flow:

```text
Authenticate request and scope
    → load record alongside required authorization facts
    → check role currently active in context
    → check object-level permissions, limits, and separation of duties
    → check state, revision, and business conditions
    → write decision with audit and outbox if any
    → commit
```

Every path that can record a decision—including HTTP, consumers, admin tools, and jobs—needs an appropriate authority model. Never let a consumer see a role name in a message and assume permissions are still valid.

### 6.1. Choosing explicit evaluation milestones

A request may pass through multiple timestamps:

```text
receive request
    → wait for lock
    → evaluate permissions
    → write data
    → commit
    → worker starts external side effect
```

The role can expire between these milestones. Define which milestone matters for each action.

In the Java function example, validity is checked at decision time after facts are prepared. If the transaction waits further or effects occur later, do not interpret the function as proving permissions remain valid at every future milestone.

If policy requires permissions to remain valid before a critical execution point, an enforcement gate or deadline-bounded authorization mechanism is needed at that point. Adding one check at request start does not guarantee “permission still valid at commit” or “permission still valid when external service executes.”

### 6.2. Request starts early but uses permissions late

Suppose activation expires at 10:30. A request arrives at 10:29:59 but waits on a lock until 10:30:05.

If policy checks at decision time after acquiring the lock, the request must be blocked. Do not use request-arrival time to extend permissions unless the contract explicitly chose that milestone and protects its consequences.

The time source must also match semantics: transaction start time and actual evaluation time may differ depending on technology. The time adapter must provide the milestone required by policy.

### 6.3. Expiration does not erase historical decisions

A decision validly accepted within the permitted window retains its history after the role expires. Never turn that decision into “never approved.”

Subsequent actions may require a different active permission or activation. Having approved earlier does not authorize performing every subsequent step.

If a cancellation or invalidation workflow exists, execute it through an authorized action with corresponding audit.

## 7. Concurrency, revocation, and idempotency

### 7.1. Revocation can occur before expiration

A role before `expiresAt` can still lose usability because:

- The assignment is revoked.
- The activation is deactivated or revoked.
- The session is terminated.
- The user loses required membership.
- Policy changes make the old activation unacceptable.

Therefore, time comparison is only part of the check. A future end timestamp does not prove the permission is still granted right now.

Define the revocation guarantee: effective at the permission source, on every new request, or after an acceptable delay. Never promise immediate revocation if the architecture only checks self-contained tokens or TTL caches.

### 7.2. Coordinating over the right data scope

Activate, extend, revoke, and usage commands can race. If usage must be blocked once revocation takes effect, they must coordinate via locks, versions, authority generations, or an equivalent mechanism.

Locking only the business object does not lock the activation or assignment. Locking only the activation also does not prevent another path from modifying the assignment without following the protocol.

When touching multiple aggregates, use a consistent lock ordering and an explicit model for permission sources outside the local database. One transaction does not make external identity-system facts atomic.

When versioned, a revocation or renewal change must advance the relevant version or generation per contract. Never let a renewal based on stale state overwrite an already-accepted revocation.

### 7.3. Concurrent re-issuance and renewal

Two renewal commands can read the same end timestamp and compute durations differently. Arbitrarily adding time can push the result past the limit.

Policy should define the anchor point, maximum window, and renewal conditions; writes must verify versions and related states. Re-granting after expiration can be a new activation with a new basis rather than silently rewriting history.

An assignment about to expire remains an upper bound if policy forbids keeping an activation beyond the assignment. Do not auto-extend both records from an activation-renewal command.

### 7.4. Retries do not extend duration or effects

For the same activation command and fingerprint, a retry must return the existing `activationId` and granted window. It must not create a new activation starting from retry time.

For a business command already accepted while the role was valid, a replay is not a new usage creating another decision. Permission to read the old result must be checked under read-result actions and current authentication state.

If a prior command has an ambiguous commit outcome, reconcile using a stable identifier. Never both report an expired role and re-execute the effect under a broadly privileged technical identity.

## 8. Tokens, sessions, and caches must not extend activations

### 8.1. Token still valid while role usage window has ended

A token may outlive an activation. If the application only inspects the token and sees an `APPROVER` claim, it can accept operations after the role is no longer active.

Design options may include:

- Checking activation and assignment at the authoritative source upon permission use.
- Binding the token to `activationId` and bounding privileged claims by the corresponding end timestamp.
- Checking authority generations or revocation mechanisms per system guarantees.
- Using lifetimes and caches aligned with acceptable staleness.

These options carry different guarantees. A properly signed token proves facts about issuance; it does not automatically reflect changes occurring after issuance.

If early revocation is required, shortening token lifetime alone does not create immediate effect. The design must have a mechanism meeting that requirement or document the corresponding limitation.

### 8.2. Session refresh does not auto-refresh privileged roles

Refreshing tokens or maintaining sessions can serve regular permissions. It should not push an activation's `expiresAt` further out.

When issuing a new token, inspect the current activation and include only capabilities still permitted per contract. Never copy the privileged role list verbatim from the old token ignoring expired windows.

Conversely, if the user requests a valid new activation, issuance must go through the corresponding check, versioning, and audit flow. Do not treat routine refresh as satisfying all activation requirements.

### 8.3. Bounding cache TTL by the nearest milestone

Suppose an `ALLOW` decision is cached. Its lifetime should not exceed the known validity boundary:

```text
remaining = effectiveEnd - currentAuthoritativeTime

if remaining <= 0:
    do not use decision as an active permission

else:
    cacheTtl <= min(configuredTtl, remaining)
```

`effectiveEnd` is the nearest limit among applicable boundaries, not solely `activationEnd`.

Cache keys must preserve tenant, subject, session, role, action, and any versions or attributes on which the decision depends. An activation in session S1 must never unlock permissions in S2 if policy scopes by session.

TTL alone still does not solve early revocation. Coordinate invalidation or version verification per chosen consistency level. When a verification source fails, never fall back to treating the role as indefinitely active.

## 9. Background tasks and long-running actions

### 9.1. Choosing an execution authority model

The following two models have different meanings:

| Model | What must be protected |
|---|---|
| Permissions checked when accepting a bounded execution | Persist basis, object, content, operation ID, deadline, and cancellation rules if any |
| User permissions must remain active before critical effect | Worker must re-check per policy at that milestone; expiration leads to waiting or appropriate rejection |

Do not accidentally switch from the second model to the first merely because work passes through a message queue.

Workers also need appropriate identities and technical permissions. A message carrying `roleActive=true` does not prove it came from an authoritative source or still satisfies current conditions.

### 9.2. Role expires while work is queued

If policy requires the role to remain active when the worker starts, an execution waiting too long must be handled per contract: halt, require re-authorization, or route to authorized handling.

If policy allows an accepted execution to continue, preserve the exact granted scope. Never let it pick up new objects, increase amounts, or add another action after the user's activation ends.

Whether revocation blocks queued executions must also be specified separately. Revocation does not automatically undo an external effect that already occurred.

### 9.3. Batch jobs do not mean using permissions forever

A large batch may span past activation expiration. If each item is a new action requiring active permissions, check at the corresponding milestone for each action.

If the batch is a single bounded command authorized at intake, lock the batch scope and limits. Never let the worker keep pulling new IDs or data from a list that can be modified later.

Technical retries must preserve `executionId` and idempotency. Do not use each retry to request or implicitly create a new activation.

## 10. Timezones, work schedules, and clocks

### 10.1. Store unambiguous instants, display per context

An absolute milestone should have an unambiguous representation. For example:

```text
09:00 with offset +07:00
    corresponds to
02:00Z on the same day
```

In Java, `Instant` fits representing an absolute point in time. Timezones should be handled when parsing local schedules or rendering for users.

Never let changing a browser timezone or personal profile alter the window granted by policy.

### 10.2. Recurring schedules need extra rules

A schedule “08:00 to 17:00 local time” requires specifying the timezone and applicable calendar. A 22:00 to 06:00 shift crosses midnight; multiple shifts per day create disjoint intervals.

In regions with seasonal clock changes, a local hour may not exist or may occur twice. Policy and conversion layers must define explicit handling; never let a library default silently decide who has permissions.

Each occurrence can be converted into exact instant intervals per the applicable schedule version. Retain enough context to explain which schedule bounded the activation.

### 10.3. Choosing time sources and testability

Never use client-supplied time as the source deciding validity. Nodes need a time source and skew bounds fitting requirements; clock anomalies must be observable.

In-process elapsed timers and calendar instants serve different purposes. An elapsed counter cannot represent a shared expiration milestone across multiple services.

In code, pass a clock or time port so tests can control start, boundary, and post-expiration instants. A mock clock is a testing tool, not a public input field for callers to pick whatever time they want.

## 11. Audit and user feedback

History should show:

- Who received the assignment, who activated, and in which tenant.
- Which session or context the activation binds to.
- Requested window and actual granted window.
- `AssignmentVersion`, `policyVersion`, and relevant supporting basis.
- Who extended, revoked, or deactivated the activation.
- Which sensitive command used which activation and at what evaluation timestamp.

Do not log raw tokens, session cookies, or secret keys. If linking sessions in audit is needed, use a reference that is not reusable authentication material.

Expiration events recorded late by a job must distinguish the end of validity from the timestamp the system logged the event. Do not imply permissions remained valid until the job ran.

The UI may display active roles, a countdown, and a reactivate button. The countdown aids UX, while the server still checks on every privileged action.

When a role expires, responses should indicate reactivation or step-up authentication is needed if the caller is permitted to know. Never auto-resubmit a sensitive decision after the user reactivates while skipping their confirmation of changed content.

Past successes should not be displayed as failures merely because the role is now expired. Distinguish committed command results, current permission state, and authority to execute new commands.

## 12. Testing role activation periods

### 12.1. Testing time boundaries

For `[10:15, 10:30)` under the chosen convention:

| Evaluation timestamp | Result for time condition |
|---|---|
| Before 10:15 | Not yet usable |
| Exact 10:15 | Usable if other conditions hold |
| Mid-window | Usable if other conditions hold |
| Immediately before 10:30 at supported resolution | Still within window |
| Exact 10:30 | No longer permits new usage |
| After 10:30 even if status still ACTIVE | No longer permits new usage |

Resolution tests must match how timestamps are stored and compared between application and database. Avoid tests relying on precision the storage layer drops.

With multiple boundaries, make each layer expire earliest in turn to verify the system takes the true minimum. Include both disjoint intervals and intervals touching at a single instant.

### 12.2. Abuse-scenario matrix

| Scenario | Outcome to verify |
|---|---|
| Assignment exists without required activation | Cannot use role permissions |
| Activation still valid but assignment expired | Bounded by assignment |
| Token still valid but activation expired | Cannot use stale role claim to continue |
| Activation valid but token or session rejected | Not allowed by activation alone |
| Client sends `expiresAt` later than granted milestone | Does not expand permissions |
| Client alters machine clock or time header | Does not alter authoritative time source |
| Using activation of another subject or tenant | Rejected per binding |
| Using session S1 activation in S2 | Enforces defined per-session boundary |
| Calling refresh after activation expires | Does not auto-reactivate privileged role |
| Retrying same activation command | Returns same activation and granted window, adds no duration |
| Two concurrent renewal commands | Does not exceed ceiling or overwrite revocation |
| Two conflicting roles activated concurrently | Accepts only combinations permitted by policy |
| Preparer disables role then enables approval role | Transaction separation-of-duties history still checked |
| Cached `ALLOW` remains past `effectiveEnd` | No longer used as active permission |
| Background job arrives past milestone requiring active permission | Halts or requests re-authorization per contract |
| Batch spans past expiration | Preserves per-action or granted-batch-scope semantics |
| Privileged role expires while regular role remains valid | Does not wrongly block unrelated permissions |
| Fails to load required activation or policy data | Does not default to infinite permissions |
| Schedule has break between shifts | Not merged into one long window covering break hours |
| Activation revoked before expiration | Verification mechanism meets published revocation guarantee |

### 12.3. Concurrency and fault-injection points

Valuable integration cases:

1. Request arrives before expiration but acquires lock only after expiration.
2. Activation revocation concurrent with sensitive command.
3. Assignment revocation concurrent with a new activation.
4. Renewal concurrent with revocation.
5. Two commands activating conflicting roles within the same control scope.
6. Failure after saving activation but before writing audit or idempotency result.
7. Commit succeeds then activation response is lost.
8. Cache has not received revocation notification.
9. Worker waits past deadline before reaching execution point.

For each case, determine which ordering or milestone governs the outcome. If policy guarantees permissions only at local acceptance, tests should not assume it guarantees through every external effect.

Use a database and coordination mechanism matching deployment characteristics when testing locks and transactions. A correct `contains` function does not prove the entire concurrent-revocation flow is sound.

### 12.4. Verifying what must not happen when blocked

For a new usage lacking temporal authority:

```text
do not record a successful approval decision
do not leave partial business state changes
do not create an unauthorized accepted execution or outbox entry
do not extend activation as a side effect of the request
do not re-grant an expired or revoked assignment
do not switch to a technical account to bypass conditions
do not write a false success audit entry
do not erase previously valid committed decisions
```

Denials can be recorded to the appropriate observability stream. If a transaction rolls back, corresponding success traces must not persist as committed results.

For failed activation commands, verify no new active activation exists and no permissions opened in other sessions.

### 12.5. Testing with a controllable clock

Separate tests by purpose:

- Window tests: start, end, empty intersections, and multiple boundaries.
- Binding tests: right person, tenant, role, assignment, and session.
- Policy tests: maximum duration, extra conditions, and conflicting roles.
- Integration tests: locks, commits, revocations, tokens, and caches.
- Execution tests: queues, deadlines, retries, and ambiguous outcomes.

Do not sleep for real minutes just to test a simple expiration timestamp. Controllable clocks make tests deterministic, while integration tests still confirm real adapters and time sources obey the chosen semantics.

## 13. Applied exercise

Design an approval role usable only after activation within a specific session.

1. Distinguish assignment, activation, session, token, and execution deadline.
2. Choose interval start/end conventions and authoritative time source.
3. Compute the effective window when each boundary has a different end milestone.
4. Design activation, renewal, and revocation commands; identify which fields the server must decide itself.
5. Describe how to handle two conflicting roles and role-switching attempts to self-approve.
6. Define check milestones when a request waits for a lock and when a worker processes late.
7. Explain how token refresh, caches, and other sessions are affected by activation.
8. Choose transactions, versions, and audit data to explain a single permission usage.
9. Write test cases for exact `expiresAt`, retry after lost response, and renewal concurrent with revocation.

An activation period is meaningful when the system maintains that boundary from grant through the exact point of use defined by policy. Duration must bind to the right subject, session, and role, while remaining subject to all object, state, separation-of-duties, and action-consistency constraints.
