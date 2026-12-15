# Reauthentication — Re-Authenticating Within the Session Lifecycle

## 1. Why Might a Valid Session Still Require Reauthentication?

Reauthentication is requiring a user to re-provide authentication evidence meeting policy, even though they previously logged in. The goal may be confirming the user is still present, refreshing stale evidence, or meeting requirements before a sensitive operation.

For example, An logs in to the HR portal in the morning and leaves the machine open. By afternoon, the browser still has the session cookie. The cookie helps the server recognize the session, but does not by itself prove the person operating the machine is still An or that the initial MFA evidence is fresh enough to change the payroll bank account.

NIST describes periodic reauthentication to confirm the user's continued presence within a session, with overall and inactivity limits applied per assurance policy. [Source: NIST SP 800-63B-4, Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication).

In an IAM system, reauthentication produces an additional verifiable authentication event. It does not by itself grant additional roles, restore a disabled account, or prove every subsequent action was approved by the user.

## 2. Distinguishing from Refresh, Step-Up, and Recovery

| Mechanism | Key Question | Possible Outcome |
| --- | --- | --- |
| Initial authentication | Does the subject control an authenticator of the account? | Establish initial authentication context |
| Reauthentication | Is there fresh authentication evidence satisfying current requirements? | Refresh or re-establish appropriate context |
| Step-up authentication | Is a different authentication level or method required for this task? | Collect additional evidence or use a method meeting higher policy |
| Refresh token | Is the client still permitted to request a new token? | New token per granted permissions and conditions |
| Authorization | Which resources is the subject allowed to act on? | Permit or deny the specific action |
| Account recovery | When existing authenticators cannot be used, how is control restored? | Recovery capability or credential setup via separate flow |

Reauthentication and step-up can occur within the same flow yet are not synonymous. Re-entering a password may satisfy freshness requirements for one action while still failing to meet the phishing-resistant MFA requirement of another action.

A newly issued access token also does not prove the user just provided fresh evidence. If a token was issued via a refresh token or from an existing IdP session, issuance time and actual user authentication time can differ significantly.

## 3. When Should Reauthentication Be Triggered?

Common categories include time limit expiration, credential changes, high-impact operations, and risk signals. OWASP recommends reauthentication for sensitive functions or after events such as recovery, security info changes, and suspicious behavior. [Source: OWASP Authentication Cheat Sheet, Reauthentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events).

In the hypothetical HR portal, the IAM team may define policies as follows:

| Scenario | Requirement to Evaluate |
| --- | --- |
| Session hits inactivity or overall timeout | Do not continue using old context for protected resources |
| Changing password, recovery email, or MFA methods | Suitable evidence from someone authorized to manage credentials |
| Changing payroll bank account | Sufficiently fresh authentication and confirmation scope matching exact operation |
| Granting or changing admin roles | Current admin permissions and required authentication level |
| Login or operation with anomalous signals | Evaluate risk to require additional evidence or deny |
| After recovery related to suspected compromise | Re-evaluate credentials, sessions, and permissions allowed to continue |

Network or device signals support risk decisions; they do not become identity evidence on their own. For instance, an IP change can be caused by a mobile network; keeping the same IP also does not prove the browser has not been compromised.

Do not place the requirement only on a UI button. If the backend still processes direct requests when required evidence is missing, a "please reauthenticate" modal creates no access control.

## 4. Evaluating Subject, Freshness, and Method Properly

A reauthentication result is only useful when it simultaneously satisfies all dimensions required by policy.

| Evaluation Dimension | Question to Answer | Incorrect Example |
| --- | --- | --- |
| Subject and context | Does evidence belong to the exact account, tenant, and transaction? | Logging in with another account in a popup and elevating current session |
| Freshness | Was evidence created recently enough relative to action time? | Using yesterday's MFA event to replace a factor |
| Method or assurance | Does evidence type satisfy the action's requirement? | Freshly entered password when action requires phishing-resistant MFA |
| Current status | Are account, credentials, and permissions still valid? | Role was revoked yet reauth grant is still treated as admin permission |

