# Account Recovery Journey Entry Points

## 1. What Role Does a Recovery Entry Point Play?

**A recovery journey entry point is where a user starts or resumes a request to regain control of an account when they cannot use an authentication factor as expected.** It can be a "Forgot password" link, a "Can't use this method" option, an official support page, or a link to continue an already created request.

In the Recovery Journey chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, entry points need to serve lost passwords, MFA, passkeys, and authenticators alike. The goal is to help users find an appropriate resolution path while not creating a shortcut for someone else to take over the account.

A good entry point should answer three questions:

1. What problem is the user facing, and which capability do they want to recover?
2. What does the system reliably know about the account, session, and request?
3. What next step is permitted by policy in that context?

Being able to open the recovery page does not prove the visitor is the account owner. Entering the right email does not grant permission to change the password either. The entry point only receives the intent, establishes the initial context, and guides the user to the appropriate verification step.

For example, someone clicks "Lost phone" on the MFA screen. The system knows that person is passing through a certain sign-in context, but it cannot yet conclude they are allowed to remove MFA, change the recovery email, or create a full session. Those permissions require separate decisions based on evidence and policy.

## 2. Distinguishing Start, Continuation, and Incident Reporting

Different locations can lead to the account help area, but they do not carry the same meaning:

| Entry point type | Primary function | What must not be inferred |
| --- | --- | --- |
| Help discovery | Explains options when unable to sign in | That the viewer has already created a recovery request |
| Request initiation | Receives the goal and minimal data for processing | That the account has been verified or modified |
| Request continuation | Brings a holder of valid context or evidence back to the right step | That all recovery permissions have already been granted |
| In-session management | Handles lost authenticators or adds backup options within a session context | That the current session is strong enough for every security change |
| Reporting unauthorized changes | Receives signals of suspected compromise for incident handling | That the reporter is authorized to reset the entire account |

A link in a password reset email is usually a continuation point for an existing request. An "I didn't request this change" page is an incident reporting point. The two should not be combined into a single button that immediately grants account management permissions.

Similarly, a "Sign in again" link after a session expires may still only lead to the normal authentication flow. Only when the user can no longer use an authentication factor should the system present an appropriate recovery option.

This distinction keeps product messaging accurate: "Request received" differs from "Verified," and "Instructions sent" differs from "Completed."

## 3. Common Entry Points

### 3.1. From the Password Sign-In Screen

The "Forgot password" link should be easy to find where users enter or choose password authentication. This entry point typically accepts an account identifier and then applies policy to decide which channel can be used to send instructions.

This request should not by default also allow:

- Removing enrolled MFA.
- Changing the recovery email or phone number.
- Enrolling a passkey chosen by the requester.
- Signing out all devices solely because a public form was submitted.

If a user successfully resets their password but still lacks MFA, the system needs to give them a next path with the proper scope. It should not silently drop MFA to turn a password reset into a successful sign-in.

### 3.2. From the MFA Challenge Screen

A user may remember their password but lose their phone, security key, or remaining backup codes. A "Can't use this method" option should appear at the MFA step so they do not have to go back and look for a password reset form that does not solve the actual problem.

First, the system can let them choose another still-valid factor if policy allows. Using an already enrolled factor to complete sign-in is not necessarily an account recovery event.

Only when a factor needs to be replaced or re-configured does the request enter the corresponding recovery branch. The context of having entered the correct password can be used according to policy, but it is not sufficient on its own to waive the additional factor requirement.

### 3.3. From the Passkey Sign-In Experience

An unsuccessful passkey operation can occur because the user dismissed the dialog, picked the wrong device, the device is unavailable, or no matching authenticator remains. Every error or cancellation should not be treated as proof that the passkey is lost.

The UI can offer options to retry, use another enrolled method, or seek recovery help. These choices need to reflect the capabilities the product actually supports.

