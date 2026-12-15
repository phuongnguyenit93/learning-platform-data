# Reauthentication failure handling

## 1. Objectives and scope

In the **Reauthentication** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, reauthentication is used to check whether a user continuing a session or wishing to perform a sensitive action satisfies current authentication conditions.

Failures can occur when the user enters a wrong password, presents an expired code, cancels a passkey operation, loses an MFA device, encounters an identity provider error, or uses a context that has changed.

Failure handling must simultaneously uphold two requirements:

- The action requiring reauthentication proceeds only after the server verifies sufficient conditions.
- Legitimate users receive a retry, recovery, or session termination path matching the cause and policy.

This lesson focuses on **reauthentication failure**: classifying outcomes, protecting sensitive actions, deciding session validity, limiting abuse, and transitioning to recovery when needed.

The states, endpoints, and pseudocode in this lesson are illustrative designs. Lifetimes, attempt counts, and method combinations must be defined per product. Do not use these examples to claim a specific AAL level.

## 2. What constitutes an unsuccessful reauthentication?

### 2.1. Success conditions have multiple components

A result can only be accepted when:

1. The evidence is verified by an appropriate verifier.
2. The evidence belongs to the exact principal requiring reauthentication.
3. The challenge, request, or context is still valid.
4. The method satisfies policy for the current situation.
5. The session, credential, and security state remain acceptable.
6. The result is bound to the exact intended purpose or permission scope to be granted.

A correct password is insufficient if policy still requires MFA. A validly signed assertion is insufficient if the credential was revoked or the result belongs to another operation.

OWASP recommends requiring reauthentication for sensitive features and after risk events such as recovery or security information changes. [OWASP, Re-authentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events)

### 2.2. Three outcomes to separate

| Outcome | Meaning | Required behavior |
| --- | --- | --- |
| Evidence verified | Verifier accepted one component or the full evidence | Continue checking context and policy |
| Reauthentication requirement satisfied | Meets conditions for the defined scope | May issue result or limited grant |
| Business action executed | Sensitive change was committed | Return actual state, support safe retries |

A successful reauthentication does not by itself prove the downstream action committed. Conversely, a lost response after commit does not mean the action definitely failed to occur.

Designs must persist clear enough state so users or clients do not guess outcomes from a closed popup or a timed-out request.

### 2.3. Critical invariant

**Without a server-accepted result for the current request, the action requiring reauthentication remains blocked.**

Do not allow clients to bypass this step by:

- Closing a dialog.
- Picking a continuation URL.
- Sending a `reauthenticated=true` flag.
- Presenting a newly refreshed access token.
- Failing enough times to be automatically routed to a weaker branch.

All API paths serving the action must enforce this condition together, even when requests are sent directly.

## 3. Classifying failures before deciding the response

### 3.1. Cause groups and conclusions that can be drawn

| Group | Example | Appropriate conclusion |
| --- | --- | --- |
| Unaccepted evidence | Wrong password, invalid signature, mismatched OTP | That evidence could not be verified |
| Reused evidence | Already-accepted OTP, consumed challenge | Do not create a fresh authentication from old evidence |
| Expired context | Challenge or operation timed out | New context needed if still eligible |
| Changed context | Session revoked, target or policy changed | Old result no longer suffices for current request |
| User did not complete | Cancelled operation or failed to choose a method | No successful evidence yet |
| Unavailable method | Lost device, key disconnected, app locked | May need another method or recovery |
| Policy unmet | Authenticated but lacked required method or freshness | Sensitive permission not yet granted |
| Required service failing | Verifier, KMS, or IdP unavailable | Required result could not be determined |
| Unknown result | Response lost after service processed it | Requires status lookup or reconciliation |
| Attempt-limited | Exceeded attempt budget or send rate limit | Wait or use a valid policy-permitted branch |

Internal error groups can be more detailed than user-facing messages. Not every cause can be inferred with certainty from a client-side error code.

### 3.2. A single failure does not prove account takeover

Entering a wrong password may be a typo. A timeout may be due to connectivity. Cancelling a passkey may be the user choosing the wrong prompt.

Systems can combine signals for risk evaluation, yet should not interpret every failure as proof a credential was stolen.

