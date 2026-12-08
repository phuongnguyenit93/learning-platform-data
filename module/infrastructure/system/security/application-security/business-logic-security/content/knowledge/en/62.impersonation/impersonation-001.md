# Support impersonation: Support access in a user's context

## 1. What problem does this feature solve?

**Support impersonation** allows an authenticated support agent to use part of a user's context to diagnose issues or perform authorized support actions.

For example, a customer reports that they cannot see an order. The support agent needs to check the data, permissions, and how the application responds in that customer's context. If the agent only views it with broad administrative privileges, the result may differ from the customer's experience.

This feature creates a sensitive permission boundary: the system is allowing one principal to act in the context of another principal. A small mistake can allow:

- An agent to access customers or tenants outside their assigned scope.
- Calling sensitive APIs using the target user's permissions.
- Changing payout accounts, resetting security credentials, or approving transactions.
- Continuing to use permissions after the support session has ended.
- Recording audit logs as if the customer themselves performed the action.
- Turning support access into a long-lived customer access token.

The security objective is to preserve three facts at every step:

1. Who is actually sending the action?
2. Which user's context is the action using?
3. What basis authorizes that action on the current object?

In the business logic security module, support impersonation must adhere to business invariants, state machines, object-level authorization, transactions, and idempotency just like any other business flow.

## 2. Identity model: keeping the real actor and the represented subject separate

Do not replace the agent's entire principal with the customer's principal and discard the origin. Every request needs a structured context:

| Component | Meaning | Example |
| --- | --- | --- |
| `real_actor_id` | The person actually authenticated and performing the action | Support agent S |
| `subject_id` | The user whose context is being used | Customer U |
| `tenant_id` | The tenant boundary granted for the session | Tenant T |
| `support_session_id` | The support session or grant issued | Session G |
| `case_id` | The related support ticket, if required by policy | Ticket C |
| `allowed_actions` | The actions granted for the session | View orders, view display settings |
| `expires_at` | Expiration time of the session | A timestamp determined by the server |

In addition, the accessed object has its own owner and tenant. Those values must be verified from stored data, not inferred solely from `subject_id` in the request.

Example:

~~~text
real_actor = support-agent-17
subject = customer-42
session = support-session-805
tenant = tenant-a

action = order.view
object = order-999

Checks required:
  the session belongs to the correct real_actor
  the subject and session belong to the correct tenant
  the agent is authorized to support that tenant
  the subject has permission to view order-999
  the session permits order.view
  the support policy permits reading the returned fields
~~~

`real_actor_id` is not an optional field reserved solely for logging. It also participates in authorization checks, separation of duties, abuse prevention, and session binding.

If the context lacks the real actor's identity, the system must handle it under a deny-by-default policy. Never auto-fill `real_actor = subject` to let the request continue running.

## 3. Effective permissions are the intersection of constraints

A safe model for standard delegated actions:

~~~text
Allow(action, object) =
  agent still has support permissions within the relevant scope
  AND session belongs to the right agent
  AND session is ACTIVE and not expired
  AND session allows the action and object scope
  AND target user currently holds the corresponding permission on the object
  AND support policy permits the action
  AND business invariants remain satisfied
~~~

You can visualize it as:

~~~text
effective impersonation permissions =
  current permissions of subject
  ∩ support capabilities granted to real_actor
  ∩ session scope
  ∩ actions permitted for impersonation
~~~

"Support capabilities" here means the authority to perform actions on behalf of a user within a given scope, not ordinary permissions on the agent's personal account.

Do not take the union of the agent's administrative permissions and the target user's permissions. If the agent has system configuration management permissions, those permissions must not automatically become permissions of a request impersonating a customer.

### Distinguishing privileged support tools

There are support actions that need to be performed even when a customer account is locked, such as viewing the lock status to resolve an incident. If such an action does not belong to the subject's permissions, it should be modeled as a separate privileged support tool with separate controls.

Do not silently loosen the permission formula of all impersonation sessions to accommodate a single exception.

### Do not inherit all permissions of the target account