If the user has lost their last factor, the flow must evaluate recovery evidence before allowing a new passkey to be enrolled. A "Create new passkey" button appearing after a sign-in failure must not become a way to bypass proving rights to the account.

### 3.4. From the Security Page While Still Having a Session

A user may still be signed in on a computer but have lost the phone used for MFA. The security management page is a useful entry point because the user still retains part of their access context.

However, the session may be stale, stolen, or not meet the required authentication level. The system needs to determine which changes require re-authentication, additional evidence, or a separate recovery workflow.

An active session does not implicitly allow changing recovery channels, deleting all factors, and re-enrolling. The target account of an in-session operation also needs to be taken from authoritative server context, not solely from an identifier field sent by the browser.

If the user still has enough factors to perform normal management, they should be guided to the appropriate authenticator management feature. There is no need to force them to declare total loss of access just to add a backup option.

### 3.5. From a Help Page or Support Agent

The official help page should help users identify their situation and find the right processing path. Agents can intake cases, explain next steps, and handle exceptions within granted authority.

Talking to an agent, providing a support ticket ID, or knowing profile details does not by itself prove account ownership. The support branch must follow appropriate verification policies and authority rather than becoming a bypass around self-service conditions.

Agents should not ask users to read out a new password, OTP, backup code, or MFA setup secret over the phone or in support notes. Entering secrets needs to happen on a surface designed for that purpose.

### 3.6. From Notifications or Continuation Links

Emails, text messages, and notifications can bring a user back to a pending request. The system needs to check continuation permission, expiration, purpose, and the request's current state.

A link may be expired, already used, forwarded, or opened in a different browser. Each scenario needs a clear outcome, while error messages must not disclose account information to unauthorized viewers.

If a link is opened by an email previewer or mail scanner, the open action should not automatically complete a security change or consume a one-time modification grant. Proceeding to an impactful action requires a separately controlled step.

### 3.7. From an Application Using an External Identity Provider

With federated sign-in, the application and the identity provider may own different parts of the journey. The entry point needs to determine which party has authority to recover the lost factor.

If the password is managed by the identity provider, the application cannot change that password with an internal form. Routing to the appropriate system must rely on trusted configuration, not an arbitrary redirect URL submitted by the user.

One should not invent a weaker local sign-in method just to help users bypass an identity provider that requires verification. An alternative method is valid only when designed into the product and permitted by policy.

## 4. Choosing the Right Flow from Input Information

Different entry points should converge on consistent decision rules. Differences in UI are no reason for the same change to receive weaker verification requirements on another channel.

An initial classification approach:

| Situation stated by the user | What needs clarification | Potentially appropriate handling path |
| --- | --- | --- |
| Forgot password | Which acceptable verification options remain? | Reset password; keep active MFA requirements in force |
| Cannot use an MFA factor | Are there other valid factors or backup options? | Use a remaining option, or recover the factor per policy |
| Cannot sign in with passkey | Is this an interaction error, device issue, or lost authenticator? | Retry, choose another method, or start recovery |
| Lost device while still having a session | What authority does the current session hold? | Additional authentication or recovery to replace factors and handle old access |
| Lost all enrolled options | Is there a reliable alternative verification path? | Consider permitted supplementary branch; do not guarantee recovery |
| Suspected account compromise | What unauthorized changes and access paths need handling? | Route to appropriate risk branch beyond just changing the password |

The user selecting a reason provides a statement about the problem they are experiencing. That selection must not directly control fields such as "skip MFA," "verified," or "grant full session."

A new contact address entered by the requester is likewise only declared data. One should not send recovery authority to it and then treat receiving that authority as independent proof that they control the old account.

If no option satisfies policy, the system should explain what handling paths are still supported. Supporting users does not mean there must be a successful recovery path for every case.

## 5. Contract of the Request Initiation Step

### 5.1. Minimal Data and Sources of Trust

An initiation request can include an account identifier, the problem encountered, language, and context needed to return to the application. Not every field sent by the browser has the same level of trust.