Conversely, a claim of "I clicked by mistake" does not alter verifier outcomes. Sensitive permission is granted only when appropriate evidence exists.

### 3.3. Infrastructure errors differ from wrong evidence

If a verifier returns no result, the system does not know whether the user entered valid or invalid input. Do not increment a "wrong password" counter simply because a backend service is down.

Request rate and processing cost limits are still needed to prevent abuse. Secret-guessing counters and overload-protection counters serve different purposes.

In any unverified case, the action requiring reauthentication remains unauthorized.

## 4. How failures affect the session

### 4.1. Blocking the action and ending the session are two decisions

| Context | Sensitive action | Current session |
| --- | --- | --- |
| Valid session, one wrong entry when changing email | Keep blocked | May retain ordinary permissions per policy |
| User cancels adding a trusted device | Do not add device | Do not auto-elevate; keep session in its existing state |
| Mandatory session timeout expired | Do not continue action | End or require re-establishing session per rules |
| Evidence of session hijacking | Reject reauthentication from untrusted context | Revoke or restrict per incident decision |
| Verifier temporary error during data export | Wait or return error | Retain only permissions still valid per policy |
| Required credential was revoked | Do not use that credential to grant permission | Assess session impact; do not auto-restore credential |

Retaining ordinary permissions applies only when the session remains acceptable and those permissions are not restricted by another policy. Never use this table to extend an expired session.

### 4.2. Do not update freshness from failed attempts

Fields that may need separation:

~~~text
last_activity_at
last_successful_auth_at
reauthentication_required_for_action
reauthentication_deadline
session_expires_at
~~~

A retry request must not become `last_successful_auth_at`. Updating activity under inactivity rules is a separate decision and does not replace fresh authentication evidence.