If the subject is a tenant administrator, the support session still receives only the actions permitted by the session and support policy. A high-privilege target does not mean the agent gets full privileges.

A bearer token or cookie carrying an impersonation context must be restricted accordingly. Never issue a full login token for the customer and merely hide sensitive buttons in the UI.

## 4. Determining which actions are allowed

An illustrative policy matrix:

| Action group | Illustrative handling |
| --- | --- |
| View order status and UI errors | Allow within support scope, with data field restrictions |
| View personal data | Only fields needed for the support case, with data masking applied |
| Change display preferences with no financial impact | May be explicitly granted to a session if genuinely needed |
| Change login email, password, or authentication factors | Block in standard impersonation sessions |
| Create API keys, long-lived access tokens, or new integrations | Block in standard impersonation sessions |
| Change payout account, confirm disbursement, or issue refund | Use a separate privileged flow with appropriate approval |
| Approve transactions or accept terms on the customer's behalf | Do not automatically allow using the subject's permissions |
| Bulk export data or download sensitive documents | Requires a dedicated policy based on risk and scope |
| Send external notifications in the customer's name | Requires separate controls preserving the real actor's identity |

These are design examples, not a mandatory list for every product.

"Read-only" can still pose major risks: reading secrets, personal profiles, downloadable documents, or multi-customer data. Both the set of objects and the returned fields must be checked.

A page rendered exactly as the customer sees it may contain data the agent does not need to know. Support mode can use masked data or a dedicated view to satisfy policy.

Policy should deny actions that have not been classified for support impersonation. When the application adds a new API, that API must not automatically appear in the impersonation permission set just because the subject is allowed to call it.

## 5. Grants and state machine for support sessions

A session can store:

~~~text
support_session
  id
  real_actor_id
  subject_id
  tenant_id
  case_id
  reason_code
  allowed_actions
  object_scope
  state
  created_at
  expires_at
  ended_at
  policy_version
  authorization_version
  version
~~~

Some fields require additional data on the approver, step-up authentication evidence, or customer consent depending on policy.

The reason and case ID serve control purposes, but do not grant permissions on their own. Typing "customer requested" into a reason box does not prove the agent is allowed to access that tenant or perform that action.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED: Session requested
    REQUESTED --> ACTIVE: Eligible for grant
    REQUESTED --> REJECTED: Not eligible
    ACTIVE --> ENDED: Agent ended session
    ACTIVE --> EXPIRED: Reached expiration and marked closed
    ACTIVE --> REVOKED: Revoked
    ENDED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    REJECTED --> [*]
~~~

Do not allow a closed session to transition back to `ACTIVE`. If further work is needed, issue a new session and re-evaluate permissions.

An `ACTIVE` state in the database alone is not sufficient proof of ongoing validity. At every decision point:

~~~text
session.state == ACTIVE
AND decision_at < session.expires_at
~~~

Exactly at `expires_at`, the session is expired under the illustrative contract. A worker updating the state to `EXPIRED` helps clean up state, and must not determine how much extra time access remains permitted.

A session can be bounded to a short duration, such as ten minutes, depending on need and risk. If extension is supported, there must be a cap on total duration and a re-evaluation of conditions; do not extend indefinitely merely because new requests arrive.

## 6. Session issuance flow

### 6.1. Conditions to verify

The server needs to:

1. Authenticate the agent using the agent's real session.
2. Check permission to initiate impersonation, as well as the supported tenant and customer group.
3. Check the target subject and account state against policy.
4. Check the support case, reason, and required approval conditions.
5. Require step-up authentication if required by policy.
6. Compute the granted set of actions and objects.
7. Create the session with a server-determined expiration.
8. Record a session issuance audit entry.
9. Return a scoped access context bound to the initiator.

Do not allow starting a new session using an impersonated identity as the real identity. Policy should block chaining ("impersonate user A and from there impersonate user B") unless a dedicated multi-step delegation model has been explicitly designed.

### 6.2. Input controls

The client can submit the subject or case it wishes to support, but the server must verify the relationship. The following fields must never be decided by the client:

