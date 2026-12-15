# Writing Requirements for Authentication

## 1. Objectives of the Practice Exercise

Authentication is how a system establishes an appropriate level of confidence in the identity of an interacting principal. Authorization decides whether that principal is permitted to perform an action on a specific object.

A valid login session does not by itself permit reading another tenant's data. Having an administrative role also does not by itself prove that an additional authentication step has been performed.

This practice exercise requires turning the goal of "secure login" into security requirements that:

- Trace back to risks and business scope.
- State clear conditions, behaviors, and mandatory outcomes.
- Cover login, additional authentication, sessions, and revocation.
- Define behavior when dependencies fail.
- Link to architecture, accountable owners, and test criteria.

The output is a specification set that can be reviewed, implemented, and verified. The exercise does not ask you to build an authentication protocol or implement cryptographic algorithms from scratch.

Time thresholds in the examples are product assumptions, not universal mandatory values for every system.

## 2. Assigned Context and Scope

### 2.1. Hypothetical Product

A customer support portal with multiple workspaces:

- Staff use a browser to log in.
- Users with appropriate permissions view tickets, reply, and export data.
- Administrators manage member roles.
- Sensitive operations require additional authentication per policy.
- The service is deployed across multiple instances.

The portal does not receive or store user passwords. Login and authentication factors are handled by the centralized identity service ID-CORP. The portal only accepts results through an approved integration and manages application sessions.

The exercise scope is interactive browser users. Machine identities, API keys, and service-to-service credentials belong to separate specifications; user sessions must not be used in place of them.

### 2.2. Components to Know

| Component | Responsibility in the exercise |
| --- | --- |
| Browser | Initiates login flow, holds session credentials per the chosen mechanism |
| ID-CORP | Verifies factors, issues results and authentication method metadata |
| Integration verifier | Checks source, authenticity, intended audience, and transaction binding |
| Application auth gateway | Creates, validates, and terminates application sessions |
| Authoritative session store | Stores shared session state across instances |
| Application account directory | Determines whether an account is permitted to use the portal or is disabled |
| Business API | Requires a valid session and checks permissions on actions and objects |
| Audit | Records necessary events without containing authentication secrets |

Information from the browser must not be treated as proof that ID-CORP authenticated the user. The trust boundary lies between caller-supplied data and server-verified results.

### 2.3. Functional Trust Profile of the Exercise

In this exercise, profile TRUST-01 has the following conditions:

- The accepted identity source is ID-CORP.
- The valid audience of the result is SUPPORT-WEB.
- Identity is bound by the pair of issuer and stable subject; display email is not an authoritative identity key.
- Results must be verified using the approved integration mechanism, including authenticity, integrity, validity period, and intended purpose.
- Results must correspond to a valid login transaction initiated by the portal.
- Authentication method and timestamp metadata may be used only after source and integrity are verified.
- A result verifying only a basic factor must not be self-promoted into an MFA result.
- Accepted MFA methods must belong to the organization's approved catalog, comprising independent factors per organizational policy.

TRUST-01 is an input description for the exercise, not a new protocol or a complete cryptographic configuration. In a real deployment, concrete mechanisms, trust anchors, parameters, and integration versions must be specified, reviewed, and verified.

### 2.4. Provided Timing Decisions

| Item | Assumed value |
| --- | --- |
| Incomplete login transaction | Expires after 5 minutes |
| Session idle timeout | Maximum 15 minutes based on server-measured activity |
| Session absolute lifetime | Maximum 8 hours from session creation |
| MFA freshness for sensitive operations | No older than 5 minutes at the check point |
| Revocation on application account disablement | Maximum 60 seconds from when the change is committed |
| Handling recovery or factor-reset notifications from ID-CORP | Revoke related sessions within at most 60 seconds from when the portal receives a verified notification |

The last milestone measures only the portal's processing after receiving the notification. It does not guarantee the time from when the change occurred at ID-CORP until the portal learns of it. If an end-to-end bound is required, separate requirements are needed for the notification delivery path and its failure behavior.

## 3. Risks to Translate into Requirements

