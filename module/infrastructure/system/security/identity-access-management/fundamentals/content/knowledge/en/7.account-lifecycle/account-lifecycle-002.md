# Account activation

## 1. Account activation in the IAM lifecycle

A created account record does not mean the account holder is permitted to use the system. **Account activation** is the process of transitioning an account from an unready state to a state eligible to participate in policy-authorized sign-in and access flows.

In identity and access management (IAM), this step bridges account provisioning and actual account usage. It creates a control checkpoint: before accepting an active account, the system must have sufficient evidence and approvals appropriate to the identity type, resources, and risk level.

For example, a company creates an account for an employee starting on Monday. The record exists since Friday for preparation, but the account is only transitioned to active when the HR record is valid, the start date has arrived, and mandatory security conditions are complete. Similarly, a self-registering user may need to verify their email before using certain features.

After this lesson, learners will be able to:

- Distinguish account creation, verification, activation, authentication, and authorization.
- Design activation states and conditions for different account types.
- Explain the activation token lifecycle and controls against account takeover.
- Handle concurrent activations, invitation resends, and multi-system synchronization.
- Identify audit data requirements and test scenarios.

## 2. Distinguishing operations often conflated

| Operation | Question addressed | Example |
|---|---|---|
| Account creation or provisioning | Does an account object exist in the system yet? | Creating a user record from an HR event or registration form. |
| Contact channel verification | Does the actor control the declared channel? | User proving control of a mailbox using a token. |
| Identity verification | Is there sufficient evidence tying the requester to the managed identity? | Cross-checking HR records per organizational process. |
| Approval | Has an authorized principal agreed to let the account join? | A workspace owner accepting an invitation for a collaborator. |
| Activation | Has the account met conditions to operate? | Transitioning from `PENDING_ACTIVATION` to `ACTIVE`. |
| Authentication | Has the current request proved the right to use an identity? | Signing in with a passkey or via an identity provider. |
| Authorization | Which actions may the identity perform on which resources? | Allowing view access to a project via an approved role. |

Email verification only proves a degree of mailbox control at the time of verification. It does not by itself prove legal name, employment relationship, corporate representation authority, or system administration privileges.

Activation also does not automatically grant all permissions. An active account might not yet have access to any project. When accessing a resource, the system must still check the authenticated session, account state, membership, and permissions under RBAC or ABAC.

Some products combine email verification and activation into a single transaction. This fits when policy only requires proof of email control. When additional conditions exist, such as manager approval or an employment start date, successful email verification only fulfills part of the activation requirements.

## 3. Identifying the right object being activated

The term "account" can refer to multiple objects. The design must clarify which object is being enabled.

| Object | Meaning of activation | Example conditions |
|---|---|---|
| Self-registered customer account | Allows using defined features in the service. | Contact channel verified; anti-abuse checks passed. |
| Employee account | Allows the organizational identity to enter the work environment. | Valid HR record; start date arrived; login setup ready. |
| Member in a tenant or workspace | Allows an existing identity to join a specific scope. | Invitation still valid; right tenant; authorized approver approved. |
| Privileged account | Allows using a high-impact identity. | Additional approval; appropriate authentication method enrolled; PAM policy applied. |
| Workload identity or service account | Allows an application or process to authenticate and receive permissions. | Clear owner; workload verified; credential issuance mechanism ready. |

For multi-tenant applications, separate **global identity status** from **per-tenant membership status**. A person may be active in tenant A while still pending approval in tenant B. Accepting B's invitation must not automatically alter their status or permissions in A.

Do not mechanically apply email link-clicking flows to workloads. Workload identities are typically activated through controlled deployment pipelines, platform identities, identity federation, or permission approvals. The common goal remains enabling the identity only when its origin and usage scope are established.

## 4. State model and transition conditions

A simple model may use the following states:

| State | Meaning | Typical behavior |
|---|---|---|
| `PROVISIONED` | Account has been created but has not started the full activation process. | Must not access business resources. |
| `PENDING_ACTIVATION` | Waiting for one or more activation conditions. | May perform limited onboarding actions. |
| `ACTIVE` | Activation policy satisfied. | Allowed to participate in normal sign-in and permission checks. |
| `SUSPENDED` | Account paused for operational or security reasons. | Deny access per suspension policy. |
| `DISABLED` | Account has been disabled. | Old invitations must not re-enable it. |
| `CLOSED` | Account lifecycle has ended per retention policy. | Cannot return via the initial activation flow. |

This is an illustrative model. Systems may use different names or structures, but must clearly define valid transitions and which principals may execute them.

```mermaid
stateDiagram-v2
    [*] --> PROVISIONED: Create record
    PROVISIONED --> PENDING_ACTIVATION: Initiate onboarding
    PENDING_ACTIVATION --> ACTIVE: All current conditions met
    PENDING_ACTIVATION --> DISABLED: Request canceled or onboarding expired
    ACTIVE --> SUSPENDED: Temporary suspension
    SUSPENDED --> ACTIVE: Recovery flow approved
    ACTIVE --> DISABLED: Disable
    SUSPENDED --> DISABLED: Disable
    DISABLED --> CLOSED: End lifecycle
```

An expired activation link does not necessarily expire the account. The account can remain in `PENDING_ACTIVATION` and allow requesting a new token. Conversely, if the invitation itself or the onboarding deadline has ended, issuing a new token must not automatically extend eligibility to join.

Do not use an overly long status string to represent every combination of conditions. General status can be stored alongside separate evidence fields:

```text
account.status                 = PENDING_ACTIVATION
contact_verification.status    = VERIFIED
approval.status                = APPROVED
employment.start_at            = 2026-12-01T01:00:00Z
required_authenticator.status  = ENROLLED
```

In this example, the system must still wait until the employment start time. Email verification alone is insufficient to transition to `ACTIVE`.

Activation policy can be expressed as a conceptual expression:

```text
can_activate =
    state_allows_initial_activation
    AND identity_or_membership_is_still_eligible
    AND required_evidence_is_valid
    AND required_approvals_are_valid
    AND start_time_has_arrived
    AND required_authenticator_is_ready
    AND no_blocking_security_condition
```

Only require conditions that truly belong to that account type's policy. If MFA is only mandatory before accessing sensitive resources, the account may be allowed to activate while restricting access until MFA is enrolled. If MFA is an activation condition, status must remain pending until this condition completes. Clearly document the choice to avoid treating an account as complete while mandatory protections are missing.

## 5. Designing email or invitation activation flows

A reference flow for invited users includes these steps:

1. **Receive a valid request.** The system checks whether the inviter has permission to invite into the right tenant and select authorized roles.
2. **Create a pending account or membership.** Record the request source, inviter, scope, invitation expiration, and applicable policy.
3. **Issue an activation token.** Bind the token to a specific purpose, account or invitation, contact channel to verify, and expiration.
4. **Send notification.** Explain what the user is activating, where the invitation came from, and how to handle unrecognized requests.
5. **Open confirmation page.** Display necessary context and let the user actively proceed. Simply opening the link must not activate the account.
6. **Verify token and current conditions on the server.** Check expiration, usage state, revocation, right tenant, right target, and other activation conditions.
7. **Complete remaining conditions.** This may require signing in to an existing identity, setting up an authentication method, or waiting for approval.
8. **Execute valid state transition.** Consume the one-time evidence and update state using an appropriate atomic operation.
9. **Record audit and notify outcome.** Emit events for dependent systems while granting only approved initial permissions.

If a token only verifies email while the account awaits approval, the system should record `contact_verified_at`, consume the token, and keep the account pending. When approval arrives later, the system re-evaluates stored conditions. The user does not need to keep the consumed token to finish the later step.

### Avoid activating solely by loading a URL

Email scanners, link checkers, and preview features can automatically fetch URLs before the recipient does. If a `GET` request activates the account or consumes the token, users may encounter an already-used link even though they never acted.

One design pattern is for `GET` to open an explanation page, then require an active confirmation sending a `POST` to proceed. State-changing requests need CSRF controls appropriate to the application's cookie and session model. Do not use JavaScript to auto-submit confirmation as soon as the page loads.

