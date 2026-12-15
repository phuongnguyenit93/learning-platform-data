# Reauthentication trigger

## Objectives and scope

A **reauthentication trigger** is a condition that causes a service to require the user to authenticate again before continuing a session or performing an action. A trigger determines **when account control must be re-verified**, while also specifying what evidence is missing, which action must wait, and within what scope the authentication result may be used.

In the **Reauthentication** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson places triggers into flows where a user loses a password, MFA, passkey, or authentication device. The goal is to combine risk evaluation, single-use tokens, identity verification, abuse prevention, and session control to reduce the risk of account takeover.

After this lesson, learners should be able to:

- Distinguish reauthentication, step-up authentication, fresh login, and account recovery.
- Select triggers based on action, time, security events, and risk context.
- Design server-side enforcement gates so sensitive actions are not executed before sufficient evidence is provided.
- Bind reauthentication results to the right account, session, purpose, and security state.
- Handle lost factors, IdP errors, or repeated requests without creating control bypass paths.

The profiles, state names, time intervals, and limits in this lesson are illustrative policies of a hypothetical service. They are not default configurations for every product or proof that a system fully meets an authentication standard.

## 1. What problem does reauthentication solve?

### 1.1. A valid session is not sufficient for every action

A session allows a user to maintain interaction without entering credentials on every request. However, a session cookie can be stolen, a browser can be used by someone else, or the initial authentication evidence may be too old for the requested action.

For example, reading a course list and changing a recovery email have different impacts. A session accepted for a read operation is not necessarily sufficient to change the channel that will later be used for account recovery.

OWASP recommends reauthentication for sensitive features and after risk events such as account recovery, password reset, or suspicious behavior. [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

A trigger is not merely opening an extra dialog. A trigger must change the backend decision: the associated action is not executed until both the authentication requirement and authorization conditions are satisfied.

### 1.2. Distinguishing four handling paths

| Handling path | Objective | Example |
| --- | --- | --- |
| Reauthentication | Re-confirm evidence according to freshness and context requirements | Requiring passkey reuse before changing email |
| Step-up authentication | Achieve a stronger authentication level or property than existing evidence | A session using a weaker method must switch to a phishing-resistant method |
| Fresh login | Establish an authentication context when the session is no longer valid or no session exists | The session was revoked, so the user must sign in again |
| Account recovery | Regain access when the required authentication can no longer be completed | Losing both the password and the MFA device |

Reauthentication and step-up authentication can occur together. The user may need both fresher evidence and a different type of method. Conversely, reauthentication does not always require adding a new factor: the method and evidence combination must follow the action's policy.

An account without a password that uses a valid passkey should not be forced to "enter current password" just because the system hard-codes every trigger into a password form.

### 1.3. Reauthentication does not replace authorization or lift a hold

A person may reauthenticate successfully yet lack permission to delete data, have a disabled account, or attempt an operation subject to a security hold. In that case, the authentication result does not make the action permitted.

Similarly, a revoked session must not be restored merely by setting a `reauthenticated=true` flag. It must go through the appropriate authentication path and issue a new context.

## 2. Grouping triggers by origin

### 2.1. Sensitive-action triggers

This group can be declared directly in application policy.

| Action | Why consider a trigger? | Additional conditions beyond authentication |
| --- | --- | --- |
| Change password while signed in | Can alter account access | New credential meets policy and follows the proper change flow |
| Add or replace MFA/passkey | Can grant a long-term sign-in path to someone else | Enrollment controls and credential state |
| Remove the last factor | Can strip the account of required protection | Whether policy allows removal or requires replacement first |
| Change recovery email/phone number | Can transfer future recovery rights | Verification of the new channel and protection conditions for the old channel |
| Generate or replace recovery codes | Issues secrets usable to recover the account | Revoking the old set per policy and protecting display |
| Create an API key or grant application permissions | Can open long-term access outside the current session | Scope, lifetime, and grantor permissions |
| Export sensitive data or delete account | High impact, hard to reverse | Resource permissions, intent confirmation, and business conditions |
| Elevate privileges or use admin functions | Expands blast radius | Current role and permitted administrative authentication path |

Not every action uses the same freshness window or the same method. A policy for changing email is not automatically sufficient for adding an administrator or creating a broad-privilege API key.

Triggers must sit on every endpoint that performs the same action: web UI, mobile app, internal APIs, and equivalent paths. Checking only on the settings page leaves direct API calls unprotected.

### 2.2. Time-based triggers

Three clocks must be distinguished:

| Clock | What does it measure? | What must not be used as a substitute |
| --- | --- | --- |
| Overall session age | Time since the authentication/reauthentication that established the session | Time the latest access token was issued |
| Inactivity time | Interval without activity counted as valid by the system | A client-declared timestamp |
| Action evidence age | Time since an authentication event suitable for the specific action | Time a button was clicked or page was opened |

NIST distinguishes overall timeout and inactivity timeout. Activity updates the inactivity limit; only successful reauthentication resets the corresponding limits as required. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/)