| Risk ID | Scenario | Impact to avoid |
| --- | --- | --- |
| R-AUTH-01 | Caller self-asserts identity or sends results from an untrusted source | Creating a session for the wrong person |
| R-AUTH-02 | Valid result is replayed or bound to another login transaction | Establishing a session outside the permitted flow |
| R-AUTH-03 | Pre-login session ID is retained after authentication | A pre-existing value is used as an authenticated session |
| R-AUTH-04 | Session lives too long or expiration is enforced only by the client | Continuing to use a session beyond limits |
| R-AUTH-05 | Session remains usable after logout or account disablement | Principal no longer permitted still has access |
| R-AUTH-06 | Client self-asserts MFA or uses stale verification | Performing sensitive operations without required assurance |
| R-AUTH-07 | Account recovery creates a weaker path yet counts as MFA | Bypassing policy via recovery path |
| R-AUTH-08 | ID-CORP or session store fails and the application fails open | Creating or accepting identity without sufficient basis |
| R-AUTH-09 | Tokens, cookies, or secrets appear in logs and reports | Exposure of access capabilities and related data |
| R-AUTH-10 | Same email is treated as same identity without checking source | Mis-linking accounts or crossing identity boundaries |

The table does not prove all threats are covered. When changing login methods, adding machine identities, or adding access channels, the scope must be re-evaluated.

Anti-brute-force measures at ID-CORP remain important, but cannot be assumed verified merely because the portal does not receive passwords. Accountability, criteria, and evidence for that dependency are needed according to actual deployment scope.

## 4. Tasks and Deliverables to Complete

The learner needs to produce:

1. A table of scope, assumptions, and open questions.
2. A set of requirements with stable IDs covering in-scope risks.
3. Acceptance criteria covering allowed, prohibited, and failure cases.
4. A matrix linking risks, requirements, enforcement points, and tests.
5. A quality self-review and a list of insufficiently grounded dependencies.

Do not use statements like the following as complete specifications:

- "Use secure SSO."
- "All admins must use MFA."
- "Tokens must be valid."
- "Logout must be immediate."
- "Keep complete logs."

Each statement must be converted into testable behavior. Naming a technology can explain an implementation choice, but does not replace requirements on protection outcomes.

### 4.1. Template for a Requirement

```yaml
requirementId: AUTH-XX
title: "<Specific protective behavior>"
sourceRisks:
  - "<Risk ID>"
scope: "<Principals, access paths, and relevant states>"
preconditions:
  - "<Applicable conditions>"
statement: "<What the system must perform or reject>"
timing:
  startEvent: "<If a threshold applies>"
  limit: "<Value and unit>"
failureBehavior: "<Behavior when conditions are missing or dependencies fail>"
verification:
  positive:
    - "<Valid case>"
  negative:
    - "<Prohibited case>"
  failure:
    - "<Failure case>"
owner: "<Accountable role>"
dependencies:
  - "<Integration profile or related requirements>"
```

The template may be adapted to the project. What must be preserved are the mandatory clause, scope, basis, and ability to reach a verdict.

## 5. Reference Solution: Establishing Identity and Sessions

### AUTH-01 — Create Sessions Only from Verified Results

**Requirement:** The portal may create an authenticated session only after the result from ID-CORP satisfies TRUST-01, the corresponding transaction is still valid, and the application account is permitted to operate. Session identity must be bound to the verified issuer and subject pair.

Self-submitted email, `userId`, `verified = true`, or similar client-sent fields must not be used as authentication proof.

**Acceptance criteria:**

- Valid result with right source, right audience, and right transaction creates a session for the right subject.
- Unaccepted source, tampered result, expired result, or wrong audience does not create a session.
- Result valid by source but lacking a matching transaction is rejected.
- Disabled application account cannot log in anew even if ID-CORP returns successful authentication.
- Two different subjects sharing an email are not automatically merged into one account.

**Source:** R-AUTH-01, R-AUTH-10.

### AUTH-02 — Bound, Single-Use Login Transactions

**Requirement:** Each login transaction must have a server-managed identifier and binding data tied to the initiating browser flow, valid for 5 minutes only, and completable successfully at most once.

