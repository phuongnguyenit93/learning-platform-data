# Configuring Login Settings, Remember Me, and Email Verification

Realm login settings determine which identifiers users use, whether they can self-register or recover accounts, and which steps must be completed before continuing into an application. Remember Me relates to cookies and SSO sessions; email verification relates to proving control over an email address. They serve distinct goals and must be configured alongside session policies, authentication flows, and the email delivery system.

This lesson uses an application realm to explain these options, their impacts, and how to verify them. The content applies to any client integrating with Keycloak, independent of application language or framework.

## 1. Preparation Before Changing Configuration

Assume the realm is `workforce-lab`, located at:

```text
https://id.auth-lab.test:8443/realms/workforce-lab
```

Prepare:

- An administrative account authorized to modify realm settings.
- A test client using a working login flow.
- A separate browser profile for the test user.
- A lab user with usable credentials.
- A test mailbox or lab email capture system you control.
- SMTP configured if email verification or email recovery will be tested.

Do not use fake email addresses that cannot receive mail for link-sending tests. Synthetic data works for user creation exercises, but email verification requires a real delivery path in the lab environment.

Record current settings before making changes. Because these options apply at the realm level, they can affect multiple clients sharing SSO, not just the login page open in one tab.

## 2. Distinguishing Configuration Goals

| Option Group | Question to Answer | Related Components |
|---|---|---|
| Login identifier | Does the user enter username, email, or both? | Realm settings, user profile, user sources |
| Registration and recovery | Can users self-create or recover accounts? | Registration flow, reset credentials flow, SMTP |
| Remember Me | Are browser and session maintained under a longer policy? | Cookies, SSO session, Remember Me lifespans |
| Email verification | Has the user proven control over the email address? | Email verified, required action, SMTP, action tokens |

Do not toggle every option at once and test with an account that already has an active session. That makes it difficult to determine which change produced the observed behavior.

## 3. Choosing Login Identifiers

Under the realm's login settings, Keycloak typically provides options related to username and email. Field names and locations may vary by version, so focus on their meaning.

### 3.1. Allowing Login with Email

An option like `Login with email` lets users use their email address as a login input under the corresponding conditions and configuration. It does not mean every username has been converted into an email.

For example:

```text
username: learner01
email: learner01@lab-mail.example
```

The user can log in with `learner01` or the email if policy permits. The `sub` claim in tokens remains the subject identifier provided by the issuer and should not be replaced by the application with the email value used at login.

Emails can change. Do not use email as an immutable user key across business tables solely because the login interface accepts email.

### 3.2. Using Email as Username

An option like `Email as username` is a different choice: the email is used as the username in the account model under that configuration.

Before enabling it on a realm that already has users, review:

- Do existing accounts have complete and valid emails?
- Are there duplicate emails?
- How does changing an email impact the login experience and related systems?
- Do federated user sources allow and sync as expected?
- Do applications or support workflows depend on old usernames?

Do not treat flipping a switch as a complete migration plan for existing account data. Test on a representative dataset first.

### 3.3. Duplicate Emails and Account Distinction

If email is a login identifier or recovery channel, uniqueness must be explicitly designed. Allowing multiple accounts to share the same email can introduce ambiguity in certain flows.

Keycloak enforces compatibility rules among options such as login with email, email as username, and duplicate emails. Respect the checks of the version in use and test both login and recovery flows.

For a lab using email login, an easily observable setup is keeping a separate username, allowing login with email, and disallowing duplicate emails. This is a choice for the exercise, not a claim about the default configuration of all realms.

## 4. Registration, Editing Username, and Forgot Password

### 4.1. User Self-Registration

Enabling `User registration` opens an account creation path via the realm's registration flow. Define who may register, which data is required, and whether email verification is needed before continuing.

An employee realm provisioned from an HR system may not want public self-registration. A customer portal might need this feature. Decide based on the system's identity lifecycle.

