# AAL2

## Lesson Objectives

An account with MFA enrolled does not necessarily have a session authenticated with two factors. A user may have just come through another sign-in path, used a recovery mechanism, or only completed the first step of a flow. To use authentication assurance in IAM, the system must know what the authentication event actually proved.

**AAL2 — Authentication Assurance Level 2** is an authentication assurance level requiring proof of control over two distinct types of authentication factors, bound to a subscriber account. This lesson uses **NIST SP 800-63B-4**, part of Revision 4, as its reference framework. [NIST SP 800-63B-4, Introduction](https://pages.nist.gov/800-63-4/sp800-63b/introduction/)

After this lesson, you will be able to:

- Explain why two UI steps do not automatically equate to two factors.
- Distinguish replay resistance from phishing resistance.
- Identify conditions when using OTP, security keys, and passkeys for multi-factor authentication.
- Describe how to establish, elevate, and bound session lifecycles.
- Combine AAL2 with resource permissions, SSO, and account recovery processes.

## 1. What Does AAL2 Assure?

AAL focuses on whether the accessing party controls the authenticators bound to the account. An **authenticator** is a mechanism producing authentication evidence, such as an OTP app or a cryptographic key activated by a PIN.

AAL2 does not by itself prove that the real-world name in the profile is accurate. Identity proofing belongs to the IAL axis. It also does not decide which data may be read: access permissions remain controlled by authorization policy.

For example, Mai may use a pseudonymous account with strong authentication. Conversely, an account with a proofed identity can still be compromised if sessions or recovery paths are not properly protected.

### Distinguishing Three States

| State | Meaning |
|---|---|
| Account has MFA enrolled | Possesses authenticators or methods to perform MFA |
| A flow supports AAL2 | Design and configuration are capable of performing compliant authentication |
| Authentication transaction achieved AAL2 | Specific authentication event has corresponding evidence and checks |

Do not take the first state to automatically conclude the third state. Level assessment must tie to the actual transaction and context, not merely an account label.

## 2. Two Factors Are Not Two Screens

Factor categories are commonly interpreted as follows:

- **Something you know:** something the user knows, such as a password or activation PIN.
- **Something you have:** a device or secret the user proves they control, such as a key inside an authenticator.
- **Something you are:** a biometric characteristic used through an appropriate mechanism.

Two factors can be fulfilled using two authenticators or a single multi-factor authenticator. It is not mandatory for each factor to have a separate screen or separate device.

| Illustrative Authentication | Analysis |
|---|---|
| Password followed by another independent PIN, both checked as memorized secrets | Two checks of the same knowledge factor type |
| Password and TOTP from a bound authenticator | Can combine knowledge and possession factors; must still satisfy implementation requirements |
| Merely touching a security key without user verification | Does not automatically prove two factor types |
| Cryptographic key activated by PIN or biometrics per appropriate mechanism | Can be a multi-factor authenticator |
| `deviceId` and `trustedDevice=true` self-sent by client | Not authoritative device authentication evidence |

Biometrics are not considered an independent authenticator in the NIST model; they must be combined with a suitable physical authenticator. [NIST SP 800-63B-4, Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

### Role of a Local PIN

A PIN used to activate a key inside an authenticator differs from a password sent to a server. The user can enter the PIN locally, while the server checks the cryptographic protocol result and facts indicating activation requirements were met.

Therefore, one should not require sending a password to the server in every AAL2 flow. Also do not count unlocking a phone screen earlier as a second factor if the protocol and configuration lack an appropriate basis for the authentication event under evaluation.

## 3. Key Requirements Under Revision 4

| Component | Point to Remember |
|---|---|
| Factors | Two distinct factor types via an appropriate protocol |
| Cryptography and channel | Satisfies cryptographic requirements; uses an authenticated and protected channel |
| Replay resistance | At least one authenticator must be replay-resistant |
| Phishing resistance | Verifier must offer at least one phishing-resistant option |
| Reauthentication | Must define overall timeout; recommended no more than 24 hours |
| Inactivity | Recommended timeout no more than 1 hour |

The time limits above are **SHOULD** level, not a rewrite into absolute **SHALL** limits for all deployments. Detailed requirements and additional scopes are presented in [NIST SP 800-63B-4, Section 2.2](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

A product may apply shorter limits or require a phishing-resistant method for a specific operation. That must be documented as the service's policy, rather than stating every system using AAL2 behaves identically.

This table orients reading the standard; it is not the sole basis to declare a product or flow fully satisfies AAL2.

## 4. Replay Resistance and Phishing Resistance Differ

**Replay resistance** limits the ability to reuse an authentication result for another attempt. **Phishing resistance** prevents an impersonating party from obtaining secrets or authentication results usable at the real party under the protocol model.

An OTP accepted only once can still be entered by a user into a fake site. The impersonator can relay the still-valid code to the real service before it is used. Thus, OTP is not considered phishing-resistant. [NIST SP 800-63B-4, Section 3.2.5 and OTP requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

### Consequences When Selecting Methods

Password combined with TOTP can be an MFA option in an appropriate deployment, yet should not be presented as a phishing-resistant option. When policy requires phishing resistance, the system must check that property beyond the AAL tier.

An admin portal may let users read routine data using an accepted method, yet require phishing-resistant authentication before altering identity-source configurations. This is an action-based restriction, not an implicit change in what TOTP means.

### OTP via Email and SMS

NIST does not allow using email as an out-of-band authentication channel; email address confirmation codes or recovery codes belong to different contexts. SMS or PSTN calls fall under restricted categories with corresponding conditions and alternatives; they should not automatically be called banned in all cases. [NIST SP 800-63B-4, Out-of-Band Authentication](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

When evaluating a product, record the specific method rather than just writing "OTP". Channel, binding, validity window, and recovery path all affect design.

## 5. Passkeys, Security Keys, and User Verification

A passkey or WebAuthn credential does not automatically carry an AAL2 label just because the UI provides passwordless login. One must examine what properties the authenticator and actual authentication event hold.

### User Presence Does Not Mean User Verification

In WebAuthn, **UP — User Present** indicates a presence interaction, such as touching the authenticator. **UV — User Verified** indicates the authenticator performed local user verification. The relying party must check the UV result when the flow requires an activation factor, alongside challenge, origin, RP ID, signature, and credential binding to the right account. [W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-2/#sctn-verifying-assertion)

Do not receive a boolean `uv=true` in the body and treat it as evidence. Facts must be checked as part of a valid protocol response.

### Syncable Passkeys Can Support AAL2

NIST allows syncable authenticators to support AAL2 when corresponding requirements are met, including protection of synchronization and how activation factors are used. Synced keys are exportable, so they do not satisfy the non-exportability requirement of AAL3. [NIST SP 800-63B-4, Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)

The design implication is separating:

- A credential capable of multi-factor use vs. a transaction that actually executed the necessary factor.
- Synchronization capability vs. organizational policy permitting synchronization.
- Account authentication vs. managed or compliant device state.

Signing in with a passkey does not automatically prove the device is enrolled in corporate device management. A compliant device also does not replace validating user authentication evidence.

## 6. Structuring the Flow: The First Step Does Not Create a Full Session

With a password and TOTP flow, verifying the password completes only part of the process. The system may create a temporary authentication transaction, yet that transaction must not be permitted to act as a full session for reading protected resources.

```mermaid
flowchart TD
    A[Receive login request] --> B[Verify first factor]
    B --> C[Temporary authentication transaction]
    C --> D[Verify additional factor and transaction binding]
    D --> E{Evidence meets required profile?}
    E -->|No| F[Deny or continue per policy]
    E -->|Yes| G[Establish session with verified auth context]
    G --> H[Evaluate permissions per action]
```

The diagram illustrates one type of flow. A multi-factor authenticator can complete both factors in a single ceremony, without needing to split into two screens.

### Server-Side Responsibility Pseudocode

```text
function finishPasswordAndOtpLogin(request):
    transaction:
        pending = lockPendingAuthentication(request.transactionReference)
        requirePendingTransactionActive(pending)
        requireFirstFactorAlreadyVerified(pending)
        requireExpectedEndpointBinding(pending, request)

        authenticator = loadExpectedAuthenticator(pending)
        requireAuthenticatorActive(authenticator)

        secondResult = verifyAndConsumeOtpOnce(
            authenticator,
            request.otp,
            pending
        )

        context = evaluateActualAuthentication(
            pending.firstFactorResult,
            secondResult,
            deployedAuthenticationProfile
        )
        requireContextMeetsRequestedPolicy(context, pending)

        consumePendingTransaction(pending)
        session = createOrRotateSession(pending.principalId, context)
        persistAuthenticationAuditEvent(pending, context)

    return session
```

This is architectural pseudocode, not an OTP algorithm or a complete AAL2 implementation. Libraries and verification mechanisms must meet applicable requirements, with attempt throttling and proper error handling.

`verifyAndConsumeOtpOnce` must protect against two concurrent requests submitting the same valid code. Checking and marking as used in two unprotected steps can create a reuse window. Similarly, the temporary authentication transaction must bind to the exact principal, exact flow, and have an expiration.

Do not keep an unauthenticated session ID and simply toggle `mfa=true`. Session creation or elevation processes must protect against session fixation and prevent an authentication result from being attached to another session.

## 7. Authentication Context Must Be Established by the Server

An application model may store:

```text
AuthenticationContext
  principal_id
  framework
  revision
  achieved_aal
  authentication_time
  method_record_reference
  phishing_resistant
  session_id
  overall_deadline
  inactivity_deadline
  status
```

This is example application data, not a standard claim schema. Content is derived from verified results and accepted deployment profiles.

Fields like `achieved_aal` or `phishing_resistant` self-sent by the client carry no authority. They also should not be inferred solely from `mfa_enrolled=true` in the account table.

### Elevation Must Bind to the Right Person and Session

When a user holds a session insufficient for a sensitive operation, the application can require step-up. The step-up outcome must apply to the exact principal and session that initiated the request.

If the user authenticates a different account at the IdP, the application must not use that outcome to elevate the old account. If policy requires phishing resistance, completing an OTP is insufficient to satisfy that specific condition.

Do not rely solely on when the API callback arrives. It is necessary to know the actual authentication event timestamp and accepted basis for the achieved level.

## 8. Sessions, Timeouts, and Reauthentication

A session maintains continuity via a session secret; it never rises higher than the level of the authentication event that created it. IdP and application can manage sessions independently. An active access token also does not automatically prove the user is still present. [NIST SP 800-63B-4, Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/)

Must distinguish:

- **Overall timeout:** limit measured from appropriate authentication or reauthentication.
- **Inactivity timeout:** limit during absence of user activity by design.
- **Operation freshness:** separate limit when an action requires more recent authentication.

An application may require authentication within the last few minutes before changing recovery methods, even if the overall session has not expired. The specific duration must be documented as the application's policy.

NIST provides a case for AAL2 reauthentication using a password or biometric match combined with a session secret when the inactivity timeout expired while the overall timeout has not. Do not expand that exception into letting a cookie substitute for a new login. [NIST SP 800-63B-4, Section 2.2.3](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

### Avoid Nominal Level Refreshing

Refreshing an access token, reloading a page, or generating a new ID token is not necessarily an event where the user just reauthenticated. The application must manage timestamps according to exact semantics rather than using token issuance time as authentication time in all cases.

Session cookies must be protected per the application model, including transport channel, scope, and appropriate script-access controls. Cookie expiry dates do not replace server-side session validity checks.

## 9. AAL2 When Using SSO and OIDC

In OIDC, `acr` describes the authentication context class, `amr` provides method information, and `auth_time` expresses authentication time under protocol conditions. Values must be understood per profile and bilateral agreement; the string `acr=2` does not automatically mean NIST AAL2 in every system. [OpenID Connect Core, ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)

An application relying on an external IdP must determine:

1. Which sources are accepted and how claims are verified?
2. Which authentication profile maps to service requirements?
3. Are the used method and phishing-resistance property known?
4. Is the authentication event still fresh enough for the requested action?
5. If information is missing or unrecognized, how does the application handle it?

Do not trust an `X-AAL: 2` header from an arbitrary source. If a gateway forwards authentication context, the forwarding path must be protected and external client-submitted headers of the same name stripped.

Successful SSO also does not mean every return to the IdP involves fresh authentication interaction. The application must evaluate whether the result meets its conditions, even when the IdP still has a session.

## 10. Binding, Fallback Methods, and Recovery

The process of adding, replacing, or revoking authenticators determines who can produce authentication evidence later. NIST requires tracking bound authenticators alongside properties and lifecycle events; adding authenticators must be protected per corresponding processes. [NIST SP 800-63B-4, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/)

### Do Not Let Fallback Paths Quietly Bypass Policy

If the main flow uses a security key yet an old flow allows logging in with just a password and still assigns AAL2, the system mis-evaluated the transaction. If recovery allows creating a restricted session, that session does not automatically share the same capabilities as a session eligible for privileged operations.

Backup codes, additional authenticators, and recovery workflows have distinct roles. One should not treat every code list as the same type of OTP or automatically conclude that having an accepted code achieves the required level.

Support staff resetting MFA can directly impact account control. The requester must be verified, authority limited, and actions logged. Do not preserve a high assurance label simply because the account had an MFA configuration before being reset.

### When Losing a Device or Suspecting Credential Compromise

It is necessary to identify which credentials are affected, how to revoke them, and which sessions can still operate. Revoking an authenticator does not implicitly terminate every issued session or access token unless the system has a corresponding mechanism.

With syncable passkeys, the protection and recovery model of the sync environment must also be examined. Protecting the login protocol does not eliminate all risks from shared credentials or compromised devices.

## 11. Example: Administrator Changing Permissions in Tenant A

Hà has permission to manage members of tenant A. The platform sets an illustrative policy for sensitive role-granting operations:

```text
Account and session are active
AND Hà is allowed to grant the exact role to the exact target
AND change scope lies within tenant A
AND authentication satisfies AAL2 per accepted profile
AND a phishing-resistant method is used
AND authentication event is still fresh enough for the operation
AND valid approval exists if policy requires.
```

The phishing-resistance and freshness requirements in the example are concrete conditions of the operation. Do not use an "admin has MFA" flag to replace the entire expression.

Possible outcomes:

| Scenario | Handling per Example |
|---|---|
| Hà authenticates with a method meeting the profile but not phishing-resistant | Prompt for an appropriate method before the operation |
| Hà uses an appropriate method, but the event is too old | Require reauthentication per policy |
| Hà meets authentication requirements, yet attempts to edit tenant B | Deny due to missing permission scope |
| Hà uses another account's credentials to complete step-up | Do not elevate the current session for Hà's principal |
| Hà completes everything, yet approval does not match the content | Deny change per authorization policy |

MFA and AAL2 help protect the acting identity; RBAC, ABAC, separation of duties, and auditing protect what that person is allowed to do. These responsibilities must be combined, not substituted for one another.

## 12. Misconceptions to Avoid

| Misconception | Appropriate Understanding |
|---|---|
| Entering two secrets equals two factors | Requires two factor categories and suitable mechanisms |
| MFA enabled means every session is AAL2 | Must inspect the actual authentication event and access path |
| Single-use OTP is phishing-resistant | Replay resistance does not prevent all verifier impersonation |
| Touching a key means the user was verified | User presence differs from user verification |
| All passkeys automatically achieve AAL2 or AAL3 | Must inspect activation factors, key properties, and deployment requirements |
| Refreshing a token refreshes authentication time | Token issuance time and authentication event may differ |
| The label `acr=2` is always NIST AAL2 | Requires an accepted profile and mapping |
| Achieving AAL2 grants administrative permissions | Permissions, tenants, and resources are checked separately |

When using AAL2 in IAM, determine the evidence of each transaction, the properties of the method, and the validity of the current session. Then keep those facts bound to the exact principal while controlling permissions, authenticator lifecycles, and recovery paths so that assurance levels remain meaningful in practice.