The confirmation page must also prevent token leakage via analytics scripts, third-party resources, URL logs, or referrers. The URL token can be exchanged for a short-lived onboarding context followed by a redirect to a clean URL; this exchange does not yet activate the account or consume the final activation evidence. If multiple onboarding contexts are created from the same token, the final transaction must still succeed only once.

## 6. Activation tokens: short-lived, purpose-bound proof

An activation token is sensitive data: in many flows, whoever holds the token can perform the step it represents. Process security depends on token generation, storage, transmission, validation, and revocation.

### 6.1. Required characteristics

| Property | How to apply |
|---|---|
| Unpredictable | Generate with a cryptographic random number generator; do not use sequential IDs, emails, or timestamps as secrets. |
| Sufficient entropy | For long random tokens, 32 random bytes can be chosen as a design starting point and encoded URL-safe. |
| Purpose-bound | Activation tokens must not be usable as password reset tokens or admin invite codes. |
| Target-bound | Bind to a specific account or invitation ID and tenant; do not rely on an email passed back by the browser. |
| Time-limited | Check expiration server-side based on a consistent clock. |
| Single-use | Mark consumed via an atomic update to prevent replay. |
| Revocable | Cancel when an invitation is withdrawn, target email changes, account is disabled, or an incident is detected. |
| No operational exposure | Do not write raw tokens to logs, analytics events, or customer support tools. |

Example conceptual storage schema:

```text
activation_challenge
  challenge_id
  account_id
  membership_id          # Used only if activating a membership
  tenant_id
  purpose                # E.g.: VERIFY_CONTACT or ACCEPT_INVITATION
  token_digest
  target_contact_version
  issued_at
  expires_at
  consumed_at
  revoked_at
  policy_version
```

For long tokens randomly generated by a cryptographic source, a hash digest can be stored for comparison instead of storing the raw token. This differs from human-chosen passwords: passwords require a password-hashing mechanism with appropriate cost to resist offline guessing. Do not apply reasoning for long random tokens to short numeric codes.

If short codes are used for manual entry, add attempt rate limits, suitable expiration, and controlled re-issuance. Short codes have a much smaller guessing space than long random tokens.

### 6.2. Expiration and resending

Token lifetime depends on risk level, notification delivery latency, and onboarding experience. A figure like 30 minutes is only meaningful when justified in a specific context; there is no single universal lifetime for every system.

When a user requests a resend, clearly decide:

- Whether to revoke previous unused tokens. A policy allowing only the latest token to remain valid is usually easier to reason about and reduces active secrets.
- How often resends are permitted and which limits apply by account, recipient address, request source, or risk signals.
- When the pending account or invitation itself expires and requires new approval.
- How email delivery failures are retried without erroneously changing account state.

Changing an email while pending must invalidate evidence meant for the old address. Binding the token to a contact-information version prevents an old token from mistakenly verifying a new address.

### 6.3. Signed tokens vs. opaque tokens

An opaque token is a random value looked up or matched against server-side state. A signed token can carry fields such as subject, audience, and expiration time. A signature detects content tampering; it does not by itself guarantee single-use, revoke the token, or encrypt internal data.

If signed tokens are used, appropriate replay and revocation controls are still required. Each processing attempt must check current account or invitation state. Do not activate a suspended account simply because the token signature is still valid.

## 7. Ensuring consistency under concurrent requests

A design that checks and updates separately can suffer race conditions:

```text
Request A reads token: unused
Request B reads token: unused
Request A activates and grants permissions
Request B activates and grants permissions again
```

The issue is not limited to final account state. The system could create two memberships, emit two events, or trigger two privilege-granting workflows.

### 7.1. Single-system transactions

The pseudocode below illustrates the case where the final confirmation step already satisfies all conditions and account state and tokens reside in the same transactional data store:

```text
confirmActivation(rawToken, requestContext):
    digest = hashHighEntropyToken(rawToken)

    begin transaction
        challenge = findChallengeForUpdate(digest)
        require challenge exists
        require challenge.purpose == EXPECTED_PURPOSE
        require challenge.revoked_at is null
        require challenge.consumed_at is null
        require database_now() < challenge.expires_at

        account = findAccountForUpdate(challenge.account_id)
        require account.status == PENDING_ACTIVATION
        require tenantAndSubjectMatch(challenge, requestContext)
        require contactVersionStillMatches(challenge, account)
        require allActivationConditionsHoldNow(account, challenge)

        markChallengeConsumed(challenge)
        setAccountActive(account)
        insertAuditRecordWithoutSecrets(account, challenge)
        insertOutboxEventWithUniqueId(account, "AccountActivated")
    commit transaction

    return activationCompleted
```

The `require` statements are server-side checks. Locking functions and transactions are conceptual; concrete implementation depends on the data store. Row locks or conditional updates checking affected row counts can be used, provided only one request wins the transition.

An activation transaction concurrent with a disable request must also be serialized or have conflicts detected. If the disable command has taken effect, activation must fail. If activation finishes first, the subsequent disable command must still move the account to the blocked state. An older record must never overwrite a newer decision.

Where email verification and approval are two separate steps, the verification transaction only consumes the token and stores verification proof. Afterward, the condition evaluator decides whether to transition to `ACTIVE`.

### 7.2. Idempotency and retry experience

Idempotency means repeating a valid request causes no unintended side effects. This does not mean an already-consumed token is allowed to be reused to perform a new operation.

After successful activation, a user might click again because the network dropped before displaying the result. The system should avoid granting permissions or sending notifications again. If sufficiently trusted context exists, it can show "Account already activated, please sign in." Without that context, return a generic message that the link can no longer be used and provide a safe way to continue.

Do not use a token-checking endpoint to publicly expose detailed status for arbitrary accounts.

### 7.3. Multi-system synchronization

When central IAM, target applications, and the email system operate independently, a single local transaction cannot span the entire flow. The following approach can be applied:

- Commit account state and the outbox event in the same local transaction.
- Dispatch events via a retry-capable worker.
- Have consumers track processed `event_id` values and apply changes according to appropriate versions.
- Track pending or failed target systems; run reconciliation to detect drift.
- Do not grant permissions on target systems without required approval evidence.

Marking `ACTIVE` in IAM does not mean every application is ready immediately. The UI should distinguish an activated account from resources still being provisioned. For sensitive resources, allow access only when both target status and provisioning conditions meet requirements.

## 8. Passwords, MFA, sessions, and SSO during activation

### 8.1. Setting up authentication methods

Do not send long-lived passwords in invitation emails. The flow may allow setting a password via a scoped onboarding context, registering a passkey, or using SSO per organizational policy.

If a token only permits email verification, do not implicitly turn it into permission to change authentication methods on an existing account. For existing accounts, sensitive changes require proving account ownership through an appropriate flow.

During MFA enrollment, pay attention to which factor the account is bound to and who is permitted to enroll the first factor. If an attacker holds someone else's invitation, letting them enroll MFA does not make the invitation more trustworthy. The system must still properly resolve identity binding and eligibility checks.

### 8.2. Onboarding sessions and access sessions

A session used to finish onboarding should have a short lifetime and narrow scope: viewing the invitation, confirming contact channels, or enrolling mandatory factors. It should not be accepted by business APIs as a full access session.

Upon completing onboarding, a clear option is requiring the user to sign in with the newly established method. If the product chooses auto-login, it must determine the assurance level provided by the activation proof, rotate the session identifier appropriately, and grant only corresponding scope. An email verification token does not inherently satisfy an application's MFA requirement.

When an account is suspended or disabled, blocking existing sessions must be handled by status-checking and session-revocation policies. Activation mechanisms do not replace session management.

### 8.3. Activation when using SSO, OAuth, and OIDC

SSO can help users complete authentication through an identity provider (IdP), but the application must still decide whether the local account or membership is allowed to operate. Successful IdP authentication does not automatically grant eligibility to join every tenant.

With OIDC, the application must validate the ID token according to the configured flow, map the identity using a stable identifier pair within the issuer context such as `iss` and `sub`, and then apply local onboarding policy. Do not treat a received email string as sufficient to link accounts or accept invitations. Email claims should only be trusted within the bounds of the IdP and organization-approved federation settings.