~~~text
real_actor_id
granted tenant
final allowed_actions
subject's roles
final expires_at
ACTIVE state
approval evidence
~~~

Do not place session tokens in URLs for easy sharing. URLs can end up in browser history, logs, or be forwarded to others. Credentials must be protected with a mechanism appropriate to the application.

If the application uses automatically sent cookies, protect session issuance, termination, and data mutation operations against CSRF according to the authentication design in use.

### 6.3. Do not hand over long-lived credentials of the target user

Agents do not need to know the customer's password, verification codes, or refresh tokens to use the support feature.

The session context should have a defined scope and intended audience. Credentials issued for the support application must not automatically work across all services or be exchanged for a full token of the subject.

Even a token whose integrity has been verified must still be checked for scope, intended user, expiration, and revocation status per contract. Format or signature validity does not by itself prove the business operation is permitted.

## 7. Per-request checks and object-level authorization

Example of a request to view an order:

~~~text
1. Verify access context from a trusted authentication mechanism.
2. Identify real_actor and support_session.
3. Load the authoritative session, verifying actor, subject, and tenant bindings.
4. Check session state, expiration, current support permissions, and action.
5. Load the order within the correct tenant.
6. Check whether the subject has permission to view the order based on business relationships.
7. Apply data restrictions designated for support agents.
8. Record an access audit entry per policy.
~~~

Do not rely solely on `order.owner_id == subject_id` for every product. Permissions may be based on organization membership, shared permissions, or project roles. Invoke the actual object-level authorization policy.

Conversely, do not use the agent's administrative privileges to bypass the relationship between subject and object.

If the client alters `orderId`, `subjectId`, or `tenantId`, the system must detect the scope mismatch. Using hard-to-guess UUIDs is not a substitute for that check.

Data field restrictions must also live on the server side. Hiding information in the browser while the API still returns full data does not protect the information.

### Preserving business invariants

If an action is permitted in the session, it must still adhere to domain state and rules:

- Do not modify a locked order just because support mode is active.
- Do not bypass approval thresholds.
- Do not claim benefits an additional time.
- Do not use the target account to self-approve for the real actor.
- Do not change ownership simply because view permission is held.
- Do not exceed quotas or committed resources.

Separation-of-duties rules must consider the real identity and business origin. Comparing only `subject_id` against the creator can mask the fact that the same employee is acting in both roles.

## 8. Transactions for data-modifying operations

If a support session has an authorized write action, both session validity and business data must be protected together.

Pseudocode example for changing the display theme, a low-risk action explicitly granted by policy:

~~~java
return transaction.execute(() -> {
    TrustedSupportContext context =
        identityResolver.requireTrustedSupportContext();

    SupportSession session = sessions.lockForUpdate(
        context.supportSessionId()
    );

    session.requireSameBinding(
        context.realActorId(),
        context.subjectId(),
        context.tenantId()
    );

    ProtectedAuthorization rights =
        authorization.loadProtectedContext(context, session);

    UserPreferences preferences = preferencesRepository.lockForUpdate(
        session.tenantId(), session.subjectId()
    );

    Instant decisionAt = decisionTimeSource.readAfterLocks();

    session.requireActiveAt(decisionAt);
    rights.requireCurrentSupportAccess();

    supportPolicy.requireAllowed(
        session, "preferences.theme.update", preferences, decisionAt
    );
    subjectPolicy.requireCanUpdateTheme(
        session.subjectId(), preferences, rights
    );

    Optional<UpdateResult> previous = idempotency.findSameIntent(
        context, operationKey, requestFingerprint
    );
    if (previous.isPresent()) {
        return previous.get();
    }

    preferences.changeTheme(validatedTheme);
    preferencesRepository.save(preferences);

    audit.addSupportAction(
        context, session, preferences, decisionAt
    );

    UpdateResult result = UpdateResult.updated(preferences.version());
    idempotency.save(context, operationKey, requestFingerprint, result);

    return result;
});
~~~

The types and methods above are pseudocode, not a complete implementation. When implementing, pay attention to:

- `TrustedSupportContext` must come from a verified authentication layer, not from an object mapped directly from JSON.
- Support permissions and subject permissions must be read with an appropriate consistency mechanism; the name `ProtectedAuthorization` does not create atomicity by itself.
- Lock ordering for the session and objects must be standardized across all related write paths.
- Decision time is read after acquiring the necessary locks.
- Only the validated theme field is modified; do not bind the entire entity from the request.
- The idempotency record has a unique constraint and is written in the same transaction.
- If an outbox is needed, the event commits together and carries the complete real actor identity.

Changing the theme only illustrates the structure. Permission to perform it must not be generalized to changing emails, payout accounts, or order statuses.

### Contention with session termination

An easily verifiable contract for write operations is: the operation acquires the session lock, checks, and makes its decision inside the transaction; termination or revocation also coordinates on the same session.

- If the operation is decided valid before termination acquires the lock, it may complete according to contract.
- If termination committed first, the later operation must observe the closed session and be rejected.
- If the time has reached expiration by the time locks are acquired, do not use the HTTP arrival time to proceed.

Ending a session does not mean rolling back every previously accepted request or every external side effect that has already occurred. The UI and operational documentation must accurately reflect this boundary.

If immediate revocation is required when an agent's permissions change, locking the session row alone is not enough. Permission updates and checks need an appropriate coordination mechanism, such as revocation status/version checked within a boundary with suitable consistency. Reading a stale epoch from cache at the start of a request does not guarantee that goal.

## 9. Expiration, termination, and revocation

At least three session-closing paths are needed:

| Closing path | Purpose |
| --- | --- |
| Agent-initiated termination | Work is finished or switching to another customer |
| Automatic expiration | Limit the time window during which permissions can be used |
| Active revocation | Agent loses permissions, session shows anomalies, or case is no longer valid |

These paths must affect the authoritative data source. Merely clearing a UI variable or closing a tab does not terminate server-side access.

### Server-side checks

Every protected operation must verify:

~~~text
state == ACTIVE
AND decision_at < expires_at
AND actor/subject/tenant still match
AND support permissions and scope still satisfy the contract
~~~

If a token is self-contained with an expiration but the system needs pre-expiry revocation, there must be a corresponding mechanism to check status, permission version, or revocation. Relying solely on the token's expiration will leave permissions active until the token expires.

Do not fall back to regular user mode when session verification fails. That is a path that can turn restricted permissions into broader ones.

### When the agent logs out

Define how the support session depends on the underlying authentication session. If policy requires the agent's session to remain valid, the backend must verify that; do not simply store `real_actor_id` in a token and assume the agent is still logged in.

A standalone session ID is not proof of authentication. Conversely, if the impersonation credential is a bearer credential, having the actor's name in it does not protect against credential theft on its own. Protect credentials and the authentication model according to risk level.

### Long-running requests and data streams

A data download or stream may have been authorized before the session was revoked. Data already sent cannot be clawed back by closing the session.

For long-running tasks or multi-batch reads, choose a clear contract: re-check on every batch, forbid in support mode, or use a dedicated export process. Never assume a single check at startup suffices for an unbounded task.

## 10. Preserving correct context across service calls and background processing

### 10.1. Receiving services must know the action's origin

When a support API calls an order service, do not pass only `subject_id` and let the receiving service think the customer is acting directly.

The verified context that must be preserved includes:

~~~text
real_actor
subject
tenant
support_session / grant reference
action scope
correlation / command reference
~~~

Context data must be transmitted through a mechanism that the receiving service can authenticate. An arbitrary header from the client is not proof.

The receiving service must verify the issuer or trusted caller, where the credential is allowed to be used, expiration, and scope, and then continue enforcing object-level authorization. Do not grant permission simply because the request arrived from an internal network.

If a gateway forwards special headers, it must strip spoofed external values and prevent uncontrolled bypass routes.

Do not use full customer credentials or broadly privileged admin tokens as a convenience for calling every service.

### 10.2. Background tasks

