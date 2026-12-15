# Required Actions vs. Authentication Steps

One user enters the right password yet is not returned to the application because Keycloak requires changing the password or configuring OTP. Another user sees an OTP form to prove possession of an already-registered factor. Both experiences can present screens for entering a code or password, yet they solve two different tasks.

An **authentication step** helps establish or verify identity within an authentication flow. A **required action** demands the user complete an account action before continuing the process applying that action, such as updating a password, verifying email, or enrolling a credential.

This distinction matters when designing MFA, onboarding, credential management, and SSO experiences. Treating the enrollment of a new factor as proof that the user already possessed that factor beforehand can make a policy weaker than what the operations team thinks it is enforcing.

This lesson applies to Keycloak as a centralized identity platform, independent of the language or framework of the integrating application.

## 1. Two Different Security Questions

An authentication execution typically answers questions such as:

- Does the sender know the password of the identified account?
- Did the sender prove possession of a registered credential?
- Does the current SSO session satisfy conditions to continue?
- Has this authentication branch fulfilled its obligations?

Required actions typically answer different questions:

- Are there mandatory account tasks left for the account to complete?
- Must the password be changed per policy?
- Does the email need verification?
- Must the user register an authentication method or complete profile details?

They can cooperate within the same login attempt. An execution succeeding does not mean the whole process is finished; Keycloak can still require account actions before returning the normal authentication result to the application.

### Comparison Table

| Aspect | Execution in Authentication Flow | Required Action |
|---|---|---|
| Primary role | Performs a step of authentication policy | Completes an account obligation or operation |
| Structure | Resides inside flow/subflow | Belongs to required action mechanism and related state |
| Control | Requirement, order, branch, and execution config | Enable provider, assign to user, trigger policy, or action request |
| Examples | Cookie, password form, OTP Form | Update Password, Configure OTP, Verify Email |
| Frequency | Per path of each authentication attempt | Per persisting condition or specific action request |
| After success | Step or branch completes its responsibility | Action is completed; may be required again if a new cause arises |
| Proof | Depends on credential and executed mechanism | Depends on action; does not default to adding an auth factor |

The word Required in an execution's `REQUIRED` requirement and the phrase Required action share the linguistic meaning of "mandatory," but they are not the same type of configuration.

## 2. Position in the Login Lifecycle

In a typical browser flow, the stages can be pictured as:

```mermaid
flowchart LR
    A[Login request] --> B[Authentication flow]
    B --> C[Identity satisfies auth steps]
    C --> D[Evaluate and execute required actions]
    D --> E[Satisfy conditions of login attempt]
    E --> F[Return protocol response to application]
```

This diagram is a conceptual model. Paths such as email action tokens, registration, or application-initiated actions can enter a different workflow than the pure password login example.

With standard OIDC Authorization Code Flow, the application should process the login result only when Keycloak has completed the necessary steps before returning an authorization code for that flow. A user merely passing the password form at Keycloak is not a signal for the app to create a session from an intermediate state.

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant K as Keycloak
    A-->>U: Redirect to OIDC login request
    U->>K: Start authentication
    K-->>U: Credential entry form
    U->>K: Prove identity
    K->>K: Evaluate applicable required actions
    K-->>U: Prompt to change password or complete action
    U->>K: Complete action
    K-->>U: Redirect to callback with OIDC result
    U->>A: Login callback
    A->>K: Exchange authorization code per protocol
    K-->>A: Tokens if request is valid
```

Distinguishing the two milestones helps explain "entered the right password yet cannot get into the app." That can be Keycloak enforcing account policy, not rejecting the password.

## 3. How Are Required Actions Triggered?

### Assigned to a Specific User

An administrator can add an action to an account's Required User Actions list. For example, a new account receives an initial password and must change it before continuing use per policy.

Actions must be understood within the context of the managed user and realm. Assignment to one user is not proof that all other users are subject to it.

### Set as Default Action for New Users

In the Required Actions area, Keycloak has an option to mark an action as default. Documentation describes this option for the first login of **new users** created through supported paths, such as adding a user or self-registration. It is not an automatic retroactive assignment to all existing accounts. [Required actions in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

If the organization wants to apply an action to existing accounts, an assignment plan or appropriate trigger policy is needed. For other user creation paths like brokering, data import, or custom provisioning systems, test actual behavior instead of inferring from one checkbox.

### Policy Self-Detecting Need

Some actions can trigger during policy evaluation even if an administrator did not manually add them to the account list. Examples include password change required by password age policy or completing missing required profile attributes.

Thus, if the account screen shows no pending item yet the user is still prompted to complete an action, check policy conditions as well. Clearing a pending item does not necessarily remove the underlying cause triggering the action again.

### Application-Initiated Action

An application can ask the user to perform an action at Keycloak, such as clicking "Change password" in account settings. This is an Application Initiated Action, commonly abbreviated AIA.

AIA creates an intentional interactive request, not a way to turn arbitrary application APIs into credential management screens. Use supported mechanisms and libraries to redirect to Keycloak.

## 4. Enabling a Provider Differs from Applying an Action

A required action can involve several configuration aspects:

| Aspect | Meaning to Check |
|---|---|
| Provider enabled | Action type is available and allowed to execute in the realm |
| Set as default | Applies by default to new users per supported behavior |
| Assigned to account | Specific account has a pending obligation |
| Trigger policy | Does account state automatically generate a requirement? |
| AIA | Is there an application request for this interaction? |

Simply enabling Configure OTP does not prove every user must enroll OTP on their next login. Conversely, an action can appear due to policy even if not manually assigned beforehand.

Do not treat disabling a provider as a generic fix for incomplete account errors. You need to know why the action exists, who must complete it, and what the completion criteria are. If the goal is removing a specific obligation in a lab, change the right scope rather than altering the entire realm to mask the cause.

The ordering of required actions also needs to be reviewed according to its own mechanism. They are not new rows automatically inserted right after OTP in the authentication flow tree. When an action depends on another state, test their coordination instead of inferring from display order in the user's list.

## 5. Example 1: Verifying a Password vs. Changing a Password

Suppose a user receives an initial password that must be changed.

### Password Authentication Step

The password form execution verifies submitted information per the flow's authentication mechanism. If data is invalid, the user has not passed that authentication step.

### Password Change Required Action

After satisfying appropriate authentication, the user is prompted to set a new password. Keycloak validates password policy and updates the credential per the action workflow.

The two operations are related but do not replace each other:

```text
Prove current credentials
        ↓