| Data | Appropriate usage |
| --- | --- |
| User-entered account identifier | Look up target per system normalization rules; not yet evidence |
| Recovery reason | Select branch to evaluate; does not yet grant execution rights |
| Prior session or sign-in challenge | Verify on the server before using as context |
| Access source sent by the UI | Navigation hint or analytics; does not determine authority |
| Organization hint | Cross-check against trusted configuration and account relationships |
| Return address | Accept only destinations permitted by policy |
| New contact channel | Data requiring verification in a separate flow; not automatically a trusted recovery channel |

Illustrative example of a public request:

```http
POST /recovery/intents
Content-Type: application/json

{
  "account_hint": "nguoi-dung@example.invalid",
  "journey_reason": "LOST_AUTHENTICATOR",
  "entry_surface": "MFA_CHALLENGE",
  "return_to": "/signin"
}
```

Endpoint and field names are illustrative only. The server needs to constrain inputs, validate allowed values, and bind real authentication context using its own mechanisms. A client-sent `entry_surface` value does not prove the person passed the password step.

Do not accept public fields like `verified=true`, `skip_mfa=true`, or `approved_actions` and use them to make security decisions.

### 5.2. Initiation Response Is Not a Recovery Outcome

For a request accepted for processing, the response can carry a consistent message:

```json
{
  "status": "RECEIVED",
  "message": "If the information matches recovery eligibility criteria, instructions will be sent via a supported channel."
}
```

This response does not assert that the account exists, the message arrived, evidence passed, or changes were permitted. Actual processing must be managed separately.

If an intake code is used to display progress, that code does not automatically grant permission to view all case data. Lookups must protect account information and not open another account enumeration vector.

### 5.3. Make No Security Changes Merely Because a Request Was Received

A public initiation step should not automatically reset passwords, disable MFA, delete passkeys, or revoke all sessions of the entered account.

If an outsider can cause the account owner to lose access simply by filling in an email address, the recovery form has become a disruption tool. Risk-response measures require corresponding grounds and authority, separate from routine intake operations.

## 6. Controls Needed Right at the Entry Point

### 6.1. Limiting Account Enumeration

A form can leak account existence through messages, status codes, response sizes, processing times, or returned data. Merely changing "email does not exist" to a generic sentence may not hide other observable differences.

On unverified surfaces, responses should be designed consistently to reduce observable differences between existing and non-existing identifiers. Details such as what MFA the account has, whether it has passkeys, or which specific recovery channels exist should not be displayed arbitrarily.

Asynchronous processing can help decouple intake from message delivery and reduce some differences, but it does not automatically guarantee anti-enumeration. One must also consider system behavior under rate limiting, channel delivery failures, and progress lookups.

More detailed information can be provided after an appropriately authorized context is established. This boundary must be defined by policy, not merely by whether a visitor knows an email address.

### 6.2. Limiting Mass Sending and Harassment

Attackers can use entry points to repeatedly send links, probe many identifiers, or force support to open large numbers of cases.

Controls should consider multiple dimensions, such as request origin, target identifier, device context, and system-wide behavior. Limiting solely by IP address can miss distributed sources and impact users sharing a network.

Measures can include rate limiting, deduplicating repeated requests, resend limits, and anti-automation challenges where appropriate. Anti-bot challenges are not proof of account ownership; they only address part of the automation problem.

Valid sign-in should not be locked or existing factors disabled just because an outsider sends many recovery requests. When restrictions must be applied, keep a processing path open for legitimate users and avoid responses that leak account state.

### 6.3. Preserving Policy Requirements Across Channel Switches

Someone might try starting on the web, switching to the app, and then calling support to look for the branch with the fewest checks. If the same change is performed across multiple channels, all channels must comply with the security conditions applicable to that change.

