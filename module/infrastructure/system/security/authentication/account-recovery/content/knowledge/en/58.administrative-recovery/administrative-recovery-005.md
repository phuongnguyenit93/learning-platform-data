# Administrator session security

## 1. Why is administrative session security part of account recovery safety?

In an account recovery system, support agents or administrators may be granted permissions to view request cases, evaluate evidence, approve exceptions, lock a workflow showing signs of fraud, or allow a user to re-enroll authentication factors. If an attacker hijacks the session of someone performing these tasks, they can bypass many protective layers designed for end users.

Therefore, protecting administrative accounts only at login is insufficient. The system must control the entire lifecycle of an **administrative session**: session creation, usage, authentication step-up, permission changes, expiration, and revocation. Every sensitive decision must simultaneously answer:

- Who is performing the operation and is this session still valid?
- Does that person currently hold permissions for the specific case, organization, and operation?
- Does the most recent authentication level meet the operation's requirements?
- Does the operation require independent approval, and does that approval match the exact content about to be executed?

The goal is not to make administrative sessions inconvenient at every step. The goal is to prevent a stolen session, a revoked permission, or a stale confirmation from becoming a tool to hijack user accounts.

In this lesson, **administrator** includes support roles authorized to handle recovery. A role name does not determine risk level; the capability to alter account access paths is what matters.

## 2. Distinguishing types of evidence that are often conflated

A recovery case often contains multiple signals that all appear to be “verified,” yet they answer different questions.

| Component | What does it prove or decide? | What can it not substitute for? |
|---|---|---|
| Administrative session | The server has established a sign-in context for the employee | Current permissions on each case |
| Employee step-up authentication | The employee just satisfied authentication requirements for a sensitive operation | Proof that the recovery requester is the account owner |
| User identity evidence | Supports evaluating recovery eligibility for the target account | Operator permissions |
| Independent approval | Another authorized person accepts a specific proposal | Valid session and execution permissions of the operator |
| Single-use recovery token | Permits performing one bounded recovery step | Administrative session or long-lived admin privileges |

For example, a customer provides sufficient evidence to be re-issued an authentication method. That does not make an expired support session valid. Conversely, an administrator who just authenticated with a strong factor must still deny if the customer's evidence does not meet policy.

Another dangerous mistake is inferring that “successfully signing into the admin portal” equals “permitted to reset MFA for any account.” Authentication and authorization must be evaluated separately, then combined at the moment an action is executed.

## 3. Threat model for administrative sessions

### 3.1. Assets to protect

Key assets include recovery decision authority, customer identity evidence, verified contact information, operation history, and the ability to disable or replace authentication factors. Even a session without immediate reset permissions can still cause harm if it allows gathering enough information to conduct social engineering over another channel.

### 3.2. Typical attack paths

- **Session hijacking:** malware, malicious browser extensions, XSS vulnerabilities, or token leaks expose session credentials.
- **Session fixation:** an attacker induces an employee to continue using a session identifier known to the attacker in advance after login or privilege elevation.
- **CSRF:** a browser holding a valid session is tricked into sending an unintended state-changing request.
- **Unattended session abuse:** an employee leaves their workstation with an active session, or browser windows are shared.
- **Stale permissions remaining active:** an employee changed groups, was suspended, or had permissions revoked, yet the session continues using cached permissions.
- **Confirmation replay:** a step-up proof or approval for case A is reused for case B, or for different content within the same case.
- **Bypassing controls via secondary paths:** the main UI enforces full checks, while legacy APIs, internal endpoints, or background tasks only check whether the user is signed in.

No single cookie attribute or MFA type solves this entire list. Controls are needed in the browser, session server, authorization service, and where recovery mutations are executed.

## 4. Separating administrative sessions from standard user sessions

A person who is both a customer and an operator may have two distinct sign-in contexts. The system should not promote a standard user session into an administrative session simply because the account profile gains an `admin=true` flag.

