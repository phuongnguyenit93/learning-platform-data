# Impersonation consent — Consent when accessing on a user's behalf

## 1. Support permissions do not automatically grant the right to become the customer

Support agent S needs to check why user U cannot view an invoice. The system has a "view as U" feature. If S only has to enter a user ID and the system grants all of U's permissions, a support tool can become an avenue for out-of-scope data reading, modifying accounts, or executing transactions without U's knowledge.

**Impersonation consent** is explicit consent allowing a principal to perform a set of actions under another user's context, within a defined scope and timeframe. In a secure design, this is a business object with a lifecycle and evidence, not merely a `consent=true` flag in a request.

Running example throughout this lesson: U consents for S to view one invoice for support ticket T. The session may only read data with sensitive information masked, with no bulk exports, no profile edits, and no payments. Consent has an expiration, permits creating only a single session, and can be revoked by U before expiration.

The goal is to protect core invariants: the right approver, the right support agent, the right object, the right actions, and the right time window. Controls must connect with object-level authorization, state machines, atomic transactions, idempotency, and testing for logic abuse.

## 2. Separating actor, subject, and authorized consent approver

### 2.1. The actor must not disappear from the security context

| Concept | In the example | Meaning |
| --- | --- | --- |
| Actor | Support agent S | The principal actually logged in and operating |
| Subject | User U | The user whose data context is used for support |
| Consent approver | U or an approver authorized by policy | The principal authorized to approve the requested scope |
| Tenant | Organization containing the invoice | Data and policy boundary |
| Impersonation session | Session I1 | Support context with its own scope and lifecycle |

The server must retain both actor and subject. Simply replacing `currentUserId` from S to U may cause downstream layers to think U is acting directly, bypass support restrictions, or log the wrong actor in the audit trail.

Consent is not U handing over their password, MFA codes, or refresh token to S. S must use their own identity and a dedicated support session issued by the system. Copying U's ordinary login session is neither necessary nor safe for building this feature.

### 2.2. Who may grant consent is an object-level rule

For U's personal data, the system may require U's own confirmation. For organizational data, a tenant administrator with sufficient authority or an additional approval step may be needed. Policy must state clearly under whose context the approver is granting access and to which data.

An administrator authorized to support users cannot automatically approve every permission of every member. U also cannot grant S access to data that U themselves is not permitted to use. Consent never expands permissions across tenant boundaries or overrides an organizational ban.

If the approver differs from the subject, both identities and the authority basis must be stored. Never record "U agreed" when in reality another administrator made the decision under organizational policy.

### 2.3. Separating direct permissions and support permissions

S may hold other direct administrative permissions, but while operating inside I1, I1's operations must obey support restrictions. Never merge S's admin permissions with U's permissions and pick the broader set at each endpoint.

If an independent administrative operation is required, it needs its own permission path and audit entry. Never label an admin action as U's action or use a support tag to mask the true authorization basis.

## 3. What must meaningful consent lock down?

### 3.1. Content the approver needs to understand and verify

A consent screen should show at minimum:

- Who will access: the system-verified identity of the support agent or support principal.
- Whose context will be accessed and within which tenant.
- The related purpose or support ticket.
- Which objects may be viewed or acted upon, and with which action groups.
- Which data remains masked and which actions are prohibited.
- Access duration, session count limits, and how to revoke.

Do not display only "allow account support" while the backend grants permissions to edit emails, export data, and transfer funds. Putting a "read-only" label on the UI is also insufficient if backend APIs still accept write commands.

Example of specifically scoped content:

```text
Support agent: S from verified support group
Support ticket: T-108
Subject: U, in tenant A
Object: invoice INV-42
Actions: view invoice and diagnostic info with sensitive data masked
Excluded: bulk export, account edits, payment detail changes
Duration: all session access must end before accessUntil
Session activations: maximum one time
Revocation: authorized parties can terminate access early
```

Displayed values must come from authoritative server data. Do not allow S to set a display name mimicking another agent, self-declare a valid ticket, or alter descriptions to conceal a broader scope.

### 3.2. A consent flag cannot replace evidence

Information attached to a consent decision includes:

```text
consentRequestId, revision
tenantId, actorId, subjectId
approverId and consent authority basis
purpose, supportCaseId
resourceScope, allowedActions, dataRestrictions
approveBy, accessUntil, maxSessionDuration, maxActivations
approvedAt, approvalContext, approvedContentReference
administrativeState
```

`approveBy` limits the deadline by which the request can still be answered. `accessUntil` limits the approved access window. If both are used, name and check them separately; approving right before `approveBy` does not automatically grant extra access time beyond `accessUntil`.

A consent record must bind to a specific revision and content. If actor, subject, tenant, scope, action group, or access deadline changes, consent must be re-evaluated instead of keeping a prior "approved" mark.

### 3.3. Consent must be an affirmative decision

Do not treat silence, closing a dialog, continuing to use the app, or a pre-checked box as consent for a specific session. Deny buttons and revocation instructions must be clear, avoiding pressuring users into granting full access just to get help with a minor bug.

Confirmation must happen within the primary session or a sufficiently trusted independent authentication flow of the authorized approver. For sensitive access, policy may require re-authentication before consenting. A link in an email or message does not prove the clicker has authority if mere possession of the URL suffices to approve.

This is a business decision that must be enforced properly, not merely informational text. If a user consents to viewing INV-42, the system must not interpret that as consent for all current and future invoices.

## 4. Threat model: how can consent be forged or expanded?

| Action | Loophole | Primary defense |
| --- | --- | --- |
| Sending `consent=true` from support tool | Trusting self-declared actor data | Look up backend-verified consent record |
| Using I1 to self-approve I2 | Treating subject as the logged-in user | Forbid approval endpoints from running in impersonation context |
| Changing subject after U consented | Consent not bound to identity | Lock content to actor, subject, tenant, and revision |
| Changing scope after consent | Approval flag bound only to request ID | Bind revision and approved content |
| Replaying confirmation link | Link reusable or usable for another request | Time-limited challenge, bound to exact content, identity-checked, single-use |
| Opening multiple sessions from one approval | Non-atomic session count check | Consume activation allowance inside a transaction |
| Using token after U revokes | Token holds stale permission copy | Check status and version per revocation guarantee |
| Calling write API when UI is read-only | Restrictions exist only in UI | Enforce action policy at every effect-producing endpoint |
| Carrying permissions to another tenant | Incomplete context isolation | Bind tenant and check per-object permissions |
| Logging audit as if U acted | Actor stripped from context | Audit preserves actor, subject, consent, and session |

A particularly critical rule: **a session acting under U's identity is not U's primary session for granting consent to the support agent**. If this rule is omitted, S can use I1 to approve a broader scope, extend the session, or chain sessions without U's involvement.

Beyond business logic, the confirmation page must protect actions against cross-site request forgery, deceptive UI framing, and unsafe injection of support content. Even with UI protections in place, the backend must still verify permissions and content at the moment the decision is recorded.

## 5. Invariants to protect

```text
Actor is the real performer and is always preserved in context.
Subject, tenant, and scope must never be taken arbitrarily from headers or payloads.

Consent comes from an authorized principal in a permitted context,
not from an impersonation session self-confirming.

Approved content must not change silently.
Consent does not grant beyond subject permissions or tenant policy.

Session performs only actions within the permitted support scope.
One approval with maxActivations = 1 must not create multiple sessions.

Revocation or expiration blocks all new access decisions under that session.
Retries must not multiply sessions or business effects.
Audit preserves the actor - subject - approver - consent - session relationship.
```

Here, `maxActivations=1` means one session creation over the lifetime of the consent, not merely at most one concurrent active session. Closing I1 does not automatically refund an activation for S to create I2. If business rules allow multiple reopenings, a different consent model and wording with clearly defined limits are needed.

The effective permission set must be simultaneously bounded by support-agent policy, consent terms, the subject's current permissions, tenant policy, and object-level permissions. "Support-agent policy" refers to authority to act in a support role, not a requirement that S already hold direct read access to all of U's data.

## 6. Separating consent lifecycle from session lifecycle

### 6.1. Consent can exist before a session

A reference state machine for a consent request:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: Correct approver and matching revision
    PENDING --> DENIED: Denied
    PENDING --> CANCELLED: Request cancelled
    PENDING --> EXPIRED: Response deadline passed
    APPROVED --> CONSUMED: Session created using one activation
    APPROVED --> REVOKED: Revoked before opening session
    APPROVED --> EXPIRED: Access window elapsed
    CONSUMED --> REVOKED: Linked session permission revoked
