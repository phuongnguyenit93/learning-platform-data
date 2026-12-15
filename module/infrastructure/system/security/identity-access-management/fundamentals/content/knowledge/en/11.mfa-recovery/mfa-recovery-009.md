# Phishing-resistant MFA — Multi-Factor Authentication Resistant to Verifier Impersonation

## 1. Why is enabling MFA insufficient to claim phishing resistance?

MFA requires multiple categories of authentication evidence, such as a password combined with a code from an authenticator app. This reduces account takeover risk when an adversary only has the password. However, if the user can hand both the password and the one-time code to a fake site, the adversary can still relay them to the real system.

Phishing-resistant MFA adds an essential requirement: the authentication protocol must ensure evidence cannot be effectively used at an imposter verifier to authenticate on the user's behalf to the real verifier. This protection stems from the protocol's mechanics rather than relying entirely on the user spotting a fake domain name.

NIST defines phishing resistance by the ability to prevent revealing secrets and valid authentication outputs to an imposter verifier without relying on user vigilance. Manual OTP-entry methods are not considered phishing-resistant because outputs can be relayed. [Source: NIST SP 800-63B-4, Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing).

In this lesson, the goal is to understand the cryptographic bindings that create this property, select appropriate MFA flows, and keep policies consistent across login, recovery, sessions, and privileged permissions.

## 2. A one-time code can still be relayed

Consider a hypothetical scenario: An needs to sign into the admin portal. An adversary sends An a page mimicking the real portal UI, then relays the data An enters to the real system.

```text
An enters password and OTP
          ↓
Fake site controlled by adversary
          ↓ relayed while code is still valid
Real authentication endpoint
          ↓
Session issued inside adversary-controlled flow
```

TOTP is valid only for a limited window and can be guarded against reuse. Yet the very first use can still be the adversary relaying the code. "Single-use" and "usable only for the right verifier" are two different properties.

Similarly, push approval actions can be tricked or exploited via repeated requests causing the user to tap approve. Number matching helps users compare context and reduces certain accidental approvals; comparing numbers alone is not enough to conclude the protocol cryptographically binds to the genuine verifier.

HTTPS on the fake site does not solve this scenario either. It can protect An's connection to that fake site while the site remains under the adversary's control. An encrypted-connection icon is not proof that the user is interacting with the exact service they intended to reach.

## 3. Cryptographic binding to the verifier

NIST identifies two ways to achieve phishing resistance: channel binding and verifier name binding. The first binds evidence to a specific authentication channel; the second binds it to the authenticated verifier's identity. WebAuthn is an example of verifier name binding; TLS client-certificate authentication is an example of channel binding. [Source: NIST, Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing).

To visualize the difference, compare two statements:

```text
Re-entered OTP:
"Here is the current code I have."

Evidence bound to verifier and challenge:
"I control the key registered for this service,
and I am answering that service's specific authentication request."
```

This is a learning illustration, not the protocol's actual wire format. The key takeaway is that a valid response carries not merely a sign that "the user holds a secret," but also a binding the verifier can check.

A random challenge prevents replaying old responses. Verifier binding prevents using responses at the wrong service. Credential-owner checks prevent using a valid credential to sign into the wrong account. These checks address distinct problems and must work together.

## 4. Comparing methods across real flows

| Method | Can provide MFA in an appropriate setup? | Properties to note when evaluating phishing |
| --- | --- | --- |
| Password and SMS OTP | Yes | Manually entered codes can be relayed; phone-number risks also apply |
| Password and TOTP | Yes | Codes do not self-bind to the verifier the user is viewing |
| Password and push approval | Yes | Protocol and approval context must be examined; a bare approve button is insufficient |
| Password and hardware OTP token | Yes | Hardware device may still output manually entered codes vulnerable to phishing |
| Password and compliant FIDO/WebAuthn key | Yes | Can use protocol verifier binding; backend must verify properly |
| Passkey with appropriate user verification | Can replace password + additional factor flow | Evaluate UV, authenticator capabilities, and actual policy |
| Client certificate with appropriate activation mechanism | Yes | Consider channel binding, key protection, and activation factors |