Checking, consuming the transaction, and creating the session must ensure two concurrent processing attempts do not produce two policy-violating successful outcomes.

Post-login redirect targets must come only from permitted destinations; do not use an arbitrary caller-supplied target.

**Acceptance criteria:**

- A valid flow completes within the time limit.
- Missing or mismatched transaction binding creates no session.
- Result from transaction A does not complete transaction B.
- Results arriving at or after expiration are not used.
- Replaying or concurrently processing the same result creates no additional successful session.
- Out-of-scope redirect targets are handled per the agreed safe contract.

**Source:** R-AUTH-02.

### AUTH-03 — Issue a New Session Identifier After Authentication

**Requirement:** Upon successful login, the portal must issue a new session identifier using an approved secure generation mechanism. Pre-authentication identifiers or state must not become an authenticated session.

Session credentials must be transmitted and stored according to the architecture's session-protection profile. Clients must not alter subject, authentication level, or lifetime by modifying client-side data.

**Acceptance criteria:**

- Pre-login and post-login identifiers are not used as the same authenticated session.
- Pre-login values cannot access protected APIs.
- Modifying client-side data does not change server-side identity or authentication level.
- Transport and storage comply with the chosen session-protection profile.
- Generation and management mechanisms are reviewed with proper basis; unpredictability is not concluded merely because a small sample showed no collisions.

**Source:** R-AUTH-03, R-AUTH-09.

### AUTH-04 — Server-Determined Session Lifetime

**Requirement:** A session is accepted only if it has not exceeded both the 15-minute idle limit and the 8-hour absolute lifetime.

Let:

- `t_login`: time the portal successfully creates the session.
- `t_last`: most recent server-calculated valid activity timestamp, initialized to `t_login`.
- `t_now`: time the server decides whether to accept the session.

The session expires when:

```text
t_now >= min(t_login + 8 hours, t_last + 15 minutes)
```

The list of actions that refresh `t_last` must be finalized. In this exercise, authenticated business operations on the list count; background heartbeats and polling are explicitly excluded from refreshing lifetime.

This is server-measured inactivity time, not proof that the user is or is not typing at the keyboard. Do not trust client-asserted timestamps.

**Acceptance criteria:**

- Session valid before thresholds operates per policy.
- At or past either threshold, it must be rejected.
- Counted activity refreshes idle timeout without shifting `t_login`.
- Excluded heartbeats or polling do not keep a session alive indefinitely.
- Continuous activity does not extend a session past 8 hours.
- Changing the client clock does not allow the session to be accepted longer.

**Source:** R-AUTH-04.

### AUTH-05 — Logout Terminates Current Session at Authoritative Store

**Requirement:** Before confirming logout success, the portal must invalidate the current session at the authoritative session store. All new authentication decisions for that session after confirmation must be rejected across instances.

Deleting the browser cookie is part of client-side state cleanup and does not replace server-side session termination.

In this exercise, requests that already passed the authentication check before logout may complete under the prior decision. If in-flight operations must also be aborted, separate requirements are needed for re-check points and cancellation behavior.

**Acceptance criteria:**

- Successful logout prevents the old session from calling protected APIs.
- Replaying old session credentials on another instance is still rejected.
- Logging out one session does not automatically terminate all other sessions when the user chooses current-session logout only.
- If the session store cannot be updated, do not respond with success as though termination completed.
- Logging in again creates a new session rather than restoring validity to the old identifier.

**Source:** R-AUTH-05.

## 6. Reference Solution: MFA, Revocation, and Failure Cases

### AUTH-06 — Account Disablement Revokes All In-Scope Sessions

**Requirement:** When an account is disabled in the application account directory, all sessions of that account must be rejected on new authentication decisions within at most 60 seconds from when the change is committed.

Scope covers the listed instances and protected API paths. New logins must also be rejected per AUTH-01.

This threshold applies to account disablement from the application source. It does not weaken AUTH-05's current-session logout requirement.

**Acceptance criteria:**

