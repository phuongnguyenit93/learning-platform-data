# Eligible Account Conditions

In the **Eligibility Rules** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **eligible account conditions** are the set of rules that determine whether an account is permitted to use a specific recovery route for a specific action.

When users lose a password, MFA, passkey, or authentication device, the system must help them regain access without accidentally bypassing lock states, administrative policies, or restrictions protecting the account. Therefore, "finding an account" does not mean "every kind of code may be sent," and "verifying a code" does not mean "full login is granted."

Eligibility conditions must combine account lifecycle, identity authority, established recovery methods, scope of change, and risk context. They are checked server-side before granting authority and re-checked when executing the change.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish account eligibility from verifying the person requesting recovery.
- Identify the effects of active, locked, suspended, closed, or deleted account states.
- Select the right recovery authority when an account uses federated login or is managed by an organization.
- Evaluate whether an established channel or piece of evidence is actually usable for the requested action.
- Design clearly scoped evaluation results instead of a single generic "recoverable" flag for every situation.
- Prevent recovery routes from becoming a way to bypass restrictions, enumerate accounts, or exercise an expired or revoked right.

## 2. Four Questions That Must Be Separated

An easy-to-make design mistake is having only a single "account is recoverable" attribute. That attribute does not tell you who is making the request, what they want to do, or what restrictions remain after the change.

| Question | Meaning | Example |
| --- | --- | --- |
| Is the account within the scope of this recovery route? | Check account conditions and policy | Does the account support a local password that can be reset? |
| Has the requester proven sufficient authority? | Verify evidence | Is the backup code valid, unused, and bound to the right account? |
| Which actions are permitted? | Scoped authorization | Password change is allowed, but MFA removal is not yet allowed |
| Is signing in or using the service permitted after the change? | Enforce current access policy | The account remains suspended even after a credential is repaired via a permitted route |

This lesson focuses on the first question and its relationship to the remaining three questions.

**Being eligible to begin verification does not mean having been verified.** For example, an account with active backup codes may belong to the backup-code route. The requester must still provide a code accepted by the server before receiving permission to make a change.

Similarly, permitting a credential repair does not necessarily mean reopening the account. A suspension order must remain in effect unless there is a separate decision to lift the suspension.

## 3. Identifying the Target Account Consistently

Before evaluating conditions, the system must internally resolve the target account, organization scope, and requested action. Never base decisions directly on attributes self-reported by the client.

For example, a requester might enter an email and select "I forgot my password." The system must still check:

- Whether that email maps to an appropriate account within the scope being processed.
- Whether the account has a password method that the service is authorized to reset.
- Whether the requested action is permitted by the account's policy.
- Whether a corresponding recovery route is established and still eligible for use.

### Account Identifiers and Contact Addresses Are Two Different Things

An email address or phone number can change, be reused, or appear across multiple organization scopes. Transactions should be bound to a stable internal account identifier, not just an email string.

If an email once belonged to a deleted account and is later used for a new account, recovery codes from the old account must not apply to the new account. Matching addresses do not create inheritance of identity, data, or credentials.

In multi-organization systems, account lookup and change execution must stay within the proper organization scope. A recovery grant in organization A must not be usable to modify an account with the same email in organization B.

## 4. Conditions by Account Lifecycle

Actual state names vary across systems. What matters is defining the impact of each state on actions and recovery routes.

The table below is an illustrative design model, not a mandatory rule set for every service.

| State or Situation | Evaluation Direction | What Must Not Be Assumed |
| --- | --- | --- |
| Pending registration completion | May direct to completing registration or verifying contact via a separate flow | Having a registration record does not mean the account already has full privileges |
| Active | May use a recovery route if other conditions are met | Active status does not by itself prove the requester is the account owner |
| Temporarily locked due to repeated failed logins | Determine whether an alternative recovery route is permitted | Changing the password does not automatically clear all restrictions and grant immediate sign-in |
| Restricted due to suspected compromise | Apply incident-handling policy and review channel trustworthiness | Channels currently on file are not guaranteed to still be safe |
| Suspended by administration | Separate credential repair permission (if any) from account reactivation permission | Someone who proves their identity does not automatically gain the right to lift a suspension |
| Closed with a supported state-restoration process | Check conditions for reopening and for credential repair separately | Password recovery does not automatically reopen the account |
| Permanently deleted under the product model | Do not use credential recovery flows to recreate the old account | Historical data remaining in another system does not mean recovery is permitted |
| Does not exist in the scope being processed | Internally create no permission to modify an account | Public responses should not confirm the lookup result |

