# AAL1

## Lesson Objectives

In the **Identity assurance** chapter, this lesson delves into Authentication Assurance Level 1 — AAL1. After studying it, you will be able to:

- Explain what AAL1 assures and what it does not automatically prove.
- Identify permitted authenticator types and why AAL1 is not just passwords.
- Describe protection requirements for a single-factor password flow under NIST SP 800-63B-4.
- Distinguish an authentication event, session, registered methods, and resource permissions.
- Analyze residual risks, conditions requiring additional authentication, and the impact of recovery or revocation.

## 1. What Is AAL1?

**AAL1 — Authentication Assurance Level 1** provides basic confidence that the authenticating party controls an authenticator bound to the account. This level permits single-factor authentication and also permits multi-factor methods. This lesson uses **NIST SP 800-63B-4** as its reference framework. [NIST SP 800-63B-4 — Authentication Assurance Level 1](https://pages.nist.gov/800-63-4/sp800-63b/aal/#authentication-assurance-level-1)

The central question is:

> Has the party signing in proven control of an authenticator that the service recognizes for this account?

AAL1 does not mean "just enter a username." The login name selects the account to authenticate; the system must also check evidence via an appropriate mechanism.

### End-to-End Example

A documentation reading portal has public content and allows users to save favorite article lists. Lan registers an account to keep reading preferences and bookmarks. Suppose the organization assessed impact and selected an authentication profile meeting AAL1 for this functional scope.

Lan logs in with a password over a protected channel. The portal checks the evidence, creates a session, and lets Lan manage only lists belonging to her account. When the portal adds higher-impact features, the organization must re-evaluate requirements; it must not keep the old level simply because a login screen already exists.

This is a hypothetical scenario for analysis, not a conclusion that every learning portal or data-saving feature suits AAL1.

## 2. Assurance Scope: Identifying the Right Account Differs from Knowing the Full Person

A sign-in event can prove control of an authenticator, yet does not automatically prove all real-world information about the user.

| Question | Which Responsibility? |
| --- | --- |
| Does the applicant match the claimed identity per the required process? | Identity proofing and enrollment |
| Does the current party control the authenticator bound to the account? | Authentication, including AAL requirements |
| Was the result from an identity provider transferred and verified properly? | Federation |
| Is the account allowed to read, modify, or administer the target resource? | Authorization |

For example, Lan's self-entered display name does not become real-world verified information just because her password authenticated successfully. Similarly, a successful login does not make Lan an administrator of the portal.

### AAL1 Is Not IAL1 or FAL1

Levels sharing the same digit do not infer one another. A system may need account authentication without needing to verify real-world identity in the same way another service does. If federation is present, receiving outcomes also carries separate requirements.

Each assurance type must be determined by service need, rather than assigning a generic "level 1" label and assuming all stages are resolved. [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

## 3. Which Methods Does AAL1 Permit?

AAL1 does not mandate passwords. Types listed by NIST include passwords, look-up secrets, out-of-band devices, single- or multi-factor OTP, and single- or multi-factor cryptographic authentication. Each type must still satisfy its corresponding requirements. [NIST SP 800-63B-4 — Permitted Authenticator Types](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

| Type | Conceptual Evidence | What Must Be Understood Correctly |
| --- | --- | --- |
| Password | Knowledge of an established secret | Simply having a password box does not satisfy AAL1 |
| Look-up secret | Ability to supply a secret from a properly held and managed set | Not synonymous with personal knowledge questions |
| Out-of-band | Control of an authenticator over a secondary channel per protocol | Not every code-receiving channel is accepted |
| OTP | Ability to generate or use one-time evidence from an authenticator | Must also control expiration, reuse, and attempt limits per type |
| Cryptographic authenticator | Proving ability to use a key in a protocol | A self-uploaded public key does not prove valid binding |
| Multi-factor authenticator | Using an authenticator with appropriate activation conditions | Can be used on services requiring AAL1; does not automatically elevate the entire system to another level |

### Do Not Relax Method Requirements Because the Target Level Is AAL1

For example, if using an OTP type requiring single-use enforcement, do not skip that control arguing "AAL1 does not mandate replay resistance at the level tier." General level requirements and individual authenticator requirements must be evaluated together.

### Things That Do Not Automatically Become Valid Authenticators

- An email address or phone number sent in a request.
- A `userId` field chosen by the browser.
- A familiar IP, geolocation, or low risk score.
- An old cookie simply because the user selected "remember browser."
- Answers about personal information that many people might know.

These values can assist routing, context, or session management by design, yet do not replace necessary authentication evidence.

## 4. One Factor Does Not Mean One Step, One Device, or One Screen

With a password used alone, evidence falls into the knowledge category. Another PIN also sent to the server as a second secret does not automatically turn the process into two distinct factors.

Conversely, a cryptographic authenticator activated locally by a PIN or appropriate biometrics can utilize multiple factors within a single device. One must look at the actual mechanism rather than counting screens.

### Two Layers of Information to Separate

```text
Account configuration:
    Lan has registered a password and another authenticator.

Current login event:
    Lan only used the password flow permitted by the application.

Conclusion:
    do not record that the second authenticator was used
    merely because that authenticator exists in the profile.
```

An `mfaEnabled` flag typically describes configuration as defined by the product. It is insufficient to prove a specific access event executed MFA or possesses phishing resistance.

AAL1 also does not forbid an organization from offering stronger options. Offering an option and requiring its use for specific actions are two different decisions.

## 5. Single-Factor Password Example Under SP 800-63B-4

Passwords are a familiar example for AAL1, yet setup, verification, and storage must all be inspected. This section focuses on memorized secrets sent to a verifier for checking, not PINs used solely locally to unlock an authenticator.

NIST SP 800-63B-4 requires passwords used as a single-factor mechanism to be at least **15 characters** long; it does not enforce mandatory character-class composition rules or periodic password changes without evidence of compromise. When evidence of compromise exists, change must be forced. [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#password-verifiers)

### 5.1. Length Is Not the Entire Protection

Suppose a portal requires long passwords yet allows unlimited guesses. An attacker can still guess online or use passwords leaked from other services. If the portal stores plaintext, a data breach immediately exposes user secrets.

Therefore, checking one length condition does not prove the entire flow satisfies AAL1. Other protection layers must be examined, including rules rejecting common or compromised secrets, rate limiting, and proper storage.

### 5.2. Rejecting Easily Guessed Secrets

In the example, a long password that is commonly used or appears in compromised-secret sets should not be accepted simply for exceeding the character threshold. Blocklist mechanisms reduce choices attackers readily try.

Rejection notices should help users choose a different secret, without encouraging simple single-character pattern substitutions. Arbitrary rules like banning all spaces or forcing monthly changes can also push users toward hard-to-remember yet predictable variations.

### 5.3. Verifier-Side Protection

An implementation must use salted, appropriately costly password hashing to resist offline guessing; do not use plain fast hashes or reversible encryption as standard password storage. The portal must also effectively limit failed authentication attempts per account. These are responsibilities stated in verifier requirements. [NIST SP 800-63B-4 — Password Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

In application design, properly maintained authentication components or libraries should handle these tasks. An example snippet calling `verifyPassword` is not a complete implementation of hashing algorithms or rate-limiting mechanisms.

### 5.4. Helping Users Use Secrets Properly

Password managers and autofill capabilities help users maintain unique secrets per service. Interfaces should not block such tools merely out of treating manual typing as a security signal.

Also do not log passwords into error logs, behavioral analytics data, or request tracing systems. Protecting the account store loses effectiveness if the same secret is copied into a less controlled log store.

## 6. Transport Channels and Session Protection Must Not Be Skipped

AAL1 requires authentication communication over a protected, server-authenticated channel, alongside related cryptographic requirements. This is not a level permitting transmitting secrets over arbitrary paths. [NIST SP 800-63B-4 — AAL1 Requirements](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

In a web example, the application must configure protected channels and validate certificates properly. Redirecting to a secure page after already submitting a password over an unprotected path does not undo the secret's potential exposure.

### Path from UI to Verifier

If the application uses proxies, gateways, or an intermediate backend, define where secrets are received, which path forwards them, and which components have permission to read the data. Do not assume all internal hops are secure merely because an external hop uses HTTPS.

### TLS Does Not Automatically Make Passwords Phishing-Resistant

A user can still enter a password into a fake site with its own HTTPS connection. Protecting the channel to a website does not by itself prove that website is the exact party the user intended to use.

Therefore, "having HTTPS" and "having a phishing-resistant protocol" are two distinct properties. AAL1 does not guarantee eliminating phishing risk simply because the transport channel is valid.

## 7. Authentication and Access Flow in the Example

```mermaid
sequenceDiagram
    actor Lan as Lan
    participant Browser as Browser
    participant Verifier as Authentication verifier
    participant Accounts as Accounts & verification data
    participant Session as Session management
    participant API as Bookmarks API
    Lan->>Browser: Enter login credentials
    Browser->>Verifier: Send evidence over protected channel
    Verifier->>Verifier: Apply attempt rate-limiting
    Verifier->>Accounts: Look up and check evidence per mechanism
    Accounts-->>Verifier: Result and account status
    Verifier->>Session: Create session from accepted outcome
    Session-->>Browser: Protected session token/cookie
    Browser->>API: Request to view bookmarks
    API->>Session: Validate session and extract principal
    API->>API: Restrict data per principal's permissions
    API-->>Browser: Permitted bookmarks
```

The diagram depicts the success path. When evidence is wrong, the account cannot be used, or conditions are unmet, the application must halt at the proper point instead of creating a session and merely hiding UI elements.

### Responsibility Separation Pseudocode

```text
function loginWithPassword(request):
    requireProtectedAuthenticationChannel(request)
    attempt = checkAndTrackAttemptPolicy(request)
    account = lookupAccountForAuthentication(request.loginName)

    result = passwordVerifier.verifyWithAccountProtection(
        account,
        request.password,
        attempt
    )

    if result is not accepted:
        recordSafeAuthenticationFailure(attempt)
        return genericAuthenticationFailure()

    requireAccountPermittedToAuthenticate(account)
    context = establishContextFromAssessedPasswordFlow(account, result)
    session = sessionService.createProtectedSession(account.id, context)

    recordAuthenticationSuccess(account.id, context)
    return sessionService.createClientResponse(session)
```

This is responsibility pseudocode, not complete implementation code or an AAL1 certification. Verification functions must handle non-existent accounts, wrong data, and retry throttling, avoiding inadvertently leaking information via response differences or processing behavior.

`establishContextFromAssessedPasswordFlow` denotes that the application relies on a defined and evaluated flow. Do not attach an AAL1 label to any arbitrary request with a matching password while skipping system conditions.

## 8. AAL1 Sessions and Reauthentication

After authentication, a session may be used to maintain interaction. Holding a session secret does not mean the user re-presents an authenticator on every request. A session must not be treated as having higher assurance than the authentication event it is based on. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/)

### 8.1. Overall Timeout Differs from Inactivity Timeout

- **Overall timeout** limits the duration from authentication or reauthentication, even if the session remains active.
- **Inactivity timeout** handles idle periods without user activity per policy.

For AAL1, NIST requires defining an overall reauthentication timeout and recommends no more than **30 days**. An inactivity timeout may be applied but is not mandatory at this level. [NIST SP 800-63B-4 — AAL1 Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

Do not interpret this as "every application should keep sessions for 30 days" or "AAL1 never needs a timeout." Applications may require shorter durations based on environment and impact. Mandatory, recommended, and optional terms carry distinct meanings.

### 8.2. Remembering a Browser Does Not Replace Authentication

In the example, an old cookie can maintain a session still valid by design. It is not by itself evidence of a fresh authentication event. Once the session exceeds its usage conditions, looking like a familiar device is insufficient to skip necessary processes.

Expiration must be enforced on the authoritative side, not merely by setting an expiry date in the browser. If the backend still accepts a revoked session identifier, clearing cookies in the UI does not protect against directly sent requests.

### 8.3. A New Token Does Not Mean the User Was Just Present

An access token or refresh token can persist beyond direct user interaction. Issuing a fresh token must not be taken as a conclusion that Lan just re-entered a password or completed another authentication step.

Applications need to separate authentication time, token issuance time, and session start or refresh time. These values serve different purposes.

## 9. What Risks Remain at AAL1?

AAL1 does not require every transaction to possess phishing resistance, replay resistance, or authentication intent at the level tier. However, requirements of the specific method in use must still be followed. Do not use the AAL1 label as an excuse to skip necessary protocol checks.

| Illustrative Risk | Why Care Remains Necessary | Related Protection Layer |
| --- | --- | --- |
| Password leaked at another service | Attackers can reuse secrets if users recycle them | Unique secrets, blocklists, monitoring, and login controls |
| Online guessing | Many values can be tried if unthrottled | Attempt limiting and appropriate account handling |
| Offline guessing after store breach | Request limits no longer stop guessing on a copy | Offline-resistant password storage |
| Phishing | Users can submit secrets to an impersonator | Choosing phishing-resistant protocols or higher requirements where appropriate |
| Session hijacking | Session secrets can be used without knowing the password | Protecting sessions, devices, channels, and revocation |
| Abused recovery | Authenticators can be swapped to take account control | Recovery processes and credential change controls |
| Overly broad permissions | Legitimate logins can still read or alter too much | Least privilege, RBAC, ABAC, and resource checks |

The table is an analysis for application design, not a list of every threat. Choosing AAL1 is a decision accepting a baseline assurance level per need, not an assertion that accounts can no longer be compromised.

### Behavioral Risk Does Not Automatically Become a Factor

A familiar IP address can reduce suspicion, yet an attacker can also use a compromised device or network. Risk scores can prompt an application to require extra checks; they do not prove an authentication factor the user did not perform.

## 10. Email Verification, Login Codes, and Recovery Must Not Be Arbitrarily Merged

### 10.1. Codes via Email Are Not Implicitly Valid Out-of-Band Authentication

NIST SP 800-63B-4 does not permit using email as an out-of-band authentication channel. This rule distinguishes it from codes used to confirm an email address or recovery codes, which are workflows with separate purposes and requirements. [NIST SP 800-63B-4 — Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#out-of-band-authenticators)

Therefore, do not declare a login flow satisfies AAL1 simply because it emails a code and calls that code an OTP. One must check whether that method belongs to an accepted type and meets the chosen framework's requirements.

In the documentation portal example, confirming email at signup may serve contact or enrollment completion per policy. That outcome does not substitute for subsequent password authentication.

### 10.2. Biometrics Are Not an AAL Labeling Shortcut

An application having images or facial recognition features does not automatically prove it uses an accepted authenticator. One must know which mechanism biometrics participate in, whether it binds to a physical authenticator, and what the verifier actually verifies.

Similarly, two confirmation screens or a question about personal history cannot count as suitable authentication methods simply because they appear before the home page.

## 11. After AAL1 Login, the Application Must Still Authorize

In the documentation portal, Lan may only read and edit her own bookmark lists. The API should not take `userId` from a parameter and treat it as the caller.

```text
function getMyBookmarks(request):
    session = requireAcceptedSession(request)
    principal = session.verifiedPrincipal
    requireAccountAndMembershipActive(principal)

    return bookmarkRepository.listWithinAllowedScope(principal.id)
```

This is data-scope pseudocode, not a full session management implementation. If an administrative API exists to read others' lists, that is a separate action requiring corresponding permissions and conditions.

### Distinguishing Three Outcomes

| State | Example |
| --- | --- |
| No valid access context | Session expired or evidence rejected |
| Has session but lacks permission | Lan is not allowed to read Minh's lists |
| Has permission but lacks required auth context for action | A sensitive feature requires a stronger flow or fresher authentication |

These states can lead to different behaviors: prompting sign-in, denying, or initiating additional authentication. Lacking permissions should not be solved by simply prompting to re-enter the same password and then allowing access.

### Roles Are Not Authentication Levels

An account with an admin role does not automatically possess a higher AAL. Conversely, a session using a strong method does not automatically grant an admin role. RBAC and ABAC must explicitly enforce action, organization, resource, and business condition scopes.

## 12. AAL1 in SSO, Federation, and OAuth/OIDC

An application does not need to check passwords directly when using an identity provider — IdP. There, the verifier role at the identity system executes authentication, while the application receives results via protocols and trust relationships.

The application still needs to determine which subject the result refers to, which process occurred, and whether that context meets its requirements. Client-asserted data like `aal=1` or `loginSuccess=true` is not trustworthy evidence.

### SSO Does Not Elevate Levels Automatically

Lan signs in at one application and opens another. If SSO reuses an existing session, the second application must understand the transferred context rather than treating skipping the password prompt as a stronger or fresher authentication.

OIDC adds an identity layer over OAuth 2.0; access tokens serve resource access per their purpose. Receiving a token does not by itself fully describe the authentication level. Contextual claims must carry meanings agreed upon by the parties and be properly verified.

### Sessions at Different Parties Have Separate Lifecycles

An IdP session and an RP session do not automatically share the same expiration time. When the application requires reauthentication, the IdP issuing a new response from an old session does not prove the user just re-performed the necessary process. NIST requires examining session management separately in federation. [NIST SP 800-63B-4 — Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b/session/#reauthentication)

In the example, the application must record context from an accepted source and enforce its own policy. One should not infer an assurance level based solely on a provider name or login logo.

## 13. Enrollment, Recovery, and Revocation

Authenticators must be bound to the right account and managed across addition, loss, replacement, and revocation. These events are handled in the authenticator lifecycle, not solely in the login check function. [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/)

### 13.1. Enrolling on the Right Account

If an unauthorized person can set a password on Lan's account, the verifier may validate that password accurately, yet account control has already been altered.

Therefore, creating, changing, and binding authenticators must be protected. In administrative actions, distinguish the acting actor from the target account, while checking management scope.

### 13.2. Recovery Is Not Just Regaining the Login UI

A recovery process can help Lan enroll a new authenticator when she can no longer authenticate. The system must have acceptance conditions, exception handling, and appropriate notifications; do not skip all checks simply because a user knows a name or contact address.

Having a recovery channel does not turn that channel into a normal sign-in method. Each flow's proper purpose and requirements must be maintained.

### 13.3. Revocation Must Address Active Access Paths

When a password is suspected compromised, handling may involve changing secrets, inspecting sessions, and checking other authenticators. Simply changing a password does not prove all previously issued sessions or tokens stopped working.

When Lan's usage need ends, the account or membership must be handled within the appropriate scope. For organizations, Joiner, Mover, Leaver flows must propagate changes to enforcement points, not merely update a user directory list.

## 14. When Must You Re-Evaluate or Require Higher Levels?

AAL1 is not a fixed choice for a product's entire lifespan. Organizations must re-evaluate when data, actions, user groups, or impact change.

In the hypothetical documentation portal, the following changes could trigger new requirements:

- Adding private data carrying significant impact if exposed.
- Allowing changes to trust configurations, granting permissions, or managing other people's accounts.
- Adding operations capable of affecting multiple people or organizations.
- Explicit phishing-resistance requirements for a group of accesses.
- Expanding an account's permissions beyond the originally evaluated scope.

These changes are reasons to review requirements, not an automatic lookup table mapping a feature to a specific AAL.

### Step-Up Must Be Verified

If an action requires a higher context, the application may prompt for an additional or different authentication flow. After completion, verify the outcome meets the required profile and remains fresh per policy, then re-evaluate permissions before executing.

```text
Existing session accepted for basic features
    -> request sensitive action
    -> check permissions and authentication requirements
    -> execute step-up if needed
    -> verify outcome
    -> re-check conditions and execute action
```

Do not elevate a session label just because an MFA screen was displayed. User cancellation, provider failure, or invalid results can all prevent the action from proceeding.

### Workloads Do Not Automatically Inherit the Initiator's AAL

A job created by Lan may run after Lan leaves the application. Workload identity and Lan's context must be managed separately. A workload authenticating with a key or fetching a new token does not prove Lan just performed a fresh authentication.

## 15. Auditing and Explainability of Outcomes

Useful logs must distinguish authentication results, session establishment, and executed actions. Example internal structure:

```text
actor: user-781
flow: assessed-password-login
result: SUCCESS
authenticationTime: recorded authentication timestamp
sessionRef: appropriate internal reference
policyVersion: policy version
requestId: correlation ID
```

This is illustrative data, not a standard claim or certification label. If a system records an assurance level, there must be a basis regarding the evaluated flow and configuration, rather than appending a static string to every successful event.

Do not log passwords, codes usable for authentication, cookies, or full bearer tokens. Logs also require protection of access rights and integrity.

Operations must distinguish wrong evidence, locked accounts, dependency failures, expired sessions, and missing resource permissions. Lumping everything into "login failed" can destroy the ability to find the root cause.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| AAL1 is any screen with username and password | Must meet flow, verifier, method, and session requirements |
| AAL1 only permits passwords | Many authenticator types are permitted, including multi-factor methods |
| A long enough password satisfies all of AAL1 | Storage, attempt throttling, transport, and related requirements also apply |
| AAL1 needs no cryptographic protection because it is basic | Channels and mechanisms still carry corresponding protection requirements |
| Sending a code via email is implicitly AAL1 | Must inspect the exact method type; NIST prohibits email as out-of-band authentication |
| Two knowledge secrets are always MFA | Two pieces of evidence in the same category do not become two factors |
| A "remember browser" cookie is a new factor | Must distinguish maintaining a session from authentication |
| Sessions can extend forever if the user keeps clicking | Activity does not replace reauthentication per overall timeout |
| AAL1 proves the user is the claimed real-world identity | Identity proofing is a different responsibility |
| Valid login lets you read all data | Permissions on each resource must still be enforced |

## 17. End-to-End Example: Documentation Portal Expanding Features

Initially, the portal allows Lan to manage personal bookmarks over public content. The hypothetical organization selected and evaluated a password flow suitable for AAL1 for this scope.

The system protects password setup, uses an appropriate channel, checks evidence, limits failed attempts, and creates sessions with a lifecycle. The bookmarks API determines the principal from a valid session, not taking the caller from a self-asserted `userId`.

Later, the portal adds an admin area capable of assigning roles and altering login configurations. The design team does not treat an existing basic session as sufficient simply because Lan was granted a new role. They evaluate requirements for the new functions and set corresponding authentication policies.

When Lan accesses a sensitive operation, the application checks permissions within the target scope, requires the necessary context, and verifies outcomes before executing. If Lan only holds a basic session or authentication is no longer fresh per policy, the operation is not performed.

When Lan's password is discovered compromised, operations handle the authenticator and related sessions per process. Logs link login events, sessions, and operations, rather than assuming a password change resolved all prior accesses.

The example shows AAL1 is meaningful when tied to service scope, a protected process, and an observable lifecycle, rather than merely a UI choice.

## 18. Questions When Describing an AAL1 Flow

When surveying or designing, determine:

- What assurance level does the service require, and based on what impact?
- What type is the authenticator, and via which process is it bound to the account?
- Does the verifier execute full checks and protections for that type?
- If using single-factor passwords, under which standard version is the policy set, and have other protection layers been defined?
- Which channel receives, processes, and forwards secrets; which components have permission to read the data?
- How are sessions created, expired, reauthenticated, and revoked?
- Are fallback paths, federation, and recovery distinguished per their proper purposes?
- After login, where are data scopes, memberships, and permissions still enforced?
- When features become more sensitive, how does the application re-evaluate and require suitable context?

These answers help place AAL1 properly in an IAM platform: a baseline authentication assurance level with concrete requirements, coordinating with session management, identity lifecycle, least privilege, and auditing.