Illustrative application policy: changing a recovery channel requires a suitable authentication event within the last 5 minutes. A session still eligible to read content after 20 minutes without sensitive activity may have to reauthenticate to change the channel.

Do not indefinitely extend authentication age via heartbeats, refresh tokens, or background requests. These operations do not themselves create evidence that the user just controlled an authenticator.

### 2.3. Security-event triggers

An event can render a previous authentication result no longer suitable:

- Completing a password reset or account recovery.
- Changing credentials, recovery contacts, or recovery channels.
- Revoking a session/refresh family associated with a lost device.
- Changing a role or the resource's authentication policy.
- Detecting a compromised credential or activity requiring investigation.

Not every event leads to the same response. If a session was revoked or an account is on hold, the system may have to deny or require a fresh login rather than merely asking to re-enter a factor in the old session.

An unverified public password reset request is not enough to force all active sessions to reauthenticate. Doing so would allow anyone who knows an email address to cause continuous disruption.

### 2.4. Context and risk-signal triggers

Signals such as a new device, network change, unusual action velocity, or history of denied pushes can raise authentication requirements.

However, signal quality varies:

- IP addresses and inferred locations can change due to mobile networks, VPNs, or roaming.
- User-Agent, hostname, and browser fingerprints are not cryptographic proof of a device.
- A "trusted" cookie can be copied along with the session.
- Proving control of a device key carries different value from a client-sent device ID string.

Therefore, policy should use signals according to their reliability, context, and appropriate combination. Do not conclude takeover with certainty from a single new IP, nor skip a mandatory trigger just because the IP is familiar.

For signals indicating severe compromise, the response may be revocation, hold, or incident escalation. Requesting another OTP on the same suspected-compromised device may not solve the problem.

## 3. Triggers in the account recovery lifecycle

### 3.1. Before changing recovery methods

When the user can still authenticate, triggers are needed before operations that alter recovery paths: adding a channel, replacing a recovery contact, viewing/generating recovery codes, or changing MFA.

For example, an open session cookie on a public computer should not be enough to generate a new set of recovery codes. If it were, someone with temporary browser access could seize long-term recovery control.

Policy must select commensurate evidence. Requiring verification of only the new email proves control of the destination channel, not that the requester has authority to change the account's channel.

### 3.2. When the user has lost a factor

If a trigger requires an authenticator the user can no longer use, provide a policy-permitted recovery path. Do not drop the trigger or substitute easily found personal questions just to keep the flow moving.

Also do not create a loop:

~~~text
Want to recover MFA -> must use the lost MFA
Cannot use MFA -> return to that exact step
~~~

Recovery has its own evidence criteria. A `RECOVERY_ONLY` session has only the permissions granted for that workflow; it is not a fully reauthenticated session for arbitrary business actions.

### 3.3. After completing recovery

A trigger may require a fresh login/authentication before continuing, or require higher freshness for sensitive actions in the post-recovery period.