- Create two sessions for the same account and one session for another account.
- Disable the account at the authoritative source, recording commit time t0.
- Test sessions across relevant instances and protected paths.
- At or after t0 + 60 seconds, all new decisions for the disabled account must be rejected.
- Unrelated account sessions continue operating within their permissions.
- Delayed messages or session-activity updates do not restore a revoked session.

**Source:** R-AUTH-05.

### AUTH-07 — Sensitive Operations Require Fresh MFA Bound to Right Session

**Requirement:** Bulk data export and member role changes may proceed only when the session is valid, the user holds corresponding business permissions, and MFA proof verified under TRUST-01 is sufficiently fresh.

In this exercise, sufficiently fresh means no older than 5 minutes from the additional-factor verification timestamp provided by the trusted source, measured when the server checks the operation's condition.

The proof must bind to the exact subject, session, and corresponding step-up transaction. Do not accept a client-asserted `mfaVerified` flag.

Additional authentication results may update only a session that is still valid. They must not revive a session that was logged out, expired, or revoked while the user was completing the additional step.

**Acceptance criteria:**

- Valid session with fresh MFA and sufficient permissions executes the operation.
- Session with basic authentication only is prompted for the additional step.
- Stale MFA does not satisfy sensitive-operation conditions.
- Another user's or another session's proof cannot be attached to the current session.
- Sending `mfaVerified = true` does not alter server-side assurance level.
- Users without permission are still rejected even if MFA succeeds.
- Logging out while MFA is pending and then returning the result does not revive the old session.

**Source:** R-AUTH-06, R-AUTH-05.

### AUTH-08 — Recovery Creates No Authentication-Level Bypass

**Requirement:** The portal must not treat submitting a recovery request, receiving an email, or knowing a support reference code as proof of successful authentication.

After recovery at ID-CORP, login and MFA must still satisfy the corresponding trust profile. The portal must not self-elevate assurance merely based on "recovered" status.

When the portal receives a verified recovery or factor-reset notification from ID-CORP, affected sessions per the event cutoff timestamp must be revoked within at most 60 seconds.

The event contract must specify source, audience, integrity, subject, event ID, and authoritative change timestamp. Duplicate processing must not shift the cutoff timestamp and inadvertently terminate valid new sessions outside the event's scope.

**Acceptance criteria:**

- Newly requested recovery state does not create a session.
- Result with basic authentication only does not unlock MFA-required operations.
- Forged events or wrong-subject events do not revoke unintended sessions.
- Valid events revoke all in-scope sessions within the deadline.
- Replaying the same event does not corrupt scope or restore old sessions.
- Out-of-order event delivery still preserves revocation rules per contract.

Measurement here starts when the portal receives the verified event. Additional requirements are needed to bound latency from ID-CORP to the portal or handle lost events.

**Source:** R-AUTH-07, R-AUTH-05.

### AUTH-09 — Missing Authentication Basis Does Not Fail Open

**Requirement:** If a login result or MFA result cannot be verified, the portal must not create a session or elevate assurance based on unverified data.

If the session store cannot provide sufficiently trustworthy state for a decision, protected APIs must reject per the failure contract; do not trust client-side fields as a substitute.

When ID-CORP is unavailable, existing application sessions may continue only if the server can still verify validity, account status, and required permissions under current requirements. Do not extend lifetimes or waive MFA requirements to compensate for an outage.

**Acceptance criteria:**

- ID-CORP failure creates no new sessions or fake step-up results.
- Valid existing sessions with full local checks behave per policy.
- Expired sessions are not extended because ID-CORP failed.
- Session-store failure does not cause APIs to accept unverified identifiers.
- Fallback paths do not use self-asserted emails or unspecified special accounts.
- Error responses do not leak integration secret details.

**Source:** R-AUTH-08.

### AUTH-10 — Authentication Audit Is Useful Without Containing Secrets

**Requirement:** Login success/failure decisions, MFA, logout, revocation, and recovery-notification processing must generate audit events per the agreed catalog.

Events must include action, outcome, timestamp, component, correlation ID, and identity or session references at the needed level. Do not log passwords, factor codes, tokens, session cookies, or result payloads usable for access.