This is an architectural analysis table, not a product certification list. Two USB devices can implement completely different protocols: one outputs OTPs for manual entry, while the other generates service-bound signatures. Hardware form factor does not determine phishing resistance.

OTP-based MFA still holds value in reducing risk from leaked passwords. When the requirement is resisting relay through imposter verifiers, add a mechanism meeting that exact requirement rather than simply adding more user steps.

## 5. How does WebAuthn make a difference?

WebAuthn uses Relying Party-scoped public-key credentials. During authentication, the authenticator produces an assertion; the server checks it using the public key bound to the account. Verified data includes challenge, origin, RP ID, and signature, along with ceremony conditions. [Source: W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

Hypothetical configuration example of a service:

```text
Valid origin: https://login.example.test
RP ID:        example.test
Fake site:    https://login-example.test
```

A spec-compliant browser will not let the fake site use the legitimate RP's credential merely by requesting an RP ID outside its permitted scope. If the adversary uses a credential belonging to the fake domain itself, the assertion fails the real RP's expected checks.

On the server, never skip origin verification assuming "the browser already handled it." Never take the accepted origin or expected RP ID directly from an untrusted request. These must come from service configuration and explicitly permitted deployment cases.

RP ID and origin are not synonymous. One RP ID can cover a domain scope matching multiple permitted origins; managing subdomains, origins, and trusted apps within that scope is therefore part of the design.

In this hypothetical system, the development team organizes backend checks into these groups:

| Check group | Flaw it prevents |
| --- | --- |
| Pending transaction and challenge | Stale, expired, or cross-request responses |
| Ceremony type and expected origin | Wrong response type or response from an unacceptable context |
| RP ID and authenticator data | Evidence meant for the wrong service scope |
| Credential and owner | Using a credential from another account or tenant |
| Signature and algorithm | Invalid evidence against the stored credential |
| User verification and policy requirements | Accepting an authentication not meeting the required protection level |

The WebAuthn server library must implement the full specification, including extensions, user handle, and relevant credential state; the table above does not replace the standard's verification algorithm. Never hand-roll a check doing only "signature valid" and call it complete WebAuthn.

## 6. User presence, user verification, and factor counts

User presence typically indicates user involvement in an operation, such as touching a security key. User verification is a local user check, potentially via PIN or biometrics depending on authenticator capabilities. These two properties are not interchangeable when policy requires UV.

A key requiring only touch can be paired with a password in an MFA flow. An authenticator protecting key usage with a PIN or biometric can participate in a multi-factor passwordless flow under appropriate configuration and evidence. Never infer factor count solely from screen count or click count.

FIDO describes passkeys as either device-bound or synced across devices. When biometrics unlock passkey use, biometric data is processed on-device without sending biometric templates to websites. [Source: FIDO Alliance, Passkeys FAQ](https://fidoalliance.org/passkeys/).

The backend must rely on verified protocol results and accepted properties. A `userVerified=true` string sent by the frontend is not equivalent to checking the UV flag in valid authenticator data.

UI labels like "Face login," "hardware key," or "fingerprint sign-in" also insufficiently describe protection level. Determine what evidence is produced, whether it can be relayed to another verifier, and which MFA policy it satisfies.

## 7. Synced passkeys, device-bound keys, and assurance levels

A synced passkey can retain the protocol's phishing resistance when used properly. Sync capability does not turn it into an OTP that can be typed into any website. However, managing and recovering the passkey provider's account introduces additional dependencies to evaluate.

With device-bound credentials, the organization must handle lost or broken devices. If the recovery procedure needs only an unverified phone call, the benefit of a well-protected key can be undermined by that bypass.

Do not automatically assign AAL3 to every passkey or USB key. NIST requires AAL3 authenticators to be phishing-resistant and use non-exportable private keys; synced authenticator keys are by nature exportable outside device boundaries. AAL3 also imposes further requirements beyond these two conditions. [Source: NIST SP 800-63B-4, AAL3 and Non-Exportable Keys](https://pages.nist.gov/800-63-4/sp800-63b.html#aal3).

For a concrete IAM system, explicitly state the policy properties to know: whether UV is required, whether sync is permitted, whether hardware attestation is required, how lost credentials are handled, and who can modify those requirements.

Attestation can inform authenticator evaluation, yet hardware models should not be inferred from user-entered display names. Similarly, lacking trusted attestation does not mean the protocol loses all phishing-resistant properties; it limits what conclusions can be drawn about device origin and attributes.

## 8. Policy must rely on the authentication event that occurred

An account having a registered passkey does not mean the current session used a passkey. The user might have just signed in with TOTP or completed a restricted recovery flow.

For example, an admin portal adopts the rule: changing administrative roles requires a recent phishing-resistant authentication, satisfying policy MFA, performed by the right actor. The backend needs a server-managed authentication context, such as:

```text
subject_id
tenant_id
verified_authentication_method
mfa_policy_satisfied
phishing_resistance_verified
user_verification_result
authentication_time
credential_reference
authentication_policy_version
```

This is an illustrative internal model, not a standard WebAuthn or OIDC schema. Values must be derived from verified results or trusted identity sources, never copied straight from client-asserted booleans.

Operation evaluation pseudocode may look like:

```text
authorizeSensitiveAction(actor, action, authContext):
    requireAccountActive(actor)
    requirePermission(actor, action)
    requireSameSubjectAndTenant(actor, authContext)
    requireTrustedAndCurrentAuthContext(authContext)

    if not authContext.satisfiesMfaPolicy(action):
        requireStepUpAuthentication
    if not authContext.hasVerifiedPhishingResistance():
        requireStepUpAuthentication
    if not authContext.isFreshEnoughFor(action):
        requireStepUpAuthentication

    allowOnlyTheAuthorizedAction
```

`requireStepUpAuthentication` means halting the current operation and requiring an additional authentication flow; never let the action proceed and show a warning afterward. After step-up, re-verify permissions, account state, and action context.

Phishing-resistant authentication proves a property of sign-in, not signing the contents of every subsequent transaction. If an operation requires approving an exact amount, recipient, or specific permission change, add corresponding transaction-content binding design.

## 9. SSO/OIDC must convey suitable evidence

In an SSO model, the IdP may perform WebAuthn directly while applications only receive outcomes via OIDC. Applications need to know what the IdP authentication satisfied before granting sessions or sensitive action rights.

OIDC defines `acr` for authentication context, `amr` for authentication methods, and `auth_time` for authentication timestamp. Protection-level semantics must be agreed with the IdP; no universal rule says every `mfa` string means phishing-resistant. `acr_values` in a request expresses preferred values and does not by itself prove the outcome met them. [Source: OpenID Connect Core 1.0, ID Token and Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

In the admin portal design, the application must verify tokens per the OIDC flow—including issuer, audience, and required transaction bindings—then check the received authentication context against its IdP agreement. Where required evidence is missing, request appropriate authentication or deny the operation.

Do not rely on an access token that was merely decoded without verification to assign authentication level. Also do not equate fresh token issuance time with when the user last actively authenticated: tokens can be re-issued from an existing session.

Local fallback logins, support accounts, and legacy integrations must be inventoried. If they still grant the same administrative permissions via a weaker flow, requiring "SSO login with passkey" on one button does not cover all access paths.

## 10. Binding, fallback, and recovery belong in the protection scope

An adversary does not have to break WebAuthn. They may try to bind their own credential to the account, use a weaker backup method, or persuade support to remove MFA.

Therefore, deploying phishing-resistant MFA requires protecting credential enrollment and replacement rights as well. An existing session may be insufficient to add a new key; require proper re-authentication, risk checks, and change notifications. OWASP treats changing factors as sensitive operations needing separate protection. [Source: OWASP Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

For the hypothetical admin portal, a consistent policy might include:

- Routine admin flows require a phishing-resistant method satisfying MFA policy.
- Users register compliant backup authenticators before needing recovery.
- Recovery does not immediately grant a full admin session without evidence meeting requirements.
- Post-recovery credential and session changes are evaluated against suspected compromise scope.
- Emergency exceptions have accountable owners, scope, expiration, and audit evidence.

There is no need to delete every fallback option blindly. Define which state and permissions each option is permitted to reach. A flow that restores credential-setup authority can be useful without allowing direct entry into administrative functions.

If the product offers "try another way," UI and backend must enforce the same policy. Never let the frontend ask for a security key while an API endpoint still issues the exact same session after SMS OTP.

## 11. Threats that still must be handled post-login

Phishing-resistant MFA focuses on the authentication protocol. It does not automatically protect every part of an IAM system.

| Remaining threat | Why additional mechanisms are needed |
| --- | --- |
| Stolen cookies or bearer tokens post-login | Adversary can use session credentials without repeating initial ceremony |
| Malware on endpoint or compromised browser | User's trusted environment can be observed or controlled |
| App vulnerabilities or compromised legitimate origin | Authentication method cannot fix hijacked application logic |
| Overly broad RBAC/ABAC grants | Valid login can still receive excessive privileges |
| Tricking user into authorizing unwanted apps | Valid sign-in does not prove a consent decision was sound |
| Abused recovery or support | Adversary can alter account control without breaking login protocol |

Combine session protection, endpoint management, application controls, least privilege, and auditing. Never market a product as "unphishable" merely because one authenticator type was added.

A session created after WebAuthn also does not automatically become a device-bound token. If it remains a bearer token, storage protection, transport, lifetimes, and token revocation still require dedicated design.

## 12. Risk-based rollout and operational readiness

IAM teams can start with high-impact paths: identity administration, role changes, secret management, and sensitive system access. Before enforcing mandatory use, ensure users have compatible devices and a working support workflow.

A rollout plan for an admin portal might follow these steps:

1. Inventory all login paths and equivalent privilege-granting paths, including local, SSO, API, and backups.
2. Select accepted authenticator properties per action type and define backend evidence checks.
3. Establish primary methods, backups, and revocation flows; protect binding as a credential change.
4. Enforce requirements in the backend and at federation boundaries, not solely in the UI.
5. Monitor failures, recoveries, exceptions, and usage of non-compliant methods.

During migration, multiple methods can coexist while distinguishing which permissions each session may exercise. Never label an entire account phishing-resistant while users can still reach the exact same functions via an old method.

Audits should record the actual method used, applied policy, verification outcome, and necessary timestamps. Never log OTPs, private keys, session tokens, or intact credential payloads for debugging.

## 13. Design verification scenarios

| Scenario | Expected outcome |
| --- | --- |
| Response for already used challenge is replayed | Rejected for the new authentication |
| Assertion has valid signature but unacceptable origin | Rejected |
| Valid credential belonging to another account or tenant | Does not log in or elevate the current subject |
| Policy requires UV yet response lacks it | Required authentication level not granted |
| Account has a passkey yet current session used only OTP | Session is not treated as phishing-resistant |
| SSO returns context weaker than application requires | Step-up or denial per policy |
| User switches to SMS in backup flow | Does not receive same privileges if SMS fails operation requirements |
| Recovery completed without meeting admin auth requirements | Holds only permitted recovery or setup authority |
| Session token revoked post-incident | Access components actually enforce revocation state |
| Primary authenticator lost | Pre-designed and audited backup path exists |

Tests must run in authorized environments using test accounts and test domains. The goal is verifying policies and protocol bindings, not merely confirming the passkey sign-in button works on the happy path.

## 14. Applied exercise

An enterprise added WebAuthn at the IdP, yet the admin application checks only a generic `mfa` claim. Users can switch to TOTP and still receive the exact same privileges. Support staff can also remove MFA after asking date of birth; admin session cookies are long-lived and are not re-evaluated when credentials change.

Redesign the policy and answer:

1. What evidence does the application need to distinguish relayable MFA from phishing-resistant authentication?
2. Which parts belong to WebAuthn checks at the IdP, and which belong to the OIDC contract and authorization at the application?
3. What permissions may backup and recovery flows grant before the user satisfies the policy again?
4. Why do cookie protection and session revocation remain necessary after deploying WebAuthn?
5. Which access paths must be verified before announcing that administrative functions mandate phishing-resistant MFA?

The solution must clarify protocol, authentication event evidence, and enforcement points. Factor counts, device types, and UI labels carry meaning only when they accurately reflect constraints the backend genuinely verifies.