This does not force every channel to use an identical UI. A manual branch may collect different evidence, but there must be a basis showing that evidence satisfies policy. Requirements must not be lowered just because an action comes from an agent or because the user chose "try another way."

Critical state needs to reside on the server with clear transition rules. Refreshing the page or opening the app must not turn "awaiting verification" into "approved."

### 6.4. Protecting Stateful Requests

Operations that use cookies or sessions to continue must be protected against initiation from unintended contexts. Depending on architecture, mechanisms can include request origin checks, anti-CSRF tokens, and appropriate cookie attributes.

A recovery request needs to bind the correct account, purpose, and current step. It must not be possible to take evidence from case A and apply a change to account B by modifying browser parameters.

Short-lived state in the browser also needs protection appropriate to its function. Do not place long-lived recovery tokens in storage easily read by many components just for page-navigation convenience. When using cookies to hold a recovery session, restrict that session's permissions, lifetime, and usage paths.

### 6.5. Controlling Return Destinations and Link Origins

After recovery, products often want to take the user back to the right page or app. Parameters such as `return_to` must not become an open redirect URL to arbitrary domains.

A design can prefer allowed internal paths, validate destinations against trusted configuration, and store return context on the server. If there are multiple applications or organizations, bind the destination to the corresponding app, organization, and request.

When generating outbound links, use a pre-configured trusted origin address. Do not construct recovery URLs from an unvalidated host value supplied by a public request.

Users also need to recognize the official domain and app to avoid being led to fake pages. Instructions should direct to product-controlled surfaces rather than asking users to send secrets over an arbitrary chat.

## 7. Continuation Links and Moving Between Web, App, and Devices

### 7.1. Distinguishing Link Access from Grant Consumption

A link containing a token is a way of carrying limited authority or evidence. It must be checked for target account, purpose, expiration, and usage state as designed.

However, the first access may be performed by an email previewer. Therefore, opening a URL with a read request should not automatically set a password, disable a factor, or consume an unrecoverable modification grant solely from a page load.

Displaying or checking continuation eligibility can be separated from the impactful confirmation step. The step that applies the change must still re-verify current conditions and consume the one-time grant through a consistent mechanism.

Previously checked authority must not be treated as valid forever. The case may already be completed, the token may have been revoked, or an important change may have invalidated the prior decision.

### 7.2. Avoiding Token Leakage During the Journey

URLs containing tokens can enter history, logs, analytics systems, or data sent when loading other resources. Where the token appears and which components can receive it must be restricted.

A design can exchange the initial token for a scoped recovery context after appropriate validation, and then redirect the user to a clean URL. The implementation must preserve the proper timing of grant consumption and continuation capability; never assume every token exchange means recovery is complete.

Pages handling recovery data need to consider third-party resources, referrer policies, and logging at proxies or monitoring services. Do not log raw tokens in analytics events just to measure traffic sources.

### 7.3. Switching to an App Does Not Increase Trust

Links that open an app need to use platform-appropriate deep linking and destination verification mechanisms. The fact that an app received parameters from a URL is not sufficient proof of authority to modify the account.

The backend must still verify the token, case, and scope. Avoid relying solely on a parameter like `approved=true` or the fact that the app opened successfully.

If the app is not installed, the fallback to web must preserve the journey's semantics and not send the user through an uncontrolled redirect chain. The fallback path must preserve verification requirements.

### 7.4. Switching Browsers or Re-opening Links

Some designs require the same browser context; some designs allow continuing on another device with separate evidence. What matters is stating conditions clearly and handling them consistently.

Users should not be forced to open the very device they lost without providing a supported path. Conversely, allowing a device switch does not mean dropping all request-binding checks.

If the context is invalid, the UI should state clearly how to safely continue or start over. It should not show a generic error and endlessly open a new request every time the user clicks the link again.

An already-used link may bring an authorized person to the recorded outcome, but it must not grant another modification attempt. A case ID or easily shareable URL does not automatically grant permission to view account details.

