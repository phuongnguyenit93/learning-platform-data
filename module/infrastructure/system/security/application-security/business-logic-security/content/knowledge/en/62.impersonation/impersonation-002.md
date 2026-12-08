# Administrator impersonation — Administrators acting on behalf of users

## 1. Objectives and scope

In the **Impersonation** chapter, administrator impersonation is a feature that allows an authorized administrator to inspect or perform certain operations within the context of another user. For example, a support agent needs to reproduce why a user cannot view an order. This is an intentional system feature; its safety depends on how the system restricts permissions, preserves action provenance, and controls the session lifecycle.

Critical logic bugs arise when an application simply replaces `currentUserId` with the supported user and continues processing as if it were a real login. That approach can lose the actor's identity, mistakenly combine admin permissions with user permissions, skip approval steps, or produce a change whose audit log records it as performed by the user themselves.

This lesson focuses on business invariants, object-level authorization, state machines, transactions, idempotency, and testing abuse scenarios. The illustrative policy prioritizes viewing for support, permits only a few explicitly declared minor changes, and blocks sensitive actions in impersonation mode.

After this lesson, learners will be able to:

- Distinguish the real administrator from the user selected as context.
- Determine effective permissions through multiple intersecting conditions rather than merging both sides' permissions.
- Design impersonation sessions with scope, expiration, and revocation mechanisms.
- Preserve state constraints, approvals, and separation of duties.
- Handle tokens, caches, background tasks, and retries without losing authorization basis.
- Build tests for switching users, crossing tenants, and using ended sessions.

## 2. Real identity, impersonated identity, and operating mode

### 2.1. Do not replace the entire identity

A request in this mode must distinguish at minimum:

| Component | Meaning |
| --- | --- |
| `operatorId` | The administrator or support agent actually operating |
| `operatorAuthSessionId` | The administrator's real authentication session |
| `subjectUserId` | The user selected as the support context |
| `tenantId` | The tenant scope authorized for this session |
| `impersonationSessionId` | The authoritative impersonation session record |
| `sessionAuthorizationRevision` | Revision of the authorization grant for the session |
| `mode` | Normal mode or impersonation mode |

For example, if S supports U, then `operatorId=S` and `subjectUserId=U`. Every change must still trace back to S as the actor. Do not record U as having logged in or self-confirmed simply because U is the request subject.

Knowing U's password is not required to build this support feature. Never reset passwords, extract U's credentials, or issue an ordinary login session that strips origin provenance in place of a controlled impersonation session.

### 2.2. Distinguishing three authorization bases

| Mode | Basis and handling |
| --- | --- |
| Normal user action | Uses the user's authenticated identity and own permissions |
| Administrator performing admin action | Uses admin permissions granted for the specific admin action |
| Administrator impersonating a user | Uses the impersonation session and the intersecting constraints of this mode |

An action denied during impersonation must not automatically fall back to using admin privileges to succeed. If an agent needs a special administrative action, they must enter the appropriately authorized admin flow, with separate auditing and approvals when needed.

Similarly, an impersonation session must not use the subject's permissions to open another impersonation session. Nesting makes provenance hard to trace and easily creates scope-bypass paths; in this lesson's model, it is blocked.

### 2.3. Client selectors are not proof of authorization

The client can send `impersonationSessionId` to select a context. The backend must load the session and verify its binding to the authenticated operator, real login session, subject, tenant, and revision.

Values such as `X-User-Id`, `onBehalfOf`, `isAdmin`, `subjectRole`, or a `tenantId` in the body do not establish a trusted context on their own. They must not be used to construct a principal while bypassing the authoritative session.

If a request explicitly specifies impersonation mode but the session is invalid or ended, reject it or ask to re-select the context. Never silently drop the selector and process under normal admin privileges: the same UI button could cause a stronger effect than the operator intended.

## 3. Permission invariants and action boundaries

### 3.1. Effective permissions are simultaneously bounded

For an action on an object, all of the following must hold simultaneously:

```text
Operator still has a valid real authentication session.
Operator still has permission to support this exact subject and tenant.
Impersonation session is currently valid and matches all bindings.
Subject remains eligible for support under policy.
Subject has permission for the specific action and object.
Session allowlist permits that action.
Action is not in the category prohibited in impersonation mode.
All other business conditions remain satisfied.
```

The action-level permission portion can be expressed as:

```text
effectiveActions = subjectObjectActions
                   ∩ impersonationSessionActions
                   ∩ actionsPermittedBySupportPolicy
```

This expression also requires conditions on operator, tenant, time, and state. It is not the union of the administrator's permissions and the subject's permissions.

For example, S has admin permission to view all orders in the tenant, while U may only view orders in project B. When S impersonates U, selecting an order in project C must be denied based on U's scope. Conversely, the fact that U has permission to approve refunds does not mean the support session is allowed to approve refunds.

### 3.2. Illustrative action policy

| Action | Handling in the illustrative support session |
| --- | --- |
| View orders or profiles within U's scope | May be permitted, with appropriate data projection |
| View display settings | May be permitted |
| Edit minor display preferences | Permitted only if the session is explicitly granted this action |
| Approve payments or refunds | Blocked in this mode |
| Change payout account | Blocked |
| Change password, MFA, or credentials | Blocked; use dedicated admin or recovery workflows |
| Create API keys or login tokens for U | Blocked |
| Grant roles, escalate privileges, or chain impersonation | Blocked |
| Bulk export data | Blocked unless a dedicated workflow and permission are designed for it |

View permission also does not mean reading every field U can see. Secrets, authentication data, or fields unnecessary for support may need masking. Data-return policy must evaluate both object authorization and field projection; an endpoint using HTTP GET does not prove its contents are safe to return.

### 3.3. Invariants to preserve

- Always be able to trace both the real operator and the subject in every resulting side effect.
- A session binds strictly to the granted subject and tenant, unchangeable via request parameters.
- Produce side effects only when the session, source permissions, and object conditions are still valid at the decision point.
- Do not use impersonation to substitute for confirmation, consent, or MFA that the business requires from the user themselves.
- Do not bypass approval thresholds, state transitions, or separation of duties based on an admin role name.
- Retries must not create duplicate side effects, extend the session, or change the authorization basis.
- Session termination, revocation, or expiration must block new requests according to the chosen validity contract.

## 4. Session creation and lifecycle control

### 4.1. Conditions for opening a session

Do not check only `role == ADMIN`. The backend must verify permission to open a session for the specific subject, tenant, and support type. An agent authorized to handle tickets for tenant T1 does not automatically have permission to support T2.

Conditions may include:

- The operator's authentication session is valid and meets the step-up authentication level required by policy.
- The subject is within an eligible scope and is not a system account or privileged account prohibited from impersonation.
- A valid reason and ticket exist if required by workflow, not merely an arbitrary text string to legitimize access.
- Sufficient independent approval or user consent exists if required for this support type.
- The action list, duration, and scope are determined by the backend within policy bounds.

Do not substitute U's MFA evidence for S's authentication level. If an action requires U's own confirmation, the support session must not fabricate that confirmation. Consent, when present, must bind to the exact scope and content revision; it also does not open permissions outside the operator's granted scope.

### 4.2. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_APPROVAL: Requires approval or consent
    REQUESTED --> ACTIVE: Eligible without additional steps
    PENDING_APPROVAL --> ACTIVE: Valid evidence for matching revision
    PENDING_APPROVAL --> REJECTED: Rejected
    REQUESTED --> CANCELLED: Cancelled before activation
    PENDING_APPROVAL --> CANCELLED: Cancelled
    ACTIVE --> ENDED: Operator ended session
    ACTIVE --> REVOKED: Revoked or eligibility lost
    ACTIVE --> EXPIRED: Absolute or idle expiration reached
    ENDED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

The branch without additional approval may only be selected by the backend per policy. Clients must not set `approvalRequired=false` or `state=ACTIVE` to self-open a session.