### 4.2. Allowing Username Edits

Usernames may appear in support workflows, sync processes, or data mappings. If editing is allowed, ensure related systems do not treat username as an immutable identifier without change-handling mechanisms.

Similarly, editing a display name should not be mistaken for editing the account subject. Applications need to know which attribute is for display and which is used for identification.

### 4.3. Forgot Password

Enabling `Forgot password` or an equivalent option requires pairing with a reset credentials flow and a working notification channel.

Seeing a "Forgot Password" link on the page does not prove the flow is ready. Check:

- Which identifier does the user enter to start?
- Do responses avoid revealing account existence outside policy?
- Does the email reach the right mailbox?
- Does the link use the correct HTTPS hostname?
- Are the expiration and subsequent verification steps appropriate?

Password recovery can become a critical account takeover vector. Do not design a strong MFA policy while overlooking the protection level of the recovery path.

## 5. What Does Remember Me Remember?

When enabled, `Remember Me` typically adds a remember option on the supported login screen. It affects how browser-side state is maintained and can apply Remember Me SSO lifespans.

This feature does not save passwords for autofill like a browser password manager. Nor does it make access tokens valid indefinitely.

```mermaid
flowchart TB
    Login[User completes login]
    Choice{Remember Me selected?}
    Normal[Standard cookies and session policy]
    Remember[Remember Me cookies and session policy]
    Token[Tokens still have separate lifespans and constraints]
    Login --> Choice
    Choice -->|No| Normal
    Choice -->|Yes| Remember
    Normal --> Token
    Remember --> Token
```

### 5.1. Cookies and Server Sessions Work Together

Cookies help the browser prove association with a session. The server-side session still has limits and state managed by Keycloak.

A surviving cookie does not guarantee the server session is still valid. Conversely, deleting cookies does not necessarily clear all session state or issued tokens on the server and applications immediately.

Closing and reopening the browser is also not an absolute test for session cookies, because some browsers restore sessions automatically. Observe both cookie policies and session state rather than relying solely on whether a window was closed.

### 5.2. Standard SSO Lifespans vs. Remember Me Lifespans

In session settings, there may be dedicated fields for Remember Me idle timeout and maximum lifespan. Names are typically similar to:

```text
SSO Session Idle
SSO Session Max
SSO Session Idle Remember Me
SSO Session Max Remember Me
```

Understand that:

- **Idle timeout** limits how long inactivity is tolerated before the session expires.
- **Maximum lifespan** sets an overall cap on the session per policy, even with activity.
- **Access token lifespan** is a separate limit; do not alter it just to simulate Remember Me.
- **Application sessions** may have their own cookies and lifespans that must be coordinated with Keycloak SSO.

Hypothetical values for an observation exercise:

| Policy | Standard Session | Remember Me Session |
|---|---|---|
| SSO idle | 20 minutes | 2 hours |
| SSO max | 8 hours | 24 hours |

These numbers are purely illustrative. Real values must be grounded in risk, device types, and operational needs. Also verify the behavior when a field is left blank or uses special values in your exact version.

A Remember Me session should not be understood as "staying active for a full 24 hours even if left untouched". If the idle timeout expires first, the session may no longer continue. Refresh calls or related activities can affect idle time depending on how the implementation handles them, so tests must control background client activity.

### 5.3. Shared Devices Require Clear Policy

Remembering logins on public kiosks or shared devices increases the risk of another person continuing the session. Decide whether to allow this feature in the realm and guide users appropriately.

A realm-level Remember Me switch is not inherently a granular per-device or per-client policy. If different risk profiles must be distinguished, evaluate the capabilities of supported flows, policies, and architecture.

### 5.4. Remember Me Is Not Offline Access

Offline tokens and mechanisms for access when the user is no longer interacting have separate lifecycles and permissions. Do not grant offline access just to keep browsers logged in longer. Those use cases must be designed and managed separately.