In all cases, current account state must be checked. If a restriction window on changing recovery channels is still active, the fact that the user just used a new passkey does not automatically lift that restriction.

A pitfall to avoid is using a credential newly issued during recovery to retroactively prove that the initial recovery authorization step was valid. It only proves ability to use the new credential; authority to bind the credential must have prior grounds.

### 3.4. Do not auto-elevate trust from a single timestamp

A single `lastReauthAt` field easily causes errors if every type of authentication updates it.

For example:

~~~text
09:00  User completes password and MFA.
10:30  Client refreshes access token.
10:31  User wants to change recovery email.
~~~

If the action requires suitable evidence within 5 minutes, the 10:30 timestamp does not make the 09:00 MFA event fresh. Re-evaluation must be based on the actual method, time, and state of the authentication event.

Similarly, a fresh password entry must not make the timestamp of old phishing-resistant evidence current.

## 4. Trigger decision outcomes

### 4.1. Do not return only a boolean

| Illustrative outcome | Meaning | Pending action |
| --- | --- | --- |
| `ALLOW_WITH_EXISTING_AUTH` | Existing evidence still satisfies policy | May proceed after remaining permission checks |
| `REQUIRE_REAUTH` | Fresher or more suitable evidence is needed within the same requirement level | Action not yet executed |
| `REQUIRE_STEP_UP` | An authentication property/level not present in existing evidence is needed | Action not yet executed |
| `REQUIRE_LOGIN` | No valid session remains to continue under the old context | Establish an appropriate login context |
| `RECOVERY_REQUIRED` | Required method cannot be completed; must consider recovery path | Do not let the action pass automatically |
| `DENY_OR_HOLD` | Permissions, security state, or account restrictions disallow it | Reauthentication alone does not resolve this |
| `RETRY_OR_REVIEW` | Mandatory facts are missing or verification component is unavailable | Do not grant permission for sensitive action |

`RECOVERY_REQUIRED` must not be inferred solely because a credential does not appear in a browser picker. Other valid methods may exist. Client information helps choose support paths; the server must still verify all evidence.

### 4.2. Contents of a decision

A decision should contain or reference:

- Relevant account, tenant, session, and client context.
- Action, target resource, and payload version to be executed.
- Trigger reason: stale evidence, unmet profile, security event, or risk.
- Required authentication profile, maximum evidence age, and permitted methods.
- Security epoch/credential version along with policy version.
- Challenge lifetime, result reuse scope, and failure handling.

Detailed reason codes serve auditing and operations. User-facing messages should suffice to understand the next step without enumerating all internal risk thresholds.

## 5. Trigger policy design

### 5.1. Authentication profiles need definitions

A profile can describe required attributes: accepted methods, user verification, phishing resistance, assurance level, and freshness requirements. A profile name like `FRESH_MFA` is only an internal label; it does not itself prove the transaction met the requirements.

Do not sort `acr` values lexicographically and pick the "largest" value. The meaning and relationships among profiles must be defined in the contract with the verifier/IdP.

A profile must be able to specify valid alternatives. For instance, different authenticators may satisfy the same requirement. Do not force the user to perform every method in a list simultaneously if policy actually allows choosing one of the combinations.

### 5.2. Illustrative configuration sample

~~~yaml
policyId: account-sensitive-actions
version: 4

actions:
  changeRecoveryChannel:
    requiredProfile: APPROVED_MFA
    maxAuthenticationAgeSeconds: 300
    bindToAction: true
    singleUseActionGrant: true

  regenerateRecoveryCodes:
    requiredProfile: APPROVED_MFA
    maxAuthenticationAgeSeconds: 300
    bindToAction: true
    singleUseActionGrant: true

  grantAdministrativeAccess:
    requiredProfile: PHISHING_RESISTANT
    maxAuthenticationAgeSeconds: 120
    bindToAction: true
    singleUseActionGrant: true