### 4.3. What should the session record pin down?

```text
id, tenantId, operatorId, operatorAuthSessionId, subjectUserId
allowedActions, objectScope, dataProjectionPolicy
reason, ticketReference, approvalOrConsentReferences
createdAt, validFrom, absoluteExpiresAt, idleExpiresAt
state, sessionAuthorizationRevision, rowVersion
```

Changing the subject must create a new session, rather than mutating a live record from U to V. Expanding actions or switching tenants must also go through new authorization rules, preventing a read-only approval from turning into write access.

Distinguish the authorization content revision from the row version used for concurrency control. Updating last-activity timestamps does not necessarily change the content revision; expanding scope may require invalidating old evidence and tokens.

Expiration may include both an absolute limit and an idle timeout. When updating the idle limit, never exceed the absolute limit. Re-reading a retry result must not automatically extend an expired session or revive an ended one.

## 5. Example of combining permission conditions in Java

The example uses Java 17 syntax. The records represent internal data already validated or loaded from authoritative sources, not DTOs deserialized directly from client JSON. `Evidence` must be constructed for the exact subject, action, and object under evaluation from current permissions.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class ImpersonationPolicy {
    public enum Mode { NORMAL, IMPERSONATION }
    public enum State { ACTIVE, ENDED, REVOKED, EXPIRED }
    public enum Action {
        VIEW_ORDER, VIEW_PROFILE, UPDATE_DISPLAY_PREFERENCE,
        APPROVE_REFUND, CHANGE_PAYOUT_ACCOUNT,
        CHANGE_CREDENTIAL, CREATE_API_KEY, MANAGE_ROLES,
        START_IMPERSONATION, BULK_EXPORT
    }

    private static final Set<Action> BLOCKED_ACTIONS = Set.of(
        Action.APPROVE_REFUND, Action.CHANGE_PAYOUT_ACCOUNT,
        Action.CHANGE_CREDENTIAL, Action.CREATE_API_KEY,
        Action.MANAGE_ROLES, Action.START_IMPERSONATION, Action.BULK_EXPORT
    );

    public record Context(
        Mode mode, String operatorId, String operatorAuthSessionId,
        String subjectUserId, String tenantId, String impersonationSessionId,
        long sessionAuthorizationRevision
    ) {}

    public record LiveSession(
        String id, String operatorId, String operatorAuthSessionId,
        String subjectUserId, String tenantId, long authorizationRevision,
        State state, Instant validFrom, Instant absoluteExpiresAt,
        Instant idleExpiresAt, Set<Action> allowedActions
    ) {
        public LiveSession {
            allowedActions = Set.copyOf(allowedActions);
        }
    }

    public record Evidence(
        boolean operatorLoginValid,
        boolean operatorMayImpersonateSubject,
        boolean operatorAssuranceSufficient,
        boolean subjectEligible,
        boolean prerequisitesSatisfied,
        boolean sessionScopeContainsObject,
        Set<Action> subjectObjectActions
    ) {
        public Evidence {
            subjectObjectActions = Set.copyOf(subjectObjectActions);
        }
    }

    public static boolean permits(
        Context context, LiveSession session, Evidence evidence,
        Action action, String objectTenantId, Instant decisionAt
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(session);
        Objects.requireNonNull(evidence);
        Objects.requireNonNull(action);
        Objects.requireNonNull(decisionAt);

        if (context.mode() != Mode.IMPERSONATION) return false;
        if (!context.impersonationSessionId().equals(session.id())) return false;
        if (!context.operatorId().equals(session.operatorId())) return false;
        if (!context.operatorAuthSessionId()
                    .equals(session.operatorAuthSessionId())) return false;
        if (!context.subjectUserId().equals(session.subjectUserId())) return false;
        if (!context.tenantId().equals(session.tenantId())) return false;
        if (!session.tenantId().equals(objectTenantId)) return false;
        if (context.sessionAuthorizationRevision()
                != session.authorizationRevision()) return false;

        if (session.state() != State.ACTIVE) return false;
        if (decisionAt.isBefore(session.validFrom())) return false;
        if (!decisionAt.isBefore(session.absoluteExpiresAt())) return false;
        if (!decisionAt.isBefore(session.idleExpiresAt())) return false;

        if (!evidence.operatorLoginValid()
                || !evidence.operatorMayImpersonateSubject()
                || !evidence.operatorAssuranceSufficient()
                || !evidence.subjectEligible()
                || !evidence.prerequisitesSatisfied()
                || !evidence.sessionScopeContainsObject()) return false;

        if (BLOCKED_ACTIONS.contains(action)) return false;
        return session.allowedActions().contains(action)
            && evidence.subjectObjectActions().contains(action);
    }
}
```

This combiner does not access a database or verify signatures on its own. A client submitting `operatorMayImpersonateSubject=true` and `subjectEligible=true` flags does not produce valid `Evidence`. The application layer is responsible for the source and freshness of this data.

For view operations, after the permission decision, field data policies, pagination, and result limits still must be applied. For write operations, state preconditions, object version, business constraints, and executability are also required. `permits=true` must never be used to bypass those steps.

## 6. Transactions, business state, and idempotency

### 6.1. Decision point must be explicit

In the illustrative model, the decision timestamp is read after locking or consistently verifying the session and object, immediately before executing the action. Session permissions, current permissions, and business state are checked for this same action.

A transaction decided valid may commit after the decision timestamp. Do not interpret that model as a guarantee of comparing expiration against the exact physical commit time. What must hold is that revocation, termination, and session usage flows coordinate under the same transaction ordering and time rules.

If permissions or the session reside in another service, a local transaction does not prevent them from changing externally. Define the contract for authorization decision validity, freshness, revocation, and checks at the effect-producing service; never claim immediate revocation if reality only syncs lazily via cache or events.

### 6.2. Illustrative execution flow

The pseudocode below assumes the session, permissions requiring coordination, object, and business writes reside in the same transactional domain. The example uses a write action allowed by the session, such as updating a display preference; prohibited actions never reach the effect-producing step.

```java
TrustedContext context = authentication.requireImpersonationContext(request);