OAuth serves access delegation; an access token is not inherently suitable authentication evidence to activate an account. When using federated identity, clarify what constitutes authentication proof, what constitutes delegated permissions, and what constitutes application activation conditions.

In a just-in-time (first-login) account creation model, records may be created when the user returns from the IdP, but trusted identity source, allowed tenant, and initial permissions must still be checked. Do not automatically merge an existing account with a new identity just because they claim the same email.

## 9. Principle of least privilege and privilege governance

Activation should only unlock necessary initial usage. Higher privileges must follow corresponding workflows and evidence.

For example, a new employee may receive a basic role to view internal announcements. Access to a project's source repository requires approved project membership. Production admin access may require a separate PAM workflow with time limits, approvals, and appropriate authentication assurance.

In RBAC, verify the initial role and who is authorized to assign it. Do not let someone who only has permission to invite members arbitrarily choose an admin role. In ABAC, check the source and freshness of attributes such as department, contract type, or employment status; do not use attributes editable by self-registering users to make privilege decisions.

For suspended accounts, an old activation invitation must not become a recovery path. Account reactivation is a separate decision that may require resolving the suspension reason and obtaining new approval.

For workloads, initial permissions must be scoped to task, environment, and resources. Avoid activating by issuing a shared secret with broad permissions and leaving privilege narrowing to an unowned later step.

## 10. Practical scenario: collaborator invited to a workspace

The "Payments" workspace invites a QA collaborator into the `TEST_VIEWER` role. This person already has an account in another workspace.

Desired flow:

1. The inviter must have permission to add members to the "Payments" workspace and be allowed to assign `TEST_VIEWER`.
2. The system creates a `PENDING_ACTIVATION` membership tied to the workspace, invitation, and target recipient address.
3. The link opens the confirmation page for the right workspace and requires the recipient to sign in to an identity eligible to accept the invitation.
4. The server checks whether the current user meets invitation binding rules. If signed in as a different account, the system lets them switch accounts; it does not auto-merge accounts by email.
5. While the invitation remains valid and approval conditions hold, the system activates the membership and grants the approved role in a consistent flow.
6. The global account and membership in the old workspace retain independent states. Permissions in the "Payments" workspace are evaluated against the new membership.

Suppose the inviter withdraws the invitation before step 5. Even if the token has not expired, the acceptance operation must be rejected because eligibility to join is no longer valid.

Suppose the inviter changes the role from `TEST_VIEWER` to a sensitive role while the recipient has the confirmation page open. Policy must define whether re-approval or a new invitation is required. On confirmation, the server must use current data and verify the accepted version; never accept the role from a hidden UI field.

If email delivery is delayed and the recipient holds two links from requesting a resend, only links valid under policy are accepted. The UI should guide users to use the latest message and allow resends via a rate-limited process.

## 11. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Transitioning to `ACTIVE` right after recording registration | Unqualified users can use the system. | Separate record creation from the activation decision. |
| Equating verified email with vetted identity | Granting permissions based on insufficient evidence. | Explicitly specify what each piece of evidence proves. |
| Trusting `account_id`, `tenant_id`, or role from request without validation | Activating the wrong object or privilege escalation. | Bind token to server-side data and verify scope. |
| Allowing activation tokens to reopen disabled accounts | Bypasses newer administrative decisions. | Permit only defined initial activation transitions. |
| Leaving old tokens valid after email change or invitation withdrawal | Holders of stale evidence can still finish the flow. | Revoke or invalidate based on object version. |
| Checking only token validity and ignoring current state | Accepting no-longer-appropriate evidence. | Re-evaluate conditions at confirmation time. |
| Sending permission-granting events before committing state | Target systems may receive an uncommitted decision. | Use a consistent mechanism like transactional outbox. |
| Putting tokens into support logs or analytics scripts | Secrets leak beyond intended boundaries. | Mask or strip tokens before logging. |
| Returning "this email is already registered" to every public request | Aids account enumeration. | Use appropriate public responses; keep details in authenticated channels. |
| Treating activation as granting default admin rights | New accounts have excessive privileges. | Grant only approved baseline rights; separate privilege assignment. |