### 4.1. Do Not Turn Login Lockout into Permanent Account Loss

If every account locked due to brute-force attempts is banned from recovery, an adversary can intentionally trap the legitimate owner. An appropriate handling route must exist for the legitimate owner when policy permits.

However, that route must still verify evidence. An anonymous "please unlock" request is not sufficient to remove account protection controls.

### 4.2. Do Not Use Recovery to Bypass Suspension

A suspended account may have two distinct needs: repairing compromised credentials and requesting restoration of active access.

If the product supports credential repair while suspended, the outcome only performs the permitted change. Data-access APIs and login sessions must continue enforcing the active restriction.

If that action is not supported while suspended, the system needs a clear policy-driven outcome. Do not automatically redirect to a support branch that could bypass the state.

## 5. Who Has Authority to Recover the Identity?

Eligibility is not just about an "active" status. The application must know which credentials fall under its authority and which policies govern the account.

### 5.1. Accounts Managed Directly by the Service

A service may manage passwords, TOTP, passkeys, or backup codes. Each action requires a corresponding route.

An account that does not use a password does not automatically belong to the password-reset route. If adding a password as a new method is desired, the product must have a dedicated design and policy for that; the "recovery" label cannot be used to create a method outside the permitted scope.

### 5.2. Accounts Signing In Through an Identity Provider

For accounts that sign in exclusively through an identity provider, the application may not have a local password to reset. The flow must identify the party responsible for handling that loss of access.

A local password should not be created automatically when a user loses access at the provider, as doing so can bypass organizational authentication policies or alter the trust model.

If an account genuinely supports both federated sign-in and local methods, each route must be evaluated against its permitted configuration. Do not infer this solely from an email domain or the sign-in button the user just clicked.

### 5.3. Organization-Managed Accounts

An organization may mandate recovery methods, require administrator approval, or restrict self-service actions. The service must load policies within the correct organization scope from trusted server-side data.

A recovery route intended for personal accounts must not be automatically applied to organizational accounts just because the requester holds the same type of evidence.

For privileged accounts, the consequences of erroneous authorization can be greater. Policy may require a dedicated route, independent approval, or limited initial access. This must be a pre-designed condition, not an ad-hoc decision by support staff.

## 6. Is at Least One Suitable Recovery Route Established?

An existing, active, service-managed account may still lack a suitable self-service route for the requested action.

A route is only available when its prerequisite conditions are met. For example:

| Illustrative Route | Prerequisites to Check | Still Must Verify Afterward |
| --- | --- | --- |
| Use remaining authenticator | An eligible credential is accepted by the account and not disabled | Requester completes authentication as required |
| Use backup code | Account has an active backup-code mechanism under policy | Provided code is valid, unused, and in scope |
| Receive link via email | An established, verified channel permitted for the action exists | Requester provides evidence from an accepted transaction |
| Use phone number | Number is verified and the route is supported by policy | Code or evidence satisfies transaction conditions |
| Review via dedicated process | Account type and situation fall within a supported review process | Checks are completed and an authorized decision is received |

Users do not need to prove they still possess every lost method to recover. What is needed is an alternative route appropriate to the situation and the level of privilege change.

Conversely, having an email on an account does not mean email alone is sufficient to remove all MFA. Prerequisites must be evaluated **per action**, not merely by the presence of a data field.

### Existing Channels, New Channels, and Suspected Compromised Channels

A new channel entered by a requester is not by itself grounds for account ownership. Receiving a code at a new email only proves the ability to receive messages at that email, not the right to change the email of the old account.

For a recently changed channel, policy may need to examine history, change timing, and the origin of the authority that permitted the change. A fixed number of days does not need to be assumed for every product; the rule must have a rationale and be enforced consistently.