return transaction.required(() -> {
    RequestScope scope = RequestScope.forImpersonation(
        context.tenantId(), context.operatorId(),
        context.operatorAuthSessionId(), context.impersonationSessionId(),
        context.subjectUserId(), command.action()
    );
    String fingerprint = canonicalFingerprint(command);
    RequestRecord call = idempotency.claimOrLock(
        scope, command.idempotencyKey(), fingerprint
    );
    call.requireSameFingerprint(fingerprint);

    ImpersonationSession session = sessions.lockByTenantAndId(
        context.tenantId(), context.impersonationSessionId()
    );
    BusinessObject object = objects.lockByTenantAndId(
        context.tenantId(), command.objectId()
    );
    CurrentEvidence evidence = authorization.loadCurrentEvidence(
        context, session, object, command.action()
    );
    Instant decisionAt = trustedClock.instant();

    if (call.isCompleted()) {
        resultPolicy.requireReadableNow(
            context, session, evidence, call.storedResult(), decisionAt
        );
        audit.appendReplayAccess(context, session, object, decisionAt);
        return call.storedResult();
    }

    require(impersonationPolicy.permits(
        context, session, evidence, command.action(), object.tenantId(), decisionAt
    ));
    object.requireExpectedVersion(command.expectedObjectVersion());
    object.requireActionAllowedByState(command.action());
    domainPolicy.requireInvariants(context, object, command);

    BusinessResult result = object.applyAllowedCommand(command);
    effects.insertUniqueBusinessEffect(command.businessOperationId(), object);
    objects.save(object);
    audit.appendImpersonatedEffect(context, session, object, decisionAt, result);
    outbox.appendEventsWithActorContext(context, session, object, result);
    idempotency.complete(call, result);
    return result;
});
```

Ensure `claimOrLock` relies on a unique constraint and handles contention. Looking up a missing key and then inserting without a unique constraint still allows two concurrent requests to run together.

Return success only after commit. If writing the object, mandatory audit log, or result storage fails, roll back all changes in the transaction. If publishing events to another system, an outbox durably records intent alongside the effect; consumers must still handle duplicates and verify appropriate context.

### 6.3. Do not use the subject to bypass approval rules

In the illustrative policy, refund approvals and sensitive financial actions are blocked. Business constraints still must reside in a shared layer so other endpoints or a future policy cannot bypass them.

For example, if a specialized workflow is designed to allow an approval action in impersonation mode, the condition is not merely `subjectUserId != createdBy`. All identities to which separation-of-duties rules apply must be considered, including both the real operator and the represented user. An operator who created a case and then impersonates a manager must not turn themselves into an independent approver.

Similarly, if the subject's permissions cover only a certain quantity or value threshold, admin privileges must not be brought in to raise that threshold. Modifying quantities after approval, editing prices, or skipping state steps must still be blocked just as in normal flows.

### 6.4. Idempotency scope must include the impersonation context

If only `(operatorId, key)` is used, a key used while supporting U could be re-read when the operator switches to V. Old results could leak data or attach effects to the wrong target. The scope in the example includes tenant, operator, real auth session, impersonation session, subject, and action type.

The fingerprint must cover the canonicalized intent, such as object, version, action, and business-impacting payload. Same key with different content must be rejected, rather than returning the result of another subject or object.

API idempotency does not replace business uniqueness. Two different keys still must not produce the same side effect that is permitted only once per record. Conversely, two genuinely distinct actions in the same session should not be collapsed solely because they share similar payloads.

When retrying after commit, the original result may be returned only if read permission still holds under the current context. An ended session must not continue reading data through a result-cache path that skips checks. When a transaction rolls back and retries, time, session, permissions, and state must be re-evaluated instead of reusing a stale decision.

## 7. Tokens, cookies, caches, and downstream services

### 7.1. Do not issue ordinary subject credentials

Credentials for a support session must preserve markers indicating impersonation, subject, operator, tenant, source session, and relevant revision. Their usable lifetime must not extend beyond the session contract. A valid signature only protects the authenticity of token claims; it does not prove the session is still permitted after revocation.

The backend must verify whether the token matches the target system, scope, and binding to the real session. Never accept an impersonation session token as an ordinary credential to change passwords, create keys, or access another application outside scope.

If the operator logs out or the real auth session is revoked, linked impersonation sessions must lose their basis for use per policy. Never let a subject token keep operating independently just because its expiration timestamp is far off.

### 7.2. Separating context across tabs and requests

Cookies are typically shared across tabs within the same cookie scope. If the application only stores a global "which user is currently being supported" variable, a tab supporting U might send a request after another tab has switched to V.

The backend needs an explicit session context per request and binding verification, rather than inferring from a UI variable. If the product supports multiple tabs or multiple sessions, design selectors and credentials accordingly so requests do not silently switch subjects. Selectors remain data to be verified; they do not confer authority on their own.

The UI should clearly display whom the operator is supporting, which tenant, what scope, and what expiration, along with a termination control. A banner reduces confusion but does not replace backend controls. Endpoints that create, use, and terminate sessions still require anti-CSRF controls and credential protection suited to the chosen authentication mechanism.

### 7.3. Do not lose the actor when calling downstream services

A downstream service receiving requests from a privileged backend must not ignore the original context. If the backend calls the refund service using a service account, the downstream service must not assume every action sent by that service account is a direct administrative operation.

Forwarded context must preserve operator, subject, tenant, session, action, and authorized basis through an authenticated inter-service mechanism. Arbitrary client-sent headers are not proof. Authenticating the calling service identity does not prove the original principal has permission on the object.

Every effect-producing service must enforce the policies under its responsibility or verify a decision with trusted scope, validity, and origin. Never let routing through an internal endpoint turn read-only support access into write permissions.

### 7.4. Caches must not mix two authorization bases

Permission and data cache keys must distinguish the components that affect the outcome: tenant, subject, mode, session scope, revision, and relevant object or projection. A shared key keyed solely by user ID can return admin data to an impersonation session or mix data across tenants.

Permissions denied in impersonation mode must not pull a cached `allowed=true` result stored for the operator in admin mode. Data caches must also avoid reusing a full-field response for a masked-field response.

If the system requires revocation to take effect immediately in transactional order, there must be an authoritative decision source or protocol providing corresponding freshness guarantees. Short TTLs and delayed event-based invalidation provide a different contract; they do not guarantee immediate revocation on their own.

## 8. Session termination, revocation, and asynchronous tasks

### 8.1. Termination is a server-side permission change

The "end support" button must update the authoritative session state, not merely hide a banner or redirect the page. Previously copied tokens or selectors must be blocked according to the new state and revocation contract.

The termination flow must verify who is authorized to end the session, handle contention, and store `ENDED` along with timestamp and reason. Revocation by an authorized administrator can use `REVOKED`; expiration uses time conditions directly in the request path rather than waiting for a worker to relabel the row.

An ended impersonation session is not equivalent to user U logging out. Audit logs must record the event under the operator and support session. If an additional security action must be taken on U's account, that is a separate administrative action with a clear basis.

### 8.2. In-flight requests contending with session termination

In a single-transaction data model, the effect-producing request and the termination command both lock or check the session version:

- If the action is decided and committed first in transaction order, ending the session does not automatically erase that valid effect.
- If termination or revocation commits before the action's decision point, the request must be denied.
- If a transaction encounters a conflict and retries, it must read the latest session state rather than reusing a previously read permission result.

Merely deleting a token in the browser cannot arbitrate this contention. A worker, an old tab, or an already-sent request may still arrive at the server.

### 8.3. Distinguishing pending intents from already-authorized effects

There are two types of background work that require different handling:

| Work type | Permission semantics |
| --- | --- |
| Newly queued intent without a final business decision | Worker must re-check session, permissions, and state upon execution |
| Publishing events or completing technical steps of an already-authorized and committed effect | Use the effect identifier and designed protocol; ending the session does not negate an event that already occurred |

For example, an unexecuted edit request must not wait until after the session expires and then run with full service-account privileges. Conversely, an event for a committed preference change can be published after the session ends, provided the consumer executes only the recorded intent and enforces deduplication.

Do not use session state as a reason to replay the entire original action. Also do not hold a subject credential indefinitely inside a message so a worker can arbitrarily expand the work.

### 8.4. Keeping context safe inside processes

Do not mutate a shared `currentUser` variable in a singleton and then process other requests against the same object. Authentication context must be request-scoped and carry full operator, subject, mode, and session details.

If using thread-bound context, clean up or restore it properly on completion, even when exceptions occur. For async tasks or thread pools, propagate context explicitly and verify at the point of use; never rely on assumptions that the previous request's context is still accurate or safely copied automatically.

A context-leak bug can cause U's normal requests, S's admin requests, or another tenant's tasks to run under the wrong subject. This is an identity-binding failure, not merely a username display glitch.

## 9. Audit, returned data, and operational observability

### 9.1. Audit must preserve true provenance

A decision or effect record should contain:

```text
operatorId, operatorAuthSessionId, subjectUserId, tenantId
impersonationSessionId, sessionAuthorizationRevision
mode, action, objectId, objectRevision
decisionAt, result, denialReason
reasonOrTicketReference, approvalOrConsentReference
businessOperationId, correlationId
```

For a data change, store before and after information commensurate with traceability requirements while restricting sensitive fields. History UIs can display "S changed during support session for U", instead of recording "U performed it".

Impersonation must never fabricate evidence such as "U accepted the terms", "U confirmed the payment", or "U completed MFA". Those are events with different business semantics from S's support actions.

### 9.2. Auditing read access and retries

Read operations may not modify objects yet still access sensitive data. Where policy requires access auditing, operator, subject, scope, and outcome must be recorded before returning protected content per operational contract.

For write operations, mandatory audit records can be saved in the same business transaction. If logs are shipped to a central store, durable local records or an outbox can be used per design; losing connectivity to the destination must not turn into an unrecoverable audit gap.

Retries returning stored results can generate a separate access or replay event referencing the original effect. Do not emit another record as if a new business change just occurred. Conversely, never return cached data while skipping current read permissions and access logging when required by policy.

### 9.3. Data minimization and anomaly investigation

Do not write passwords, access tokens, subject credentials, or full sensitive payloads into logs. People authorized to open support sessions also do not implicitly get permission to edit their own audit logs.

Signals worth monitoring include:

- An operator opening many sessions or selecting many subjects in a short timeframe.
- Attempts to open sessions for privileged accounts or tenants outside ticket scope.
- Repeated attempts to invoke prohibited actions like refunds, payout account changes, or role grants.
- Attempts to reuse stale selectors, tokens, or revisions after session closure.
- Cache bugs returning data for the wrong mode, subject, or field projection.
- Many small accesses aimed at bypassing object scope or session export limits.

Reconciliation can look for effects missing the real operator, effects tied to sessions lacking authorization evidence, or actions exceeding the allowlist. When detected, investigate the basis at decision time; never rewrite history as U's action to make data look consistent.

## 10. Testing logic attack scenarios

### 10.1. Identity and object scope

| Scenario | Outcome to verify |
| --- | --- |
| S has permission to support U in T1 and views an order in U's scope | Permitted if session, time, and all other conditions are valid |
| S knows the ID of a session created by another operator | Unusable due to operator or real auth session mismatch |
| Changing `subjectUserId` in body or header | Does not change the bound subject |
| Changing tenant or selecting a T2 object | Denied per session and object scope |
| S has broad admin permissions, but U cannot view order C | Impersonation mode still denies viewing C |
| U has refund permission, but session is view-only | Refund is not allowed |
| Forging `isAdmin`, `approved`, `operatorId`, or `mode` in payload | Does not establish an authoritative context |
| Target is a system or privileged account prohibited by policy | Cannot open support session |
| Using impersonation to open another impersonation session | Denied per no-nesting policy |
| Invalid impersonation request, though operator has admin permissions | Does not fall back to admin mode to execute |

### 10.2. State, time, and data

| Scenario | Invariant to uphold |
| --- | --- |
| Missing required approval or consent | Does not transition to ACTIVE or grant permissions |
| Read-only approval followed by client adding write permissions | Evidence from old content does not apply |
| Decision exactly at absolute expiration | Denied because validity interval excludes end timestamp |
| Idle timeout expired while label remains ACTIVE | Still denied based on authoritative time |
| Operator loses support permission or real login session is revoked | Cannot continue using old impersonation token per chosen validity model |
| Subject loses permission on object | New decisions do not use stale subject permissions |
| Subject is locked and policy forbids impersonating locked accounts | Denied; use dedicated admin flow if profile inspection is needed |
| Returning data from admin cache to a masked view-only session | Does not leak fields outside granted projection |
| Two tabs supporting two different people | Requests preserve exact subject and session, independent of shared UI state |
| Ending session and resending old token or selector | Does not create new effects or read result cache past permissions |

### 10.3. Business invariants, retries, and concurrency

| Scenario | Required outcome |
| --- | --- |
| Using support mode to alter prices, thresholds, or statuses past allowlist | Blocked at backend and relevant business layers |
| Operator creates a case then impersonates an approver | Does not bypass separation-of-duties rules of the designed flow |
| Same key and content after lost response post-commit | Returns original result if read permission still holds; does not write effect again |
| Same key with different object, payload, or context | Rejects conflict or isolates scope properly; does not return wrong data |
| Two different keys attempting an effect permitted only once | State and unique constraints still prevent the second effect |
| Termination or revocation racing with a write request | Yields only outcomes consistent with transaction ordering and decision point |
| Error after writing object but before mandatory audit or result | Rolls back writes in the transaction |
| Undecided background intent runs after session expires | Does not use full service-account privileges to bypass checks |
| Outbox of a valid effect replays after session ends | Does not re-execute original action or amplify permissions |
| Thread-pool request reuses previous request context | Tests detect and prevent mixing operator, subject, tenant, or mode |

Tests should verify stored state, effect counts, returned data projections, and audit content. An HTTP 403 that still wrote a change is a failure. An HTTP 200 from cache returning the wrong subject's data is also a failure.

For contention, actively create an intersection between session termination and an in-flight request. Use an injected clock to test time boundaries rather than sleeping. When the contract allows multiple valid transaction orderings, assert final invariants rather than forcing one fixed request to win.

## 11. Error-prone implementations and alternatives

| Error-prone approach | Suitable design direction |
| --- | --- |
| Setting `currentUser=targetUser` and dropping operator | Maintain a context holding real actor, subject, mode, and session |
| Checking only ADMIN role when opening or using sessions | Check opening permission for exact target, session scope, and current permissions per action |
| Taking the union of operator and subject permissions | Evaluate intersection of required permissions and blocked action groups |
| Disabling buttons in frontend while API still allows writes | Enforce allowlist and invariants on the backend |
| Switching subject inside the same live session | Create a new session with its own basis |
| Hiding the banner to end session | Update server-side state and block old credentials |
| Caching permissions solely by user ID | Partition by mode, tenant, subject, session, and permission-affecting conditions |
| Worker using service account while dropping initial context | Preserve origin and check permissions according to work type |
| Auditing only the target user | Record real actor alongside subject and session basis |
| Retrying failed context requests with admin permissions | Reject explicitly and require an administrative flow with its own basis |

Support functionality should pass through a shared policy orchestration layer so legacy endpoints, internal APIs, and workers do not interpret the same session differently. This layer must coordinate with each service's object and business policies; never turn an "impersonation" flag into an exception that bypasses all checks.

## 12. End-to-end example and self-check questions

Suppose S supports U in tenant T1 via ticket C. U has permission to view orders in project B; S is authorized to support this case, and the issued session is view-only:

1. S opens a session after satisfying authentication and policy permissions. The backend resolves tenant, subject, ticket, allowlist, expiration, and stores session J bound to S's real authentication session.
2. The UI displays that U is being supported. Requests to view order O in project B carry reference context J, which the backend verifies against S and T1.
3. The backend checks that J is valid, S is still authorized to support U, U has permission to view O, and the action is in the allowlist. Returned data applies the appropriate projection and the access is logged per policy.
4. S tries changing the ID to an order in project C. Even if S holds other admin permissions, a request in impersonation mode must be rejected if U has no permission on that order.
5. S tries approving a refund using permissions U holds in normal mode. The view-only session and policy blocking financial actions cause the request to be rejected before any effect.
6. S ends session J. The backend commits the ENDED state; an old tab sending another request with J is blocked and does not automatically switch to an admin request.
7. If a separate administrative adjustment is needed to resolve the ticket, S uses an administrative flow authorized for that action. Audit logs must show the administrative basis, never recording U as the actor.

Before implementation, you must be able to answer:

- Where does the system keep the real operator when the subject changes?
- Which permission authorizes opening a session for a specific target and tenant?
- Which actions are always blocked, and which data fields must be masked?
- If the subject lacks permission while the operator has admin privileges, how is the current request handled?
- Which approvals, consents, or MFA steps must never be replaced by support actions?
- At what point are termination, revocation, expiration, and in-flight requests arbitrated?
- Do caches, idempotency, downstream services, and workers preserve the exact session and origin?
- Can the audit log explain who acted, on behalf of whom, on which object, and under what authority?

Administrator impersonation is secured when support access has a clear scope, real identity is preserved end-to-end, and every effect continues to obey object-level permissions and business invariants. A valid session provides a bounded basis for troubleshooting; it does not turn the administrator into the real user or create exceptions to approval, state, and anti-duplication conditions.