## 8. User Experience and Messaging at Entry Points

### 8.1. Using Option Names That Describe the Problem

Users usually know what they lost, not the internal names of individual flows. Options can describe the problem directly:

| Context | Option that can be displayed |
| --- | --- |
| Password sign-in | "Forgot password" |
| Additional factor challenged | "Can't use this method" |
| Difficulty with passkey | "Try again" or "Use another sign-in method" if supported |
| Lost authenticator device | "I lost my authentication device" |
| Unrecognized change spotted | "I didn't make this change" |
| Request already in progress | "Continue request" within permitted context |

Options should lead to actual behavior supported by the product. "Try another way" should not end up asking again for the exact factor the user just declared lost.

Do not place a single instruction like "Sign in to contact support" on every branch for people who currently cannot sign in. If an unauthenticated intake channel exists, state clearly that submitting a case is not identity verification.

### 8.2. Clearly Stating What Happened and What Comes Next

| Actual state | Appropriate message |
| --- | --- |
| Public form received | Received; instructions will be sent if the request meets eligibility criteria |
| Waiting for user to take a granted step | State the next step within an authorized viewing context |
| Link no longer permits continuation | Explain that this link cannot be used; provide a safe handling path |
| User lacks sufficient evidence | List policy-supported options without promising grant issuance |
| Change applied with mandatory tasks remaining | State what occurred and what is still processing, if the viewer is authorized to know |
| Recovery completed | State the completed scope and next required sign-in or authentication |

Messages should avoid giving the impression that the account has already been reclaimed when the system has only sent an email. Nor should they say "all devices signed out" unless the access enforcement points have guaranteed it.

For users relying on screen readers, keyboards, or constrained devices, entry points still need to be easy to find and operate. An inaccessible anti-abuse mechanism can push users to manual support without solving the underlying risk.

### 8.3. Keeping Support Information Minimal

Before verification, do not list factors, contact addresses, or detailed progress just to make the journey look personalized.

Once appropriate viewing rights exist, hints can help users choose the right option. Display scope must follow policy; masking part of an address does not automatically make any piece of data safe to expose publicly.

The UI should also avoid requesting too much sensitive data at the initial step. Evidence collection should have a clear purpose, proper access controls, and controlled storage locations.

## 9. End-to-End Example: Retaining Password but Losing MFA Phone

Mai no longer has the phone used for MFA but still remembers her password. Mai clicks "Forgot password," receives password reset instructions, and then gets blocked at the MFA step again. This is a journey with an easy-to-find entry point whose routing fails to solve the real need.

A better design could proceed as follows:

1. On the MFA screen, Mai selects "Can't use this method."
2. The server checks the current sign-in context and shows the continuation options that context is permitted to know.
3. If Mai still has another enrolled factor, the system can let her use that factor per policy. Completing authentication via another option is not necessarily recovery.
4. If the lost factor must be replaced, Mai enters a recovery request explicitly scoped to replacing that factor.
5. The system evaluates evidence, runs anti-abuse controls, and issues a scoped setup grant if eligible.
6. Mai confirms setup of the new factor; the system handles the old factor, sessions, and recovery grants according to the scenario.
7. Once mandatory conditions are met, the case completes; subsequent sign-in and usage permissions are handled per policy.

If Mai switches from web to the app at step 4, permissions must not automatically escalate. If Mai calls support, the agent must work with the corresponding state and policy rather than opening an unsubstantiated MFA removal path.

If Mai reports that the phone was stolen and notices unusual activity, the flow needs to evaluate existing access as well. That information changes the risk scope, not merely a UI label.

The example shows that a good entry point helps identify the right problem, preserves appropriate context, and prevents confusion between "choosing a path" and "already being authorized to make a change."

## 10. Entry Point Convergence Model