For example, the HR portal chooses to require a suitable authentication event within the last 5 minutes when changing payroll payout info. This number is an illustrative product decision, not a mandatory milestone from every standard.

```text
sufficiently fresh ⇔ server_now - verified_authentication_time <= allowed_age
```

The timestamp must come from a server-verified event or trusted identity source, not a client-sent clock. Allowed clock skew, handling nonsensical future timestamps, and boundaries where evidence just expired must be defined.

Do not maintain a single generic `lastMfaAt` timestamp and update it after every password re-entry. Know which event satisfies which policy; refreshing low-level evidence does not automatically refresh high-level evidence.

## 5. Choosing Methods Appropriate to Account and Purpose

Reauthentication can use the current password, an enrolled MFA authenticator, a passkey, or another accepted method. Choices should rely on policy and registered capabilities, rather than always forcing every account to enter a local password.

SSO or passwordless accounts may have no local password at the application. Creating an extra local password just to serve a reauthentication dialog creates another credential and access path to manage.

If the goal is defending against a stolen session, merely re-presenting the existing cookie provides no fresh independent evidence. If the goal requires phishing resistance, a re-entered OTP may still not satisfy policy even if the code is fresh and belongs to the right account.

There is no rule that every reauthentication must always repeat all factors. NIST permits an AAL2 case using a password or biometric match alongside the session secret when inactivity timeout occurred while overall timeout has not yet expired; AAL3 has different requirements. Application must match exact conditions, never generalizing to "one factor is always enough." [Source: NIST SP 800-63B-4, AAL2 and AAL3 Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#aal2).

When the required method cannot be used, the system must transition to recovery or a managed exception. Do not automatically substitute security questions or a simple confirmation button while keeping the same assurance label.

## 6. Binding Reauthentication Transactions on the Server

For a sensitive action, the backend can create a reauthentication transaction independent of rendering the dialog. Example record:

```text
reauth_transaction_id
subject_id
tenant_id
session_binding
required_authentication_policy
purpose
action_reference
resource_reference
resource_version
created_at
expires_at
attempt_count
state
challenge_reference
```

This is an illustrative model, not a schema of the module or a standard protocol. Account and session must be determined from a backend-accepted context. Clients must not change them to authenticate for someone else.

States may include `PENDING`, `VERIFIED`, `CONSUMED`, `EXPIRED`, and `CANCELLED`. Evidence may only be used for the permitted purpose and lifetime. A login challenge must not be reused as an approval challenge for replacing factors unless the design has corresponding bindings.

With WebAuthn or OTP, use that method's verification library and flow. Do not use a `reauthenticated=true` field or a frontend-claimed "success" result. For authentication via an IdP, results must also pass protocol and subject checks.

If the server rotates the session ID upon success, the transaction needs controlled re-association to the new session. Do not keep a grant presentable from any other session of the same user, unless policy actively designs that scope.

## 7. Separating Authentication Events from Action Execution Authority

There are two common ways to use the result:

- Updating the session's authentication context to record a fresh event, with verified method and timestamp.
- Issuing a short-lived grant for a defined action or action group.

Not every product needs a separate grant for every operation. However, when using grants, clearly describe what it permits, in which session, whether it is single-use, and what invalidates it.

For example, a grant allowing changing a recovery email should not be usable to delete an authenticator or grant admin roles. If business data changes after the user confirms, re-verify correspondence with the action they intend to perform.

Binding grants to actions on the server helps prevent purpose confusion, yet does not turn a login into a cryptographic signature over all transaction contents. When specific content approval is required, design appropriate transaction authorization and reliably display data to be confirmed.

## 8. Reference Processing Flow

A reauthentication flow for a sensitive operation may follow this sequence:

```text
User requests action
        ↓
Backend checks permissions and authentication policy
        ↓ missing sufficiently fresh or suitable evidence
Create scoped reauthentication transaction with challenge and expiration
        ↓
Verify fresh evidence via accepted method
        ↓
Record server-side event or grant
        ↓
Backend re-checks action and consumes grant per policy
        ↓
Execute operation and log audit without secrets
```

Pseudocode for an action using a one-time grant:

```text
executeSensitiveAction(actor, action, grantReference):
    begin transaction:
        grant = lockCurrentGrant(grantReference)
        now = trustedServerTime()

        requireGrantVerifiedUnexpiredAndUnused(grant, now)
        requireSameSubjectTenantAndSession(actor, grant)
        requireAccountAndSessionStillAllowed(actor)
        requireAuthenticationPolicyStillSatisfied(grant, action)
        requireActionAndResourceVersionMatch(grant, action)
        requireCurrentAuthorization(actor, action)

        applyActionWithConcurrencyCheck(action)
        markGrantConsumed(grant)
        appendAuditWithoutSecrets(actor, action, grant)
    commit
```

The pseudocode assumes `grantReference` is handled as untrusted data and does not allow bypassing ownership checks. It does not implement cryptographic verification or all repository details.

Grant consumption and state changes must have appropriate atomic relationships. If the operation calls an external system, one cannot assume a database transaction automatically covers that external system; orchestration, outbox, or business idempotency mechanisms are needed.

Two competing requests must not both use a single-use grant to perform two actions. If a request times out after committing, retries must locate the result per an idempotency contract rather than creating duplicate effects or arbitrarily reopening the grant.

## 9. Reauthentication via SSO/OIDC

Applications and IdPs manage separate sessions. Redirecting to the IdP may return a result from an existing SSO session without fresh authentication interaction. Thus, "having gone through the IdP login page" does not prove reauthentication requirements were met.

OIDC provides `max_age` to request authentication freshness at the OP; when using this parameter, the returned ID Token must include `auth_time`. `prompt=login` requests reauthentication, while `acr` describes the authentication context. Request parameters do not replace checking the actual received result. [Source: OpenID Connect Core 1.0, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

HR portal policy example: the application requires a suitable event no older than 5 minutes and an authentication context agreed upon with the IdP. When the callback arrives, the backend must verify the token and OIDC transaction, then verify the subject is still the exact account needing reauthentication.

Federated subjects must be identified by properly established issuer and subject, not solely by display email. If the IdP popup switches to another account, that is not reauthentication evidence for the current account.

Do not use `iat` as when the user authenticated: it is token issuance time. Also do not treat a generic `amr=["mfa"]` claim as sufficient description for every requirement, such as phishing resistance; an agreement on claim value semantics with the IdP is required.

`acr_values` only requests contexts in order of preference in OIDC Core, so the application must still evaluate the actual `acr` received. If evidence is missing, too old, or fails to meet requirements, halt the sensitive action and handle per policy rather than silently downgrading requirements.

After the callback, continue protecting CSRF, transaction binding, navigation target, and session fixation per application design. Do not accept an arbitrary return URL and redirect with credentials or grants to it.

## 10. OAuth APIs Can Signal Fresh Authentication Requirements

A resource server may receive an access token valid in signature, expiration, and audience, yet the authentication event bound to the token is still too old or insufficient for the resource.

RFC 9470 defines the `insufficient_user_authentication` error alongside challenge parameters such as `max_age` and `acr_values` to communicate this requirement. The example below illustrates a maximum age requirement of 300 seconds. [Source: RFC 9470, Authentication Requirements Challenge](https://www.rfc-editor.org/rfc/rfc9470.html#section-3).

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", max_age="300"
```

The header does not perform reauthentication by itself. The client must go through the authorization server via an appropriate flow and present a token meeting the requirement; the resource server re-checks the evidence bound to the new token. Do not merely retry the request with the same token or silently refresh without satisfying the required freshness.

Insufficient authentication level must be distinguished from insufficient permissions. If the user lacks permission to edit a resource, performing MFA again does not create that permission. APIs must decide and describe errors properly, while avoiding infinite authentication loops for an inherently forbidden operation.

Do not assume every OAuth client has a user present. Workloads using machine identities need separate credential and permission policies; do not force a background job to open a user password prompt to solve a workload authorization problem.

## 11. Protecting Reauthentication Endpoints and Session Lifecycle

Reauthentication endpoints are also authentication endpoints, needing protected channels, rate limiting, challenge checks, and error handling that reveals no secrets. Do not log passwords, OTPs, intact assertions, session cookies, or usable grants.

For cookie-using sessions, CSRF protection is needed for state changes and sensitive actions. Requiring credential re-entry does not replace all CSRF or XSS protections. The UI should help users recognize which service and purpose they are authenticating for.

Failed attempts must be recorded persistently. Do not increment a counter inside a transaction and roll it back whenever returning an error. If multiple requests run in parallel, limits must be enforced on the server per account, session, or transaction with appropriate signals.

After reauthentication, use the session manager mechanism to update context and rotate the session identifier when policy requires, especially when changing protection levels. Old secrets or contexts must not continue unlocking new privileges. Do not automatically elevate all sessions on all devices just because one session just reauthenticated.

Changing passwords, replacing factors, or recovery may also require revoking other sessions. That scope is a separate security decision from issuing a grant for the current action; it must be enforced across all relevant nodes and token-accepting components.

When signs appear that an account or authenticator was compromised, do not treat an adversary's continued ability to present credentials as sufficient to close incident handling. Revocation, recovery, and account status must be evaluated based on available evidence.

## 12. User Experience and Auditing

The UI should briefly explain the purpose: "Reauthenticate to change recovery email" is clearer than a password box appearing with no context. Allow methods suitable for the account, including SSO or passkeys when supported.

If the user cancels reauthentication for an action, the application must not execute that action. Depending on policy and session status, they may continue less sensitive functions; not every cancellation must force a full system logout.

When the authentication service temporarily fails, inform the user and keep the operation incomplete. Do not automatically grant success to reduce UI errors. Operational exception flows need separate scope and controls.

Audits can record subject, trigger reason, verified method, timestamp, policy version, grant purpose, and action outcome. An event reference helps link evidence to the operation without replaying credentials.

Useful metrics include cancellation rates, failures, expired challenges, subject-mismatch callbacks, repeated step-up counts, and grants denied because permissions changed. They help distinguish integration bugs from abuse without collecting raw authentication data.

## 13. Design Verification Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| Valid cookie yet evidence too old for action | Backend requires reauthentication; action not executed yet |
| New token has fresh `iat` yet old `auth_time` | Evidence not treated as newly created |
| Right subject and fresh, yet method fails requirements | Requires suitable method or denies |
| IdP returns a different account | Does not elevate original account's session |
| Client modifies boolean or auth timestamp | Cannot create valid context or grant |
| Using email-change grant to delete MFA | Rejected due to wrong purpose |
| Permission revoked after grant issuance | Action still denied upon permission re-check |
| Resource data changed after confirmation step | Version mismatch detected and handled per policy |
| Two requests simultaneously use a single-use grant | Only one valid business effect occurs |
| User cancels or challenge expires | Action is not executed |
| Disabling JavaScript and calling API directly | Reauthentication requirement is still enforced |
| Diagnostic logging enabled | No credentials, cookies, or usable grants exposed |

Time boundaries, IdP callbacks, and contention scenarios must all be tested. Showing a dialog and returning to a success page only proves the UI flow runs, not that the backend binds evidence properly.

## 14. Practice Exercise

An admin portal requires re-entering a password before changing roles. The frontend stores `reauthenticated=true` in the browser for 30 minutes; the API only checks that flag. For SSO accounts, the application uses the ID Token's `iat` timestamp as the new authentication time. Admin permissions are not re-checked after the popup completes.

Redesign and explain:

1. Which data must be server-managed to accurately know subject, method, and freshness?
2. Why are a new token or a frontend flag insufficient to prove reauthentication?
3. What evidence must the SSO flow request and verify when the callback returns?
4. What scope and consumption rules does the grant need so it cannot be used for another action or twice concurrently?
5. If the role is revoked between reauthentication and action execution, how must the backend decide?

The plan must specify which authentication event was verified, where it is usable, and for how long. Reauthentication protects the identity lifecycle when its result is bound to the right session and policy, while access permissions are always evaluated at the time the action executes.