Complete password change requirement
        ↓
Continue login attempt once other conditions are met
```

A screen for entering a new password does not by default prove the sender knows the old password. Whether re-authentication is needed and how it happens depends on the action entry path, session state, and applicable policy.

Similarly, setting `UPDATE_PASSWORD` as a required action does not mean every future login must change the password. Once completed, the action may not be prompted again until a new assignment or policy condition arises.

If a user changes their password and keeps getting prompted in a loop, check the update outcome, action state, trigger policies, and redirect paths; do not add a new password execution to Browser flow just to treat an undiagnosed loop.

## 6. Example 2: Configure OTP vs. OTP Form

This is the pair most easily confused when designing MFA.

### Configure OTP: Enrolling a Credential

The user receives the configuration needed to set up an authenticator app, then completes required verification checks so Keycloak saves the credential. The goal is creating a method usable for subsequent appropriate authentications.

### OTP Form: Using a Credential to Authenticate

The user enters a code matching the credential linked to the account and Keycloak verifies it inside the authentication flow. The goal is proving possession of the required method at the time of authentication.

### Why Does This Difference Affect Assurance Level?

If a user merely knows a password and is allowed to self-enroll a new OTP right in that attempt, completing enrollment does not prove they possessed **an independent previously registered factor**.

The enrollment process may still require entering a code to verify the new setup, yet that proof differs from requiring a credential issued by the organization or registered prior to the evaluated event.

Policy examples to distinguish:

| Intent | What Needs Designing |
|---|---|
| Invite user to enroll OTP on first time | Appropriate required action and enrollment workflow |
| Require using registered OTP on login | OTP execution inside suitable authentication branch |
| Users without OTP cannot access sensitive client | Corresponding deny branch and conditions or credential issuance policy |
| Allow OTP enrollment after initial auth | Explicitly accept onboarding model and check first factor |
| Protect adding or replacing factors | Appropriate re-authentication policy and assurance level |

Some second-factor authenticators set to Required can trigger credential setup if the user lacks one. Hence, seeing OTP Form Required in the tree is not enough to conclude "accounts without OTP are definitely denied." Test both accounts with and without credentials. [Notes on credentials in Keycloak authentication flows](https://www.keycloak.org/docs/26.8.0/server_admin/).

## 7. Example 3: Verify Email vs. Email Authentication

Verify Email requires completing email address verification per Keycloak's policy and mechanism. It can provide proof that the actor controlled the mailbox at the time the action was completed.

That does not automatically make email a factor asked on every login. Verified email status and authenticating a new login are two separate things.

Example:

```text
First time:
  Authenticate per flow
  Complete Verify Email
  Account records verified email per workflow

Next time:
  Authentication flow applies to the new request
  Does not automatically generate an email challenge just because Verify Email ran once
```

If you want users to authenticate via email code every time or in risky situations, a mechanism designed for that purpose is needed. Do not treat Verify Email as a repeating default MFA step.

Similarly, Update Profile requests updating profile data; Terms and Conditions requests accepting terms. Those actions carry business value but do not inherently add proof of possessing a login factor.

## 8. Application Initiated Action: Can Start When SSO Already Exists

For OIDC clients, Keycloak supports requesting an action via the custom parameter `kc_action`, such as `kc_action=UPDATE_PASSWORD`. This is a Keycloak extension, not a universal standard OIDC parameter. Users can cancel an AIA; Keycloak can return `kc_action_status=cancelled` per supported flow. [Keycloak Application Initiated Actions](https://www.keycloak.org/docs/26.8.0/server_admin/).

Conceptual example on the application side:

```text
User opens Account Settings page
        ↓
Clicks Change Password
        ↓
