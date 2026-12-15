# Forgot Password and Sending Reset Links

The forgot-password workflow lets users set a new password when they no longer know their current password. With Keycloak, the self-service path typically starts from the **Forgot Password?** link, sends an email carrying authorization to perform the recovery action, and continues in the configured flow.

A support system can also instruct Keycloak to send an email for the user to execute **Update Password**. The two paths differ in flow selection, calling permissions, and associated lifespans. Distinguishing them helps avoid sending to the wrong account, creating unwanted redirects, or assuming that sending an email means the password has already changed.

This lesson focuses on administration and general HTTP integration, independent of Java, Spring, or application frameworks.

## 1. Learning objectives

After this lesson, learners can:

- Enable and verify the realm's self-service forgot-password path.
- Prepare email delivery, public hostname, and the Reset credentials flow.
- Send Update Password emails via the Admin Console or Admin REST API.
- Design lifespans, return addresses, and anti-enumeration messaging.
- Check impacts on MFA, sessions, and users from external sources.
- Test expired links, link reuse, repeated sends, and delivery failures.

## 2. Distinguish password-related operations

| Operation | Who initiates | What happens |
| --- | --- | --- |
| Forgot password | Unauthenticated user | Enters the self-service Reset credentials workflow |
| Email with Update Password action | Authorized administrator or backend | Sends authorization to perform selected actions to the user's email |
| Assign required action Update Password | Administrator/policy | User must complete the action in an appropriate context; does not automatically send email |
| Direct password set/reset | Authorized administrative actor | Writes new password via corresponding API/UI |
| Change password while logged in | User managing their account | Updates credential per re-authentication and account management policies |

Within the scope of this lesson, the goal is **sending a link so the user themselves sets a new password**. Support staff do not need to know the new password or send a temporary password over chat when an appropriate action email can be used.

Turning off Forgot password controls the corresponding self-service path. It does not replace authorization controls for every administrative API that can send action emails or modify credentials.

## 3. Self-service forgot-password flow

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant KC as Keycloak
    participant M as Email system
    U->>B: Select Forgot Password
    B->>KC: Start Reset credentials
    U->>KC: Enter username/email per UI
    KC->>KC: Identify account and evaluate policy
    KC->>M: Send email to account address if eligible
    KC-->>B: Appropriate notice without unnecessary disclosure
    M-->>U: Email with time-limited link
    U->>KC: Open link
    KC->>KC: Validate action permission and context
    KC-->>U: Prompt for new password and related steps
    U->>KC: Submit new password
    KC->>KC: Validate policy and update credential
    KC-->>B: Outcome and next behavior per configuration