```

`CONSUMED` does not mean subsequent revocation or expiration checks can be skipped. It records that the session-opening allowance has been used. `accessUntil` and current status still constrain the session created from that consent.

If content changes while `PENDING`, a new revision and re-confirmation against that exact revision are required. Once approved, keep content immutable; create a new request for scope changes. Never mutate the old object and keep the original consent evidence.

### 6.2. Sessions also have their own states

A support session can move from `ACTIVE` to `ENDED`, `REVOKED`, or `EXPIRED`. A terminal state must never revert to `ACTIVE` via refresh tokens or replaying an old command.

```text
sessionExpiresAt = min(
    consent.accessUntil,
    startedAt + consent.maxSessionDuration,
    actorSessionExpiresAt,
    other mandatory policy limits
)

Session is time-valid when:
    startedAt <= decisionAt < sessionExpiresAt
```

In the example, all access by I1 must end before `accessUntil`, not just the action of creating I1. If business needs a separate "must start session before" deadline, define a distinct field and document it clearly; do not overload one "expiration" label with two meanings.

Background jobs can update status to `EXPIRED` for display or cleanup. They must not be the sole mechanism terminating access: endpoints must still compare timestamps even if background jobs lag.

### 6.3. Renewing consent must establish a new basis

If I1 expires before support is finished, a new consent can create I2 per policy. I2 must have its own basis and expiration. Never update `approvedAt` or extend I1's `accessUntil` to make it appear as though U always consented.

If the assigned agent changes from S to S2, that is also a change in the accessing principal. Do not assume S2 can reuse consent granted to S. Policies granting access to a support group rather than an individual must be explicitly modeled, displayed, and bounded from the start, not inferred after consent was given to a specific person.

## 7. Confirmation and session initialization must resist race conditions

### 7.1. Approval endpoint accepts decisions only from the right source

An approval flow may include:

1. Authenticate the authorized party using their primary session or an approved independent mechanism.
2. Reject impersonation contexts and out-of-policy proxy delegations.
3. Load the request scoped to the tenant and resources that party is authorized to view.
4. Display normalized content of the exact revision.
5. Verify the request is still `PENDING`, within the response deadline, and not superseded.
6. Atomically record the decision, identity, timestamp, and content reference.

If using a challenge for the confirmation page, bind the challenge to the request, revision, and eligible responder. It must have an expiration and be consumed per defined rules. Never put a user ID with `approved=true` in a URL and treat opening the URL as consent.

Links or challenges are vehicles leading to the action; they do not replace the approver's authority. Resubmitting the same confirmation after success may return the stored result, but must never approve a new revision or automatically create additional sessions.

### 7.2. Anti-pattern: non-atomic check-then-create session

```java
// Two concurrent requests can both pass this condition.
if (consent.isApproved() && consent.activationCount() == 0) {
    createImpersonationSession(consent);
    consent.markConsumed();
}
```

Two threads both reading `activationCount=0` can create two sessions. Similarly, if the session is created in one place but marking consumption in another fails, the actor can reuse the consent.

### 7.3. Sketch for session initialization handling

The following is Java-style pseudocode, not runnable framework code:

```java
SessionResult startSupportSession(TrustedContext ctx, StartCommand command) {
    requirePrimaryActorSession(ctx);

    return transactions.execute(() -> {
        Consent consent = consents.lockForActor(
                ctx.tenantId(), ctx.actorId(), command.consentId());
        requireObjectPermission(ctx, consent);

        Operation operation = operations.lockOrCreate(
                ctx.tenantId(), ctx.actorId(), "START_SUPPORT_SESSION",
                command.idempotencyKey(), canonicalHash(command));
        requireSameRequest(operation, command);

        if (operation.hasFinalResult()) {
            return currentSessionResult(ctx, operation.sessionId());
        }

        Instant decisionAt = authorityTime.nowForDecision();
        requireApprovedExactRevision(consent, command.consentRevision());
        requireCurrentActorAndSubjectEligibility(ctx, consent);
        requireConsentWithinAccessWindow(consent, decisionAt);
        requireUnusedActivation(consent);

        SupportSession session = sessions.createBounded(consent, ctx, decisionAt);
        consent.consumeActivation(session.id());
        audit.appendSessionStarted(ctx, consent, session, decisionAt);
        outbox.appendSessionStarted(session.id());

        return operation.complete(session.result());
    });
}
```

`TrustedContext` is created by the system from the authenticated identity. `canonicalHash(command)` is computed by the backend from meaningful parameters; a client-supplied hash is not proof of unchanged content. Appropriate constraints and locks are required so operations and activations cannot be multiplied across instances.

`currentSessionResult` returns only the session attached to the operation, after verifying view permissions and current status. It does not create a new session, reopen an ended session, or extend expiration. If a token must be re-issued for a still-valid session, the new token remains bounded by the originally stored `sessionExpiresAt`; never use retry time as a new start time.

In the single-activation example, an additional unique constraint between consent and created session can be added. If the system allows multiple activations, counting models and constraints must reflect that policy. In-JVM locks do not protect across multiple processes.

The session, consumption state, idempotency result, and source audit must be saved consistently. Never issue a usable token before session creation commits. When forwarding events to other systems, write to an outbox in the same transaction and handle duplicate delivery via event ID.

## 8. In-session permissions: narrower than the supported account

### 8.1. Context must distinguish support mode

An internal context might contain:

```text
mode: IMPERSONATION
actorId: S
subjectId: U
tenantId: A
consentId, consentRevision
supportSessionId, sessionRevision
allowedActions, resourceScope, dataRestrictions
expiresAt
```

These values must originate from a server-issued session or an authenticated and verified internal message. Never trust headers like `X-Acting-User` arbitrarily sent by a browser. Gateways may forward context only after stripping external spoofed data and building context via a defined trusted mechanism.

A token with a valid signature protects the integrity of certain claims; it does not prove the consent has not been revoked or that the subject still retains permissions. Receiving services must verify current conditions under the chosen consistency model.

### 8.2. Per-action and per-object checks

Authorization decisions can be expressed as:

```text
allow = actor is eligible for support
    AND session is permitted for use, not expired
    AND consent still permits, matching revision/basis
    AND action is within the consented set
    AND resource is within the corresponding scope and tenant
    AND subject still holds relevant permission on the resource
    AND tenant policy and all business conditions allow it