Generic responses are insufficient if processing paths, response times, or resend limits still clearly reveal account existence. Flow behavior must be considered while ensuring legitimate users still have a clear path to continue.

## 12. Auditing and operational observability

Events that may need to be logged include:

- `ActivationRequested`: activation request or invitation created.
- `ActivationChallengeIssued`: token issued, storing only a reference ID.
- `ContactVerified`: contact-channel verification evidence accepted.
- `ActivationAttemptRejected`: rejected due to expiration, prior use, revocation, or unmet conditions.
- `AccountActivated` or `MembershipActivated`: object transitioned to active.
- `ActivationCanceled`: flow canceled by an authorized principal or policy.

Each record should include timestamp, event ID, target object, tenant, acting principal, request source, before and after state, outcome code, policy version, and correlation ID. Network or device data should only be collected according to operational needs and the system's data policy.

Never log passwords, raw tokens, MFA backup codes, or recovery secrets. Restrict log read access and define data retention periods. User-facing error messages can be brief, while internal logs store reason codes sufficient for investigation.

Useful operational metrics include:

| Metric | Operational question |
|---|---|
| Activation completion rate by request cohort | Are users getting stuck in onboarding? |
| Time from request creation to active | Is delay caused by email delivery, approvals, or target provisioning? |
| Number of pending accounts past policy deadline | Do invitations need revocation or pending records cleanup? |
| Resend rate and notification delivery failures | Are there issues in the delivery channel or user guidance? |
| Count of invalid, expired, or reused token attempts | Are there user mistakes, link scanners, or abuse behavior? |
| Latency from activation to readiness on target systems | Is permission sync stuck? |

A single token reuse may just be a double-click. Correlate signals before concluding an attack. At the same time, increasing activation success rates must never become a reason to skip defined control conditions.

## 13. Scenarios to test during implementation

The following list supports designing and testing a real-world implementation:

| Scenario | Expected outcome |
|---|---|
| Valid token and all conditions satisfied | Correct object transitions to active; only one corresponding business side effect occurs. |
| Valid token but awaiting approval | Only relevant evidence is saved; account still cannot access business features. |
| Expired, tampered, or nonexistent token | No state change; appropriate response returned. |
| Two concurrent requests using the same token | Only one request consumes the token and performs the state transition. |
| Retry after success when response was lost | No duplicate permissions granted or side effects emitted. |
| Using tenant A's token for membership in B | Rejected. |
| Changing recipient address after token issuance | Old address's token cannot verify the new address. |
| Withdrawing invitation after token issuance | Withdrawn invitation cannot be accepted. |
| Account disabled prior to confirmation | Old token cannot re-enable the account. |
| Disable command racing with activation transaction | Conflict is handled; disable decision is not lost. |
| Email scanner auto-opening link | Does not consume final evidence or activate account. |
| Email delivery failure or target app sync failure | Retryable and reconcilable; status accurately reflects completed parts. |
| Onboarding session calling business APIs | Rejected due to lacking appropriate session and permissions. |
| SSO succeeds but membership unapproved | Cannot access tenant solely based on IdP authentication. |
| Repeated resend requests or short-code guessing | Rate-limited and attempt-limited per policy. |

## 14. Self-check questions

1. Should a person who has verified their email but has not yet been approved by the workspace owner access workspace data? Which condition is missing?
2. Why are an unexpired token and valid signature still insufficient to activate an account?
3. When the target email changes, how must the system handle previously issued tokens and prior verification evidence?
4. How do you distinguish a user clicking a link twice from allowing a token to trigger side effects a second time?
5. Why does a successful SSO sign-in not mean local membership is active?
6. For an employee before their start date, is completing MFA enough to transition to `ACTIVE`?
7. When an account is active in IAM but a target application has not finished provisioning, what should the UI and access checks reflect?

When designing the flow, make sure server-side data answers three questions: **which object is activated, which conditions allow activation right now, and what minimum permissions are unlocked afterward**. These answers turn activation into a controllable and auditable IAM decision throughout the account lifecycle.