Separated design typically includes:

1. Administrative entry points and authentication flows with dedicated policies.
2. Session contexts with clear type, audience, and usage scope.
3. Dedicated cookies or credentials with appropriate host and path scoping.
4. Server-side verification that administrative endpoints accept only administrative sessions.
5. Revocation workflows capable of invalidating all administrative authority without depending on whether the user closes their browser.

A backend service accepting a valid session for the customer portal must reject it if that session is presented to an administrative endpoint. Do not rely on “regular users do not see the button” or “the admin URL is hard to guess.”

If federated login via an identity provider is used, distinguish the **session at the identity provider** from the **session at the administrative application**. Logging out of one does not automatically guarantee the other revoked its session. The application needs clear rules on when to accept federated login again, require fresh authentication, and handle revocation signals.

In particular, an employee account that just went through a recovery workflow should not automatically regain all sensitive privileges simply by signing back in. Policy may require additional verification, temporary restrictions, or approval before reactivating administrative permissions. This is a separate decision from restoring login capability.

## 5. Session states and permission lifecycle

A simple model can distinguish a base session, step-up proofs, and terminal states:

```mermaid
stateDiagram-v2
    [*] --> BaseSession: Administrative login succeeded
    BaseSession --> StepUpReady: Step-up authentication succeeded
    StepUpReady --> BaseSession: Proof consumed or expired
    BaseSession --> Expired: Session expired
    StepUpReady --> Expired: Session expired
    BaseSession --> Revoked: Revoked or risk detected
    StepUpReady --> Revoked: Revoked or risk detected
    Expired --> [*]
    Revoked --> [*]
```

`StepUpReady` does not need to be a session-wide flag. In a stricter design, the session remains a base session, while the server issues a separate proof usable for only one command. This makes clear that one authentication event does not unlock all administrative actions for a long duration.

A session record may carry the following data:

| Data | Purpose |
|---|---|
| Opaque, unpredictable session identifier | Look up the session without exposing business data to the browser |
| Employee identifier and session type | Identify the actor and administrative context |
| Creation time, last accepted activity time | Enforce absolute and idle session timeouts |
| Authentication timestamp, method, and level | Evaluate authentication requirements per operation |
| Revocation status | Block use of invalidated sessions |
| Employee security version or revocation epoch | Bulk-invalidate old sessions |
| Bounded device data and risk signals | Assist anomaly detection without replacing identity |

The server must check time using its own authoritative time source. Browser-sent data such as `lastActivity` is insufficient to decide session extension.

## 6. Secure session establishment and storage

### 6.1. Regenerating identifiers at authentication boundaries

After successful sign-in, the application should establish a new session identifier and invalidate the pre-authentication identifier. If privilege elevation creates a new session context, the old identifier must also be handled so unintended access does not remain.

Session identifiers must be generated using a suitable cryptographic random source, be sufficiently unpredictable, and contain no email, case numbers, admin privileges, or personal data. Do not accept an arbitrary client-chosen session identifier as an authenticated session.

### 6.2. Cookies and browsers

For a browser-based admin portal, an illustrative cookie configuration is:

```http
Set-Cookie: __Host-admin_session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Strict
Cache-Control: no-store
```

This example assumes deployment on a dedicated admin host over HTTPS, no `Domain` attribute on the cookie, and login flows compatible with the `SameSite` choice. Do not copy configurations while ignoring federated login flows, cross-site redirects, and how the system actually operates.

- `Secure` restricts cookie transmission to HTTPS connections.
- `HttpOnly` prevents ordinary JavaScript from directly reading the cookie value, but does not prevent XSS code from sending requests from the compromised page itself.
- `SameSite` reduces certain cross-site cookie-sending scenarios; state-changing operations still require appropriate CSRF defenses.
- Narrow cookie scoping reduces sending credentials where they are not needed. The path attribute is not an authorization boundary between untrusted applications on the same host.