```

There are multiple distinct milestones:

```text
Reset request received
Email accepted by outbound mail system
Email reaches mailbox
User opens link
Credential successfully updated
User logs in again or continues per policy
```

Do not collapse these milestones into a single "reset completed" state as soon as the email is sent.

## 4. Enable Forgot password and prepare the realm

In the Admin Console, the typical configuration path is:

```text
Realm settings → Login → Forgot password → On
```

The forgot-password link then appears in supported login UIs. Check that any custom theme displays the capability properly.

Continue verifying:

- The selected realm is the realm actually serving the target users/clients.
- The Reset credentials binding points to the right flow.
- The Update Password required action is enabled when the workflow needs it.
- The password policy is appropriate and satisfiable.
- The user has an email and a user source type permitted by the designed workflow.
- The realm's email setup is working.

Keycloak describes enabling Forgot password, configuring email, and using username/email to start recovery. [Keycloak Forgot password guide](https://www.keycloak.org/docs/latest/server_admin/index.html#enabling-forgot-password).

### 4.1. Binding differs from enabling the feature

Creating a flow like `reset-credentials-training-v1` does not put it into use. You must bind it to the realm's **Reset credentials flow** per supported configuration.

Conversely, enabling Forgot password does not prove a custom flow is correct. If the flow omits steps proving control over the account, a link could lead to a process weaker than the security objective.

### 4.2. Check account types

Local users, LDAP users, and IdP-only users may not share the same ability to update passwords in Keycloak.

Do not create an out-of-policy local password solely to make the flow succeed for a user managed entirely by another source. Determine which system owns the credential and where changes are permitted.

## 5. Prepare email delivery and public addresses

### 5.1. Realm email

In the Email section of Realm settings, configure settings according to the delivery service:

| Category | Items to verify |
| --- | --- |
| Sender addresses | From, display name, and related addresses if used |
| Mail server | Host, port, and connection security mechanism |
| Authentication | Outbound email account/credentials protected |
| Connectivity | DNS, firewall, and reachability from Keycloak's runtime environment |
| Mail reception | Spam/quarantine, domain policies, and user addresses |

Do not include SMTP passwords in source control, screenshots, or real documentation examples. A successfully sent test email confirms connectivity, but you must still test the full reset email with a test user.

### 5.2. Public hostname affects links

Emails must contain the Keycloak address reachable by users, using HTTPS and the correct hostname. Do not let links point to a container hostname, internal port, or a host injected by an arbitrary request.

Hostname and proxy settings must be consistent so Keycloak builds proper public endpoints. This is also an important safeguard against generating recovery links with the wrong domain. [Keycloak hostname documentation](https://www.keycloak.org/server/hostname).

### 5.3. Email is a security-sensitive recovery channel

A reset link can authorize replacing credentials. Whoever controls the email or a copy of the link can exercise that authority within what the token/flow permits.

Treat email changes, email verification, and mailbox access control as part of the account protection model. Do not treat a reset email like a harmless notification that can be forwarded to anyone.

## 6. User experience during forgot password

An appropriate public notice could be:

```text
If the information matches an eligible account,
we will send recovery instructions to the registered address.
```

The message should not directly confirm whether an email exists, whether an account is disabled, or whether a user only uses a specific IdP when doing so exposes unnecessary details.

After receiving the email, the user should:

1. Verify the sending domain and link address match the system.
2. Open the link within its validity period.
3. Enter the new password on the genuine Keycloak page.
4. Complete any additional steps the flow actually requires.
5. Log in again or proceed according to configured behavior.

Support staff must never ask users to send their new password or forward the full reset link to prove they received the email.

### 6.1. Opening directly from an application

In addition to the link on the login page, Keycloak documents a path to start Reset credentials for OIDC integrations, using `forgot-credentials` instead of `auth` in the appropriate request context.

Example endpoint path:

```text
/realms/training/protocol/openid-connect/forgot-credentials
```

Maintain the login request parameters and constraints expected by the client/library. Do not copy a URL under `login-actions` from an email or an old session as a hardcoded endpoint for the application to invoke.

## 7. Administrators sending password-update emails

### 7.1. Using the Admin Console

The typical workflow includes:

1. Select the right realm.
2. Locate the user and verify the account identifier along with the email address.
3. Open the Credentials/Credential Reset section depending on UI version.
4. Select **Update Password** in the action list.
5. Choose an appropriate lifespan if available.
6. Send the email and log the support action.

Do not rely solely on display name when multiple users share names or across multiple tenants.

### 7.2. Using the Admin REST API

Endpoint used to send action emails:

```http
PUT /admin/realms/training/users/USER_ID/execute-actions-email?lifespan=600 HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

["UPDATE_PASSWORD"]
```

In the example, `lifespan=600` is 600 seconds for the issued token. This is an illustrative value, not an appropriate lifespan for every system.

`USER_ID` is the internal ID of the user in the realm, not the username/email. The body is an array of required action names, not an object containing a new password.

The API documentation covers the `execute-actions-email` endpoint and the `client_id`, `redirect_uri`, and `lifespan` parameters. The older `reset-password-email` endpoint is marked deprecated; new designs should use `execute-actions-email` with Update Password. [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 7.3. Adding a post-completion continuation address

Example with a client and a registered fixed return address:

```http
PUT /admin/realms/training/users/USER_ID/execute-actions-email?lifespan=600&client_id=learning-web&redirect_uri=https%3A%2F%2Flearn.example.test%2Fauth%2Fpassword-updated HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Content-Type: application/json