## 6. What Does Email Verification Prove?

Email verification typically requires the user to receive a message and follow a link or action. The result confirms that the user was able to control that address within the test context.

It does not automatically prove:

- The legal identity of the user.
- That the person is a valid employee of an organization.
- That the device being used is managed.
- That the account has completed MFA.
- That the email will always belong to the same person in the future.

Applications may require `email_verified` under token contracts or identity data requirements, but they must still verify the issuer and how the identity source sets that status.

## 7. Preparing SMTP Before Requiring Verification

In the realm's email settings, configure an appropriate mail delivery service. Typical fields include:

- SMTP host and service port.
- Sender address and display name, if needed.
- SMTP authentication method.
- Connection protection such as TLS according to the service's configuration.
- Credentials to authenticate to the mail service.

Do not randomly toggle TLS options without understanding whether the SMTP service expects implicit encryption from connection start or STARTTLS upgrade. Use the exact configuration and verify certificates properly.

If the UI provides a connection or test-email button, use it for an initial check. Afterward, still run a real email verification flow in the lab, because generated links also depend on the public hostname, realm, and action tokens.

Required checks:

```text
Keycloak connects to SMTP
    -> SMTP accepts authentication and sender
    -> Message arrives in lab mailbox
    -> User opens the HTTPS link
    -> Link reaches the right realm and completes the action
```

Each arrow can fail independently. SMTP accepting a message for delivery does not guarantee the message appeared in the inbox.

## 8. Enabling Verify Email and Observing Required Actions

Once SMTP works, enable the realm's email verification requirement in the UI. For users whose email is not yet marked verified, the standard flow will require completing the verification action as configured.

A general sequence:

```mermaid
sequenceDiagram
    participant U as User
    participant K as Keycloak
    participant M as Lab Mailbox
    participant A as Application
    U->>K: Log in via client
    K->>K: Check email and verification status
    K->>M: Send email containing verification action
    K-->>U: Prompt to complete verification
    U->>M: Open email
    U->>K: Access valid link
    K->>K: Validate action token and update status
    K-->>U: Continue flow per context
    U->>A: Return to application upon completion
```

If the user lacks an email address or the user profile requires additional fields, completing that step first may be necessary. If using custom flows or federated user sources, verify actual behavior instead of assuming every user takes the exact same path.

### 8.1. Email Verified Status Is Not a Button to Bypass SMTP Errors

Administrators may have permission to modify verification status. Marking an account verified simply to bypass a delivery failure removes proof that the user actually received the link.

In the lab, test actual email sending, keep a user unverified, and complete the real flow. In production, update status manually only through a documented process with evidence and proper authorization.

### 8.2. Link Lifespan Limits

Verification links use action tokens with corresponding expirations. Choose an expiration long enough for receiving email without extending it arbitrarily.

Test these scenarios:

- Valid link belonging to the right user.
- Expired link.
- Action already completed previously.
- User email or status changed in the meantime.
- User opening the link in a different browser or session.

Messages may vary by context and version, but an invalid link must never produce permissions or state outside policy.

### 8.3. Email Changes and External Sources

When an email changes, determine who is responsible for verifying the new address. For federated users, emails may be managed or synced by an external source.

If configuring trust for email status sent by an identity provider, do so only when you understand the provider's assurance level and data mappings. Do not treat an arbitrary claim from an uncontrolled source as sufficient proof to mark an address verified.

## 9. Illustrative Configuration for an Internal Realm

Suppose an organization provisions employee accounts via a centralized process, wants to allow email login, and requires email verification before using relevant functions.

A subset of realm attributes could express this intent as follows:

```json
{
  "registrationAllowed": false,
  "registrationEmailAsUsername": false,
  "loginWithEmailAllowed": true,
  "duplicateEmailsAllowed": false,
  "editUsernameAllowed": false,
  "rememberMe": false,
  "verifyEmail": true,
  "resetPasswordAllowed": true
}
```

