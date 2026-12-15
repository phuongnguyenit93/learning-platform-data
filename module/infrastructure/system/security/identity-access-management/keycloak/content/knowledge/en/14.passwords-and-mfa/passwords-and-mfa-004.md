# WebAuthn for multi-factor or passwordless authentication

WebAuthn lets users prove possession of a public-key credential through an authenticator such as a security key, a device platform authenticator, or a passkey provider. Keycloak can use this mechanism as an additional factor after a password, or as a passwordless login method.

Those two uses do not share the same requirements. A simple key touch proving user presence is not automatically equivalent to user verification via PIN or biometrics. Likewise, omitting a password is not enough to conclude an authentication satisfies MFA. You must evaluate the authenticator, User Verification, the flow, and any remaining fallback paths.

This lesson explains the mechanism, policy choices, and system-level WebAuthn deployment in Keycloak, applicable to OIDC or SAML applications on any platform.

## 1. Roles of Keycloak and applications

In a typical login:

```text
Application → redirects user to Keycloak
Keycloak    → coordinates WebAuthn with browser and authenticator
Keycloak    → issues OIDC or SAML result to application
```

Keycloak is the WebAuthn Relying Party. At the same time, for OIDC applications, Keycloak is the OpenID Provider. The same acronym "RP" is used across protocols, so always specify which relationship is meant.

Applications using Keycloak do not have to call WebAuthn APIs directly or store users' public keys. They continue integrating via their chosen login protocol and verify authentication results, permissions, and their own sessions.

Keycloak documents WebAuthn support and notes that outcomes depend on the authenticator, browser, and user platform. See [W3C Web Authentication in Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_webauthn).

## 2. Public-key mechanism instead of shared secrets

Conceptually, a credential consists of a key pair and associated identifying metadata. The server holds public verification data; the authenticator manages private-key usage.

### Credential registration

```mermaid
sequenceDiagram
    participant U as Verified user
    participant K as Keycloak
    participant B as Browser and platform
    participant A as Authenticator
    K->>B: Registration request, challenge, RP, and policy requirements
    B->>A: Create credential for RP
    A->>U: Request consent and UV if needed
    U->>A: Confirmation or local verification action
    A-->>B: Credential data and registration info
    B-->>K: Registration response
    K->>K: Verify and bind credential to right user
```

### Authenticating with a registered credential

Keycloak generates a fresh challenge. The authenticator produces a cryptographic response for the eligible request; the server checks the response against the registered key and protocol conditions. No account password is sent for server comparison as in traditional password schemes.

Browser and server collaborate to protect credential scope. Verified challenge, origin, RP ID, and related data bind the response to the right context. See [Web Authentication API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API).

Keycloak does not receive private keys to log in on a user's behalf. However, do not claim that every key "never leaves a physical device": synced passkeys have a different model from device-bound credentials.

## 3. User Presence and User Verification

| Concept | What does it prove? | Examples |
|---|---|---|
| User Presence, UP | An action indicating a user is present and participating | Touching a button on a security key |
| User Verification, UV | Authenticator locally verifies the person authorized to use the credential | Authenticator PIN, fingerprint, or face per device capability |

UP and UV are distinct outcomes in WebAuthn. A touch action alone does not prove a PIN or biometric was used. See [UP/UV definitions and flags in WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/).

A PIN unlocking an authenticator is not the Keycloak account password. Biometric data is processed locally by the authenticator/platform according to supported mechanisms; Keycloak receives protocol assertions, not fingerprint or face images to match.

### Why passwordless is not automatically MFA