Do not put session identifiers in URLs, error messages, analytics tools, or access logs. These places can be saved in browser history, screenshots, monitoring systems, or referrer headers.

### 6.3. XSS and leakage of recovery data

Recovery cases may contain customer-submitted content: filenames, notes, incident descriptions, or evidence. When rendering this content in the admin portal, output must be contextually encoded and active content execution restricted. If a malicious note executes code in the admin browser, `HttpOnly` cookies alone do not protect actions the browser can issue.

Pages and responses containing sensitive data require appropriate cache policies. However, `no-store` does not erase screenshots, downloads, or copies outside the application. Restricting view permissions, masking unnecessary data, and controlling downloads remain separate protective layers.

## 7. Session expiration: more than just one clock

At least three time bounds should be distinguished:

1. **Idle timeout:** the session expires after a period without activity counted as valid.
2. **Absolute timeout:** the session expires after a total duration from creation, even if activity continues.
3. **Step-up freshness:** step-up authentication proof is accepted only within a short window for sensitive operations.

An internal design example might use a 10-minute idle timeout, a 4-hour absolute timeout, and a 2-minute step-up proof for executing a recovery mutation. These are only numbers illustrating three distinct timeout types, not default values for every organization. Actual values must reflect risk level, operation type, and working conditions.

Do not let polling requests, hidden tabs, or automatic heartbeats continuously extend a session as if the employee were actively interacting. The system must define which event types count as activity and enforce that rule on the server.

When a session or proof expires while an employee is filling out a form, the application may preserve non-sensitive drafts to reduce rework. However, after re-authentication, it must re-read case state and confirm final content, because someone else may have locked or modified the case in the meantime.

Extending the base session must not inadvertently extend a stale step-up proof. Likewise, refresh tokens or “remember me” mechanisms must not defeat the purpose of the absolute timeout set for administrative sessions.

## 8. Step-up must bind to the specific recovery action

### 8.1. Choosing boundaries that require fresh authentication

Not every screen needs the same assurance level. Reading masked information may have different requirements from opening full evidence, changing contact channels, or allowing MFA re-enrollment.

Actions that should be considered for stronger controls include:

- Accepting an exception when a user has lost multiple authentication factors.
- Permitting replacement or re-enrollment of MFA/passkeys after recovery.
- Changing the delivery channel for recovery links.
- Lifting a protective restriction on an account.
- Executing decisions on privileged accounts or high-risk cases.

Authentication method requirements must match risk and system capabilities. Simply requiring re-entry of the same secret on a spoofed page does not by itself solve phishing risks. Even with strong authentication methods, compromised devices or browsers still require separate mitigations.

### 8.2. Do not use a global flag like `recentlyVerified=true`

Suppose an administrator re-authenticates to approve case `RC-2041`. If the server merely sets a “recently verified” flag, the same session could use that flag for another case or switch from “resend notification” to “replace MFA.”

A clearly scoped step-up proof may contain or reference:

```text
proofId
administratorId
sessionBinding
tenantId
caseId
targetAccountId
action
commandDigest
expectedCaseVersion
issuedAt
expiresAt
usedAt
```

`commandDigest` represents the normalized command content presented to the employee for confirmation. That content must include fields affecting account access, not merely a button label. The digest is computed by the server from validated data, not an arbitrary client-supplied value trusted by the server.

If a critical field changes, the old proof is no longer valid. If the case changes version, the system should force re-reading and confirmation per policy rather than applying the decision to a new state the employee has not seen.

Session binding should use an internal identifier or server-managed binding mechanism. Do not embed secret session cookie values in HTML or observable proofs merely to achieve this binding.

## 9. Re-authorizing at execution time

Permissions valid when opening a page may no longer be valid when clicking the button. Every sensitive endpoint must re-check employee status, session, organization, case scope, and operation permissions.