```

Do not apply the rule "if U has permission, then S has that permission". With INV-42, U may be permitted to pay, while consent allows only viewing. I1 must be denied payment, even if that endpoint has no button in the support UI.

Actions that normally must be blocked or have separate approval flows include changing passwords, changing MFA, changing recovery addresses, issuing API keys, bulk exporting data, changing payment details, approving privileged changes, and granting further consent. The exact list depends on business rules; the principle is never inferring full privileges from the label "becoming U".

Data restrictions must also be enforced on the backend. Allowing a masked invoice view does not mean allowing downloads of the unmasked original via another endpoint, accessing attachments, or following an out-of-scope resource URL.

### 8.3. Downstream services must not lose actor or mode

If a frontend calls service A and A calls B using a technical account, B must still know the request is in support mode and under which scope. Do not let A use broader system privileges to execute an action prohibited to I1.

Propagated context must be bound to the receiving service and intended purpose via an appropriate internal mechanism. A service must never read `subjectId` from an untrusted payload and reconstruct an ordinary identity for U.

## 9. Revocation, expiration, and session termination

### 9.1. Revocation must take effect on the backend

When U or an authorized party revokes consent, the system must record the decision at the authoritative source and prevent the linked session from producing new access decisions. Clearing cookies in S's UI is insufficient if S retains tokens or other connections.

Within the same data boundary, revocation and session usage can coordinate using locks or consistent version checks. If revocation wins before the check point, new actions are denied. If an access decision was already finalized beforehand, handle it according to that operation's contract; you cannot assume revocation claws back every byte already returned to the actor.

Across multiple services, state propagation delays and status check methods explicitly. Purely offline token verification cannot automatically know a revocation event just occurred. Short sessions limit the risk window, but do not prove system-wide immediate revocation.

### 9.2. Tokens, caches, and long-lived connections all need limits

Cached allow results must not outlive the session expiration. Yet TTL expiration alone does not handle early revocation, subject permission changes, or actor loss of support eligibility. Check status, revision, or use appropriate invalidation mechanisms.

An open WebSocket connection or subscribed event stream must not keep receiving new data indefinitely after revocation. Bound subscriptions, re-check before delivering further data, and close connections per the designed model. For streaming or exports, distinguish already-delivered data from remaining data that can still be withheld.

Logging out of support mode should terminate or invalidate session usage per contract, not merely hide a banner. Exiting I1 must return the actor to S's original context without letting cookies or other tabs accidentally retain subject U.

### 9.3. Extensions and emergency access are distinct decisions

Extension requires fresh consent or pre-approved, properly displayed re-issuance rules. A refresh token does not substitute for U agreeing to additional time.

If an organization has a break-glass emergency access mechanism that does not wait for subject consent, it must be represented as a distinct basis with corresponding permissions, scope, duration, reason, and audit. Never fabricate a fake consent record claiming U agreed, and never flip a denied request into an approved one.

## 10. In-flight requests, queues, and retries after revocation

### 10.1. Pin down the exact permission check timing

A request might arrive before U revokes, yet read data afterward due to waiting on locks or queues. If the contract requires checking when deciding to serve data, do not reuse an "I1 valid" result captured at the start of the request.

```text
10:05:00  S sends request to view INV-42.
10:05:01  Request waits on query or processing slot.
10:05:02  U revokes I1 at the authoritative source.
10:05:03  Data-serving checkpoint must observe the revoked session.
```

If a valid decision was finalized and the response is already streaming before revocation, do not assume revocation deletes data the actor already received. For long operations, divide into bounded delivery or execution checkpoints so policy can still block subsequent parts.

Do not describe a pre-run check as a guarantee that all effects complete before expiration. Guarantees must match actual decision points, state sources, and system boundaries.

### 10.2. Background jobs must preserve basis and limits

A job created from I1 must preserve actor, subject, consent/session reference, content, and relevant scope. Never strip support mode when enqueueing and let consumers run with full system privileges.

If the job will make a new access decision upon execution, the consumer must re-verify current permissions at that point. If the event only completes technical effects of an already-finalized valid decision, it must reference durable evidence and finalized content; never trust a client-asserted `alreadyAuthorized=true` flag.

In the example where I1 may only view INV-42, a request to export all invoices must be blocked immediately, even if export runs asynchronously. Placing a task on a queue does not turn an out-of-scope action into a permitted one.

### 10.3. Read-only still carries business risk

A read endpoint can expose unmasked data, open related files, generate download links, or change "viewed" states. Define consented behavior by product semantics, not just HTTP method or whether the primary SQL statement is `SELECT`.

If I1 is not permitted to export data, allowing it to generate a long-lived download URL can defeat that restriction. All derived resources must obey scope, expiration, and revocation by design, or require a separate authorization decision with clear terms.

### 10.4. Retries only replay the exact operation

After a session or operation ends, a retry may return stored status if the actor still has view permission. It must not reactivate the session, create another task, or switch objects per a new payload.

Do not scope idempotency solely by subject and return the same result to any support agent. Key namespaces and ownership checks must include the actor and operation type, or an equivalent binding. Same key with a different consent, session, subject, or content must be treated as a conflict per API contract.

Deduplication retention must suit retry windows and potential message redelivery. Once idempotency records are purged, lifecycle constraints such as single activation per consent must still prevent unintended extra sessions.

## 11. Audit must prove who consented and who accessed

### 11.1. Record decisions with accurate semantics

Events may include:

```text
CONSENT_REQUESTED
CONSENT_APPROVED / CONSENT_DENIED
CONSENT_REVOKED
SUPPORT_SESSION_STARTED
SUPPORT_ACCESS_AUTHORIZED / SUPPORT_ACCESS_DENIED
SUPPORT_SESSION_ENDED / SUPPORT_SESSION_EXPIRED
```

A consent event must link to the exact content, revision, and confirmation context. An access event must link to the actual consent and session used, not merely log subject U.

| Evidence group | Key data |
| --- | --- |
| Principals | actor, subject, approver, tenant |
| Consent terms | consent ID, revision, purpose, scope, actions, restrictions |
| Expiration | approveBy, accessUntil, sessionExpiresAt |
| Basis | authentication method, approver authority, applicable policy |
| Session | session ID, state, start and end timestamps |
| Access | action, resource ID, outcome, decision timestamp, reason code |
| Correlation | request ID, operation ID, support case ID |

Never record "U downloaded data" when S was the actor. Record "S accessed INV-42 in U's context under consent C1" and retain the corresponding structured identifiers.

### 11.2. Example of a view-authorization record

```json
{
  "eventType": "SUPPORT_ACCESS_AUTHORIZED",
  "eventId": "event-108",
  "tenantId": "tenant-a",
  "actorId": "support-s",
  "subjectId": "user-u",
  "approverId": "user-u",
  "consentId": "consent-c1",
  "consentRevision": 1,
  "supportSessionId": "session-i1",
  "supportCaseId": "ticket-t108",
  "action": "VIEW_MASKED_INVOICE",
  "resourceId": "invoice-42",
  "dataRestriction": "MASK_SENSITIVE_FIELDS",
  "decisionAt": "2026-12-10T03:05:00Z",
  "result": "ALLOWED"
}
```

This is evidence of an authorization decision under the illustrative schema. It does not prove the actor received the full response or actually read the contents. If tracking data delivery is needed, emit a meaningful separate event at an observable point; do not lump every step into an ill-defined "access succeeded".

Do not store tokens, passwords, MFA codes, or entire invoice contents in audit logs just to prove viewing occurred. Keep necessary references and policy snapshots, while protecting audit read permissions by tenant and role.

### 11.3. Protecting evidence from loss and tampering

Critical changes like consent approval, session activation consumption, and revocation must be saved atomically with source evidence. A log call fired post-commit can be lost if the process crashes. When shipping to another store, write atomically to an outbox and deduplicate at the receiver by event ID.

Permission to modify consent and permission to modify audit logs must never be arbitrarily combined. Proper append, retention, backup, and reconciliation policies are needed. A table named `audit_log` does not protect against someone with delete privileges; a hash stored in the same database does not protect against someone who can rewrite both data and hash.

Notifying the subject or providing a session history page helps users stay aware of access, but does not replace prior consent. "Notification sent" is not proof that the recipient consented.

## 12. Testing logic attack scenarios

### 12.1. Testing consent and content binding

| Scenario | Setup | What to verify |
| --- | --- | --- |
| Forged consent flag | S sends `consent=true` without valid consent | No session created |
| Wrong approver | Unauthorized user calls approve endpoint | Approval decision is not recorded |
| Wrong tenant | Using consent or invoice from another tenant | No access and no out-of-scope data leak |
| Revision mismatch | U views revision 1, S edits scope to revision 2 | Revision 1 consent does not apply to revision 2 |
| Actor swap | Consent for S, agent S2 tries to use it | Denied if consent is only for S |
| Subject swap | Keep consent ID but submit different subject | Bound subject does not change |
| Competing responses | Approve and deny arrive concurrently while pending | Only one valid final outcome, no conflicting state |
| Replayed challenge | Reuse challenge for another request or revision | Does not approve new content |
| Self-approval | I1 calls approve endpoint for I2 | Denied even though subject has permission when logged in directly |
| Altered expiration | S extends accessUntil after U agreed | Does not prolong permissions from old consent |

### 12.2. Testing sessions, scope, and lifecycle

| Scenario | Setup | What to verify |
| --- | --- | --- |
| Concurrent activations | Two instances start sessions from single-use consent | Only one session created and allowance consumed exactly once |
| Lost-response retry | First attempt created I1, retry with same key | Returns I1 reference under current state, does not create I2 |
| Different-content retry | Same key but changed consent or subject | Conflict, does not borrow authority from old result |
| Ended session | Retry start command or refresh I1 | Does not reopen or extend expiration |
| Read-only calling write API | I1 attempts email, payout, or API key change | Backend denies, not just UI hiding buttons |
| Out-of-scope object | I1 is for INV-42, requests INV-43 | No access even if U has direct permission on INV-43 |
| Unmasked data | Call endpoint to download original or related file | Restrictions still enforced |
| Actor loses permission | S removed from support group while I1 still has time | New actions handled according to current permission checks |
| Subject loses permission | U's access to INV-42 is removed | Consent does not continue granting beyond subject |
| Revocation before data delivery | Request waiting, U revokes, request resumes | Decision point observes revocation per consistency guarantee |
| Unexpired token | Keep token after I1 is revoked | Token signature and expiration alone are not treated as sufficient |
| Long-lived connection | Revoke while subscription is active | Does not deliver new data outside defined termination rules |
| Delayed job | Task queued while I1 valid, runs after expiration | Checks exact basis at execution time |
| Audit failure | Force source audit write failure on session open | Does not create a successful session lacking evidence per invariant |

For time checks, test immediately before, exactly at, and immediately after `approveBy`, `accessUntil`, and `sessionExpiresAt`. The end boundary is excluded from the interval. Use a controllable clock instead of waiting in real time; add round-trip tests to detect precision loss through the database.

### 12.3. Self-escalation consent scenario

```text
Given:
    U approves C1 for S to view INV-42 in a short session
    I1 operates with actor=S, subject=U, mode=IMPERSONATION