A job created inside a support session must durably record its origin. Do not just store `created_by = subject`.

You can choose one of two contracts:

- **The job remains dependent on the session:** the consumer checks that the session is still valid at the decision point before taking effect, and rejects or cancels when the session is closed.
- **A narrowly scoped, durably authorized command:** the command has immutable content, its own scope, expiration, and revocation policy; command issuance is checked and clearly audited.

Do not silently switch from the first contract to the second simply because a worker runs slowly.

If a command has already been accepted by an external system, revoking the session does not automatically undo its effect. Appropriate business reconciliation or compensation mechanisms are required.

### 10.3. Idempotency in an impersonation context

The same key must not be applied across two different subjects or two different intents. Key scope and fingerprint must include the necessary context: actor, subject, operation, object, and session/grant per contract.

Idempotency records must not be used as a ticket to reopen permissions after the session closes. A retry returning cached results must still satisfy current read permissions for the result. If agents need to view receipts of completed actions after closing a session, provide a dedicated receipt endpoint with appropriate permissions and restricted data.

Retries must not cause additional side effects even if the agent opens a new support session. Core business anti-duplication invariants must still exist outside per-session namespaces.

## 11. Avoiding context confusion across tabs, requests, and sessions

### UI must clearly display the context

There should be clear indicators that the agent is in support mode:

- Identity of the customer and tenant currently being supported.
- Key action set or restrictions.
- Session expiration.
- A button to end the session.
- Context warning before authorized write operations.

These elements help reduce mistakes; security enforcement remains on the server.

Do not use display name alone to identify a customer. Two customers can share the same name; provide suitable distinguishing details while avoiding unnecessary data exposure.

### Multiple tabs and switching customers

If all tabs share a mutable global "current customer" variable, a request from an older tab may execute under the new subject.

Bind requests to a specific session context, and have the backend re-verify the binding. When switching customers, handle the old session explicitly according to policy, rather than swapping only a subject field inside the same credential.

Ending a session must return the agent to their authenticated agent context. Do not restore context based on a client-supplied URL or user ID.

### Context in application code

Do not store the impersonation subject in a static variable shared across all requests.

If using thread-bound context mechanisms, load and clear them cleanly at request boundaries, even when exceptions occur. For asynchronous processing or thread pools, propagate context deliberately; never assume it automatically carries over to another thread or is always cleared.

Permission or data caches must also partition across the necessary dimensions. Caching solely by `subject_id` can return the customer's full view to a support session that requires data masking.

Requests must be independent: ending or switching a session in one tab must not cause the backend to mix up the real actor or target user of another request.

## 12. Audit logs must record the accountable actor

An action record should contain:

~~~text
event_id
event_type: session_started / action_allowed / action_denied /
            session_ended / session_revoked
real_actor_id
subject_id
tenant_id
support_session_id
case_id / reason_code
action
object_type, object_id
decision_at
policy_version
outcome, reason_code
correlation_id
command_id / idempotency_reference if applicable
~~~

Before/after states and permitted changes may be added. Do not log passwords, tokens, verification codes, or full sensitive data payloads.

Example:

~~~json
{
  "eventType": "support.action.allowed",
  "realActorId": "support-agent-17",
  "subjectId": "customer-42",
  "tenantId": "tenant-a",
  "supportSessionId": "support-session-805",
  "caseId": "case-208",
  "action": "preferences.theme.update",
  "objectId": "preferences-customer-42",
  "outcome": "ALLOWED"
}
~~~

This illustrates only the identity and object fields; actual records require timestamps and references as defined by policy.

### Audit durability

For successful write operations, the audit record or audit outbox can be saved in the same transaction to avoid data changing without a trace.

Denied events need an appropriate write path. If written in the same transaction and the transaction rolls back, the denial trace could be lost. Design a durable audit channel for that case.

If audit logging is mandatory for a sensitive operation, policy must define behavior when audit writing fails. Do not simply report success and hope logs appear later.

Logs should be protected against arbitrary modification or deletion, with access controls and retention policies. User-entered reason text must be sanitized so it does not cause log injection or unnecessary information disclosure.