challenge:
  ttlSeconds: 180
  reuseEquivalentPendingChallenge: true
  allowSilentFallbackToWeakerMethod: false

postRecovery:
  enforceAccountRestrictionsBeforeChallenge: true
  acceptRefreshAsAuthentication: false
~~~

In the example, an action grant is the authority to execute an action after reauthentication meets requirements, distinct from the challenge used in the ceremony. A 180-second challenge does not mean the user may perform arbitrary actions for 180 seconds.

The `APPROVED_MFA` and `PHISHING_RESISTANT` profiles must be implemented by a verifier and policy with concrete criteria. The client must not pick a weaker profile or modify `maxAuthenticationAgeSeconds`.

### 5.3. Combining multiple triggers

If a request is simultaneously subject to action, time, and context triggers, a composite requirement must be produced. Typically, all mandatory constraints must be met together; a stricter age limit is not overridden by a looser one.

For example, an action allows evidence no older than 5 minutes, but a recent event forces reauthentication after that event. An authentication event from 2 minutes ago is still insufficient if it occurred before the required checkpoint.

If two policies produce requirements that cannot be simultaneously satisfied, return a result requiring policy handling or appropriate support. Do not silently drop a condition to find an executable method.

## 6. Server-side execution flow

### 6.1. Blocking the action before issuing a challenge

~~~mermaid
flowchart TD
    A[Request to perform action] --> B[Load account, session, permissions, and policy]
    B --> C{Hold or action disallowed?}
    C -->|Yes| D[Deny or escalate to security handling]
    C -->|No| E{Valid session?}
    E -->|No| F[Require appropriate login]
    E -->|Yes| G[Evaluate trigger and existing evidence]
    G --> H{Fully satisfied?}
    H -->|Yes| I[Recheck state then execute action]
    H -->|Not yet| J{Permitted auth route exists?}
    J -->|No| K[Recovery or support per policy]
    J -->|Yes| L[Issue challenge bound to account and action]
    L --> M[Verify ceremony result]
    M --> N{Correct subject and meets requirements?}
    N -->|No| O[Keep action unexecuted]
    N -->|Yes| P[Issue narrow action grant]
    P --> Q[Final check of permissions, state, and action data]
    Q --> R[Consume grant and commit action]
~~~

The browser may display a pending state, but the backend is where the action is held unexecuted. Do not update the email first and open a "reconfirm" dialog afterward.

Side-effect-free requests, such as reading the status of an already authorized challenge, can have their own policy. Do not let every background request automatically send a push or open another ceremony.

### 6.2. Trigger evaluation pseudocode

The Java snippet below illustrates a decision gate, not a complete authentication library.

~~~java
TriggerDecision evaluateTrigger(TrustedRequestContext context) {
    Account account = accountFacts.current(context.accountId());
    Action action = actions.resolveAndNormalize(context);
    Session session = sessionFacts.verifiedSession(context);
    Instant now = clock.instant();

    if (!requiredFactsAvailable(account, action)) {
        return TriggerDecision.retryOrReview("REQUIRED_STATE_UNAVAILABLE");
    }
    if (account.hasSecurityHold()
            || !authorization.mayRequest(account, context, action)) {
        return TriggerDecision.denyOrHold("ACTION_NOT_ALLOWED");
    }
    if (!session.isValidAt(now)
            || session.securityEpoch() != account.securityEpoch()) {
        return TriggerDecision.requireLogin("SESSION_NOT_CURRENT");
    }

    Policy policy = policies.current(account, action);
    if (policy.blockedByAccountRestrictions(account, action)) {
        return TriggerDecision.denyOrHold("ACCOUNT_RESTRICTION");
    }

    RiskSnapshot risk = riskFacts.validatedFor(account, session, action, now);
    if (!risk.satisfiesAvailabilityRequirements(policy)) {
        return TriggerDecision.retryOrReview("RISK_STATE_UNAVAILABLE");
    }
    if (risk.requiresSecurityReview()) {
        return TriggerDecision.denyOrHold("SECURITY_REVIEW_REQUIRED");
    }

    AuthRequirement required = policy.combineRequirements(
        action, account.securityEvents(), risk
    );
    AuthEvidence existing = authenticationFacts.forSession(session);

    if (existing.satisfies(required, account, action, now)) {
        return TriggerDecision.allowWithExistingAuth(required);
    }
    if (!authenticators.hasPermittedRoute(account, required)) {
        return TriggerDecision.recoveryRequired("NO_PERMITTED_AUTH_ROUTE");
    }
    return required.needsStrongerEvidenceThan(existing)
        ? TriggerDecision.requireStepUp(required)
        : TriggerDecision.requireReauth(required);
}
~~~

