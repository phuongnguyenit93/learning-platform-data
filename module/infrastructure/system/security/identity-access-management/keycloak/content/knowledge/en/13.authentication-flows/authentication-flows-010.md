# Preventing Branch Configurations That Allow Bypassing Mandatory Steps

In Keycloak, setting an execution to **Required** is not enough to prove every login passes through that step. The execution might sit in an unselected branch, under a skipped Conditional subflow, or alongside an alternative authentication path that already suffices to complete the flow.

To prevent paths weaker than policy, evaluate **all paths that can succeed**, including SSO cookies, forms, passkeys, IdPs, credential recovery, and client-specific configurations. The goal is ensuring every accepted path supplies authentication proof meeting business requirements.

This lesson focuses on configuring and testing Keycloak authentication flows, applicable broadly across application platforms without depending on Java or Spring.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Translate a requirement like "mandatory MFA" into clear verification conditions.
- Explain why Required on a child step may not protect the entire flow.
- Identify Alternative, Conditional, or Allow Access branches that weaken requirements.
- Distinguish unintended bypasses from valid reuse of authentication context.
- Design behavior when users lack credentials, providers fail, or users switch methods.
- Test permitted paths and paths that must be denied before activating a configuration.

## 2. Start from the Policy Being Protected

"Everyone must enter OTP" can carry several meanings:

| Interpretation | Example Actual Requirement |
| --- | --- |
| Only the password branch needs an extra factor | A suitable passkey is accepted as another path |
| Every new login must satisfy MFA | Can reuse an SSO session that achieved MFA within allowed window |
| Every sensitive action needs sufficiently fresh strong auth | Needs step-up and resource checks, not just login flow |
| Must enter OTP specifically on every authentication | Does not automatically treat other methods as equivalent |

Without agreeing on interpretation, a Cookie branch not prompting for OTP might be called a bug even though policy allows SSO. Conversely, a password-only session reused for an action demanding strong assurance may be a bug even if the UI looks normal.

### 2.1. Write Conditions by Outcome

Policy example:

```text
P1: For password logins to the admin client,
    complete only when the second factor is satisfied per policy.

P2: Users without a second factor must not enter the admin app
    via a password-only path.

P3: Data export requires strong ACR and appropriate freshness,
    while still requiring business authorization.
```

This phrasing specifies client scope, credential state, and enforcement point. It is better than the vague request "set OTP to Required."

### 2.2. Rule for Evaluating Every Successful Path

A design principle:

```text
For every path that can lead to an accepted outcome:
    that path must satisfy the policy applicable to it.
```

If even one successful path fails policy, having very strong other paths does not compensate for that gap.

A path without the same OTP screen can still be valid if it provides an equivalent mechanism already approved by policy. Evaluate the proof, not just screen names.

## 3. Required Is Scoped by the Flow Tree

Consider a simplified structure:

```text
Browser
├── Cookie                         Alternative
└── Forms                          Alternative
    ├── Username Password Form     Required
    └── OTP Form                   Required
```

OTP is Required **when the Forms branch is executed under this structure**. If Cookie succeeds and Forms is not chosen, having OTP Required inside does not make OTP a global step.