### Monitoring anomalous behavior

Useful signals:

- One agent opening many sessions across multiple tenants in a short period.
- Repeated denials when invoking sensitive operations.
- Repeated access outside the support case's scope.
- Loading many objects or unusual data exports.
- Continuous extensions or using credentials after session closure.
- Attempting to start nested sessions.
- Background jobs missing `real_actor` or session/grant references.

Limiting session counts and access rates can reduce abuse, but does not replace per-object authorization checks.

Products can also display support history or access details to customers according to policy. Such notifications or histories must reflect the agent as the actor, avoiding logging it as if the customer acted themselves.

## 13. End-to-end example: investigating a missing order

Customer U in tenant T reports not seeing order O.

### Step 1: Issuing a session

Agent S is assigned case C and has permission to support T. The server issues session G for U with:

~~~text
allowed_actions = [order.view]
object_scope = data U is permitted to view in T
expires_at = a short timestamp determined by policy
~~~

The session does not yet have permissions to modify orders, issue refunds, or approve actions.

### Step 2: Inspecting the order

S sends a request to view O within G. The server verifies:

- The real actor is S and G belongs to S.
- The subject is U and the tenant is T.
- G is still valid.
- S still has permission to support T.
- O belongs to T and U has permission to view O.
- The response contains only fields allowed in support mode.

If O actually belongs to someone else and U has not been granted shared access, the request is denied. The fact that S can view O in a separate admin tool does not grant session G permission to view it.

A separate privileged diagnostic tool can assist in verifying authorization bugs if policy permits, but requires its own basis and audit. Do not implicitly broaden impersonation permissions to handle this situation.

### Step 3: Attempting a write path

S sends a request to update the shipping address or issue a refund using G.

Expected: denied because G only allows `order.view`, even if U has permission to perform some of those operations in the order's current state.

If further handling is needed, use an appropriately authorized support workflow or ask the customer to perform the action according to policy.

### Step 4: Termination and request replay

S ends G. Afterward, the browser or another tool replays the request to view O using the old credential.

Expected: no new access through G. If a prior idempotency record exists, it must not automatically reopen the session or return customer data outside current permissions.

### Step 5: Audit reconciliation

An auditor must be able to determine that S used U's context, accessed or attempted to access O under case C, via session G, and with what outcome.

If the audit only records `user = U`, the system has lost the ability to distinguish support actions from direct customer actions.

## 14. Testing logic attack scenarios

### 14.1. Test matrix

| Scenario | What must be proven |
| --- | --- |
| Agent lacks permission to start a session | No grant or credential issued |
| Agent authorized for tenant A requests tenant B | No cross-scope access |
| Changing subject or tenant in a request after session issuance | Issued binding does not change |
| Using another agent's session ID | Does not bypass authentication or actor binding |
| Subject is a tenant administrator | Session remains constrained to the support action set |
| Submitting forged `role=admin`, `allowedActions`, or `expiresAt` | Server does not grant permissions based on client data |
| Viewing an object outside the subject's permission scope | Denied according to object-level policy |
| Valid view path containing sensitive fields | Data is filtered accurately for support mode |
| Calling password change, key creation, or payout change APIs | Blocked by impersonation policy |
| Calling a new, unclassified action | Does not automatically inherit permission |
| Attempting self-approval through another subject | Does not bypass separation of duties |
| Starting a session from an active impersonation session | Does not form an unauthorized impersonation chain |
| Before expiration, exactly at expiration, and after expiration | Exact boundary operator for validity |
| Worker has not marked EXPIRED yet, but time is past expiration | Request is still denied |
| Session is ENDED or REVOKED, token has not yet expired | Revocation is enforced per contract |
| Agent or subject permissions change | New permissions take effect under the chosen consistency model |
| Two tabs supporting two different customers | No mixing of subject, tenant, or cached data |
| Exception occurs before request context cleanup | Subsequent request does not receive stale context |
| Receiving service missing real_actor or grant | Does not treat it as an ordinary customer request to proceed |
| Internal header forged externally | Does not establish a trusted support context |
| Credential used for wrong service or scope | Denied |
| Job executes after session closes | Follows session-dependency or narrow-command contract |
| Retry with same key for a different subject | Does not return wrong result or act on wrong object |
| Retry after session closure | Does not resurrect permissions or leak data from idempotency cache |
| Failure after data mutation before audit/commit | No partial updates violating contract |
| Auditing denied actions | Trace is not lost due to transaction rollback |