["UPDATE_PASSWORD"]
```

This address must be valid for the specified client under its redirect configuration. Do not edit **Valid Post Logout Redirect URIs** to fix an error on action emails: that list serves a different purpose.

If no redirect is provided, the API documents that there is no specified return path after actions complete. Do not interpret not automatically returning to the app as the password not having been changed.

### 7.4. Calling permissions must reside in backend/admin tools

Administrative tokens must not be embedded in public frontends. A backend authorized to send emails must also check the requester's business permissions, the realm, and the target user.

Do not let clients arbitrarily supply `realm`, `USER_ID`, action lists, target email, or redirect and have the backend execute them verbatim with admin privileges.

## 8. Link lifespans and timeout types

| Type | Meaning |
| --- | --- |
| User-Initiated Action Lifespan | Baseline value for user-initiated actions per realm settings |
| Default Admin-Initiated Action Lifespan | Default value for administrator-initiated actions |
| Per-action overrides | May exist for Forgot password, Execute actions, or corresponding groups by version |
| `lifespan` on execute-actions-email | Explicit lifespan when issuing a token via this admin request |
| Login/authentication session timeout | Lifecycle of an active login workflow state; does not mean all email tokens share the same expiry |

Read the effective values in the deployed version. Do not assume all reset links have the same expiration or increase Access Token Lifespan expecting emails to live longer.

### 8.1. Balancing lifespan and delivery

Too long a lifespan leaves the capability in the link active for a long time if the email or URL leaks. Too short a lifespan can cause links to expire before the user receives them or finishes the steps.

Measure delivery latency and real usage times, distinguishing self-service resets from admin-initiated emails sent to offline users. Do not use a very long lifespan to mask an ongoing delivery issue.

### 8.2. Resending does not automatically invalidate all older links

Do not assume "only the newest email works" without testing the token mechanism and relevant configuration. Two issued emails may have independent capabilities and expirations.

Test using the old link, the new link, an already-completed link, and behavior after the credential has changed. If business policy requires keeping only one active reset request, that must be a verified property or implemented via a supported capability.

### 8.3. Replay and expired links

A completed reset must not allow token reuse beyond the action's semantics. When a link is invalid/expired, direct the user to restart via a supported path; do not skip checks to "help them continue."

Do not attempt to extend expiration by modifying timestamps in the URL or creating another internal link on the frontend.

## 9. Protecting tokens and return addresses

### 9.1. Treat links like temporary credentials

Links may carry an action token or data authorizing continuation of a sensitive process. Avoid letting full URLs appear in:

- Unfiltered access logs.
- Analytics and session-recording tools.
- Support tickets or screenshots.
- Unvetted link shorteners/trackers.
- External pages loaded from the reset screen that leak data via referrer per implementation behavior.

Do not treat the fact that a token is signed or encrypted as a reason to expose it. Anyone holding a valid string can still present it within permitted scope.

### 9.2. Redirect targets must be fixed and narrow

Support portals should pick redirects from managed configuration. Do not take a raw `next=https://...` supplied by the caller and use it as the action email target.

The application's landing page should also not forward users to an arbitrary URL. An allowlisted destination that contains an open redirect inside can still cause issues.

### 9.3. Email content should not include superfluous sensitive data

Emails should explain the purpose, expiration, and what to do if the user did not request the change. Do not send a new password, OTP secret, or recovery codes alongside a reset email.

Templates must be checked in both HTML and plain text formats, especially when changing themes or localizations. A truncated link or one using the wrong domain is an operational bug that can break the workflow.

