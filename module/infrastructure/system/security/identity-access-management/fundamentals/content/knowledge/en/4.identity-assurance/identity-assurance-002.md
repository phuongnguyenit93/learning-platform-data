# Authentication Assurance Level

## Lesson Objectives

In the **Identity assurance** chapter, this lesson explains Authentication Assurance Level and how it is used in identity and access management — IAM. After completing this lesson, you will be able to:

- Distinguish AAL from identity assurance, federation assurance, and business permissions.
- Explain the core differences among AAL1, AAL2, and AAL3.
- Analyze authentication factors, replay resistance, phishing resistance, and key protection.
- Recognize the impact of sessions, reauthentication, account recovery, and fallback methods.
- Describe how an application uses a trusted authentication context to require step-up while still checking resource permissions.

## 1. What Question Does AAL Answer?

**Authentication Assurance Level (AAL)** is the assurance level of the authentication process: how much confidence the system has that the party signing in controls the authenticator bound to the account. This lesson uses the **NIST SP 800-63B-4** framework, avoiding mixing requirements across revisions. [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)

For example, Lan's account may have been properly enrolled, yet one sign-in only checks a password. Another time, Lan uses a cryptographic authenticator with an appropriate activation factor. Two sign-in events do not necessarily have the same assurance level just because they belong to the same account.

AAL should be viewed as a property of **the process performed and the access context maintained**, not a fixed badge attached to every user operation.

### Four Different Questions

| Perspective | Question |
| --- | --- |
| Identity proofing | Through which process was the account bound to the claimed identity? |
| Authentication | How does the acting party prove control over the account's authenticator? |
| Federation | How is the result transferred from the authenticating party to the application and verified? |
| Authorization | What is the subject allowed to do on a specific resource? |

In an IAM system, these parts work together but do not replace one another. A strong authentication event does not re-verify all real-world identity information, nor does it automatically grant administrative permissions.

## 2. Fundamentals: Factors, Authenticators, and the Authentication Process

### 2.1. Authentication Factors Are Not Screen Counts

The three factor categories are commonly expressed as something you know, something you have, and something you are. Multiple pieces of evidence belonging to the same category do not automatically form multiple factors. [NIST SP 800-63-4 — Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/)

| Illustrative Scenario | Analysis |
| --- | --- |
| A password followed by a PIN sent to the verifier as a second secret | Both belong to the knowledge category; one cannot simply count two input boxes to conclude MFA |
| A password and a code from a properly implemented OTP authenticator | Can combine knowledge with control of a code-generating authenticator; the full process must still be evaluated |
| Using a cryptographic key that requires a local PIN or biometric check to activate | Can be a multi-factor authenticator; does not necessarily require two devices |
| IP belonging to the corporate network | Contextual information; does not by itself prove an authentication factor of the subject |

A PIN activating a key locally must be distinguished from a second secret sent to the server. In the activation case, the system uses both control over the cryptographic authenticator and the condition permitting use of that authenticator.

### 2.2. A Multi-Factor Authenticator Does Not Mean Multiple Devices

One device can require two factors for an authentication transaction. Conversely, using two devices does not automatically prove two sufficient factors: one must know what each device and protocol is actually proving.

For example, the fact that a phone was previously unlocked is not enough for an application to assume the current authentication event used biometrics. There must be a basis from the protocol and corresponding verification results.

### 2.3. Biometrics Must Be Bound to an Authenticator