Examples of permissions that should be split by business capability rather than bundled into a single “recovery admin” permission:

| Capability | Boundaries to enforce |
|---|---|
| View case | Exact tenant, work scope, data masking level |
| Evaluate evidence | Exact assigned case, does not expand to execution permission |
| Propose exception | Records reason and proposal content, does not yet alter factors |
| Approve exception | Independent of proposer when policy requires |
| Execute decision | Exact approved proposal, valid session and step-up |

If using permission caches or self-contained tokens carrying roles, clarify acceptable revocation latency. An unexpired token may still carry stale roles. High-risk recovery operations typically need additional checks against revocation state or current permission versions, rather than checking only signature and expiration date.

For endpoints confirming sensitive permissions, do not take `administratorId`, tenant, or role from the request and use them directly as a trusted identity. The server derives the actor from the authenticated session and verifies target objects within permitted scope.

## 10. Anti-replay and handling concurrent requests

One button click can generate multiple requests due to retries, dropped connections, or two active tabs. Checking `usedAt == null` and then updating in a separate step is insufficient to stop two requests from both passing.

The system must ensure consuming single-use proofs and recording business mutations are safely coordinated. Within one database, transactions, locks, or conditional updates with appropriate unique constraints can be used. If effects span multiple services, design durable commands, idempotency, and reliable messaging rather than assuming one transaction spans everywhere.

Illustrative flow:

```mermaid
sequenceDiagram
    actor Operator as Operator
    participant Console as Admin Portal
    participant Auth as Session Service
    participant Recovery as Recovery Service
    participant Store as State Store
    Operator->>Console: Confirm command on viewed case
    Console->>Auth: Perform step-up for specific command
    Auth-->>Console: Time- and scope-bounded proof
    Console->>Recovery: Send command, proof, idempotency key
    Recovery->>Store: Check session, permissions, case, approval
    Recovery->>Store: Atomically consume proof and record command
    Store-->>Recovery: Saved outcome
    Recovery-->>Console: Outcome corresponding to command
```

The pseudocode below expresses control conditions, not production-ready implementation code:

```java
RecoveryResult executeRecovery(AuthenticatedRequest request,
                               RecoveryCommand input) {
    csrfProtection.verify(request);
    CanonicalCommand command = commandValidator.validateAndNormalize(input);

    return transaction.run(() -> {
        AdminSession session = sessions.loadForAuthorization(request);
        Administrator admin = administrators.loadSecurityState(session.actorId());
        require(session.isActiveAt(clock.now()));
        require(admin.isEnabled());
        require(session.securityEpoch() == admin.securityEpoch());

        RecoveryCase recoveryCase = cases.lock(command.caseId());
        permissions.requireCurrentPermission(admin, recoveryCase, command.action());

        // Valid retries must match the same actor, key, and stored command digest.
        var previous = executions.findBoundResult(
            admin.id(), command.idempotencyKey(), command.digest());
        if (previous.isPresent()) {
            return previous.get();
        }

        require(recoveryCase.version() == command.expectedCaseVersion());
        require(recoveryCase.allows(command.action()));

        StepUpProof proof = proofs.lock(command.proofId());
        proof.requireUnusedAndUnexpired(clock.now());
        proof.requireBinding(admin, session, recoveryCase, command);
        approvals.requireValidIndependentApprovalIfNeeded(
            admin, recoveryCase, command);

        proof.consume(clock.now());
        RecoveryResult result = recoveryCase.recordAuthorizedTransition(command);
        executions.saveBoundResult(admin.id(), command, result);
        outbox.appendAuditAndRequiredEffects(admin, session, command, result);
        return result;
    });
}
```

In real implementations, reading security state at the start of a transaction does not automatically solve every race with revocation operations. Define the point at which authority is considered decided: for instance, coordinating via a security version checked conditionally on write, or via an appropriate serialization mechanism. If revocation took effect before that point, the command must be rejected.