```mermaid
flowchart TD
    A[Sign-in: forgot password] --> G[Receive intent and check context]
    B[MFA or passkey: cannot use factor] --> G
    C[In-session security page] --> G
    D[Help or support] --> G
    E[Continuation link] --> H[Check continuation rights and existing case]
    F[Report unauthorized change] --> I[Assess incident and reporter authority]
    H --> J[Apply policy for purpose and account]
    G --> J
    I --> J
    J --> K{Permitted path exists?}
    K -->|Yes| L[Appropriate verification or authentication step]
    K -->|Not yet| M[Guidance or additional handling per policy]
    L --> N{Eligible for change grant?}
    N -->|Not yet| M
    N -->|Yes| O[Scope-limited recovery grant]
    O --> P[Setup and post-change controls]
```

The diagram only illustrates policy convergence; it does not require every entry point to create the same case type. Someone who already holds valid evidence can resume at the appropriate step instead of always starting from scratch.

The key rule to preserve is that every permission decision relies on verified context and evidence. Access source, button label, or support channel is not evidence on its own.

## 11. Observing the Journey Without Leaking Recovery Data

Product teams need to know whether users find entry points and whether they are misrouted. Security teams need to detect abuse. Observability should use minimal data and proper access control.

Trackable milestones include:

- Entry points displayed and selected.
- User-declared problem category.
- Intake outcome using controlled internal codes.
- Channel switches or request continuations.
- Steps where users drop off or seek support.
- Resend counts and rate-limited actions.
- Timestamps for eligibility, change application, and completion.

Do not log passwords, OTPs, full tokens, or URLs containing tokens in analytics events. If milestones need correlation, use appropriate identifiers and control who has permission to trace back to the account. Do not treat a transformed identifier as harmless data under all circumstances.

Also distinguish client-declared source from server-verified source. An adversary can send `entry_surface=HELP_DESK`; that value does not prove the action was actually created by an authorized support agent.

Metrics carry different meanings:

| Metric | What does it show? | What does it not prove? |
| --- | --- | --- |
| Entry point selection count | Usage of the option | That there are that many legitimate account owners |
| Intake requests count | Volume of initiations processed | That all accounts exist or are eligible |
| Instructions sent count | Send-step outcome per operational definition | That users received, read, or recovered |
| Branch switch rate | Likelihood of picking the wrong flow or needing alternatives | That every switch is an attack |
| Completed cases count | Outcomes meeting completion criteria | That all users signed back in or all incidents are resolved |

A high completion rate achieved by dropping verification steps is not an improvement toward the right goal. Usability, abuse resistance, and account control outcomes must be evaluated together.

## 12. Scenarios Requiring Correct Behavior

| Scenario | Behavior to preserve |
| --- | --- |
| Entering a non-existent identifier | Public response creates no unnecessary disclosing differences |
| Submitting repeatedly for someone else's account | Limit abuse; do not automatically lock all of the owner's factors |
| Dismissing the passkey dialog | Do not automatically delete factors or conclude the account is lost |
| Having password but losing MFA | Route to the right branch; do not weaken MFA requirements just because password is known |
| Having a session and wanting to replace a factor | Check current authority and require appropriate additional authentication |
| Choosing an out-of-scope return address | Reject or use a defined safe destination |
| Email previewer opens link | Do not automatically apply changes or consume a one-time modification grant |
| Opening an already-used link | Do not trigger a new change; only provide outcome if authorized |
| Modifying target account during continuation | Do not apply this case's evidence to another account |
| Switching from self-service to support | Preserve policy requirements and verified scope |
| Signing in via identity provider | Route to the proper authority; do not invent a weaker bypass |
| Reporting an unauthorized change | Intake and assess; do not automatically grant full recovery rights to the reporter |

When specifying an entry point, state where it appears, what intent is accepted, which data is trusted, which next steps are allowed, and which changes must strictly not occur at that moment. This clarity helps UI, backend, and support teams share one understanding of the journey, from the moment a user seeks help until they meet the conditions for safe recovery.