A cryptographic mechanism proving possession of a key alone can be a single factor. When using the key requires an additional verified activation factor, the mechanism can satisfy multi-factor cryptographic authentication under corresponding policies. NIST draws this distinction clearly. See [Multi-Factor Cryptographic Authentication](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

Therefore, inspect policy requiring UV and actual verification results rather than inferring MFA from the word "passkey," a fingerprint icon, or the absence of a password box.

An authenticator allowing multiple people to share a PIN or register multiple faces must also be evaluated under device policies. UV indicates the authenticator ran a supported verification mechanism, not legal identity proofing of the person at the keyboard.

## 4. Three login experiences to distinguish

| Experience | User supplies | WebAuthn role |
|---|---|---|
| Password and WebAuthn | Password then WebAuthn credential | Additional factor |
| Passwordless with prior user identification | Username or identification step, then WebAuthn | Authentication method without account password |
| Loginless with discoverable credential | Select credential/account from authenticator | May require neither username nor password input |

A discoverable credential lets the client/authenticator locate matching credentials in an experience where the server does not supply a user-specific credential list beforehand. It does not mean exposing private keys or letting arbitrary websites enumerate accounts.

Do not count screen count to count factors. One authentication can combine key plus UV in a single dialog; two screens could just be username followed by password without forming MFA.

For applications, align how authentication outcomes are represented. If using claims like ACR/AMR or SAML contexts, configure and verify their actual meaning. Do not assume every Keycloak version emits identical claims for every WebAuthn login.

## 5. Synced passkeys vs. device-bound credentials

FIDO distinguishes between passkeys that can sync across devices and device-bound passkeys. With synced passkeys, the passkey provider manages protection and availability across authorized devices. With device-bound credentials, keys remain restricted to the authenticator under its model. See [FIDO Alliance on passkeys](https://fidoalliance.org/passkeys/).

| Property to evaluate | Synced passkey | Device-bound credential |
|---|---|---|
| Use on a new device | Depends on provider account and sync mechanism | Usually requires the authenticator itself or enrolling another credential |
| Recovery | Involves the sync provider's recovery process | Involves backup credentials and RP procedures |
| Trust boundary | Includes the provider's protection and recovery mechanisms | Includes key protection on the device and device management |
| Policy fit | Evaluate against target assurance and usability | Evaluate against device/key control requirements and backup capability |

"Platform authenticator" and "roaming security key" describe attachment/connection style, not whether a key can sync. Likewise, a user-assigned label on a credential does not prove hardware model or key-protection properties.

If the organization requires a specific authenticator class, verify policy enforcement capabilities and verified metadata. Do not simply tell users to name their key "company-key" and treat it as managed hardware.

## 6. Configuration components in Keycloak

Keycloak provides separate policies, enrollment paths, and authentication paths for two-factor and passwordless usage:

| Purpose | Components to check |
|---|---|
| WebAuthn as second factor | WebAuthn Policy, WebAuthn registration required action, WebAuthn Authenticator in flow |
| Passwordless/loginless | WebAuthn Passwordless Policy, passwordless registration required action, corresponding execution or passkey experience |

The policy governs requirements on credentials and operations; the required action enables or mandates registration; the flow decides when the method executes. Enabling one piece does not complete the other two. See [Keycloak WebAuthn and passwordless guide](https://www.keycloak.org/docs/latest/server_admin/).

Do not assume a credential enrolled via the two-factor path automatically becomes a passwordless credential. Verify the exact stored credential type and the authenticator execution in use.

### Questions when choosing policy settings

| Decision field | Architectural question |
|---|---|
| RP ID and RP name | Which hostname scope does the credential belong to, and what name do users see? |
| User Verification Requirement | Must the authenticator verify the user? |
| Discoverable Credential | Is an account-picker experience without prior username entry needed? |
| Authenticator Attachment | Should authenticator attachment types be restricted? |
| Signature Algorithms | Do browsers, authenticators, and server mutually support them? |
| Attestation and authenticator model | Is verifying a specific device class required? |
| Timeout | Is interaction time appropriate for users and devices? |

Selecting `preferred` is not equivalent to `required`. If policy mandates UV, configure it as required and test cases where an authenticator does not provide it.

Do not generalize a policy edit to assume pre-existing credentials' properties are regenerated. Some requirements govern registration ceremonies; authentication-time requirements must be checked separately against existing credentials.

## 7. RP ID, origin, and public hostname

Suppose the platform has:

```text
Application:          https://learn.example.com
Public Keycloak page: https://sso.example.com
Intended RP ID:       sso.example.com
```

In this architecture, WebAuthn ceremonies typically run on the Keycloak page, so do not put the application's hostname into RP ID out of habit.

An RP ID is a domain identifier under WebAuthn rules, not a full URL. These strings are not the same kind of value:

```text
sso.example.com                          domain identifier
https://sso.example.com                  origin/URL depending on context
https://sso.example.com/realms/employees URL with path
```

An origin consists of scheme, host, and port; browser and RP verify corresponding scope per protocol. A stable public hostname avoids registering credentials on one domain and unexpectedly shifting login flows to another.

### With reverse proxies or multiple nodes

All nodes must serve the same public hostname, policy, and realm credential data. Never let a node generate internal URLs or see a different origin than designed.

WebAuthn uses a browser secure context; production deployments require proper HTTPS. Development exceptions are no basis for running over arbitrary HTTP hostnames. Refer to [Web Authentication API environment requirements](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API).

If changing domains, RP ID, or access paths, plan the transition and re-enrollment where required. Changing a config field does not rewrite the scope for which old credentials were created.

## 8. Deploying WebAuthn as a second factor

Suppose the requirement is password plus a WebAuthn method for administrators.

The design workflow should include:

1. Identify mandatory groups and relevant client/realm scope.
2. Prepare a WebAuthn Policy matching allowed authenticator types.
3. Enable the enrollment path and define when users must register.
4. Place WebAuthn in a flow structure that truly enforces the policy.
5. Verify alternative and recovery paths do not unintentionally weaken requirements.
6. Test fresh logins, existing SSO sessions, and broker paths if used.

A conceptual tree:

```text
Primary authentication                         REQUIRED
  appropriate primary method

Additional factor for target group             REQUIRED or CONDITIONAL
  scope condition if any
  WebAuthn Authenticator                       per design policy
```

This tree is not an importable configuration. Container requirements and sibling branches must be inspected together.

### The "ask only if already configured" trap

A conditional subflow may require the second factor only when the user already has a credential. If unregistered users are skipped, that is voluntary MFA, not mandatory for the group.

For groups where MFA is mandatory, provide a protected enrollment path and clear behavior if they cannot yet register. An account with a compromised password should not be considered to have proven ownership of a prior authenticator merely because a new authenticator was just registered in the same session.

## 9. Deploying passwordless and passkey experiences

Passwordless can start with a username identification step followed by WebAuthn. Loginless needs the ability to discover and select a matching credential. In Keycloak, both experiences relate to WebAuthn Passwordless Policy; check UV and discoverable credential settings per use case.

Keycloak versions provide passkey integration on default login forms, including conditional UI/autofill and an explicit prompt trigger. Availability depends on browser and platform; the absence of an autofill suggestion does not prove the account lacks a credential.

When deploying, document:

```text
Is the user identified beforehand?
Is a discoverable credential required?
Is UV mandatory?
What is the manual trigger to select a passkey?
If no suitable credential exists, what is the next path?
Does the fallback method meet the client's policy?
```

Do not assume "enabling passkeys" disables passwords on every path. A form might still offer passwords, another client might have a separate flow, or another token path might remain unchanged.

If moving completely away from passwords, inventory logins, resets, brokers, required actions, legacy devices, and user support. If only adding passkey as an option, describe scope accurately so no one assumes every session uses a phishing-resistant method.

## 10. Attestation: verifying authenticator properties, not just a name

Attestation provides and verifies information about an authenticator at registration time. Common deployments may not need extensive device metadata; other environments need to restrict accepted authenticator types.

If using a device-model allowlist, understand data like AAGUID and how attestation is verified. A self-asserted identifier or untrusted attestation does not prove a credential was created on approved hardware.

Policy processes must clarify:

| Question | Meaning |
|---|---|
| What properties are required? | E.g., requiring a device class matching organizational policy |
| What data proves it? | Verifiable attestation information |
| What trust source is used? | Trust chains and managed metadata |
| What if a device fails? | Reject or redirect enrollment intentionally |
| How are existing credentials handled? | Do not assume a new registration policy re-evaluates all old ones |

Do not turn on strict attestation requirements without testing target devices. Widespread enrollment errors may stem from authenticators or browsers not providing the requested attestation type rather than user error.

## 11. Protecting enrollment, adding credentials, and recovery

Registering an additional authenticator is a sensitive action: someone controlling an active session could try to attach their own credential to the account. Require appropriately fresh and strong verification before allowing additions or removals, and monitor/notify on important changes per policy.

A recovery plan should be ready before enforcing WebAuthn:

- Register an appropriate backup option while the user still has valid access.
- Distinguish two independent credentials from two devices relying on one synced account.
- Maintain a verification process when all authenticators are lost.
- Restrict and audit support actions replacing credentials.
- Test recovery scenarios for high-privilege accounts.

Recovery should not become easier to compromise than the primary method. For instance, a support flow relying solely on public profile details can negate the benefit of a strong login flow.

### Deleting a credential and ending sessions are two actions

Deleting a credential in Keycloak prevents its use according to corresponding server state, but does not prove previously issued sessions and tokens are immediately invalidated. Logging out does not mean the passkey was removed from the user's storage.

If account compromise is suspected and an unfamiliar authenticator was added, changing the password alone may be insufficient. Review credentials, sessions, tokens, and related changes within incident scope.

With synced passkeys, user and provider sides also retain their own state. Keycloak manages credential acceptance at the RP; it does not automatically delete every copy across the provider's entire ecosystem.

## 12. SSO, recency, and outcomes accepted by applications

After logging in with WebAuthn, Keycloak can create an SSO session usable across multiple clients. Opening a subsequent client may reuse the session without running a new ceremony.

If an application requires strong or fresh authentication for an action, enforce step-up/recency policies and check appropriate outcomes. A newly issued token alone does not prove the user just performed WebAuthn at that instant.

A policy table can distinguish:

| Context | Example requirement |
|---|---|
| Normal content viewing | Reuse valid session per general policy |
| Changing credentials or recovery | Fresh authentication, not merely an unexpired old session |
| Administrative data export | Meet prescribed assurance level and resource permissions |
| Login via IdP | Verify source assurance or run supplemental step per design |

Do not treat having a registered security key as evidence that the current SSO session used that key. Distinguish credential existence, credential used, and still-acceptable evidence.

## 13. Testing across the lifecycle, not just one successful login

Prepare a test realm/client, expected authenticator types, and a specific browser/platform list. Record versions, credential types, policies, and initial session states.

| Test case | What to confirm |
|---|---|
| Successful registration | Credential binds to right account and right type in Keycloak |
| Registration canceled or timed out | Not treated as complete or bypassed |
| UP-only authenticator when UV required | Does not complete under UV-required policy |
| Password + WebAuthn | Both flow responsibilities satisfied |
| Passwordless with username | No account password required on selected path |
| Loginless | Discoverable credential and account picker work properly |
| Conditional UI absent | Appropriate explicit trigger exists without lowering policy |
| Roaming key and platform authenticator | Compatible across declared supported types |
| Synced passkey on another device | Behavior matches sync and assurance policies |
| Old credentials after policy change | Know which requirements remain met and which need re-enrollment |
| Existing SSO from weaker method | Does not bypass sensitive client requirements |
| Deleting lost credential | Cannot reuse that credential; session state handled separately |
| Hostname/RP ID change in test env | Impact uncovered before changing public domain |
| Multiple nodes | Policy, URLs, and authentication data consistent |
| Recovery and adding new credentials | Support/enrollment paths do not create account takeover vectors |

For applications, verify tokens/assertions and final access rights, not just the browser prompt. Do not record full challenge responses, tokens, PINs, or secrets in shared reports.

## 14. Diagnosing common errors

| Symptom | Where to check |
|---|---|
| WebAuthn does not appear | Flow/binding, credential type, policy, and browser support |
| Only prompted if user registered | Conditional subflow using user-configured condition? |
| Registered but absent in loginless | Correct passwordless type and discoverable credential? |
| Key touch works but rejected | Policy requiring UV that the key did not satisfy? |
| Registration fails after domain change | Do RP ID, origin, and public hostname still match? |
| Works on one device, fails on another | Platform, provider, sync availability, and UI trigger |
| No passkey autofill suggestion | Try explicit modal UI; do not assume credential deleted |
| Errors after tightening attestation | Device proof capability and trust chain |
| Admin client skips WebAuthn | Inspect SSO reuse and all succeeding branches |
| Passkey deleted but API still works | Distinguish credential from already-issued sessions/tokens |

A browser `NotAllowedError` does not automatically prove the user lacks a credential. Cancellation, timeout, or unmet environment conditions may need to be separated using appropriate evidence. Avoid instructing users to delete all credentials based solely on one generic error name.

## 15. Scenario exercise

A platform enables passwordless for administrators. Policy sets UV to preferred, the flow still has a password branch without a second factor, and backup credentials are not set up. Some users only tap their key without entering a PIN. The deployment team announces that all admin sessions are now phishing-resistant MFA.

Analyze the unsupported conclusions.

An appropriate solution is that passwordless does not automatically equal MFA; actual UV enforcement and authenticator policy must be verified. A remaining password path can also create sessions without WebAuthn. Testing only accounts that already have credentials omits enrollment and recovery.

Define the required assurance level, configure appropriate UV and flows, test all successful paths, and prepare backups before broad rollout. Finally, verify that applications accept only contexts meeting policy—never conclude security from a feature name or a lock icon in the UI.