## 10. Anti-enumeration and outbound email abuse prevention

OWASP recommends consistent messaging, rate-limiting abuse, and token protection in forgot-password workflows. Receiving a request should not itself modify credentials or lock accounts. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### 10.1. Go beyond identical wording

If building a custom forgot-password portal, inspect status codes, bodies, response times, and error behavior. Identical text with drastically different responses between existing and non-existing accounts can still leak information.

Do not directly expose user lookup results or Admin REST errors to unauthenticated callers. Details needed for operations can be logged with proper access controls, without tokens or passwords.

### 10.2. Multi-dimensional rate limiting

One source can submit requests for many users; many sources can also target one user to spam their mailbox. Policies should consider source, target user, and overall volume according to implementation capabilities.

Balance cooldowns so genuine users are not deprived of recovery solely because someone else repeatedly submits requests for them. Do not use permanent account lockouts as a default reaction to someone clicking Forgot Password multiple times.

### 10.3. Send only to the account's bound address

If the backend accepts an email input to look up a user, never use a different email field in the request as the recipient for that user's reset capability.

Do not auto-merge two accounts with similar emails/names or infer the realm from untrusted input without explicit tenant rules.

### 10.4. Pseudocode for a custom portal

```text
requestPasswordHelp(request):
    realm = trustedTenantContext(request)
    applyAbuseControls(request, realm)

    target = resolveEligibleAccountUsingConfiguredRules(realm, request.identifier)
    if target exists and sendingIsAllowed(target):
        scheduleOrSendKeycloakActionEmail(
            realm,
            target.internalUserId,
            actions = [UPDATE_PASSWORD],
            redirect = configuredReturnUrlForTenant(realm)
        )

    return genericPublicAcknowledgement()
```

This is a design model, not a built-in Keycloak endpoint. The system also needs queueing/error handling and delivery observability suited to its architecture. If using Keycloak's UI directly, do not build an extra public API solely to forward administrative privileges.

## 11. New passwords, MFA, and sessions after reset

### 11.1. Password policy is still enforced

Users must choose a password that meets the realm policy and credential source capabilities. A valid email link does not waive constraints on the new password.

Do not truncate, normalize, or transform passwords on the frontend using rules not agreed upon with the identity system. Use HTTPS and do not log form contents.

### 11.2. Reset credentials flow can affect MFA

In documented default configurations, reset credentials can include an OTP handling branch. If the business goal is solely changing a password, inspect the exact executions and requirements rather than assuming OTP always stays intact.

Conversely, an action email with body `["UPDATE_PASSWORD"]` requests performing that specific action; it does not mean every branch of the self-service Reset credentials flow ran.

Recovery paths must be evaluated alongside MFA and recovery codes so that single-channel email control does not weaken a stronger policy the organization expects.

### 11.3. Re-login behavior has dedicated configuration

Keycloak provides a **Force login after reset** configuration on Send Reset Email in applicable versions. Options can distinguish forcing a fresh login, continuing under same-browser conditions, or handling federated users separately.