In the NIST model, biometric characteristics are not considered an independent authenticator; they are used alongside a physical authenticator or as an activation factor for a multi-factor authenticator under corresponding conditions. [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

Therefore, a system having a "face scan" screen is not sufficient basis to claim an AAL. It is necessary to inspect what mechanism it is, how it binds to the account and authenticator, what the verifier checks, and how sensitive data is protected.

## 3. Comparing AAL1, AAL2, and AAL3

Key characteristics under NIST SP 800-63B-4 are summarized below; the table does not replace the full requirements for authenticators, verifiers, and operations. [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

| Characteristic | AAL1 | AAL2 | AAL3 |
| --- | --- | --- | --- |
| Factors | Single-factor permitted | Two distinct factors required | Multi-factor, with public-key cryptographic authenticator |
| Replay resistance | Not required at this level | Compliant authenticator required | Required |
| Phishing resistance | Not required | Must offer a compliant option | Required in accepted processes |
| Non-exportable private key | Not required | Not required | Required |
| Authentication intent | Not required | Recommended | Required |

### 3.1. AAL1: Permits Single-Factor, Still Has Protection Requirements

A password-based flow can be a candidate for AAL1 if it meets relevant requirements. AAL1 does not mean storing passwords arbitrarily, skipping transport protection, or accepting any manner of secret checking.

For example, a content portal with basic accounts may choose a lower login policy than an admin portal. That is a choice based on service needs and risk, not a license derived from an interface "only having content".

Using a strong method in an application that only requires AAL1 also does not make the entire operational process automatically satisfy AAL2 or AAL3. Requirements beyond the login action itself must still be examined.

### 3.2. AAL2: MFA Is an Important Condition, Not the Whole Conclusion

The memorable point of AAL2 is two distinct factors. However, the factor count does not cover all conditions regarding protocols, channels, authentication handling, and lifecycle.

For example, an application has passwords and OTP, yet a fallback endpoint still allows creating a full session with just a password. Access through that fallback path cannot be treated as having completed two factors simply because the account has OTP enrolled.

Requiring a phishing-resistant option does not mean every method permitted at AAL2 is inherently phishing-resistant. An organization may enforce stricter policies for specific user groups or actions; that policy must be distinguished from the general description of the AAL level.

### 3.3. AAL3: Not Just Adding an OTP to AAL2

AAL3 introduces conditions on cryptographic authenticators and key protection, not merely counting extra steps. NIST also specifies corresponding cryptographic technical and validation requirements; therefore, simply plugging in a hardware device is not enough to conclude this level is achieved. [NIST SP 800-63B-4 — Authentication Assurance Level 3](https://pages.nist.gov/800-63-4/sp800-63b.html#authentication-assurance-level-3)

A candidate example could be a suitable public-key authenticator requiring activation by a second factor, deployed alongside a compliant verifier, protocol, and session management. The word "candidate" is important: a conceptual feature description is not a compliance assessment.

## 4. Replay Resistance, Phishing Resistance, and Intent Are Different

### 4.1. Replay Resistance

Replay resistance aims to prevent an attacker from taking previously used authentication evidence and re-submitting it as another valid transaction. Transaction-bound challenges or controlled one-time codes are ways protocols express this idea.

### 4.2. Phishing Resistance

Phishing resistance in this context relates to a protocol's ability to prevent evidence from being used against an impersonating party, rather than relying solely on the user noticing an unfamiliar website. An OTP can be relayed while still valid; single-use properties do not automatically prevent that scenario.

### 4.3. Authentication Intent

Intent relates to having an interaction demonstrating deliberate authentication, rather than allowing software to use the authenticator completely outside user awareness. A touch gesture may serve intent, but does not implicitly prove local user verification or a second factor.

These characteristics are specified separately by NIST for authenticators and protocols. [NIST SP 800-63B-4 — Authenticator Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

### Analysis Example

Lan enters an OTP into a fake page. The attacker immediately relays the OTP to the real service. The service may reject a second use, yet still accept the first relayed submission.

In this example, single-use is not enough to prove the transaction is phishing-resistant. Nor can one conclude Lan consented to a specific business action merely because Lan intended to sign in.

## 5. Passkeys, Key Syncing, and Limits of Product Labels

A product or method name such as "passkey" does not by itself determine an AAL. One must know whether the authenticator uses an activation factor, whether keys can be exported or synced, what data the verifier checks, and how other requirements are met.

NIST permits syncable authenticators to support AAL2 when corresponding conditions are satisfied. Key synchronization requires keys to be exportable, so it does not satisfy the non-exportability requirement of AAL3. [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)

| Question About an Illustrative Deployment | Why Ask? |
| --- | --- |
| Does the verifier validate local user verification? | Not relying solely on whether the device UI shows a PIN or biometric prompt |
| Can the key be copied or synced? | Distinguishes key protection properties and permissible scope |
| How is the authenticator bound to the relying party and transaction? | Evaluates relevant protocol properties |
| What fallback methods are accepted? | An alternate access path may not carry the same assurance level |
| How does recovery alter key control? | Must consider the lifecycle, not just normal sign-in |

One should not infer that "passwordless means single-factor". A cryptographic authenticator activated by an appropriate factor can be a multi-factor authenticator. Conversely, removing a password screen does not automatically make a mechanism MFA.

## 6. Required Level, Account Capability, and Actual Authentication Event

Three pieces of information that are frequently conflated must be separated:

1. **Service-required level:** policy set for the application or action.
2. **Enrolled capability:** which authenticators the account has, and which flows it can perform.
3. **Evidence of the current access:** which flow was actually performed and remains valid within the session context.

Illustrative example:

```text
Lan's account:
    has a password and an accepted multi-factor authenticator

Current session:
    created from a single-factor sign-in flow

Administrative action:
    requires a higher and fresh authentication context per policy

Conclusion:
    enrolled capability does not automatically elevate the current session;
    the application must require a compliant flow before proceeding.
```

An `mfaEnabled=true` flag in a profile only describes a configuration state as defined by the product. It does not prove the current login used MFA, is phishing-resistant, or happened recently.

Similarly, an admin account does not automatically possess AAL3. "Administrator" is a permission role; AAL is a requirement and evidence regarding the authentication process. Policy may require administrators to use a stronger flow, yet the system must still enforce that requirement.

## 7. Selecting AAL Based on Service Risk

NIST situates assurance level selection within risk assessment, while also considering the impact of identity mechanisms on privacy and service usability. [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

For an illustrative application, the design team can analyze:

- If another party controls the account, what data can be read or modified?
- Can an action affect just one user or multiple other organizations?
- Does the account have the ability to grant permissions, change authentication methods, or alter trust configurations?
- What devices and methods do users have; how are lost authenticators handled?
- Are there specific requirements for phishing resistance or key protection for any group of operations?

### Internal Selection Example

A platform has public content, customer billing, and a policy administration area. The organization can set different requirements for areas or actions based on its assessment.

One should not assign a fixed AAL level to every system sharing the same business name. Two "reporting" portals may differ drastically in data and harm potential. Tables or educational examples cannot substitute for determining requirements for a specific service.

Signals like an unusual location or new device can trigger additional checks. They do not automatically become a factor and do not raise AAL merely because a computed risk score is high or low.

## 8. Sessions and Reauthentication Are Part of the Problem

Authentication is typically used to start a session, allowing users to continue working without re-presenting full evidence on every request. A session must not be treated as having higher assurance than the authentication event it is based on. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/)

### 8.1. Distinguishing Three Time Concepts

| Concept | Question |
| --- | --- |
| Authentication time | When did the user complete the accepted process? |
| Overall timeout | When is reauthentication required even if the session remains continuously active? |
| Inactivity timeout | How long is the session accepted while idle? |

Token issuance time is a different piece of information. A newly issued token may still rely on an authentication event that occurred earlier. Refreshing a token does not automatically prove the user just re-presented an authenticator.

### 8.2. Reading Mandatory vs. Recommended Limits Correctly

NIST SP 800-63B-4 specifies the following reauthentication milestones; the distinction between **SHALL** and **SHOULD** must be preserved rather than turning everything into one type of limit. [NIST SP 800-63B-4 — Reauthentication by AAL](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

| Level | Overall Timeout | Inactivity Timeout |
| --- | --- | --- |
| AAL1 | Must define a limit; recommended no more than 30 days | May be applied, not mandatory at this level |
| AAL2 | Must define a limit; recommended no more than 24 hours | Recommended no more than 1 hour |
| AAL3 | Mandatory no more than 12 hours | Recommended no more than 15 minutes |

These milestones are not a reason to default to the longest duration for every application. Practical policy must also consider the environment and applicable requirements. "Recommended" also does not mean it can be ignored without weighing the rationale.

### 8.3. An Action Policy Can Be Stricter Than the Session Timeout

Suppose the application sets a dedicated requirement: changing recovery methods must rely on an appropriate authentication within the last 5 minutes. This is an **illustrative value for the example**, not a universal NIST threshold.

Lan may have a valid session whose authentication event is older than this requirement. In that case, the application must reauthenticate per policy before permitting the change. One should not just look at an unexpired cookie or a token with `exp` in the future.

Conversely, a recent authentication using a non-compliant method is also insufficient. **Strength** and **freshness** are two conditions that must be evaluated separately.

## 9. Step-Up Authentication: Elevating Assurance When Needed

**Step-up authentication** is requiring an additional or stronger authentication process when the current context does not satisfy the action's requirements. Depending on the situation, the user may need an additional factor, a different method, or to re-execute the full process.

Not every step-up is "send another OTP". If policy requires phishing resistance, a relayable OTP may still fail to qualify. If non-exportable key properties are required, adding a code-entry step does not create those properties.

### 9.1. Illustrative Flow at the Application

```mermaid
sequenceDiagram
    actor Lan as Lan
    participant App as Application
    participant IdP as Auth Service or IdP
    participant Policy as Permission & Context Policy
    Lan->>App: Request sensitive action
    App->>Policy: Determine permissions and auth requirements
    Policy-->>App: Applicable conditions for action
    App->>App: Check session, context, and freshness
    App-->>Lan: Prompt authentication for missing conditions
    Lan->>IdP: Perform required flow
    IdP-->>App: Result via trusted protocol
    App->>App: Validate result and satisfied requirements
    App->>Policy: Re-evaluate permissions and resource conditions
    Policy-->>App: Allow or deny
    App-->>Lan: Action result
```

The diagram illustrates responsibilities, not all OIDC or authentication protocol messages. Sending a step-up request does not prove the authentication side executed it properly; the application must verify the actual outcome.

### 9.2. Verification Pseudocode on the Trusted Side

```text
function performSensitiveAction(request):
    principal = requireVerifiedPrincipal(request)
    resource = loadRequestedResource(request)

    requireCurrentPermission(principal, request.action, resource)
    requirement = loadAuthenticationRequirement(request.action, resource)
    context = loadVerifiedAuthenticationContext(principal.sessionId)

    if not satisfiesAcceptedProfile(context, requirement):
        return beginBoundStepUpTransaction(principal, request, requirement)

    if not satisfiesFreshness(context, requirement):
        return beginBoundReauthentication(principal, request, requirement)

    requireCurrentPermission(principal, request.action, resource)
    requireBusinessConditions(resource, request.action)
    return executeWithinRequiredConsistencyBoundary(request, resource)
```

This is a custom model to separate responsibilities, not a NIST-compliant library or configuration. Step-up transactions must be bound to the exact principal, session, and request; do not allow changing the target resource or action beyond permitted scope after completion.

The example uses `satisfiesAcceptedProfile` instead of directly comparing AAL level names. In real implementations, it is necessary to know which source confirms the context, which profiles are accepted, and whether additional properties like phishing resistance are met.

During the time the user switches to the IdP, permissions or resource states may have changed. Therefore, completing authentication does not replace re-checking conditions before performing the operation.

## 10. Passing Authentication Context via Federation

In SSO or federation, an application may rely on authentication at an IdP. The application must receive information via trust relationships and protocols, never accepting a self-asserted `aal` field from the browser.

OIDC has relevant claims: `acr` references the Authentication Context Class; `amr` describes the methods used; `auth_time` is the time of authentication. `iat` indicates when the token was issued. The meaning of `acr` values must be agreed upon by the parties; there is no universal rule that any arbitrary string maps directly to a NIST AAL. [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)

### 10.1. Information Needing a Trust Basis

An illustrative design can store internal context after validating the protocol:

```text
VerifiedAuthenticationContext
    localPrincipal: user-781
    source: approved-company-idp
    acceptedProfile: company-workforce-mfa
    authenticationTime: timestamp provided by trusted source
    phishingResistance: result mapped per trust agreement
    sourceTransaction: verified transaction reference
```

This is illustrative internal data, not standard claim names. The `acceptedProfile` field is meaningful only if the organization has defined what it guarantees and what evidence is accepted.

For example, receiving `amr` indicating password and OTP were used does not fully describe all verifier, session, or lifecycle conditions. The application should not self-declare achieving an AAL simply by seeing two elements in an array.

### 10.2. Outgoing Request vs. Incoming Result

The application can request context or freshness via mechanisms supported by the provider. In OIDC, requesting an `acr` value is not enough to skip checking the actual returned value; a preferred request may not carry the same mandatory weight as an essential claim request. [OpenID Connect Core 1.0 — Requesting the acr Claim](https://openid.net/specs/openid-connect-core-1_0.html#acrSemantics)

In the example, if an operation requires a phishing-resistant profile and the result does not prove compliance, the application must stop or proceed to an appropriate flow. A "login successful" response must not be treated as implicitly satisfying all desired conditions.

### 10.3. Independent IdP Session and Application Session

An application with an expired session may redirect the user to an IdP that still has an active session. The IdP might issue a result based on the old context if the flow allows it. The application still needs to determine whether its own reauthentication requirement has been satisfied.

Logging out at one party also does not implicitly terminate every session at other parties. AAL policy cannot rely solely on "SSO was used" while ignoring each session's lifecycle.

## 11. Enrollment, Recovery, and Fallback Methods

Strong authentication capability depends on authenticators being bound to the right account and managed throughout their lifecycle. Adding, replacing, and recovering authenticators are security events requiring appropriate processes. [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/)

### 11.1. Strong on the Main Flow, Weak Elsewhere

Suppose Lan normally uses a phishing-resistant method. If the application simultaneously allows creating a session with the same permissions and assurance label using a weaker support path, an attacker can choose that path.

The level must be determined by the **actual accepted process**, not inferred from the strongest method the account owns. After a fallback flow, the application may need to restrict actions or require re-satisfying the appropriate profile before sensitive operations.

### 11.2. Recovery Is Not Exempt from Checks

Recovery can help the account owner re-enroll an authenticator, but it must not become a capability to self-elevate context. A support agent marking an account "verified" needs a clear process, evidence, and authority.

When replacing an authenticator or detecting account compromise, it is also necessary to inspect active sessions, tokens, and privileges. Simply revoking an authenticator does not prove that all previously created sessions have been invalidated.

### 11.3. Account Changes Do Not Refresh Authentication

Granting an administrative role to Lan does not make an old sign-in satisfy the authentication requirements of the administrative area. Conversely, role revocation must take effect even if the session has a strong authentication context. Permission lifecycle and authentication context are distinct inputs to access decisions.

## 12. How AAL Coordinates with Authorization and Privileges

A decision for a protected action can be expressed conceptually as:

```text
Allow execution when:
    identity and session are accepted
    AND account and membership are active
    AND permissions for the action and resource are satisfied
    AND authentication context meets the action's requirements
    AND freshness and business conditions are satisfied
```

An administrator who authenticated strongly can still be denied because they are not authorized to manage the target organization. A user with read permission may still need step-up before changing authentication methods. Roles should not be modified merely to signify that a login recently met stronger conditions.

RBAC and ABAC organize permission evaluation; PAM manages privileged access by scope and duration. They can set or consume authentication requirements, but they are not synonymous with AAL.

### Workload Identities

AAL in this lesson's model focuses on user authentication. A workload using certificates or short-lived tokens has its own assurance mechanisms; do not automatically call it AAL3 just because it holds a private key or does not use passwords.

When a workload acts on behalf of a user, the workload identity must be kept distinct from the initiating user's context. A background job must not automatically record that the user just completed MFA merely because the workload obtained a new access token.

## 13. Auditing and Context Data

The system needs to know why an action was allowed, denied, or required additional authentication. An internal event might contain:

```text
actor: user-781
action: account.change-recovery-method
resource: target account
requiredProfile: sensitive-account-change
observedProfile: profile mapped from trusted source
authenticationTime: verifiable timestamp
contextSource: approved-company-idp
result: STEP_UP_REQUIRED
reason: authentication_too_old
requestId: correlation ID
policyVersion: active policy version
```

This structure is only an example, not a standard format. It is necessary to distinguish **step-up requested**, **step-up succeeded**, and **business action completed**. The three events do not substitute for one another.

Logs should not contain passwords, active OTP codes, full tokens, or biometric templates. Device and behavioral data must also be limited according to need and privacy policies.

When a provider changes configuration or a new fallback method is added, the context mapping must be reviewed. A profile label keeping the same name does not prove the actual process retains the same properties.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| AAL is an account permission level | AAL relates to authentication; resource permissions must be checked separately |
| An account with MFA enabled means every session is MFA | Must inspect the flow actually executed in the current session |
| Two screens or two secrets equal two factors | Must distinguish factor categories and how they are proved |
| Having OTP means phishing-resistant | Codes can be relayed; replay resistance does not equal phishing resistance |
| Passkeys or hardware keys are always AAL3 | Must inspect activation, key exportability, protocol, and all relevant requirements |
| Biometrics by themselves prove an AAL | Must examine the authenticator and process in which biometrics participate |
| A new token means a new authentication | Issuance time differs from the user's authentication time |
| Successful SSO is enough for every operation | The RP must verify its own context, freshness, and permissions |
| Device signals or risk scores are a second factor | Signals can adjust policy but do not replace a factor |
| Raising AAL automatically fixes overly broad permissions | Least privilege and authorization still require separate design |

## 15. End-to-End Example: Changing a Recovery Method

A platform allows Lan to view assigned data after sign-in. For changing a recovery method, the organization sets an internal requirement for an accepted phishing-resistant profile and recent authentication.

Lan opens the change screen from an old session. The application checks operation permissions on the target account, then checks the authentication context. If the profile or freshness is not satisfied, the application initiates a step-up transaction bound to Lan's session.

After the IdP returns a result, the application validates the protocol, matches the principal, reads the context per the trust agreement, and evaluates conditions. It does not merely decode a token looking for the string `mfa`, nor does it treat token issuance time as authentication time.

If the result is appropriate, the application re-checks permissions and conditions before applying the change. If the IdP cannot provide the required condition or the user cancels, the operation is not performed. A "login successful" notification elsewhere does not alter this conclusion.

The system records necessary events, sends change notifications per policy, and handles impacts on account control. Thus, authentication requirements are tied to actual actions rather than serving merely as a profile label.

## 16. Questions When Applying AAL to IAM

When analyzing a design, seek concrete answers:

- What does the service or action require, and on what risk assessment is that requirement based?
- Which factors and properties do the accepted methods actually prove?
- Do the authenticator, verifier, and session management implementations satisfy all relevant conditions?
- How does the system distinguish enrolled capabilities from the authentication event underlying the current session?
- From which source do context and authentication time originate; if using federation, under what agreement are values mapped?
- When step-up is needed, where is the transaction bound and the result verified?
- Do fallback methods, recovery, and old sessions alter the actual accepted level?
- After sufficient authentication, are action and resource permissions still enforced?

These answers help apply AAL as an enforceable, verifiable requirement across the authentication, session, federation, and authorization chain of an IAM system.