Older channels are not automatically safe either. If there are signs an email or device has been compromised, the system must determine which routes remain trustworthy. An incident-handling route may use pre-incident evidence under a dedicated process, but checks should not be skipped simply because data has "existed for a long time."

## 7. Action-Specific Conditions and Result Scope

Eligibility should be expressed as a contextual decision:

> Account A, within organization T and in its current state, may proceed along route R to verify for action X, subject to the stated requirements and restrictions.

This phrasing is clearer than "A can recover."

| Action | Example Account Conditions | Result Scope to Preserve |
| --- | --- | --- |
| Reset password | Account has a local password and is permitted to change it via this route | Change password; applicable MFA or access restrictions remain in force |
| Replace lost MFA factor | That factor type exists and has a policy-accepted replacement route | Replace only the factor under the approved transaction |
| Register new passkey after loss of access | A recovery route exists that permits granting authenticator registration | Do not automatically grant extra permission to change email or remove all methods |
| Change recovery channel | Policy permits the change and suitable evidence independent of the new channel exists | Change only the target channel; evaluate impact on subsequent recoveries |
| Handle sessions on lost device | Revocation action is within granted scope | Do not turn session management rights into rights to change all credentials |
| Reopen closed account | Product supports reopening and dedicated conditions are met | Do not automatically bundle with password reset |

If the requester changes their goal mid-flow—such as switching from resetting a password to removing MFA—conditions and evidence must be re-evaluated for the new action. Never reuse a transaction that satisfied a lower requirement to grant higher privileges.

Registering a strong authenticator after recovery also does not fix an earlier erroneous acceptance decision. If an adversary is mistakenly granted permission to register a passkey, the new passkey may work strictly according to protocol while still belonging to the adversary.

## 8. Risk Signals and Conditions That Must Not Be Bypassed

Signals such as a familiar device, IP address, usage history, or approximate location can assist evaluation. They do not by themselves replace prerequisite conditions or required evidence.

For example:

- A familiar IP does not turn a permanently deleted account into an active account.
- A device-recognition cookie does not grant authority to lift a suspension.
- A new device does not by itself prove the legitimate owner has lost ownership.
- Multiple correct profile facts do not substitute for missing evidence if those facts could have been leaked.
- A valid code does not authorize an action outside that code's scope.

When compromise is suspected, the system may switch to a controlled handling route instead of continuing the normal route. However, an unverified claim by anyone should not automatically impose permanent restrictions or revoke all methods on the target account.

### Distinguishing Not Permitted, Insufficient Basis, and Temporary Error

These three outcomes require different handling:

| Internal Outcome | Meaning | Handling Direction |
| --- | --- | --- |
| Not permitted by policy | Action or route is outside the supported scope | Keep restrictions; switch routes only if genuinely permitted |
| Insufficient basis | A supported verification or review step may still remain | Request the proper evidence or route to the defined process |
| Unable to evaluate | Missing reliable data or a dependency is failing | Do not grant change permission; allow retry or handle operational incident |

Missing suspension-status data does not mean the account is not suspended. At the same time, a policy-loading error should not be recorded as a permanent conclusion that the account owner can never recover.

## 9. Evaluation Result Model

Instead of returning a generic true/false value, an internal evaluation result can include:

- Resolved target account and organization scope.
- Action under consideration.
- Outcome: continue verification, route to the proper authority, await review, unsupported, or retry later.
- Permitted verification routes.
- Restrictions that must be preserved after the change.
- Policy version and relevant security state metadata.
- Decision reason for internal auditing.

Having these fields does not mean all of them should be returned to an unauthenticated user. Information such as whether an account exists, suspension status, or registered channels may need to remain internal.

~~~mermaid
flowchart TD
    A[Recovery request] --> B[Internally resolve account, scope, and action]
    B --> C{Lifecycle and restrictions permit action?}
    C -- No --> D[Do not authorize via this route]
    C -- Needs data or review --> E[Hold for processing via permitted mechanism]
    C -- Yes --> F{Correct credential authority?}
    F -- No --> G[Route to proper authority if supported]
    F -- Yes --> H{Suitable recovery route established?}
    H -- No --> I[Review if supported, or terminate]
    H -- Yes --> J[Allow verification to continue within scope]
    J --> K[Check evidence and current conditions]
    K --> L{Authorized for action?}
    L -- Yes --> M[Apply exact change, preserve active restrictions]
    L -- Insufficient --> N[Provide additional evidence or terminate per policy]