This illustrates relevant attributes, not a complete configuration to import over a live realm. Values must be checked against version capabilities and actual settings.

Rationale for choices:

- No self-registration because accounts are centrally provisioned.
- Keep separate usernames while allowing email as a login input.
- Disallow duplicate emails to reduce ambiguity in email-dependent flows.
- Keep Remember Me off initially.
- Require email verification once mail delivery is ready.
- Allow password recovery once the reset credentials flow and SMTP are verified.

When testing Remember Me, enable only that feature, set explicit session lifespans, and run a test matrix. Do not simultaneously change token lifespans, flows, and mappers if the goal is solely to observe cookies and SSO.

## 10. Repeatable Test Matrix

Prepare at least two lab users or states: one with a verified email and one with an unverified email. Use clean browser profiles for scenarios requiring fresh logins.

| Scenario | What to Observe |
|---|---|
| Correct username and credentials | Login proceeds per configured flow |
| Correct email when email login is enabled | Resolves the right account without colliding with others |
| User with unverified email | Prompted to complete action per policy |
| User with verified email | No unnecessary step repeated given current state |
| Misconfigured SMTP in lab | Observable error; email is not treated as verified |
| Expired verification link | Action cannot be completed using an invalid link |
| Remember Me unchecked | Standard session policy applies |
| Remember Me checked | Expected Remember Me cookies and session policy apply |
| Close and reopen browser | Compare both browser session restore behavior and server state |
| Exceed session idle or max | Session does not continue past configured limits |
| Application logout | Verify whether SSO terminates per desired flow |
| Change email | Observe verification status and data ownership per policy |

When testing timeouts, control background client activity such as refresh tokens. If the application continuously keeps the session alive, the user not touching the keyboard does not mean the server receives no activity.

A session created before enabling Verify Email or changing policies may not react like a fresh login. Do not assume flipping a toggle immediately revokes all existing sessions and issued access tokens. Separately verify requirements applying to existing sessions and tokens accepted by APIs.

## 11. Diagnosing Errors by Category

### User Cannot Log In with Email

Check login options, the actual email on the user, duplicate emails, the active realm, and the user source. Do not bulk-rename usernames before identifying the root cause.

### Remember Me Enabled but Still Prompts for Login

Check whether the user checked the remember box in the right flow, whether cookies were kept, whether the server session hit idle or max, and whether the client requested fresh authentication. Also check browser policies and logouts from other applications.

### Remember Me Unchecked but SSO Persists After Reopening Browser

Check browser session restore mechanisms, whether the profile was actually closed, and cookie state. Do not use this result to conclude Keycloak ignored session policy.

### Email Sends but Link Points to Wrong Hostname

Check public hostname and proxy configuration. Fix the URL generation source rather than asking users to manually edit addresses in emails.

### User Already Verified but Still Prompted for Action

Check the exact user, exact realm, remaining required actions, and data from federated sources. A custom flow or synced data can produce behavior different from initial assumptions.

### Forgot Password Works but Bypasses Desired Protections

Review the reset credentials flow, email channel, and authentication steps. Evaluate the entire account recovery path, not just the primary login page.

## 12. Configuration Completion Criteria

Administrators should be able to explain and demonstrate:

- Which identifiers users can enter and whether email uniqueness is required.
- Who can self-register, who can change usernames, and who can initiate password recovery.
- Which cookies and sessions Remember Me affects, and under what limits.
- That SMTP delivers mail and links use the correct HTTPS hostname.
- Which steps unverified users must complete before continuing.
- Which flow or trusted source establishes email verified status.
- How existing sessions and tokens are handled when policies change.

When these pieces are configured together, the login experience has clear boundaries: identifiers locate accounts, credentials and flows authenticate principals, sessions maintain state within time limits, and email verification adds proof of control over an email address. Each feature serves a distinct purpose and should be tested with its corresponding scenarios.