Identity in events must reflect confidence: unauthenticated caller-supplied data must not be recorded as a confirmed actor.

**Acceptance criteria:**

- Valid, prohibited, and failure scenarios generate corresponding events.
- Events correlate to the right attempt without storing secrets.
- Synthetic markers placed in prohibited fields do not appear in in-scope log sinks.
- Unauthorized users cannot read or modify audit records.
- Failed authentication decisions are distinguished from technical dependency errors.

Durability, forwarding latency, retention, and audit-channel failure behavior must be finalized in related operational requirements. Do not use "we have logs" as a substitute for those decisions before moving the specification to production deployment.

**Source:** R-AUTH-09.

## 7. Do Not Conflate Session Validity with MFA Freshness

A session may remain valid for ordinary tasks while requiring additional authentication before sensitive tasks.

| Application session | MFA | Business permission | Outcome |
| --- | --- | --- | --- |
| Valid | Fresh | Permitted | Proceed with sensitive operation |
| Valid | Missing or stale | Permitted | Require additional step; do not execute operation |
| Valid | Fresh | Not permitted | Rejected by authorization |
| Expired or revoked | Fresh per prior result | Any | Do not use that session to execute |
| Valid | Not needed for ordinary task | Permitted for ordinary task | Operates per corresponding requirements |

Expired MFA freshness does not automatically mean the entire session must be terminated. The system must evaluate the exact conditions of the action.

Conversely, a recent MFA result does not make a revoked session valid again.

An MFA-level requirement also does not by itself prove resistance to all credential-phishing techniques. If risk requires additional method properties, state those properties and a separate verification method rather than just writing "MFA".

## 8. Traceability Matrix and Test Criteria

### 8.1. Linking Risks, Requirements, and Architecture

| Risk | Requirement | Enforcement point | Expected evidence |
| --- | --- | --- | --- |
| Impersonation or mis-linking | AUTH-01 | Verifier, subject binding | Source, audience, subject, and account check results |
| Replay or transaction swap | AUTH-02 | Login transaction store | Replay, expiration, cross-flow, and concurrency tests |
| Reusing pre-login state | AUTH-03 | Session issuance and management | Pre/post-identifier tests and generator review |
| Session past expiration | AUTH-04 | Server-side session check | Boundary and background-activity tests with controlled clock |
| Unrevoked sessions | AUTH-05, AUTH-06 | Session store, account directory, instances | Post-logout replay and multi-session disablement tests |
| Forged or stale MFA | AUTH-07 | Assurance source and sensitive action points | Client-flag, wrong-subject, stale-MFA, and missing-permission tests |
| Recovery-path bypass | AUTH-08 | Recovery integration and event handler | Recovery state, forged/duplicate/out-of-order event tests |
| Failing open on dependency error | AUTH-09 | Auth gateway and protected APIs | Controlled fault-injection drills |
| Secret exposure in telemetry | AUTH-10 | Audit sources and related logs | Event schema, markers, and access-control checks |

This is an evidence plan, not verified results.

### 8.2. Minimum Test Suite for the Solution

| Test ID | Scenario | Key result |
| --- | --- | --- |
| AT-01 | Valid result, active account | Session created with right subject and level |
| AT-02 | Wrong source or wrong audience | No session created |
| AT-03 | Tampered or expired result | No session created, unverified data not trusted |
| AT-04 | Same email, different subjects | Identities not auto-merged |
| AT-05 | Wrong or expired transaction | Login does not complete |
| AT-06 | Two concurrent completions | No extra successes beyond policy |
| AT-07 | Replay pre-login identifier | Not treated as authenticated session |
| AT-08 | At idle or absolute threshold | Session rejected per server timestamps |
| AT-09 | Continuous background polling | Does not refresh idle if excluded from list |
| AT-10 | Logout then replay on another instance | Old session rejected on new decisions |
| AT-11 | Disable account with multiple sessions | All in-scope sessions rejected within deadline |
| AT-12 | Client sends MFA flag | No assurance elevation |
| AT-13 | Stale MFA or belonging to another session | Sensitive operation not unlocked |
| AT-14 | MFA succeeds without permission | Business action not executed |
| AT-15 | Logout while MFA pending | Returning result does not revive session |
| AT-16 | Recovery and duplicate/out-of-order events | No assurance bypass, accurate scoped revocation |
| AT-17 | ID-CORP or session store failure | Proper rejection or conditional continuation |
| AT-18 | Synthetic token in success and failure flows | Absent from prohibited log sinks |