When:
    S creates request C2 with broader scope and longer duration
    S uses I1 to call the approval endpoint for C2
    S tries omitting the mode header or sending only subjectId=U

Then:
    endpoint uses trusted context, not self-declared headers/payloads
    I1 is not treated as U's primary session for approval
    C2 is not approved using I1
    C1 and I1 retain their original scope and duration
    audit records actor S and accurately reports the denial outcome
```

This scenario tests a vulnerability easily missed by checks asking only "does user U have permission to click approve?". Both identity origin and mode must be checked, not solely subject ID.

Another scenario should coordinate two concurrent starts and one revocation. If revocation wins before the commit point, no new session is created; if the session was created earlier, revocation must prevent subsequent usage per contract. There must never remain a session lacking a corresponding consumed consent due to half-updated transactions.

## 13. Implementations that create a false sense of security

### "The customer already agreed to general support"

A general permission does not automatically specify the actor, object, actions, and duration for a specific session. If the system wants support under a standing policy, a clear authorization model with separate scope and basis is needed; never fabricate evidence claiming U just approved this session.

### "There's an impersonation banner, so it's safe"

A banner helps S recognize context and reduces accidental clicks. It does not stop direct API calls, header tampering, data exports, or losing the actor across downstream services. The backend still requires its own context and policies.

### "A signed consent or token is enough"

Integrity does not replace the approver's authority, revocation status, understood terms, and endpoint enforcement. Evidence with a valid signature can still be expired or fail to cover the requested action.

### "Read-only can't cause harm"

Reading out-of-scope data, bypassing masking, or generating long-lived download links can all exceed the consented bounds. Objects, data fields, derived tasks, and alternate access paths must all be protected.

### "Revocation means deleting cookies"

An actor may hold tokens, open multiple tabs, maintain subscriptions, or have queued jobs. Revocation must be enforced at the authoritative source and every point of use at the defined consistency level; deleting cookies handles only part of the UI state.

## 14. Applied exercise

Design a support feature to view an invoice with these requirements:

1. Assigned agent S sends a support request for U in tenant A.
2. U allows viewing only masked INV-42, with no exporting or account editing.
3. One approval allows creating only one time-bounded, revocable session.
4. Multiple instances, tokens, caches, and job queues exist.
5. S must not use a support session to approve another session.

Model the consent request, consent terms, session, idempotency, and audit. Specify who is allowed to approve, verification timing at each step, how scoped tokens are issued, and the mechanism preventing two concurrent sessions.

Next, construct three event timelines: scope is altered while U is viewing the confirmation page; S initiates two concurrent sessions and then retries; U revokes while a request is waiting and a long-lived connection is open. For each timeline, determine which effects are allowed, which are blocked, and what data proves the outcome.

## 15. Takeaways

Consent for impersonation must bind to the right principals, terms, scope, and time window. The actor is always the real performer; the subject does not become a source granting full permissions to the actor, and an impersonation session must never fabricate consent in the subject's name.

The backend must manage consent and sessions as business objects with state machines, object-level authorization, and race-resistant transactions. Idempotency protects session opening and retries; scope checks protect every action; revocation and session expiration bound ongoing use; audit logs preserve proof of who consented and who accessed.