~~~

Point J only permits the next verification step. Authority to change credentials only emerges when subsequent checks satisfy their conditions.

### Illustrative Pseudocode

~~~text
evaluateAccountEligibility(account, action, policy, now):
    if account is absent:
        return INTERNAL_UNAVAILABLE

    if not policy.allowsActionInLifecycle(account.lifecycle, action):
        return UNAVAILABLE_FOR_THIS_ACTION

    if policy.requiresDifferentAuthority(account, action):
        return USE_APPROVED_AUTHORITY_ROUTE

    restrictions = policy.restrictionsToPreserve(account, action)

    if policy.requiresControlledReview(account, action):
        return REVIEW_ONLY_IF_SUPPORTED(restrictions)

    routes = policy.routesWithEstablishedPrerequisites(
        account = account,
        action = action,
        atTime = now
    )

    if routes is empty:
        return NO_SELF_SERVICE_ROUTE

    return CONTINUE_VERIFICATION(
        accountId = account.id,
        tenantId = account.tenantId,
        action = action,
        permittedRoutes = routes,
        restrictionsToPreserve = restrictions,
        policyVersion = policy.version
    )
~~~

This pseudocode does not verify OTPs or issue login sessions. It only illustrates account eligibility evaluation. Cases where data or policies cannot be loaded must be handled as unable-to-evaluate, never falling through to an allow outcome.

Conditions in production code must rely on server-side data. Client-sent flags such as `accountActive=true` or `isPersonalAccount=true` are not trustworthy grounds.

## 10. Conditions Can Change Mid-Recovery

A transaction may span multiple steps. During that time:

- An administrator suspends the account.
- A recovery channel is changed or revoked.
- Evidence is reported compromised.
- The account is closed or deleted under product workflows.
- Policy applicable to the account type changes.
- Another transaction has already rotated credentials or consumed the grant.

Therefore, passing eligibility at the start is not an indefinite license.

### State Change Example

At 09:00, an account is active and eligible to receive a password-reset link. At 09:02, the account is suspended under administrative policy. At 09:05, the requester opens the link.

Even if the link has a valid signature, is unexpired, and is unused, the system must still check current eligibility for the action. If policy does not permit password changes while suspended, the change must not execute. If credential repair is permitted without restoring access, that exact boundary must be enforced.

**A valid token does not substitute for current account eligibility.**

### Data to Pin and Data to Re-Check

The target account, organization, and action must not silently change based on a new contact address. Security state data affecting the decision must be re-checked at authorization and execution time.

A policy version or security-state version can help detect changes. Define which changes invalidate grants and which require re-evaluation; not every display-name edit necessarily needs to cancel a transaction.

Checking state, consuming single-use authorization, and updating credentials must follow a consistent mechanism. Checking first and writing later without concurrency protection can allow an update after the account is no longer eligible.

## 11. Do Not Turn Eligibility Evaluation into an Account Enumeration Tool

Internal results can be highly detailed, but recovery entry points are typically exposed to unauthenticated users. Returning "account does not exist," "currently suspended," or "passkey only" directly can leak information.

An illustrative public response is:

> If the information matches an account and a supported recovery route, instructions will be sent.

This wording alone does not make the system safe if other observable factors still differ noticeably. Consider response codes, processing latency, resend routes, rate limits, and auxiliary APIs.

Disclose only necessary information once the requester meets the conditions to view it. Partially masking a phone number or email does not automatically make it safe to expose publicly.

Recovery requests also need appropriate abuse controls to prevent identity enumeration, mass notification abuse, and harassment of account owners. However, rate limits must not be treated as proof of ownership: waiting out a cooldown does not make an ineligible account eligible.

### Logging Decisions Without Logging Secrets

Internal logs may record the decision code, action, evaluated route, policy version, timestamp, and restrictions to preserve. This data helps distinguish policy denials, missing evidence, and operational errors.