Add tests for every actual entry point. Do not test one endpoint and conclude all protected APIs enforce session checks.

### 8.3. Testing at Time Boundaries

For threshold T, test:

- Before T, when all other conditions are valid.
- Exactly at T.
- After T.
- Concurrent activity or updates around T.
- Clock skew and uncertainty per design.

For session lifetimes in AUTH-04, exactly at the threshold means expired. For MFA freshness "no older than 5 minutes", exactly 5 minutes still satisfies freshness if all other conditions are valid. Reflect this distinction clearly in assertions.

Use appropriate time control or test clocks; tests do not need to actually sleep for 8 hours.

When correlating timestamps across multiple systems, know the skew and reconciliation method. If skew could flip a boundary verdict, the result lacks sufficient basis to mark PASS.

## 9. Example Test Specification

### 9.1. Revocation After Account Disablement

```gherkin
Feature: Revoke sessions when an application account is disabled

  Scenario: Old sessions cannot continue being used past the revocation deadline
    Given USER-A has two valid application sessions
    And USER-B has one unrelated valid session
    And the sessions have successfully called APIs within their permissions
    When USER-A's account is disabled at the application source
    And the commit timestamp is recorded as t0
    Then at or after t0 plus 60 seconds
    And all new authentication decisions for USER-A across instances are rejected
    And USER-B continues operating within their permissions and lifetime
    And new logins by USER-A create no session
```

This scenario must be turned into executable tests controlling the account source, time, and instances. Writing Gherkin alone does not prove the system complies.

### 9.2. Pseudocode Checking That Sessions Do Not Revive After MFA

```text
fixture = createValidBasicSessionWithAuthorizedUser()
assert fixture.canPerformOrdinaryAction()

challenge = beginAdditionalAuthentication(fixture.session)
holdBeforeApplyingMfaResult(challenge)

logout = logoutCurrentSession(fixture.session)
assert logout.isConfirmedByAuthoritativeSessionStore()

result = createValidTrustedMfaResultFor(challenge)
resumeAndApplyMfaResult(result)

assert oldSessionRemainsRevoked(fixture.session)
assert sensitiveActionWithOldSessionIsDenied()
assert noBusinessSideEffectFromDeniedAction()
assert auditDistinguishesMfaResultAndRevokedSession()
```

This is pseudocode, not a library API.

Synchronization points must hold precisely before applying the result. Random sleeps do not guarantee the test created the intended race condition.

If the environment uses an ID-CORP emulator, distinguish business-logic tests from true verification integration tests. A stub that always returns "verified" does not prove the application checks source, integrity, and bindings properly.

## 10. Reviewing the Solution with Specific Questions

### 10.1. Clarity

Do implementers and testers answer identically:

- What states, lifetimes, and account conditions define a "valid session"?
- Where is authenticated identity decided?
- Which activities refresh idle timeout?
- How does current-session logout differ from revoking all sessions?
- From what event is MFA freshness measured?
- When permission or session stores fail, what may continue?

If a term must be explained verbally every time, put its definition in the specification or reference a stable version.

### 10.2. Consistency

Check easily conflicting pairs:

| Condition pair | What to avoid |
| --- | --- |
| Logout must terminate before confirmation and session checks use long caches | Continuing to accept old sessions after reporting logout success |
| 15-minute idle and polling always refreshes | Sessions never go idle as product intended |
| 8-hour absolute and refresh resets login timestamp | Sessions extend indefinitely |
| Fresh MFA and revoked session | MFA result revives an old session |
| Account disablement and ID-CORP still holds SSO session | New logins bypass application account status |
| Factor recovery and old MFA level | Portal retains privileges without sufficient basis |
| Dependency failure and fallback flow | Trusting client data because verification failed |