`idempotencyKey` is not an access credential. Repeated requests must still satisfy session and authorization conditions to receive the result. If the same key is sent with a different digest, the system rejects rather than interpreting it as a new command. Result records must be retained long enough per the published retry model.

If factor mutations occur in another service, the transaction above should write a durable authorized command. The receiving service must handle duplicate commands safely and recognize cancellation or revocation before execution per defined policy. Do not log “reset succeeded” as soon as the request is merely queued.

## 11. Two-person approval does not replace session protection

For especially sensitive recoveries, having one employee propose and another approve reduces abuse risk. However, two login accounts do not automatically produce two independent decisions.

Approvals must bind to the case, target account, action, command content, version, and expiration. The proposer cannot self-approve using a different role if policy requires human-level independence. If the same person holds multiple accounts, independence rules must examine that relationship using authoritative organizational data.

Approvers also need valid administrative sessions and appropriate authentication levels. After approval, the executor must still hold current permissions. A stale approval must not override the fact that the executing employee has been suspended or the case has been locked for fraud.

For example: an initial proposal permits sending a recovery link to a verified contact address. Later, the address is changed to a new one. Because material content changed, the previous approval no longer applies. Checking only `case.approved == true` misses this change.

## 12. Session revocation, logout, and incident response

### 12.1. Events requiring revocation evaluation

- An employee is disabled, leaves the organization, or changes duties.
- There is evidence an administrative session or device was compromised.
- An employee changes authentication factors or completes recovery of their own account under a policy requiring revocation.
- Anomalous behavior is detected at a threshold warranting session termination.
- An administrator actively logs out of the current session or all sessions.

Application-side logout must invalidate server-side state and clear client cookies with matching scope. Clearing cookies alone does not stop someone who already copied the session value from continuing to use it.

### 12.2. Global revocation and propagation delay

A revocation timestamp or `securityEpoch` on the employee profile helps invalidate multiple sessions created before a change. However, every enforcing component must actually check this data. If cached for several minutes, publish and evaluate the corresponding latency window.

In distributed systems, revocation signals may arrive asynchronously. High-risk endpoints need checking mechanisms matching acceptable latency. When required state cannot be verified, denying or pausing sensitive operations is usually safer than defaulting to allow.

Session revocation must also account for long-lived connections, pending jobs, and already-authorized commands. Closing a WebSocket does not cancel a job already written to a queue. The system must explicitly define which commands can be cancelled and what must be checked prior to execution.

### 12.3. Investigation after session hijacking

When an administrative session is suspected stolen, response actions may include revoking related sessions, pausing sensitive permissions, re-verifying devices, and reviewing recovery decisions within the affected timeframe. Affected user accounts must also be evaluated, not merely whether the employee signed back in successfully.

Do not blindly revert all changes automatically. Some operations cannot be cleanly reversed, and in some cases notifications or account locks must be coordinated to avoid causing additional harm. Audit mechanisms must be sufficient to determine exact actions, targets, and actual outcomes.

## 13. Audit logging without exposing secrets

A useful administrative event should state the actor, timestamp, action type, case, target account via an appropriate reference, authorization decision, outcome, and reason code. Correlation identifiers for the session, categorized authentication method, and references to step-up proofs and approvals can be added.

Do not log session cookies, bearer tokens, OTP codes, live recovery links, or full identity evidence. Correlation identifiers used for auditing must not be usable as authentication credentials.

Events should be distinguished:

```text
ADMIN_SESSION_CREATED
ADMIN_STEP_UP_SUCCEEDED
RECOVERY_COMMAND_AUTHORIZED
RECOVERY_COMMAND_EXECUTED
RECOVERY_COMMAND_REJECTED
ADMIN_SESSION_REVOKED
```

`AUTHORIZED` and `EXECUTED` represent two distinct points in time under asynchronous processing. A browser event saying “user clicked button” also does not prove the server-side change succeeded.