Never write full tokens, OTPs, backup codes, cookies, or sensitive documents to logs just to see why a route was denied. Log read permissions and retention periods must also match their intended purpose.

## 12. Real-World Scenarios

### Scenario A: Active Account Without a Suitable Route

Mai has a passwordless account, has lost all passkeys, and has not set up backup codes. Her profile contains a contact email.

If policy does not accept a standalone email to register a new authenticator, the conclusion cannot be "active, so allow recovery via email." The account may have no eligible self-service route for this action.

The system routes to review if an appropriate process exists, or terminates as unable to recover via the evaluated route. Do not automatically create a new password to circumvent the requirement.

### Scenario B: Account Locked Due to Brute-Force Attempts

Nam still possesses a policy-accepted authenticator, but the account is temporarily locked after repeated failed attempts. The product has an appropriate handling route for this situation.

The system may allow Nam to proceed with verification via that route. After verification, apply only the changes or unlocks permitted by policy; do not strip all restrictions simply because the user entered the recovery page.

### Scenario C: Organization Account Using Federated Sign-In Only

Lan uses an organization-managed account and signs in via an identity provider. The application does not manage a local password for Lan.

The local password-reset flow is outside this account's scope. The system must direct to the organization-approved management route rather than creating a new local credential and undermining organizational policy.

### Scenario D: Repairing Credentials on a Suspended Account

Huy's account is suspended. The product's illustrative policy permits repairing a compromised credential through a controlled process, while still prohibiting active usage.

Once Huy meets eligibility and completes sufficient verification, the password may be changed within the approved scope. The account remains suspended; the system does not issue a full-access session.

### Scenario E: Link Belonging to an Old Deleted Account

An email address is used for a new account after an old account was deleted. Someone opens a recovery link issued for the old account.

The link must not apply to the new account merely because the email matches. The transaction's target account and scope must remain pinned; the current eligibility of the old account governs how it is handled.

## 13. Common Design Mistakes

| Mistake | Consequence | Design Direction |
| --- | --- | --- |
| Checking only that the account exists | Any record can be pushed into an authorization route | Check lifecycle, authority, action, and permitted routes |
| A single "recoverable" flag for everything | Password reset can be used to remove MFA or change email | Evaluate per action and specify explicit scope |
| Treating a correct code as sufficient | Bypasses suspension, crosses tenants, or ignores changed conditions | Check both evidence and account eligibility at decision time |
| Using a new email as the sole basis | Requester chooses where to receive evidence and takes over the account | Rely on established routes or another permitted process |
| Auto-creating passwords for federated accounts | Bypasses the identity provider and organizational policy | Preserve proper credential management authority |
| Banning all locked accounts from recovery | Adversary can trigger failed attempts to lock out the owner | Design an evidence-backed handling route for appropriate lock types |
| Password reset automatically lifts suspension | Recovery becomes a restriction-bypass path | Keep access state and credential-repair rights separate |
| Evaluating only at the start of the transaction | Authorization remains usable after the account becomes ineligible | Re-evaluate at grant issuance and before applying changes |
| Support can bypass every condition | Manual channel becomes a policy-bypass point | Define authority, conditions, and auditing for each exception |
| Returning internal reasons to everyone | Exposes account existence and security state | Separate internal outcomes from public responses |

## 14. Checklist When Defining Eligibility Conditions

A clear specification should be able to answer:

- Which data identifies the target account and organization scope?
- Which actions does the current lifecycle permit, and which restrictions remain?
- Does the service or another identity authority hold permission to change credentials?
- Is there a suitable established recovery route for the requested action?
- Which prerequisites differ from the evidence the requester must supply?
- How are new, recently changed, or suspected-compromised channels handled?
- When no self-service route exists, is there a genuinely supported review process?
- Can an outcome allowing verification to continue be confused with permission to modify or sign in?
- Which state changes must halt or trigger re-evaluation of a transaction?
- Do public responses and logs maintain proper data-disclosure boundaries?

Eligible account conditions must lead to a scoped decision: which account may continue on which route, for which action, with which requirements and restrictions. This enables recovery flows to help account owners regain access while keeping active protections intact.