Do not treat the user remaining logged in after a reset as a bug if that is the chosen setting; nor assume it is right for every policy. Test local users, federated users, and opening links in the same versus different browsers. [Keycloak release notes on Force login after reset](https://www.keycloak.org/docs/latest/release_notes/index.html).

### 11.4. Do not equate password change with full session revocation

Define policies for:

```text
The session used for the reset
Other sessions of the same user
Refresh tokens and offline access
Access tokens already issued to APIs
Upstream sessions if using an IdP
```

An option forcing re-login in the current workflow does not prove all other devices have been logged out. If password compromise is suspected, coordinate session revocation and credential handling according to incident scope.

## 12. Diagnosing missing emails or unusable links

| Symptom | What to inspect |
| --- | --- |
| No Forgot Password link | Realm Login setting, theme, and actual realm |
| Form exists yet no email arrives | Account eligibility, email field, SMTP, spam/quarantine, and rate controls |
| Admin API returns error | Permissions, user ID, action enabled, lifespan, and redirect/client |
| API send succeeds yet user has not received it | Acceptance for sending does not equal mailbox delivery; inspect delivery |
| Link points to internal host | Public hostname and proxy configuration |
| Link expires too quickly | Action type, override timeouts, lifespan, and email latency |
| Password update fails | Password policy or read-only/unsupported user source |
| Password changes yet does not return to app | Redirect not supplied/selected or end page requires manual continuation |
| OTP re-enrollment prompted | Reset credentials subflow and OTP policy |
| Access still works on another device | Session/token policy not handled per objective |

Link scanners, email security gateways, or browser previews may fetch links before the user does. When troubleshooting, inspect access attempts and token/flow behavior; do not infer from a single GET request alone that the password changed or the token was definitely consumed.

If asking users for evidence, use screenshots/info with tokens and personal data redacted. Do not ask them to forward the raw action URL into a channel visible to many people.

## 13. Observability without collecting secrets

Useful milestones to observe:

```text
Recovery request received
Action email requested to send
Delivery outcome if infrastructure provides it
Action started and completed
Token or policy failure
Credential changed
Support actions and related session revocations
```

This list reflects business needs; cross-check the actual events/logs emitted by your Keycloak version and mail infrastructure.

A support record could look like:

```json
{
  "action": "REQUEST_PASSWORD_ACTION_EMAIL",
  "realm": "training",
  "targetUserId": "USER_ID",
  "requestedBy": "support-operator-08",
  "actionNames": ["UPDATE_PASSWORD"],
  "lifespanSeconds": 600,
  "result": "SEND_REQUEST_ACCEPTED"
}
```

Do not record `PASSWORD_CHANGED` merely because `execute-actions-email` succeeded. Never record links, tokens, or new passwords in logs/audits.

## 14. Testing matrix

| Case | What to verify |
| --- | --- |
| Local user with valid email | Receives link and updates credential properly |
| Non-existent identifier | Public response makes no unnecessary disclosure |
| User missing email or ineligible | Does not send reset capability to arbitrary addresses |
| LDAP/IdP/read-only user | Behavior matches where credentials are managed |
| Repeated sends | Cooldowns and link validity are clearly understood |
| Expired link | Does not update, provides appropriate restart path |
| Already-completed link | Cannot be replayed beyond permitted semantics |
| Tampered link or wrong realm | Does not change another account's credential |
| Out-of-scope redirect | Rejected instead of forwarding to arbitrary domains |
| New password fails policy | Not updated and displays proper guidance |
| User with OTP/passkey/recovery | Impact on each credential matches policy |
| Open in same and different browser | Force-login/session behavior matches configuration |
| Active session on second device | Separately verify session/token termination per requirement |
| SMTP failure or slow delivery | Distinguishes send failure, send accepted, and user receipt |
| Proxy/hostname changes | Public HTTPS links remain accurate |
| User changes email before using link | No updates outside accepted account context |

When testing, use test realms and test mailboxes. Real credentials and links must not appear in reports.

## 15. Complete hands-on exercise

1. Record the version, public URL, realm, and Reset credentials binding.
2. Enable Forgot password and inspect the Update Password action.
3. Configure email, test delivery, and check the hostname in links.
4. Perform a self-service reset for a test user.
5. Verify old/new passwords and related MFA factors.
6. Send an action email using the Admin Console or `execute-actions-email` with an explicit lifespan.
7. Test valid and disallowed redirects.
8. Test expired tokens, resending, and reuse after completion.
9. Test a second session and external-source users if in scope.
10. Verify logs distinguish sending an email from changing a password and store no secrets.

A complete forgot-password workflow must deliver the right action capability to the right person within a controlled timeframe and context. Outcomes must be verified through to the changed credential and enforced session/MFA policy, rather than stopping at an "email sent" message.