Keycloak evaluates requirements together with nesting position. Browser flow documentation explains that a valid SSO cookie can complete the login path without running the Forms branch. [Keycloak authentication flows guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 3.1. Check All Parent Elements

When reviewing a mandatory step, trace from that step up to the root:

| Question | Meaning |
| --- | --- |
| Is the parent Disabled? | A child step cannot rescue a disabled branch |
| Is the parent Conditional? | Conditions can cause the whole branch to be skipped |
| Is the parent Alternative? | Another path may complete without picking the parent |
| Was there an IdP redirect beforehand? | Workflow may route into a separate broker path |
| Are you editing the effective flow? | Binding/override may still select a different flow |

### 3.2. Do Not Treat Requirements as Priorities

`Required` does not mean "prioritize running this step first." `Alternative` does not mean "run additionally if time remains." These labels participate in deciding the group's outcome.

In particular, mixing Required with Alternative at the same level is not a way to compose arbitrary AND/OR conditions. When Required components suffice to evaluate the flow, sibling Alternatives may not run as the administrator expects.

The solution is usually expressing proper groups and branches with subflows, then testing, instead of switching dropdowns to Required en masse.

## 4. Mistakes Where an Alternative Branch Is Weaker Than Policy

### 4.1. Password-Only Path Running Parallel to Password + OTP

Illustrative flawed structure if policy forbids password-only:

```text
Select login method
├── Password only                   Alternative
│   └── Password                    Required
└── Password with OTP               Alternative
    ├── Password                    Required
    └── OTP                         Required
```

The second branch has OTP Required, yet the first branch still offers another path without OTP. You do not need to enter a wrong OTP to prove the config is deficient: pointing to a permitted path succeeding with password alone suffices.

Fixes depend on policy:

- Remove or upgrade the password-only path if unpermitted.
- If it is an exception, restrict the exception with trustworthy conditions and document scope clearly.
- If all alternatives are permitted, ensure each satisfies the agreed equivalent assurance level.

Do not assume a Required branch failure will always or never switch to another branch. Outcomes also depend on authenticator and engine state. Evaluation must rely on validly configured paths and live testing.

### 4.2. OTP Set to Alternative Next to a Required Password Step

Misleading example:

```text
Forms
├── Username Password Form          Required
└── OTP Form                        Alternative
```

This does not clearly express "password and OTP." If OTP is an indispensable requirement in this branch, appropriate requirements and structure are needed so it truly becomes a completion condition.

If needing "password and one of the additional factors," the relationship can be expressed as:

```text
Interactive login branch
├── Username Password Form          Required
└── Additional factor               Required
    ├── OTP                         Alternative
    └── WebAuthn second factor      Alternative
```

The diagram only shows relationships inside the interactive login branch. Credential enrollment policy, user context, SSO, and brokering must still be handled separately. Do not use the diagram as a complete import template for all realms.

## 5. Conditional Can Cause a Mandatory Branch to Be Skipped

A Conditional subflow acts according to its conditions' outcomes. If conditions are unmet, the entire subflow can be treated as Disabled, even with Required steps inside.

### 5.1. "User Has OTP" Does Not Mean "User Must Have OTP"

Example:

```text
Forms
├── Username Password Form          Required
└── 2FA                             Conditional
    ├── Condition - User Configured Required
    └── OTP Form                    Required or Alternative per design
```

If the condition only runs 2FA when the user already configured credentials, users lacking credentials can complete the rest without 2FA. This fits an optional rollout policy, yet fails mandatory MFA for all in-scope users.

Do not test solely with an admin account that already has OTP and conclude all users are protected.

### 5.2. Must Define the Path for Users Lacking Credentials

Three business directions must be distinguished:

| Direction | Meaning |
| --- | --- |
| Deny access until valid credential is issued/enrolled | Suitable when self-setup during this login is not allowed |
| Require credential enrollment via controlled workflow | Permits onboarding; requires suitable verification conditions |
| Allow entering app without additional factor | Valid only if policy accepts it and scope is defined |

Do not let the third direction emerge accidentally because a conditional returned false without anyone making a business decision.

### 5.3. Use Fallbacks with Explicit Protective Outcomes

Keycloak documents checking an earlier 2FA subflow and denying if it did not succeed, or prompting OTP setup via another path.

Illustrative model for **a password branch with baseline authentication**:

```text
Forms
├── Username Password Form                 Required
├── 2FA with existing credential           Conditional
│   ├── Condition - User Configured        Required
│   ├── OTP                                Alternative
│   └── WebAuthn second factor             Alternative
└── Deny if 2FA did not succeed            Conditional
    ├── Condition - sub-flow executed      Required
    │   ├── Flow name: 2FA branch above
    │   └── Check result: not-executed
    └── Deny Access                        Required
```

The name `not-executed` must be understood per the condition's documented meaning: inverting the check of whether the subflow executed with a successful outcome. Do not rely merely on whether a screen appeared.

Point to the exact subflow and place the fallback where it is actually evaluated. If Forms itself is skipped by another path, a fallback inside Forms will not protect that other path automatically.

Conditional 2FA structure, subflow checking, and fallbacks are described in [Keycloak conditional 2FA examples](https://www.keycloak.org/docs/latest/server_admin/index.html#_conditional-2fa).

## 6. Do Not Use Allow Access as an Authentication Fallback

`Allow Access` is an authenticator that returns success by design. It does not require users to prove passwords, OTPs, or key possession simply because it sits inside a group named "MFA."

Example structure that can weaken an additional-factor group:

```text
Additional factor                      Required
├── OTP                                Alternative
└── Allow Access                       Alternative
```

An always-succeeding branch is not an equivalent fallback to an authentication factor. A subflow's name does not change the proof provided by its executions.

Similarly, do not fix provider errors or onboarding issues by adding Allow Access to an error branch while still claiming "MFA mandatory."

`Deny Access` can be used in branches requiring conditional denial. However, a Deny Access sitting in an unexecuted branch does not protect other paths. Evaluate both its conditions and placement. [Keycloak documentation on Allow Access and Deny Access](https://www.keycloak.org/docs/latest/server_admin/index.html#_conditions-in-conditional-flows).

## 7. Condition Data Must Come from Trusted Sources

A flow can use conditions based on roles, user attributes, groups, client scopes, or used credentials. Alongside true/false logic, determine **who can alter that data**.

### 7.1. Self-Editable Attributes Can Neutralize Policy

Suppose an organization uses an attribute:

```text
mfa_exempt = true
```

to skip a step. If users can edit this attribute via their profile or an integrated API, the exemption authority has been handed to the very person subject to the policy.

Control write sources, edit permissions, and attribute sync. Merely hiding the field in a theme is insufficient if an API path still permits writes.

Keycloak provides view/edit permission settings for user profile attributes. Attributes serving as inputs to security decisions must be governed with appropriate permissions. [Keycloak user profile guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_user-profile).

### 7.2. Roles and Groups Also Require Proper Governance

If a role controls MFA exemption, assigning that role is a security-impacting action. Check admin permissions, composite roles, group inheritance, and sync sources.

Do not inspect only role names on a test account while ignoring how it gets granted to other accounts.

### 7.3. Optional Scopes and Query Parameters Are Not Mandatory Mandates

If MFA activates only when the client sends an optional scope or a level-request parameter, users can take a request omitting that data unless another policy protects it.

When an operation truly requires a strong level, the resource must validate outcomes per server policy. Do not rest the entire protection requirement on a parameter the client can omit or alter.

Likewise, a network/IP-based exemption must use data controlled by proxies and the deployment infrastructure. An arbitrary header or query value is not proof the user is on a trusted network.

## 8. Having a User in Context Does Not Mean the User Is Authenticated

A username entry step can identify a target account without proving the actor owns that account.

Example of a flawed assumption:

```text
Username Form                 Required
OTP setup or Allow Access     Required
```

Every line saying Required does not prove an appropriate first-factor mechanism exists.

Distinguish:

- Identifying the user to select policy.
- Authenticating credential ownership.
- Enrolling a new credential.
- Placing a user in context via a trusted identity mapping.

Keycloak notes that some second-factor authenticators allow users lacking credentials to set up a credential during login. Thus, flows must have an appropriate first-factor authentication mechanism, such as password or properly configured passwordless WebAuthn. [Keycloak flow creation notes](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

If business policy requires proving a pre-existing factor, do not treat setting up that factor on the spot as equivalent proof.

## 9. Check Every Path Outside the Forms Branch

### 9.1. Cookie SSO

SSO is a valid mechanism, not automatically a vulnerability. The question is whether the reused context meets policy.

Check:

```text
Which method created the session?
Which authentication level was achieved?
Is that level still fresh enough?
Does the current client require higher assurance?
```

If policy requires step-up, use authentication level logic and verify corresponding claims. Do not simply add OTP in Forms expecting cookies to always be forced through that branch.

### 9.2. Login via IdP

When a Browser flow redirects to an IdP, the workflow can continue along the broker path and not execute the rest of the Browser flow as a normal sequential list.

If an additional factor must run after IdP login, configure a post login flow or suitable mechanism and test the final outcome. First broker login serves only initial appearance and account linking/creation, not a policy required after every IdP login.

Do not trust any arbitrary IdP as having performed MFA merely because the user logged in there successfully. Explicit trust policies and context mappings are needed. [Keycloak post login flow guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_identity_broker_post_login).

### 9.3. Passkeys and Other Methods

A passkey path may be accepted by policy without prompting OTP. That should be grounded in the configuration and properties of the method, including appropriate user verification requirements.

Do not lump all "WebAuthn" into one meaning. Passwordless WebAuthn and WebAuthn used as a second factor serve different roles in flow structure.

### 9.4. Recovery and Credential Reset

A weak recovery path can defeat the goal of a stronger primary login path. Check how users can traverse forgot password, new factor enrollment, account linking, or recovery info changes.

These paths do not necessarily show the same MFA screen, yet they must enforce acceptable proof and policy. Do not temporarily drop checks just so "users don't get stuck" without defining a proper recovery procedure.

### 9.5. Other Grant Types

If the app still allows another token issuance path such as Direct Access Grants, editing Browser flow does not push that path through the same authentication screens. Inventory actually enabled paths and apply appropriate policies to each.

Do not treat a successful Browser flow test as proof that every way of getting a client token satisfies the same level.

## 10. Verify the Exact Effective Flow

A configuration without bypass branches still fails to protect requests if requests use a different legacy flow.

Inventory:

| Selection Point | Examples to Check |
| --- | --- |
| Realm binding | Browser, Registration, Reset credentials |
| Client override | One client still using legacy Browser |
| Client Policies | Conditions selecting another flow |
| IdP configuration | First login and post login flows |
| Tenant/realm | Which issuer requests are sent to |
| Protocol/request type | Browser OIDC, SAML, or token endpoint |

When multiple clients share SSO, authentication level meanings must also be consistent. If a weak flow assigns the same strong level another flow uses for protection, the weak path can compromise session reuse at the other client.

## 11. Configuration Review Procedure Before Activation

### 11.1. Lock Policy Scope

Document users, clients, actions, and allowed exceptions. Example:

```text
Client: admin-portal
Subject: course administrators
Policy: strong level before entering sensitive admin operations
Exceptions: only approved equivalent methods
Users lacking credentials: must not take password-only path
```

### 11.2. Draw the Tree and List All Potentially Successful Paths

For each path, record:

```text
Branch entry conditions
First-factor authentication mechanism
Additional factor or equivalent proof
Conditions causing branch to be skipped
Resulting claims/authentication level
Resource point validating the outcome
```

Do not just read top-to-bottom once. Consider Try another way options, SSO, and IdP paths.

### 11.3. Look for a Counterexample

Ask: "Is there any account or credential state that allows succeeding while missing mandatory proof?"

A counterexample can be documented as:

```json
{
  "client": "admin-portal",
  "userState": "password_configured_otp_absent",
  "entryPath": "browser_password",
  "observedPath": [
    "Username Password Form: success",
    "Conditional 2FA: skipped"
  ],
  "unexpectedOutcome": "application_access_granted"
}
```

This is a test evidence template, not a mandatory Keycloak event schema.

A clear counterexample pinpoints the condition or gate to fix. There is no need to overhaul the entire flow if the flaw resides in one specific branch.

### 11.4. Fix Where Scope Is Covered Accurately

This may require:

- Changing group/requirement relationships in the relevant branch.
- Removing successful paths weaker than policy.
- Adding deny behavior or controlled onboarding for missing-credential cases.
- Applying dedicated policies for brokering or SSO.
- Adding level and freshness checks at the API.

Do not simply move a gate to the top level without re-checking Required/Alternative and user context. Moving position can break logic or still miss a broker path.

### 11.5. Re-Run Related Paths

A bypass fix must preserve permitted paths. Blocking password-only while breaking an approved passkey path means the configuration still fails its goal.

## 12. Enforce Policy at the Resource

Authentication flows establish and describe authentication context. The API must still verify permissions and levels suited to the action.

Pseudocode:

```text
handleSensitiveOperation(request):
    context = validateCredentialForThisResource(request)
    requireBusinessPermission(context, request.target)

    policy = requiredAuthenticationFor(request.operation)
    if context does not satisfy policy:
        denyOrChallengeForStepUp()

    executeAccordingToBusinessRules(request)
```

This is a control layer independent of whether the UI shows a button. Do not use an ID Token as an access token for an API just because it contains authentication level data.

If policy relies on ACR, verify issuer, value meaning, and freshness per contract. ACR request parameters from the browser can be altered; verified outcomes are what decisions rely on.

A token with a valid signature yet misconfigured level assignment can still drive wrong decisions. Thus, API checks complement proper flow configuration rather than replacing sound flow design.

## 13. Bypass Test Matrix

| Case | Variant to Test | What to Ensure |
| --- | --- | --- |
| A | User with password and OTP | Standard path succeeds per policy |
| B | User with password only | Cannot enter scope requiring additional factor via weak path |
| C | Remove OTP from user who previously used MFA | Does not silently create an out-of-policy password-only path |
| D | Wrong OTP, cancel screen, or go back | No unpermitted successful branch emerges |
| E | Try another way | Every accepted choice meets policy |
| F | Cookie from password-only session | Not treated as strong level when policy demands higher |
| G | Cookie from strong-level session within/past age | Reused or stepped up per policy |
| H | First-time and subsequent IdP login | Mandatory requirements handled properly on both paths |
| I | User with and without passkey | Does not confuse enrollment, identification, and authentication |
| J | User edits condition-related attribute | Cannot self-grant exemption from protection step |
| K | Drop optional scope/ACR request in URL | Resource still enforces required level |
| L | Client with old override | Does not misjudge which flow is selected |
| M | Forgot password or recovery | Does not weaken access conditions after recovery |
| N | Additional-factor provider unavailable | Does not fall back to Allow Access or password-only path |
| O | Another grant still enabled | Does not create a token path violating client policy |

Do not check only that the UI displayed OTP. After each case, observe the authentication outcome, relevant claims, and ability to execute a protected operation.

### 13.1. Test Missing Credentials Across States

A test account set should include:

```text
No additional credentials
OTP only
WebAuthn second factor only
OTP and WebAuthn
Passkey/passwordless if supported
Credential removed or no longer usable
```

This set exposes conditions written to work only for one sample user.

### 13.2. Test Condition Data

For every role or attribute altering the path, test:

- Present and absent values.
- Valid and unexpected values.
- Coming from admin sources and user-writable sources.
- Altered via sync from external systems.
- True conditions and negated condition outcomes.

Do not assume missing data always means "protect more strictly." In many configs, missing data makes the condition false and skips the entire branch.

## 14. Rollback-Capable Deployment

Work on a flow copy with a dedicated alias in a test environment. Record bindings, overrides, and related configurations before making changes.

Once a fix passes needed cases:

1. Identify target client/realm scope.
2. Switch the flow selection point for that scope.
3. Read back effective configuration.
4. Re-test successful paths and paths that must be blocked.
5. Monitor error rates, enrollment requests, and support feedback.
6. Retain ability to restore previous bindings/overrides.

Do not edit the active flow directly and delete the old copy before confirming admin login remains intact for recovery. In a multi-tenant shared realm, check impact across all related authentication paths.

Configuration rollback does not undo credentials created, deleted, or reset during the test window. Those data changes must be reviewed separately.

## 15. Lab Exercise: Prove a Mandatory Branch Cannot Be Bypassed

In a test realm, choose a client and a specific policy, such as requiring an additional factor on the password branch before entering the admin app.

1. Duplicate the source flow to a test alias.
2. Draw the tree and mark points where execution can succeed.
3. Prepare a user with OTP and a user without OTP.
4. Demonstrate Conditional 2FA behavior on both users.
5. If the user without OTP gets in unintentionally, record the counterexample.
6. Design a deny or onboarding fallback per chosen policy.
7. Check all alternative branches, Cookie, and IdP paths in scope.
8. Test cancellation, wrong credentials, Try another way, and credential removal.
9. Verify results at the protected resource, not just the login screen.
10. Roll back to the source configuration and note behavioral differences.

Lab outcomes must identify the protection requirement, which path previously weakened it, which change blocked that path, and evidence that valid paths still function. This is how to evaluate a "mandatory step" by whole-system behavior rather than just a Required label in the config tree.