### 14.2. Testing contention with revocation

Use two transactions or two real threads with a coordination mechanism:

~~~text
Scenario A:
  T1 locks session, checks validity, and decides the operation
  T2 requests revocation, waits for lock
  T1 completes per contract
  T2 revokes and commits
  new requests are denied

Scenario B:
  T1 revokes and commits first
  T2 acquires session lock, observes REVOKED
  T2 does not modify data
~~~

Assert final state, business data, idempotency, and audit. Do not check only HTTP status codes.

For changes to agent permissions, a dedicated test is needed for the actual permission revocation mechanism. A session-lock test does not prove that a separate authorization table or identity provider was also coordinated properly.

### 14.3. Testing time sources and recovery

Use a controllable clock in policy tests to hit the exact expiration boundary without real waiting. For database time, verify adapters and time-reading points in integration tests.

After a session transitions to a terminal state, move the test clock backward before expiration and call again. The session must not resurrect.

Restart workers or deliver duplicate messages to consumers. The system must preserve origin identity and produce no extra side effects.

### 14.4. Testing information boundaries

Check responses, downloaded files, caches, logs, and error messages. An endpoint that denies a write operation but returns full account details in the error can still leak data.

Fixtures should have at least two agents, two customers, and two tenants, with differing permissions. If every test uses a single admin account and a single customer, permission-mixing bugs are easily missed.

## 15. Designs prone to abuse

| Weak design | Consequence | Design direction |
| --- | --- | --- |
| Replacing principal with subject and dropping actor | Cannot identify who acted | Preserve both identities end-to-end |
| Issuing a full customer token | Exceeds support action set | Narrowly scoped impersonation credentials |
| Only hiding sensitive buttons | APIs can be called directly | Server-side policy gate |
| Trusting client-sent `subjectId` or headers | Spoofing target user or tenant | Verify context and bindings |
| Checking only a general support role | Accessing wrong organization or case | Scope- and object-level permissions |
| Checking only when opening session | Stale permissions continue after changes | Check validity at the decision point |
| Closing tab to end session | Credential remains usable | Close session at the authoritative source |
| Ignoring session state while token is valid | Revocation has no effect | Revocation mechanism matching contract |
| Caching solely by subject | Returning wrong view or leaking data | Context-aware cache keys and policies |
| Job records creator as subject | Loses support origin | Record actor, subject, and grant |
| Using idempotency key to return any cached result | Leaks data after permissions end | Check current read permissions |
| Falling back to customer request when context is missing | Turns narrow permissions into broad ones | Reject invalid contexts |

## 16. Questions to answer before implementation

1. Who is allowed to open sessions, and for which tenants and customer groups?
2. Which actions are permitted, blocked, or require separate privileged flows?
3. Are the subject's object-level permissions checked alongside support permissions?
4. Is the real actor preserved across all services, jobs, and audit logs?
5. Can support credentials be used to create long-lived customer access?
6. How are expiration timestamps, maximum durations, and extensions defined?
7. By what server-side mechanism are termination and revocation enforced?
8. When an agent's permissions are revoked, how do active sessions react?
9. How are in-flight requests or running tasks handled when a session closes?
10. Could multiple tabs, caches, and thread pools mix up context?
11. Can retries create additional side effects or return data after permissions expire?
12. Is there sufficient evidence to distinguish customer self-actions from agent support actions?

Safe support impersonation requires preserving the real actor's identity, scoping permissions per session, and protecting every action with server-side policies. Support capabilities are only trustworthy when impersonation does not strip away object-level authorization, business rules, and audit accountability.