Do not let each instance pick a different interpretation.

### 10.3. Feasibility and Dependencies

Before using the solution in a real system, finalize:

- Concrete protocol and integration profile for TRUST-01.
- Catalog of accepted authentication methods and level evidence.
- Session credential protection across browser, transport, and server.
- Permission source, session store, synchronization strategy, and latency.
- Recovery-event semantics, cutoff timestamps, and out-of-order handling.
- Failure scope, time skew, and observability.
- Audit policy, durability, permissions, retention, and forwarding failures.
- Accountability for factor protection, anti-brute-force, and recovery at ID-CORP.
- Other API paths or clients not yet covered in the exercise.

Do not replace those decisions with words like "standard" or "secure". If ungrounded, keep them as open issues with owners rather than declaring the implementation specification complete.

## 11. Practice Exercise Evaluation Criteria

Each dimension can be scored from 0 to 2:

- 0: missing or major contradiction.
- 1: mentioned but vague or lacking scope.
- 2: clear, consistent, and verifiable.

| Evaluation dimension | Signs of a 2-point submission |
| --- | --- |
| Scope and risk sources | Clear users, components, boundaries, and linked risks |
| Identity establishment | Trust source, subject, transactions, and replay protection specified |
| Sessions and revocation | Idle, absolute, logout, disablement, and multi-instance consistency |
| MFA and recovery | No self-elevation, freshness, binding, and anti-revival |
| Errors and data | Fail closed, no secret leakage, dependency accountability |
| Verifiability | Positive, negative, failure, time-boundary cases, and planned evidence |

Maximum total is 12 points. Even if 10 points is used as a passing bar for the exercise, mandatory conditions still apply:

- Do not trust client-asserted identity or MFA levels.
- Do not use authentication in place of authorization.
- Do not accept expired or revoked sessions.
- Do not fail open when verification basis is lacking.
- Do not claim unverified dependencies are verified.

Evaluation scores reflect specification quality within the exercise scope, not the safety percentage of a real system.

## 12. Learner Handover Dossier

A concise handover package may include these sections in one document:

1. Context, component diagram, and trust boundaries.
2. Glossary, assumptions, and timing values.
3. Versioned and owned AUTH requirement set.
4. Table of risk → requirement → enforcement point → test.
5. Acceptance criteria and synthetic data to construct.
6. Dependencies, open issues, and decisions to finalize.
7. Self-review results and evidence-collection plan for implementation.

Do not write "PASS" merely because test cases are written. Execution results must be tracked separately and bound to build, configuration, environment, test-suite version, and observation scope.

If tests are skipped, tooling fails, or it is unknown whether sessions are checked on all paths, represent those gaps accurately.

## 13. Mistakes to Avoid When Writing Authentication Requirements

| Mistake | Why insufficient | How to fix |
| --- | --- | --- |
| "Use SSO securely" | Lacks source, audience, and transaction binding | Specify TRUST-01 and session-creation point |
| "Valid token" | Unclear valid under which conditions | State source, integrity, lifetime, and usage scope |
| Using email as unique identifier | Can mis-link sources or subjects | Establish authoritative identity key |
| Assuming having a cookie means authenticated | Cookie may be stale, tampered, or invalid | Verify state on the server |
| Only deleting cookie on logout | Server session may remain usable | Revoke at source before confirming |
| Specifying idle timeout only | Continuous activity can extend session forever | Include absolute lifetime with unresettable anchor |
| "Admins always use MFA" while trusting client flag | Lacks method and freshness proof | Use verified results bound to the right session |
| MFA done means operation allowed | May lack permissions or session may be revoked | Check independent conditions |
| Recovery treated as support privilege | Creates a weaker bypass path | Preserve assurance level and revocation contract |
| Measuring from notification receipt while promising end-to-end | Ignores external latency or lost events | Separate milestones and responsibilities |
| Logging tokens for easy debugging | Creates access-capability exposure | Use references, correlation IDs, and synthetic data |
| Having a requirements table means compliance achieved | Lacks implementation evidence | Separate specification status from verification results |