If auditing is a mandatory condition of the operation, design durable recording alongside business mutations or an equivalent mechanism. Merely sending logs over the network after a change succeeds can lose audit trails when a process crashes. Meanwhile, remote telemetry failures should not be handled by disabling all application-level controls.

## 14. Risk signals and limits of device binding

IP address, approximate location, user agent, managed device posture, and behavioral patterns can assist in detecting session abuse. They are not independent identity proofs.

For example, IP changes can result from legitimate network switching; many employees may share a single egress IP address. Binding a session strictly to an IP both disrupts legitimate employees and fails to block attackers on the same network.

A risk-based response may require re-authentication, restrict reading sensitive data, pause recovery execution, or revoke the session. Decisions should be based on combined signals and operation sensitivity. Do not expose overly detailed detection rules to untrusted parties.

Managed devices and dedicated work browsers can reduce attack surface. They still do not replace per-request authorization checks. If a device is fully compromised, legitimate operations from a genuine session can also be driven by an attacker; limiting permissions, independent approvals, and monitoring help reduce blast radius.

## 15. Synthesis scenario

A support agent is handling a case for a user who lost their phone and no longer has backup passkey access. The agent is permitted to evaluate the case but not permitted to unilaterally execute an MFA replacement exception.

A secure workflow may proceed as follows:

1. The agent signs into the admin portal with a dedicated session and sees only cases within assigned scope.
2. The server checks permissions when opening evidence; unnecessary data is masked.
3. The agent proposes a clearly specified recovery action and records a reason. Proposing does not yet modify MFA.
4. An independent approver reads the exact proposal, performs required authentication, and approves the bound content.
5. An employee with execution permissions reads current state, confirms the final command, and performs step-up bound to that command.
6. The server re-checks session, permissions, approval, case version, and single-use proof, then records the change or durable command.
7. The system logs audit events based on actual outcomes, sends appropriate notifications, and applies session policy to the affected user account.

Suppose after step 5, the executor's permissions are revoked before the command reaches the server's decision point. The command must be rejected under the designed revocation mechanism, even if the UI still shows the “Execute” button and the step-up proof has not expired.

Suppose instead that connectivity drops after the command already executed. When resending with the same idempotency key and content, the valid request receives the saved result instead of creating a second mutation. If the content was altered while keeping the same key, the server rejects the conflicting request.

## 16. Common design mistakes

| Mistake | Consequence in account recovery | Proper design direction |
|---|---|---|
| Checking permissions only in the UI | APIs can be called directly to reset factors | Verify session and permissions at the execution endpoint |
| Sharing customer and admin sessions | Leakage of a regular session can escalate to admin privileges | Separate session types, audiences, and checkpoints |
| One step-up unlocks all permissions | Proof gets reused for other cases or actions | Bind to actor, session, target object, and command content |
| Caching roles in session until expiry | Revoked employees keep operating | Evaluate current permissions or suitable versioning and revocation |
| Non-atomic single-use token checks | Two requests both execute one decision | Conditional consumption coordinated with business mutations |
| Logout only deletes cookies | Copied session values remain usable | Invalidate server-side and handle related credentials |
| Trusting HttpOnly stops all XSS | Malware still submits commands via admin's browser | Prevent untrusted content execution and protect sensitive actions |
| Logging tokens for debugging convenience | Log systems become a privilege-theft source | Use non-secret references and data minimization |
| Treating approval as a case flag | Modified proposals still execute | Bind approval to version and command digest |
| Treating session revocation as cancelling all jobs | Queued tasks still mutate accounts after revocation | Define authorization points, cancellation, and pre-execution checks |

Secure administrative sessions result from coordinating authentication, authorization, command scoping, and revocation capability. In account recovery, every session is a path capable of altering someone else's access rights; therefore, the system must control specific decisions at execution time while retaining enough trails to know who did what and what actually occurred.