Application constructs valid OIDC request requesting action UPDATE_PASSWORD
        ↓
Keycloak checks session and requires re-authentication if policy demands
        ↓
User completes or cancels action
        ↓
Application handles return trip and updates UI appropriately
```

Do not manually piece together a URL lacking state checks, redirect URI, or protections handled by the OIDC library. The action parameter only adds interaction intent; it does not replace request binding and callback verification mechanisms.

### SSO Does Not Mean Actions Always Execute Immediately

A user with SSO might not need to re-enter credentials during normal login, yet an action modifying credentials may require re-authentication. Check authentication freshness policies and requirements of the specific action.

Do not assume "AIA always prompts for password again" or "AIA always uses SSO silently." Behavior also depends on policy, session state, and required authentication level.

### Cancelling AIA Differs from Bypassing a Mandatory Required Action

If a user initiates an action from the app and cancels it, the app must know it was cancelled. Do not display "Password changed successfully" just because the callback was reached.

Conversely, an obligation still mandatory to complete the login attempt cannot be bypassed by the app accepting any request at the callback page. The app must process valid protocol outcomes, never treating having passed an intermediate screen as a successful login.

## 9. Required Actions Are Not a Mechanism to Revoke Active Sessions

Suppose user U already has an app session A and a valid access token. An administrator adds a required action to U. Do not assume:

- Session A's cookie immediately disappears.
- All API requests using the old token are immediately rejected.
- Apps on other devices immediately redirect to the action screen.
- Every refresh automatically displays an interactive page.

Required actions are primarily processed along suitable interactive paths. If business requirements demand stopping current access immediately to force completion of an obligation, design session management, revocation or access blocking, and routing the user into an interactive flow.

The requirement can be split into two parts:

```text
Part A: account obligation
  which action must the user take, when, and what are completion criteria?

Part B: existing access rights
  can old sessions/tokens continue to be used, for how long, and who decides?
```

This separation is especially critical when using Keycloak across multiple apps, multiple devices, or APIs verifying JWTs locally. A flag on an account does not automatically propagate as a new decision to every stateful system.

## 10. Non-Interactive Flows and Interactive Actions

Required actions usually need user interaction in an appropriate environment. A request using username and password to fetch tokens directly lacks the ability to show Verify Email or Configure OTP pages.

Keycloak documentation notes that Direct Grant does not support interactive flows such as self-registration or required actions. Do not treat an error from an account with pending obligations as a reason to delete realm-wide policies. Use appropriate login paths and action completion flows. [Direct Grant limitations in Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

For service accounts, first define the machine identity model accurately. Account obligations meant for humans cannot be resolved by expecting a process to click through an OTP setup page. Service account policies and user onboarding policies are two distinct problems.

With SAML, account required actions in Keycloak and returning authentication outcomes still need evaluation via appropriate browser paths, but `kc_action` is not directly applied as if it were standard SAML. The AIA described above applies to OIDC clients.

## 11. Selecting the Right Mechanism from Business Requirements

| Requirement | Mechanism to Examine First |
|---|---|
| User must enter password to prove identity | Authentication execution in flow |
| Must use existing second factor per policy | Appropriate MFA execution and branch |
| New accounts must create OTP | Required action and credential issuance workflow |
| User must change temporary password | Required action and related credential state |
| Profile lacks mandatory attributes | Profile policy and data completion action |
| User clicks Change Password while on SSO | Account Console or supported AIA |
| Force stopping access from all active sessions | Session management and token/API policies |
| Block users lacking role from accessing resources | Authorization decision at the right enforcement point, not just an account update action |

A required action can be part of a larger solution, but should not be assigned responsibilities it does not perform. For example, making a user click terms acceptance does not replace API role checks; forcing OTP configuration does not guarantee old sessions achieved MFA.

## 12. Testing to Distinguish Both Behaviors

A useful test suite observes state both before and after the action:

| Test Case | What to Verify |
|---|---|
| New user with default action | Is it prompted on the chosen creation and login paths? |
| User existing before enabling default action | Is it actually applied or absent new obligation? |
| User assigned Update Password | Entering correct old password does not complete login while action remains mandatory |
| Completing action successfully | Account state and return trip reflect right result |
| Abandoning action | Opened screen is not treated as completed obligation |
| No OTP | Does system enroll, skip, or deny per policy? |
| Has OTP | Does execution actually verify the needed credential? |
| Prior SSO exists | Does action apply and require re-authentication per policy? |
| Cancel AIA | UI distinguishes cancellation from success |
| Account has pending action in non-interactive path | Clean error handling, policy not dropped |
| Assigning action while user has app session | Impact on old sessions/tokens evaluated separately |
| Self-retriggering policy | Do not confuse reappearance with state-saving bug |

When diagnosing, collect request type, realm, client, effective flow, credential state, required actions, and protocol result. Do not log passwords, OTPs, setup secrets, or email tokens.

The accurate way to read behavior is determining whether the user just **proved identity**, is **setting up or updating account data**, or has **completed all conditions to continue logging in**. Those three milestones can occur inside the same experience, yet they provide different outcomes and evidence.