NIST distinguishes inactivity timeout and overall timeout; when an applicable timeout expires, the session must end. Successful reauthentication has distinct effects on those limits. [NIST SP 800-63B-4, Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b/session/#reauthentication)

Therefore, repeatedly sending bad requests or refreshing tokens must not shift the overall deadline as if authentication succeeded.

### 4.3. Do not assume all reauthentications share the same requirements

A policy may require MFA for a special action while periodic reauthentication rules have different conditions.

For instance, NIST SP 800-63B-4 sets specific conditions for reauthentication at AAL2 when an inactivity timeout occurred before the overall timeout; requirements at AAL3 differ from that case. [NIST SP 800-63B-4, Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

Implementations must match the exact scenario, neither dropping factors for convenience nor claiming one combination suffices for every action.

### 4.4. Old step-up privileges must be scoped properly

If a new risk event forces reauthentication for the current operation, an old MFA flag on the session may no longer satisfy it.

Explicitly determine which grants were superseded or are no longer fresh enough. Do not use a global `mfa_verified` flag to bypass the new requirement.

Unrelated permissions do not necessarily all get revoked together. Response scope must follow actual decisions and state.

## 5. Operation, attempt, and bounded result model

### 5.1. Separating operations from individual attempts

An operation may require the user to reauthenticate before changing email. Within that operation there can be multiple attempts, each with its own request or challenge.

~~~text
ReauthenticationOperation
    operation_id
    account_id
    tenant_context
    session_reference
    session_security_version
    action
    target_reference
    target_revision
    policy_version
    generation
    state
    created_at
    expires_at

ReauthenticationAttempt
    attempt_id
    operation_id
    generation
    method
    challenge_or_request_reference
    state
    result_reference
    internal_reason_code
    submitted_at
~~~

Knowing an operation ID does not itself create authority to act. The server must check linkage to the authorized account, session, or context.

### 5.2. Illustrative operation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> REQUIRED
    REQUIRED --> IN_PROGRESS
    IN_PROGRESS --> RETRY_ALLOWED: Retryable error per policy
    RETRY_ALLOWED --> IN_PROGRESS: New attempt still permitted
    IN_PROGRESS --> WAITING_FOR_DEPENDENCY: Verification result not yet available
    WAITING_FOR_DEPENDENCY --> IN_PROGRESS: Valid reconciliation or retry possible
    IN_PROGRESS --> THROTTLED: Limit reached
    THROTTLED --> RETRY_ALLOWED: Eligible to try again
    IN_PROGRESS --> VERIFIED: Sufficient evidence and context
    IN_PROGRESS --> CANCELLED
    RETRY_ALLOWED --> EXPIRED
    WAITING_FOR_DEPENDENCY --> EXPIRED
    THROTTLED --> EXPIRED
    IN_PROGRESS --> INVALIDATED: Context no longer suitable
    VERIFIED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    INVALIDATED --> [*]
~~~

Every open state must be checked for expiration when used, even if the diagram does not draw every expiration edge. Waiting or throttled states do not extend the operation's lifetime.

`VERIFIED` reflects only that the reauthentication operation satisfied its conditions. The business action still requires separate permission checks and commit.

### 5.3. Successful results must be scoped

An illustrative result may be bound to:

~~~text
account A
session S
action CHANGE_RECOVERY_EMAIL
pending target E2
operation O1
generation 4
policy P
verified_at
expires_at
~~~

One authentication for changing email does not implicitly allow removing MFA, exporting recovery codes, or changing organization ownership.

If target or generation changes, the server must re-evaluate the result. Do not transfer proof from a cancelled operation to a new operation just because the user stayed in the same browser tab.

## 6. General failure handling flow

### 6.1. Keeping the action behind the verification gate

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as Application Service
    participant V as Verifier
    participant S as State Store
    U->>C: Request sensitive action
    C->>A: Send request
    A->>S: Check permissions and reauthentication requirement
    A-->>C: Scoped operation
    U->>C: Present evidence
    C->>A: Submit attempt
    A->>V: Verify by method
    V-->>A: Failed or result unavailable
    A->>S: Record state, reason, and appropriate limits
    A-->>C: Retry, wait, recovery, or end per policy
    Note over A,S: Sensitive action has not been executed
~~~

The application can save a pending request, yet pending is not applied as an official change. For instance, a new email is not used as a recovery channel merely because the user entered it before the reauthentication step.

### 6.2. Illustrative decision sequence

~~~text
handleAttempt(context, operation, attempt):
    verify caller is authorized for operation
    verify operation is still valid and matches generation
    verify session/account was not revoked or changed out of scope
    check request budget and attempt budget

    call appropriate verifier with an identified request

    if result is unknown:
        save state requiring reconciliation
        do not grant sensitive permission

    if evidence is rejected:
        record one outcome for the attempt
        update corresponding counters
        decide retry, throttle, or terminate

    if verifier accepts:
        recheck context, method, freshness, and policy
        if context is no longer suitable:
            do not issue grant
        if still suitable:
            store verified result within permitted scope
~~~

The pseudocode highlights business ordering. A full implementation also requires anti-replay, atomicity, protocol checks, and concurrency handling.

## 7. Handling errors by authentication method

### 7.1. Password

When a password is not accepted:

- Do not execute the pending action.
- Do not mark an unsatisfied component as satisfied.
- Apply anti-guessing limits per account and appropriate dimensions.
- Let the user retry or enter a supported password reset path.

Do not store the submitted password in the operation, queue, or logs to "auto-retry later". If the verifier has a temporary error, the client needs a clear outcome on next steps without retaining the secret longer than necessary.

Password reset is a different authorization flow. A forgot-password link must not automatically turn into permission to execute the original sensitive action.

### 7.2. TOTP or one-time codes

An unaccepted code may result from choosing the wrong account in the app, time-step drift, prior use, or wrong factor.

The server must validate per configuration and chosen window. RFC 6238 requires not accepting an OTP a second time after the first was successfully verified and analyzes time-step window impacts. [RFC 6238, Validation and Time-Step Size](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2)

Retry guidance can tell the user to pick the right entry in their app and use a valid code. Do not open an unlimited time window to bypass errors.

If a code was already accepted yet the response was lost, repeated requests should be handled via the stored attempt/result when appropriate. Do not present the same code as a fresh independent authentication.

Support staff do not need raw seeds or OTP codes in tickets to diagnose errors.

### 7.3. WebAuthn and passkeys

`NotAllowedError` is not definitive proof that the user entered a wrong PIN or that a credential does not exist. The specification has multiple paths leading to this error; applications must avoid inferring beyond the facts. [W3C WebAuthn, Web Authentication API](https://www.w3.org/TR/webauthn-3/)

Handling steps can include:

- Helping the user pick the right configured method.
- Guiding connection or compatible client checks.
- Allowing retry via a new ceremony while still eligible.
- Offering another policy-compliant authenticator path.
- Routing to recovery if the mandatory method is truly gone.

Server-side, a verifier must still check challenge, origin, RP ID, signature, credential state, and corresponding authentication requirements.

Do not lower user verification requirements or skip origin checks because the browser reported an error. Do not ask users to enter authenticator PINs into an RP support form.

### 7.4. Denied or unanswered push

A denied push means no accepted result exists for that request. No response must never be interpreted as approval either.

The UI should state which action is being confirmed, allow cancellation, and offer another policy-permitted method.

Send limits and cooldowns help curb continuous push delivery. Never use repeated notifications to make up for missing evidence.

### 7.5. Partial success

Suppose the password passed yet MFA failed. The server can store the component result briefly if policy allows, bound to the exact operation and generation.

That result is not complete reauthentication. Do not update `last_successful_auth_at` for the entire requirement or issue final permission before the full combination passes.

The lifetime of an already-passed component must not be extended indefinitely by failures on later components.

## 8. Failures when reauthenticating via an IdP or SSO

### 8.1. Successful redirect does not prove freshness

The RP and IdP maintain separate sessions. A trip through the IdP can return an assertion from an existing session without the user performing the fresh authentication required by the RP.

The RP must specify which data proves its requirement was met. A recently minted token does not automatically mean a human just authenticated.

OIDC defines `max_age` to request freshness and `auth_time` in the ID Token when that parameter is used. The RP must verify the result per protocol and policy. [OpenID Connect Core, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest)

### 8.2. Interaction-required errors differ from wrong passwords

For non-interactive requests like `prompt=none`, the IdP may return `login_required` or `interaction_required` when user interaction is needed. These codes do not by themselves conclude the user entered a wrong secret. [OpenID Connect Core, Authentication Error Response](https://openid.net/specs/openid-connect-core-1_0.html#AuthError)

The application can transition to an appropriate interactive flow when policy and context allow. Do not loop silent redirects infinitely and do not accept an old token to make the requirement vanish.

### 8.3. Returned principal must match the acting principal

The user might pick another account at the IdP. Even if the new account authenticates successfully, that result lacks authority to change the original account's details.

The RP must check linked issuer and subject, along with state, nonce, and flow-specific conditions. Do not match solely by display email or accept any account in the same organization.

If the principal changed, cancel or re-initialize the context for the proper purpose. Do not transfer the sensitive operation to the newly selected account.

### 8.4. IdP unavailable

If a required IdP is failing, the action requiring reauthentication remains ineligible. Options may be waiting, controlled retries, or another product-supported method.

Do not use an outage as grounds to auto-enable a bypass path. An IdP error also does not automatically prove every RP session must be revoked; that decision relies on separate timeouts, risk, and scope.

## 9. Attempt limits and abuse response

### 9.1. Counting the right events

| Event | Potentially relevant counters | What to avoid |
| --- | --- | --- |
| Password or OTP rejected by verifier | Guessing budget per account/factor and source | Rate-limiting only by IP and missing distributed sources |
| Continuous challenge creation | Context creation and cost limits | Creating new contexts to reset all limits |
| Client reports passkey cancelled | Request limits and appropriate telemetry | Treating client cancellation reports as a wrong PIN |
| Verifier timeout or KMS error | Request limits, circuit breakers, and infra metrics | Incrementing wrong-secret counters as if conclusive |
| Retrying an already-processed attempt | Idempotency and request limits | Counting as multiple independent guesses |
| Repeated push or code sends | Send and cost limits per destination | Bombarding the user with prompts to force approval |

OWASP notes that throttling must account for the account and the risk of lockout mechanisms being abused for denial of service. [OWASP, Login Throttling and Account Lockout](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling)

Limits can coordinate across account, factor, operation, session, source, and cost. Each dimension addresses part of the problem; not every error needs the same response.

### 9.2. Locking one action differs from locking the entire account

After multiple failures, a product can:

- Pause attempts for the operation or method.
- Require waiting before a new attempt.
- Require another accepted method.
- Terminate risky contexts or sessions.
- Route the case to a supported recovery branch.

Locking the entire account has broader impact and needs appropriate policy and grounds. Someone knowing only a username should not easily strip a victim's access across all sessions.

On the other hand, a session showing signs of takeover must not stay active merely to avoid disruption. Choosing a response must weigh signals, confidence, and impact.

### 9.3. Limits must survive context creation

If each new challenge grants three tries yet the caller can create unlimited challenges, a three-try cap fails to protect the account.

An appropriate aggregate budget and consistent updates across verifiers are needed. Concurrent requests must not read the same stale counter and overshoot thresholds unintentionally.

Operation lifetimes also must not automatically extend while the user waits out a throttle interval. After waiting, the server still checks whether the operation is alive and the method remains permitted.

### 9.4. Switching methods requires policy checks

A "try another way" button should select from methods the product already accepts for that purpose.

Failing a passkey or TOTP multiple times does not grant permission to downgrade requirements to a newly self-declared email. CAPTCHAs, public knowledge questions, or a familiar IP also do not substitute for mandatory evidence.

If the alternative method is actually recovery, the UI and server permissions must reflect that branch transition accurately.

## 10. Retries, replay, and unknown outcomes

### 10.1. New attempts differ from resending old requests

Two situations exist:

~~~text
New attempt:
    user actively presents evidence for the next try
    uses a new request/challenge when the method requires it

Retry:
    client resends the same request because outcome is unknown
    must look up or return the outcome of the prior attempt
~~~

Idempotency keys must bind to account, operation, generation, and relevant content. Using the same key with a different proof must not be silently treated as the same successful request.

Every status read must still verify permission on the operation. Never expose state from an attempt ID alone.

### 10.2. Timeout is not definitive proof of rejection

Example:

1. Verifier accepted the OTP.
2. Server saved the result for attempt A1.
3. Response to client was lost.
4. Client displayed a connection error.

If the user resubmits the OTP as a new attempt, the code may already be consumed. Looking up A1's result or returning the stored outcome on a proper request retry is better.

If an external service may have processed it yet local state is unknown, the operation should enter a reconciliation-pending state. Without a server-accepted outcome, sensitive permission is not granted.

Do not call the verifier indefinitely with the same secret just to "be sure". Reconciliation should use request references and protocols the service actually supports.

### 10.3. Closed challenges must not resurrect

Once an attempt is terminal or an operation is superseded, a challenge must not return to an accepted state just because a late response arrives.

A new attempt requires fresh data appropriate to the method. The server retains aggregate limits and operation conditions.

With TOTP, the code does not embed the application's challenge. Binding between TOTP outcome and operation is the responsibility of the verifier and server state; never assume a numeric code signed the full action payload.

With WebAuthn, fresh challenges and context checks prevent replaying responses from another ceremony. They do not replace checking account authority and credential status.

### 10.4. Late results are not necessarily usable

Suppose a user cancels operation O1 and creates O2. A successful result for O1 shows up afterward.

The server can save historical outcomes to explain what happened, yet must never attach it to O2.

Similarly, a once-valid proof may no longer suffice if the session was revoked or policy became stricter. "Verifier once returned success" differs from "currently permitted to execute the action".

## 11. Protecting the commit point of sensitive actions

### 11.1. Enforcement gates must sit on the server

A design flaw:

~~~text
Frontend:
    if reauthentication popup succeeds, show the save button

Backend:
    accepts save requests from any still-valid session
~~~

Someone can call the save endpoint directly. Reauthentication conditions must reside in the backend for every path capable of producing the same effect.

If multiple APIs perform the same change—such as web UI, mobile app, and admin endpoints—each path must enforce conditions appropriate to its authority.

### 11.2. Rechecking after the verifier returns

While the user is authenticating:

- The session may be revoked.
- The credential may be disabled due to an incident.
- The target email or device may have changed.
- Role or membership may have been lost.
- Policy may have been updated.
- A competing operation may have completed.

Hence, verifier outcomes must be re-evaluated against authoritative context before issuing a grant or executing the action.

Do not use every session activity update as a security version; versions should reflect security-meaningful changes to avoid unnecessary authentication loops.

### 11.3. Pseudocode for consuming a grant with the change

~~~text
commitSensitiveAction(caller, operation, grant):
    BEGIN

    verify caller permission for account and target
    verify operation is not cancelled, expired, or superseded
    verify grant matches account, session/context, action, and generation
    verify verified_at and expires_at against current policy
    verify session security version and related credential state
    verify target revision and mandatory business conditions
    verify grant has not been consumed

    if any condition fails:
        do not apply sensitive change
        return state requiring retry or new context

    apply change
    consume grant and record operation result
    write audit/outbox

    COMMIT
~~~

This pseudocode applies to data within the same transactional boundary. If an action crosses external services, a durable operation and suitable consistency mechanism are needed; do not assume one database transaction spans all components.

### 11.4. Business-step failures do not alter authentication history

A user may reauthenticate validly yet the change fails due to a revision conflict or a missing resource.

The system should record separately:

~~~text
authentication_result = ACCEPTED
action_result = NOT_APPLIED_DUE_TO_CONFLICT
~~~

Do not log this event as a wrong password. If grant reuse is permitted for a retry, scope and state must still fit; do not expand permission to a new target.

If commit succeeded yet the response was lost, return the stored business result. Do not re-apply the change or force the user to guess whether the prior attempt worked.

### 11.5. Operation binding is not transaction signing

Binding a grant to an action and target helps the server prevent out-of-scope reuse. It does not itself prove the user saw and approved all details on a trustworthy screen.

For transactions requiring stronger content confirmation, products must design appropriate transaction authorization and display channels. A reauthentication failure should not be "fixed" by skipping content confirmation.

## 12. Transitioning to account recovery when no methods remain

### 12.1. Distinguishing retries from recovery

| What remains available | Branch usable | Conditions to uphold |
| --- | --- | --- |
| Typo, but method still exists | Retry within budget | Do not extend operation or auto-lower requirements |
| Another registered authenticator exists | Authenticate with a policy-compliant method | Do not assume all methods are equivalent |
| Lost MFA, supported recovery evidence exists | Separate recovery workflow | Permission and evidence bound to case, scoped |
| Only an active session remains | May continue permitted steps | Session alone does not suffice to replace all methods |
| Only a newly self-declared email or phone | Verify new channel if needed | Does not yet prove authority over old account |
| No suitable evidence remains | Wait for additions or close per policy | Never promise support can always grant access |

Recovery workflows must be pre-defined and protected from abuse. The number of failed reauthentication attempts is not a form of ownership evidence.

### 12.2. Successful recovery can grant different permissions

A recovery case might be approved to re-enroll MFA. That outcome could be:

~~~text
purpose = REENROLL_MFA
account = A
case = R1
allowed_target = method covered by decision
expires_at = deadline
~~~

This is not yet permission to change recovery email, export data, or execute the original transaction.

After the new method is active, the product may require login or reauthentication per the action's policy. Do not label every recovery outcome `reauthenticated=true` across the entire application.

### 12.3. Do not restore old methods just to bypass a failing step

If a credential was revoked due to loss or compromise, failing when trying that credential is expected system behavior.

Support staff must not re-enable the credential simply to let the user pass the reauthentication screen. Use authorized paths to provision a replacement method or handle the incident per policy.

If no acceptable evidence remains, recovery may not be possible yet. Pressure to complete an action does not itself grant extra authority to the requester.

## 13. Error UI and retained data

### 13.1. Messages clear enough to take the next step

| Situation | Illustrative message | Next step |
| --- | --- | --- |
| Evidence not verified | "Could not verify. Please check and try again." | Retry within limits or pick a supported method |
| User did not complete ceremony | "Verification was not completed. You can try again." | New ceremony while still eligible |
| Operation expired | "Verification request expired. Please start again." | Create new context |
| Temporary rate limit | "Please wait before trying again." | Wait until server-permitted time |
| Verifier failing | "Unable to verify right now. Please try again later." | Wait or use another supported branch |
| Session no longer valid | "This session needs to be re-established." | Appropriate login or recovery |
| No authentication methods left | "Use a backup method or start account recovery." | Conditional recovery workflow |

These messages illustrate intent, not a mandatory list. Clients do not need to see every internal reason code.

### 13.2. Detail level depends on authorized context

On public endpoints, messages should not reveal whether an account exists, which factors are enrolled, or whether an account is locked.

In an already-authorized context, more helpful guidance can be provided, such as selecting the right TOTP entry, checking device clock time, or using a configured key. There is no need to turn every error into a vague sentence leaving users unsure of what to do next.

OWASP notes that authentication responses and behavioral differences can leak account information. [OWASP, Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

### 13.3. Retaining draft data with clear scope

A blocked operation may contain user-entered data. Applications may retain drafts if appropriate for sensitivity and session state.

Determine:

- Whether drafts live on client or server, and for how long.
- Who remains authorized to read them after session changes.
- Which data must be purged on logout or context revocation.
- Whether the target must be rechecked before commit.

Never keep passwords, OTPs, seeds, or reauthentication tokens in drafts. A pending new email or new device must not become an official recovery method yet.

### 13.4. Avoiding unusable loops

If the user returns from an IdP still lacking requirements, the client should show an actionable outcome rather than redirecting endlessly.

A cancel button should return safely with the action unexecuted. A retry button should initiate a new attempt only when the server permits.

Once a session ends, the UI should stop submitting proofs from the old operation. Never save an old callback and apply it automatically after the user signs into a different account.

## 14. Logging, monitoring, and support

### 14.1. Internal reason codes should have stable semantics

Illustrative events:

~~~text
REAUTH_REQUIRED
REAUTH_ATTEMPT_SUBMITTED
REAUTH_PROOF_REJECTED
REAUTH_NOT_COMPLETED
REAUTH_CONTEXT_EXPIRED
REAUTH_CONTEXT_INVALIDATED
REAUTH_THROTTLED
REAUTH_DEPENDENCY_UNAVAILABLE
REAUTH_RESULT_UNKNOWN
REAUTH_VERIFIED
REAUTH_GRANT_REJECTED_AT_COMMIT
REAUTH_RECOVERY_STARTED
~~~

A client report that the user cancelled is just one input. Logs must distinguish client signals, verifier conclusions, and policy decisions.

Do not name an event "wrong PIN" if the RP only received a non-specific WebAuthn error.

### 14.2. Recording data for investigation while protecting secrets

You can log:

- Operation and attempt references.
- Account or tenant references per access permissions.
- Method type and verifier.
- Policy version, generation, and session security version.
- Reason code, timestamp, and latency.
- Authentication outcome separate from business outcome.

Do not log passwords, raw OTPs, seeds, unnecessary full assertions, session cookies, or recovery tokens.

User-facing support codes should be lookup references, not capabilities allowing verification bypass.

### 14.3. Tracking both attacks and product defects

Useful metrics can include:

| Metric | Question it can answer |
| --- | --- |
| Rejection rate by method | Is there a spike from guessing or implementation bugs? |
| Timeout rate by verifier | Are outages being miscounted as user mistakes? |
| Context expiration rate | Are there loops or processing times exceeding lifetimes? |
| Requests per operation/generation | Are replays or retries mishandled? |
| Recovery transition rate | Is a user cohort frequently losing methods? |
| Grants rejected at commit | Are there concurrent context changes or unclear bindings? |

A single error does not necessarily require alerting the user. Alerts should rely on behavior patterns and impact to avoid spam or information leaks.

### 14.4. Supporting users without their secrets

Staff can use error codes, timestamps, methods, and operation states to guide users.

Never ask for passwords, authenticator PINs, QR seeds, or OTP screenshots in tickets. There must be no "mark as reauthenticated" button based solely on the requester's word.

If an operational override branch exists, it requires its own authority, evidence, and audit trail. It must not hide behind fixing a frontend bug.

## 15. End-to-end examples

### 15.1. Wrong TOTP when changing recovery email

Minh has a valid session and wants to change his recovery email to E2. Policy requires reauthentication with a configured method.

1. The server creates operation O1 and stores E2 as pending.
2. Minh enters an unaccepted code.
3. The server records the attempt outcome and updates corresponding limits.
4. E2 does not become the recovery email yet.
5. Minh can retry or cancel according to O1's state.
6. Only with sufficient evidence and valid commit does E2 take effect.

If Minh changes E2 to E3 while waiting, proof bound to the old target must not apply automatically to the new target outside policy.

The valid session can retain ordinary permissions. That does not unlock changing the email while reauthentication remains unsatisfied.

### 15.2. Cancelling a passkey, then discovering the key is lost

Lan selects passkey reauthentication but closes the dialog. The RP receives an incomplete outcome.

The system neither concludes Lan entered a wrong PIN nor immediately revokes all sessions. The sensitive action remains blocked and Lan can choose an appropriate method.

Lan then confirms the key is truly lost and unusable. Lan enters a supported recovery branch instead of endlessly starting new ceremonies.

Recovery authority, if granted, covers only actions within the case. Lan must meet the original action's requirements before proceeding.

### 15.3. IdP outage while session nears expiration

Ha needs to reauthenticate to export data. The required IdP is currently unavailable.

- The operation is not eligible; data is not exported.
- The error is not recorded as Ha entering a wrong password.
- The system allows waiting or retrying per policy.
- The session's overall deadline is not extended as if reauthentication succeeded.
- If the session expires, its permissions end per policy.

When the IdP recovers, a callback from an expired context does not automatically resume the export request. Ha needs a current context and compliant authentication outcome.

### 15.4. Verifier succeeds, but action response is lost

Phuc reauthenticated and requested changing his phone number in operation O2. The server committed the change and the response was lost.

The client queries O2's status or retries with proper idempotency to retrieve the saved result. It does not apply the change a second time.

If only the verifier succeeded and commit had not occurred, status must distinguish this. The UI must not use a generic network error to falsely claim "wrong code" or "change was not applied".

## 16. Scenarios to verify during implementation

| Scenario | Expected outcome |
| --- | --- |
| Evidence rejected by verifier | Sensitive action has not been executed |
| Client sends reauthenticated flag or skips popup | Backend still enforces conditions |
| Password passes but MFA fails | Complete result not granted |
| TOTP code already accepted in time step | Not re-accepted as independent evidence |
| Retry of already-resolved attempt | Returns old outcome per current permissions and state |
| Same idempotency key with different proof | Conflict detected |
| New challenge created after repeated failures | Aggregate limits remain in force |
| Client reports passkey cancelled | Not recorded as wrong PIN |
| WebAuthn response has wrong challenge, origin, or account | Rejected per protocol and context |
| Missing user verification when policy requires it | Requirement not lowered to accept |
| Verifier or KMS timeout | Not treated as wrong evidence and no default permission granted |
| Response lost after OTP was accepted | Path exists to look up or reconcile outcome |
| Result arrives after operation cancelled | Does not resurrect operation |
| Session revoked while verifier processed | No grant issued for old context |
| Credential revoked before commit | Conditions rechecked per policy |
| Target modified after authentication | Old proof not automatically applied out of scope |
| Mandatory session lifetime expired | Old permissions not retained via retries |
| Token refresh succeeds without fresh user auth | Human freshness not updated |
| OIDC prompt none returns login_required | Routes to interactive branch, not treated as wrong password |
| IdP returns a different account | Result not used for original account |
| Fresh token but auth_time insufficient | Reauthentication not treated as satisfied |
| Single operation throttled | Does not lock entire account outside policy |
| User lost mandatory method | Recovery branch exists with separate evidence and scope |
| Recovery allows MFA re-enrollment only | Cannot be used to change email or export data arbitrarily |
| Action commit succeeds but response lost | Retry does not apply effect a second time |
| Reauthentication passes but action conflicts | Authentication outcome and business outcome logged separately |
| Signing into another account after closing old popup | Old callback does not transfer permission to new account |
| Inspecting logs, drafts, and tickets | No passwords, OTPs, seeds, or raw tokens |

## 17. Key takeaways

- Until reauthentication passes, actions requiring fresh evidence remain blocked on the server.
- Wrong evidence, incomplete ceremonies, expired contexts, infrastructure errors, and unknown outcomes must be distinguished.
- Failures do not extend sessions, create freshness, or turn into recovery rights.
- Terminating a session depends on timeouts, policy, and risk evidence; it is a separate decision from blocking an action.
- Limits must persist across attempts and must not become an easy way for outsiders to lock out victims.
- Retries should look up the same attempt's outcome; replays must not create an independent authentication.
- Authentication results must match principal, purpose, context, and state at grant issuance or commit time.
- When methods are lost, use a supported recovery branch with limited permissions instead of relaxing conditions to bypass errors.