`TrustedRequestContext` and facts must be verified server-side. Proxied IP addresses must be handled per trusted proxy configuration; role, tenant, epoch, and MFA results are not taken from an arbitrary body.

`existing.satisfies(...)` must check evidence type, freshness, event checkpoints, account/session binding, and relevant versions. It does not just check `verifiedAt > now - maxAge`.

`hasPermittedRoute` states that a policy-accepted route exists; it does not assert with certainty that the user currently holds the authenticator. If the user reports a lost method, an appropriate recovery path is needed; do not alter policy to treat a weaker factor as sufficient.

Missing one risk source does not always require locking the entire account. Policy may allow less sensitive actions to proceed while keeping the action needing those facts in a disallowed state.

### 6.3. A challenge must belong to the right ceremony

When creating a challenge, the server must lock it to:

- The account and tenant being checked.
- A valid session or client context.
- Reauthentication purpose and required profile.
- Target action/resource if policy uses action-level binding.
- Security epoch, credential version, or relevant state checkpoints.
- Random challenge, expiration, attempt count, and consumption state.

Do not accept a client-chosen challenge, an old assertion, or a `success=true` flag as a ceremony result. Use an appropriate authentication library to verify protocol properties.

For passkey reauthentication on a sensitive action, keep the target account fixed and accept only credentials belonging to that account. If the user wants to switch accounts, start the appropriate flow instead of using B's result to unlock A's action. [passkeys.dev — Reauthentication](https://passkeys.dev/docs/use-cases/reauth/)

Do not lower user verification, MFA, or phishing-resistance requirements just because a ceremony was cancelled or timed out. Transport failures and policy non-compliance are outcomes that must be handled separately.

## 7. How far does a reauthentication result grant permission?

### 7.1. Two models for using results

| Model | Usage | What to control |
| --- | --- | --- |
| Profile-based authentication window | Use a fresh event for a group of actions within a time limit | Action group, profile, event checkpoint, and account restrictions |
| Single-use action grant | Grant permission for a specific action/resource | Payload binding, lifetime, replay, and atomicity |

A shared window reduces repeated prompts for equivalent actions. An action grant is suitable when tight binding to a specific change is needed, such as replacing a prepared recovery address.

Do not use a session-wide flag like `reauthenticated=true` without profile, timing, and scope. When all APIs trust such a flag, a weak ceremony can accidentally unlock all sensitive operations.

### 7.2. Binding to action payload

Suppose a user is reauthenticating to change their recovery email from the old address to `new@example.test`. If the client modifies the destination to another address after the ceremony succeeds, the old action grant must not cover that change.

An action grant can be bound to the digest of server-canonicalized action content, including action type, account, tenant, target resource, affected fields, and object version.

A digest is only part of binding control. Content must be server-determined and consistently canonicalized; do not trust a client-computed `actionHash` or treat a hash as a user signature. With standard passkey/WebAuthn, a valid assertion also does not itself guarantee the user was shown and confirmed the full transaction details.

If the content changes, revoke the grant or re-evaluate per policy. Do not let a client use a valid grant to pick any new operation sharing the label "security settings".

### 7.3. Rechecking before commit

Between trigger creation and action execution, role, epoch, credential, or hold status may change. Therefore, a final recheck is required.

In a single-database model, a transaction can be used to:

1. Lock or check the appropriate account/action/grant version.
2. Verify the grant is still valid, matching the subject, session context, and action content.
3. Check current permissions and fresh security conditions.
4. Consume the grant and apply the change together.
5. Write necessary audit/outbox records.

If the action and grant live across multiple services, an orchestration protocol or corresponding idempotency/version-comparison mechanism is needed. Do not assume a gateway check seconds earlier protects every downstream commit.

An action retry must not create multiple API keys or apply a change twice unexpectedly. An idempotency key should be bound to the principal and action content, yet knowing that key alone does not grant permission to receive secrets or re-execute the operation.

### 7.4. Session management after reauthentication

If the result changes the session's privilege level or authentication context, use an appropriate framework mechanism to rotate the session ID/token and invalidate the old context per policy. Do not migrate unverified permission flags into the new session.

Token rotation does not automatically lift a security hold, reset recovery history, or grant the old refresh family the new trust level. The new context must accurately describe the actual authentication event.

## 8. Triggers when using SSO and OAuth

### 8.1. A fresh token does not guarantee a fresh authentication event

An RP may ask the user to "sign in again", yet the IdP retains an SSO session and returns a token without requiring fresh authentication interaction. Thus, token receipt time or a fresh `iat` does not prove a freshness trigger was satisfied.

In OpenID Connect, `max_age` sets a time limit since authentication, and when this parameter is used, the ID Token must contain `auth_time`. `prompt=login` asks the IdP to reauthenticate, but the RP must still verify the response and required conditions rather than trusting that sending the parameter sufficed. [OpenID Connect Core 1.0 — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest)

The RP must interpret profiles/`acr` per its contract with the IdP and verify the value actually satisfied. Do not treat requesting a stronger profile as proof that the IdP enforced that exact profile.

If the result is insufficiently fresh or fails the profile, do not unlock the action. Return a clear state so the user can choose a permitted method or escalate to support; avoid infinite redirect loops.

### 8.2. Resource servers can signal step-up

For systems implementing RFC 9470, an API can use the `insufficient_user_authentication` error in a Bearer challenge to indicate that evidence attached to the access token is insufficient. The `max_age` parameter expresses freshness, while `acr_values` expresses the required authentication context. [RFC 9470 — Authentication Requirements Challenge](https://www.rfc-editor.org/rfc/rfc9470.html#section-3)

Illustrative example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  max_age="300",
  acr_values="urn:example:auth:phishing-resistant"
Cache-Control: no-store
~~~

The value `urn:example:auth:phishing-resistant` is a hypothetical profile in the example system, not a universal standard value.

The client uses the challenge to go through the appropriate authorization flow, then calls the API again with a compliant token. The resource server must still verify the authentication details provided by the issuer via the access token or corresponding introspection. An ID Token does not automatically become an API access token.

If the client does not yet support this mechanism, design compatible responses and continuation paths. Do not turn every authorization error into a step-up error: lacking access permission or an account hold is not solved simply by stronger authentication.

### 8.3. Preserving the right account and linked context

In reauthentication for A's action, an SSO response logged in as B must not be treated as A's evidence. Bind issuer, subject, tenant, client, and context per protocol; do not match solely by display name or email.

Protocol checks for signatures, audience, nonce/state, and redirects must be fully executed by the library/integration. Triggers are policy additions to protocol verification, not replacements for those checks.

## 9. Avoiding loops and MFA fatigue

### 9.1. One signal must not continuously create new checkpoints

Suppose a session is flagged "new device" at 10:00. Policy requires one suitable authentication after this event. If every request resets `reauthRequiredAfter = now`, the user will never catch up to the required checkpoint.

Instead, store a reference and the timestamp when the event occurred. Once the user provides compliant evidence for that event, equivalent requests are evaluated against the stable checkpoint unless a new event occurs or the evidence window expires.

Do not clear all risk signals after a single success. Record clearly which trigger was satisfied, under which profile, and within what scope. A takeover event requiring a hold does not become safe merely because an OTP was completed.

### 9.2. Consolidating equivalent challenges

When multiple tabs perform the same action, the backend may reuse an equivalent pending challenge in the same context, provided it is still valid and matches account, action, profile, and epoch.

Do not merge ceremonies across two different accounts or two different action payloads. A successful challenge for changing email must not confirm an API key creation request from another tab.

The UI should maintain a single clear authentication progress view with pending, cancelled, and expired states. Do not re-send pushes on every poll or loop indefinitely after user denial.

### 9.3. Multidimensional rate limits

Control challenge issuance counts, attempt counts, outbound pushes, and concurrent requests. Consider account, session/client context, request source, and service-wide utilization.

Rate limits by IP alone are easy to bypass and can falsely block many users behind the same network. Limits by account alone can be abused to lock the account owner out of the system. Distinguish holding sensitive actions, temporarily pausing challenge delivery, and locking the entire account.

After repeated denied pushes or invalid evidence, require another permitted path or escalate to risk handling. Do not downgrade methods to SMS/email just because a stronger method was not completed.

### 9.4. Designing UX around the actual reason

A message might read:

> To change your recovery email, please reauthenticate the displayed account. This change has not been applied yet.

If triggered by an expired freshness window, explain that re-confirmation is required before a sensitive operation. If the account is on hold, use messaging fitting the handling path; do not show a "reauthenticate to unblock" button when policy disallows it.

Allow cancellation without executing the action. For partially entered data, a safe draft can reduce friction, provided the payload is rechecked before using the grant. Do not store credentials or ceremony secrets in drafts.

Cookies are typically shared across tabs within the same browser profile. Do not promise that a cookie-based reauthentication affects only the currently open tab. If per-action permission isolation is required, use server-side binding instead of relying on tabs.

### 9.5. When the verifier or IdP fails

A timeout is neither proof of user error nor a reason to let the action proceed. For actions requiring mandatory verification, keep the unexecuted state and allow controlled retries.

If a fallback method meets the same policy, let the user choose it. If only weaker methods remain, a separate policy decision or recovery is needed; do not treat two methods as equivalent just because both have a code input box.

## 10. Audit and data for evaluating triggers

### 10.1. Log decisions, not secrets

An event sequence might include:

~~~text
SENSITIVE_ACTION_REQUESTED
REAUTH_TRIGGER_EVALUATED
REAUTH_CHALLENGE_CREATED or EQUIVALENT_CHALLENGE_REUSED
REAUTH_VERIFICATION_SUCCEEDED or REAUTH_VERIFICATION_FAILED
ACTION_GRANT_ISSUED
ACTION_COMMITTED or ACTION_REJECTED_AFTER_RECHECK
~~~

Audits must link account/tenant, session reference, action reference, policy version, trigger reason, required profile, authentication event, and final outcome.

Do not log passwords, raw recovery codes, TOTP seeds, session cookies, or usable tokens. If correlation is needed, use references or representations that cannot be used directly to authenticate.

Success at `REAUTH_VERIFICATION_SUCCEEDED` does not prove the action committed. Conversely, an action rejected due to changed permissions does not mean the prior authentication ceremony was invalid.

### 10.2. Useful metrics

| Metric | Operational question |
| --- | --- |
| Trigger rate by action and reason | Are sensitive actions under-protected or low-risk actions over-prompted? |
| Consecutive triggers for the same event | Is the requirement checkpoint being reset on every request? |
| Challenges created but uncompleted | Is there a UI bug, unsuitable method, or MFA fatigue? |
| Authentication succeeded but action blocked | Did permissions/state change or was action binding wrong? |
| Actions called directly without required evidence | Did an endpoint bypass the trigger gate? |
| Multiple SSO rounds yet profile unmet | Do the IdP/client support the requirements and check responses properly? |
| High fallback rate after provider errors | Is there an out-of-policy authentication downgrade path? |

Device, network, and behavioral signals may contain personal data. Collect only what is necessary for the decision, restrict access, and set appropriate retention periods; do not expand collection merely to complicate risk models.

## 11. Illustrative scenarios

### 11.1. Active session with stale evidence

Lan signs in using a policy-compliant method at 09:00. By 10:00, Lan is still reading content normally and wants to change her recovery email.

The action policy requires evidence no older than 5 minutes. The backend returns `REQUIRE_REAUTH`, keeps the change unapplied, and issues a challenge for the right account. A token refresh request at 09:59 does not alter the outcome.

After suitable authentication, Lan receives an action grant for the exact prepared new address. The backend rechecks before committing.

Takeaway: active session duration and action evidence age are two separate concepts.

### 11.2. Fresh evidence lacking required properties

Minh just completed an authentication method permitted for ordinary content. Minh wants to add an administrator, whereas the action requires a phishing-resistant method.

The backend returns `REQUIRE_STEP_UP` even though the event just happened. It does not just compare timestamps and allow it. If the account does not yet have a policy-compliant path, Minh must go through an eligible enrollment/recovery or support workflow, never automatically using a weaker method.

Takeaway: newer does not mean stronger; one condition does not replace the other.

### 11.3. Losing a factor when reauthentication is needed

Ha still has a login cookie on her computer but lost the phone holding her MFA. Ha wants to replace MFA with a new device.

The cookie identifies the context, but is not itself sufficient to provision a replacement factor. The system offers Ha remaining usable methods or a policy-permitted recovery path. It neither prompts for the lost factor forever nor disables checks just because Ha still has a session.

Takeaway: a valid escape hatch to recovery is needed, not a trigger bypass.

### 11.4. Action modified after the ceremony

Quan reauthenticates to change his recovery channel to address X. Before submitting the completion step, the request is modified to address Y.

The server detects that the grant does not match the canonicalized payload and rejects it. To perform Y, evaluation or authorization per policy is required. A successful ceremony does not grant blanket permission to change every address on the account.

Takeaway: authentication results must be used strictly for their intended purpose and scope.

### 11.5. Network signal causing repeated prompts

An uses a mobile network, so his IP changes frequently. A naive policy requires reauthentication on every IP change and continuously sends pushes.

Proper design evaluates signal quality, groups equivalent events, and records that the requirement has been satisfied within the defined context. New security-relevant events are still evaluated, but a noisy signal does not generate infinite challenges.

Takeaway: triggers need clear validity bounds; excessive prompts can train users to approve unintended requests.

### 11.6. Reauthenticated, but the account was just placed on hold

A challenge completes validly. Before committing the action, the account is placed on security hold by an authoritative security decision.

The final check denies the action even though the action grant has not expired. If the system checked only ceremony outcome and TTL, the old grant could bypass the new security state.

Takeaway: execution conditions must still hold at the moment the effect takes place.

## 12. Principles to uphold

- Triggers describe the held action and the missing evidence, not merely opening a screen.
- Policy distinguishes reauthentication, step-up authentication, fresh login, recovery, and denial due to security state.
- Evidence age is computed from the appropriate event, not from refresh tokens, heartbeats, or token issuance time.
- Risk signals cannot compensate for missing permissions or mandatory blocking conditions.
- The checkpoint for an event requiring reauthentication is stable and is not reset to current time on every request.
- Context and evidence always belong to the right account, tenant, session, and purpose.
- Reauthentication results are valid only within the granted profile, lifetime, and scope.
- Changes to action payload or security state can render an old grant unusable.
- Lost factors lead to a grounded recovery path; provider errors do not lead to silent downgrades.
- The server checks at every relevant endpoint and rechecks before commit.
- Audits separate ceremony success from action execution outcome.

An effective reauthentication trigger helps a service request additional evidence at the right time, for the right action, and with clear scope. In account recovery, this precision protects future recovery paths, prevents hijacked sessions from altering authentication mechanisms, and keeps access aligned with current security state.
