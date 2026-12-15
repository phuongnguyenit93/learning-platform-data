# Passkeys and requirements for browsers and devices

A passkey lets users log in with a public-key credential, typically unlocked via PIN, device unlock passcode, or biometrics. Users do not enter a website password on each login, while Keycloak verifies cryptographic proof rather than receiving a password again.

Successful deployment requires aligning Keycloak, origin/RP ID, browsers, operating systems, and authenticators or passkey providers. A device having a fingerprint sensor or a browser claiming "WebAuthn support" does not mean every passkey experience will work.

This lesson focuses on technical requirements and compatibility testing, independent of the language or framework of applications integrating with Keycloak.

## 1. Learning objectives

After this lesson, learners can:

- Explain how passkeys rely on key pairs and WebAuthn.
- Distinguish synced passkeys, device-bound passkeys, and cross-device usage.
- Identify proper HTTPS, origin, and RP ID settings in a centralized Keycloak model.
- Check user verification, discoverable credentials, and browser UI capabilities.
- Prepare passkey registration/login configuration in Keycloak.
- Design backup registration, revocation, and recovery when a device is lost.

## 2. How do passkeys work?

### 2.1. Credential registration

In a registration process with an appropriately verified user:

1. Keycloak creates a registration request containing a challenge and policy parameters.
2. The browser coordinates with the authenticator or passkey provider.
3. A credential is created for the corresponding RP.
4. Keycloak verifies the registration result and stores the public key and required credential metadata.

### 2.2. Login

When a user logs in with a passkey:

1. Keycloak issues a fresh challenge.
2. The browser locates or lets the user select an eligible credential.
3. The authenticator performs interaction/user verification requirements.
4. The credential produces a signed assertion.
5. Keycloak verifies challenge, origin, RP ID, signature, and required conditions before accepting.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Authenticator or passkey provider
    participant KC as Keycloak
    B->>KC: Start authentication
    KC-->>B: Challenge and WebAuthn requirements
    B->>A: Find/select credential matching RP
    A-->>U: Request verification or interaction
    U->>A: PIN, biometrics, or supported mechanism
    A-->>B: Signed assertion
    B->>KC: WebAuthn result
    KC->>KC: Verify and decide authentication
    KC-->>B: Continue flow and return protocol result
```

The browser does not send fingerprint or facial data to Keycloak in this authentication flow. Local verification is handled by the platform/authenticator. Private keys are not sent to Keycloak for login; how key material is stored or synced belongs to the passkey provider's model. [FIDO Alliance passkeys overview](https://fidoalliance.org/passkeys/).

## 3. Two meanings of RP to distinguish in Keycloak architecture

In OIDC, the learning application is the Relying Party to Keycloak. However, in **WebAuthn**, Keycloak is the RP directly performing passkey registration and authentication.

Example:

```text
Application: https://learn.example.test
Keycloak:    https://sso.example.test
Realm: training
```

When redirected to the Keycloak page to use a passkey, WebAuthn happens in the context of `sso.example.test`, not automatically within the learning application's origin.

| Layer | Corresponding RP |
| --- | --- |
| OIDC | Application using Keycloak to log in |
| WebAuthn on Keycloak screen | Keycloak verifying user's credential |

Applications do not need to write their own `navigator.credentials.get()` flow on their own domain to use passkeys at Keycloak. They continue using OIDC/SAML and let Keycloak handle the authentication method.

## 4. Synced passkeys and device-bound passkeys

### 4.1. Synced passkeys

A provider can back up and make credentials available across linked devices under its model. Users can use the same passkey on a new device when the environment and provider account meet requirements.

Do not assume a credential exists solely on the phone that created it. Nor should you assume every device or password manager automatically syncs across ecosystems.

### 4.2. Device-bound passkeys

The credential is tied to an authenticator or device under a model that does not sync key material to other devices. A security key with appropriate support is a typical example.

This raises clear redundancy needs: losing the authenticator can mean losing that credential unless another credential or recovery path already exists.

### 4.3. Comparing by operational requirements

| Aspect | Synced | Device-bound |
| --- | --- | --- |
| Where credential can be used | Potentially on multiple devices within compatible ecosystem/provider | Tied to the authenticator holding the credential |
| Recovery | Can additionally rely on provider recovery mechanisms | Usually requires backup authenticators/credentials or RP workflow |
| Device management | Must consider provider account and synced copies | Must manage specific devices/keys |
| Policy fit | Depends on usability and assurance goals | Depends on device-binding and governance requirements |

Synced vs. device-bound describes the credential/provider model, not how it connects during a specific login. Both can be used in supported same-device or cross-device experiences. [FIDO Alliance on passkey models](https://fidoalliance.org/passkeys/).

## 5. HTTPS, origin, and RP ID requirements

### 5.1. Secure context

WebAuthn on the web requires a suitable secure context. Production should use HTTPS with browser-trusted certificates and a stable hostname.

Some development contexts like localhost receive platform trust exceptions, but do not assume an arbitrary IP address or internal HTTP hostname will work the same way.

Behind a reverse proxy, ensure the public URL, scheme, and hostname used by Keycloak match what the browser sees.

### 5.2. Origin and RP ID are not the same string

Example:

```text
Origin: https://sso.example.test:8443
RP ID:  sso.example.test
```

An origin includes scheme, host, and port. An RP ID is a domain identifier binding credential scope, containing no scheme, port, or realm path.

These strings are not valid RP IDs merely because they resemble Keycloak URLs:

```text
https://sso.example.test
sso.example.test:8443
sso.example.test/realms/training
```

WebAuthn enforces domain relationship rules between origin and RP ID; you cannot set an arbitrary unrelated domain. Extensions for related origins require explicit support and design, never skipping origin validation. [W3C WebAuthn](https://www.w3.org/TR/webauthn-3/).

### 5.3. RP ID in Keycloak

Keycloak provides a **Relying Party ID** field in the WebAuthn policy. When left blank, default behavior relates to the Keycloak URL hostname; inspect actual configuration and version rather than assuming from internal container URLs.

Illustrative configuration:

```text
Public Keycloak URL: https://sso.example.test
WebAuthn RP ID: sso.example.test
```

When multiple applications share centralized Keycloak, credentials bind to Keycloak's WebAuthn RP. They do not need re-registration per application domain merely because applications are separate OIDC clients.

### 5.4. Changing domains is a major change

Registered credentials are bound to an RP ID. Moving from `sso-old.example.test` to a different RP ID should not be treated like a simple CNAME swap or UI edit.

Plan hostname/RP ID transitions, login continuity, and re-enrollment where needed. Do not assume changing the RP ID field makes all old credentials work automatically on the new domain.

Paths `/realms/tenant-a` and `/realms/tenant-b` do not create two RP IDs solely by path. Meanwhile, credential and user mappings still belong to Keycloak realm configuration; do not assume a passkey registered in one realm automatically logs into another realm.

## 6. Browser, OS, and authenticator must all align

The actual chain can include:

```text
Keycloak version and theme
→ browser
→ operating system
→ authenticator/passkey provider
→ connection or sync mechanism
```

### 6.1. Basic WebAuthn support does not guarantee every feature

An environment might support security key authentication without having identical autofill, synced passkey, or cross-device support as another environment.

Distinguish:

| Capability | Check question |
| --- | --- |
| WebAuthn API | Can credential registration/authentication start? |
| User-verifying platform authenticator | Is a compatible platform user-verification method available? |
| Discoverable credential | Can credentials be chosen without the server listing IDs first? |
| Conditional UI | Can passkeys be suggested in autofill? |
| Modal UI | Can an explicit method/credential picker dialog open? |
| Hybrid/cross-device | Can a passkey on another device be used? |
| Sync provider | Is the credential available on the current device? |

Capabilities vary by browser/OS version, third-party providers, and enterprise policies. Use an up-to-date support matrix as a starting point, then test your exact target environments. [Implementer device support matrix at passkeys.dev](https://passkeys.dev/device-support/).

### 6.2. PIN or device passcode can suffice for user verification

Not every passkey requires a fingerprint sensor or camera. User verification can use a PIN, device passcode, or another platform-supported mechanism accepted by RP policy.

A machine without biometric hardware can still use passkeys via another mechanism. Conversely, having a sensor does not guarantee it is configured or permitted by the browser for WebAuthn.

### 6.3. Private browsing and embedded environments

Private windows, webviews, embedded browsers, and remote desktops can impose restrictions compared to standard browsers. Do not extrapolate login success on one machine to assume all webviews support passkeys.

For native apps, choose appropriate identity integration flows and system browser mechanisms. Never turn an incompatible webview into an excuse to bypass authentication checks.

## 7. User presence, user verification, and discoverable credentials

### 7.1. User presence is not user verification

Touching a key proves someone is interacting with the authenticator, not necessarily that the person was verified via PIN or biometrics.

**User Verification**, abbreviated UV, is a property that must be required and checked when policy demands it. Do not equate "the user tapped the key" with meeting all strong-authentication requirements.

### 7.2. Discoverable credentials enable username-less experiences

A discoverable credential lets the authenticator/provider locate accounts matching the RP for user selection.

This enables loginless flows: the user does not need to type a username first for the server to look up a credential list.

Older FIDO/U2F-only keys or keys lacking suitable UV/discoverable capabilities may not meet passwordless/loginless goals. Check actual capabilities, not just the label "security key."

### 7.3. Keycloak configuration for passwordless

In **WebAuthn Passwordless Policy**, Keycloak includes relevant settings such as:

- User Verification Requirement.
- Discoverable Credential.
- Signature Algorithms.
- Authenticator Attachment.
- RP ID and other constraints.

Keycloak documentation describes UV and discoverable credentials as essential requirements for loginless/passwordless authentication. [Keycloak WebAuthn passwordless and loginless guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_webauthn_loginless).

Do not relax constraints just so a legacy device can register if doing so breaks established security requirements.

## 8. Platform, cross-platform, and cross-device are not the same axis

### 8.1. Platform authenticator

An authenticator built into the device platform being used is a common deployment model. The browser coordinates with OS verification mechanisms or platform-supported providers.

### 8.2. Cross-platform authenticator

An external authenticator connected over USB or NFC when supported by device and browser.

Choosing attachment `platform` does not prove a credential is device-bound; a platform credential can be synced by a provider. Conversely, a device-bound security key can still be used across machines by carrying the key.

### 8.3. Cross-device authentication

A user can open Keycloak on a desktop and authenticate with a passkey on a phone. The flow typically involves choosing another device, scanning a QR code, and verifying on the phone.

In common hybrid flows, Bluetooth is used to verify proximity between the two devices, while connectivity and transport must satisfy platform implementation requirements. Seeing or sending a QR image is not enough to use a passkey from an arbitrary remote location. [FIDO Alliance on cross-device authentication](https://fidoalliance.org/passkeys/).

For example, Microsoft's Windows documentation specifies Bluetooth and Internet requirements on both the Windows PC and mobile device for corresponding cross-device scenarios. Corporate networks or policies disabling Bluetooth can affect this flow. [Passkey requirements on Windows](https://learn.microsoft.com/en-us/windows/security/identity-protection/passkeys/).

Do not assume Bluetooth applies to every passkey: same-device passkeys or USB security keys take different paths.

## 9. Preparing passkey configuration in Keycloak

### 9.1. Check version and UI location

Passkey features and UI toggle placement have changed across Keycloak releases. Current documentation describes **Enable Passkeys** under the realm's Login screen settings alongside a link to WebAuthn Passwordless Policy, whereas older releases may place switches inside the policy page.

Follow documentation for your exact running version, especially when using custom themes or flows.

### 9.2. Enable passwordless WebAuthn registration

Verify the **WebAuthn Register Passwordless** required action is enabled. This is the passwordless variant, distinct from **WebAuthn Register** used for second-factor contexts.

Users need an appropriately verified path to register a credential to the right account, such as via Account Console or a managed required action.

### 9.3. Verify effective policy and flow

Confirm:

```text
Target realm and user
WebAuthn Passwordless Policy
RP ID and public origin
UV and discoverable credential
Compatible signature algorithms
Authenticator attachment/attestation if required
Browser binding and client overrides
Theme supporting the required UI
```

Do not restrict algorithms or authenticator types by guesswork. Overly strict settings lock out valid devices; overly broad settings may miss organizational assurance goals.

If device-bound keys or specific authenticator classes are mandatory, use supported verification evidence and controls in your deployed version. Attachment settings or seeing "fingerprint" on screen do not prove key storage properties.

### 9.4. Enable passkey experience on the login form

After configuring policies and required actions, enable passkey integration per your version. Test both users who have credentials and users who have not yet registered.

Keycloak supports passkey integration on default login forms via autofill/conditional UI and modal UI. Older custom flows or themes must be checked to confirm they use compatible executions and templates. [Keycloak passkeys guide](https://www.keycloak.org/docs/latest/server_admin/index.html#_passkeys).

## 10. Conditional UI and modal UI

### 10.1. Conditional UI / autofill

The browser can suggest accounts/passkeys when the user interacts with an eligible username field. Not seeing a popup immediately on page load is not necessarily a bug—it may be normal conditional UI behavior.

### 10.2. Modal UI

A **Sign in with Passkey** button can open an explicit dialog for choosing a credential, security key, or another device per environment support.

If autofill does not list a credential, modal UI can still offer other options. Never conclude "passkeys are gone" solely from an empty autofill list.

### 10.3. Mediation controls interaction, not authorization policy

Keycloak exposes Passkey Mediation settings depending on version capabilities. This shapes how the browser prompts the user for a passkey; it does not replace flow-level authentication enforcement or API authorization checks.

A prompt labeled "required" or a prominent passkey button does not prove every other login branch is disabled. Inspect the overall flow and policy.

## 11. Probing browser capabilities without over-interpreting

The following JavaScript serves only to diagnose API capabilities at the inspected origin:

```javascript
async function inspectPasskeyCapabilities() {
  const report = {
    secureContext: window.isSecureContext,
    webAuthnApi: typeof window.PublicKeyCredential !== 'undefined'
  };

  if (!report.webAuthnApi) return report;

  const Credential = window.PublicKeyCredential;

  try {
    report.platformUserVerificationAvailable =
      typeof Credential.isUserVerifyingPlatformAuthenticatorAvailable === 'function'
        ? await Credential.isUserVerifyingPlatformAuthenticatorAvailable()
        : null;
  } catch {
    report.platformUserVerificationAvailable = 'check-failed';
  }

  try {
    report.conditionalUiAvailable =
      typeof Credential.isConditionalMediationAvailable === 'function'
        ? await Credential.isConditionalMediationAvailable()
        : null;
  } catch {
    report.conditionalUiAvailable = 'check-failed';
  }

  return report;
}
```

Meaning and limits:

| Result | Can be inferred | Cannot be inferred |
| --- | --- | --- |
| WebAuthn API present | Browser exposes the corresponding API | User already has a passkey for this realm |
| Platform UV available | Compatible platform capability exists per check | Every Keycloak policy will accept it |
| Platform UV unavailable | That platform path is unavailable per check | Security keys or external devices cannot be used |
| Conditional UI available | Browser advertises this capability | Autofill will always find and display a credential |

Run diagnostics in the context of the actual Keycloak origin. Results on a different application origin do not validate Keycloak's RP ID/origin configuration.

Never use client capability checks as authentication proof. Authentication decisions remain with Keycloak validating registration/assertions.

## 12. Registration workflow and experience testing

### 12.1. Registration

1. Authenticate the user through an existing trusted path.
2. Start WebAuthn Register Passwordless for the right user.
3. Select the passkey storage destination offered by the platform.
4. Complete UV/interaction as required.
5. Give the credential a recognizable label if the UI allows.
6. Verify the credential appears in account management.

Protect adding a passkey with appropriate re-authentication and account management policies. An attacker who hijacked a session must not easily attach a new credential for persistent access.

### 12.2. Re-authentication test

Use a clean test browser context so SSO cookies do not mask the passkey step. Test both autofill and the modal button.

Verify the user enters the right account, realm, and client. A device account picker is not final proof; inspect Keycloak and application authentication outcomes.

### 12.3. Checking impact on MFA and authentication levels

A passkey with proper UV can satisfy strong authentication under policy. However, having a passkey does not automatically grant every ACR level or business permission.

Default or custom flow trees may skip a 2FA branch after passkey login by design. Confirm that is intended and inspect the claims/levels applications rely on, rather than counting how many OTP screens appeared.

## 13. Lost devices, syncing, and revocation

### 13.1. Prepare backup credentials

Before asking users to drop legacy methods entirely, organizations need a plan for lost devices or providers. Allow multiple credentials and policy-controlled recovery procedures.

Never turn recovery into a bypass around all protections. Verifying the true account owner before re-adding a passkey is as critical as regular login.

### 13.2. Deleting in Keycloak vs. deleting at the provider

Deleting a credential in Keycloak removes the public credential record accepted by the RP for future authentications. It does not guarantee the passkey vanished from all devices or providers.

Conversely, deleting a passkey on one device does not necessarily remove synced copies or the credential record in Keycloak. Verify actual behavior of providers and Account Console.

### 13.3. One synced credential can represent multiple devices

If the same credential is synced, revoking that record at the RP affects all copies sharing that credential—not solely the lost phone.

Therefore, do not label an action "log out phone only" when it deletes a shared passkey. Provider device management, app/Keycloak session termination, and credential revocation are distinct scopes.

### 13.4. Revoking a credential does not revoke all sessions

A user with an existing SSO session or access token may require separate handling per incident goals. Do not treat deleting a passkey as proof all devices lost access immediately.

## 14. Environment troubleshooting table

| Symptom | Points to inspect |
| --- | --- |
| No passkey button | Version, Enable Passkeys, effective flow, and theme |
| Button exists but API fails | Secure context, browser/webview, and platform policies |
| Browser reports RP/origin security error | Public hostname, RP ID, scheme, proxy, and actual domain |
| Registration fails | UV, discoverable credential, algorithms, attachment, attestation, and authenticator capability |
| Empty autofill | Whether credential exists for right RP, conditional UI, and active provider |
| Works on same device, fails elsewhere | Sync/provider, browser/OS, and cross-device support |
| QR code fails to complete | Bluetooth/proximity, Internet, and hybrid support on both devices |
| Old security key fails passwordless | FIDO2, UV, discoverable credential, and key capacity/features |
| Normal window works, private window fails | Browser/platform limits and passkey source availability in private mode |
| Old credentials fail after domain change | Credential RP ID binding and migration plan |

WebAuthn errors like `NotAllowedError` can cover cancellation, timeout, or other incomplete states. Never treat them as cryptographic proof that "the user declined" or "no passkey exists."

`SecurityError`, `NotSupportedError`, or `InvalidStateError` help narrow issues down, but must be correlated with registration/authentication action, configuration, and browser behavior. Do not relax policy constraints based on a generic error name alone.

## 15. Compatibility matrix recorded by capability

Do not simply write "Chrome: yes" or "mobile: supported." A useful report looks like:

| Field | What to record |
| --- | --- |
| Keycloak | Version, flow, and theme |
| Browser | Name, version, normal/private mode |
| Platform | OS, version, and relevant managed policies |
| Provider/authenticator | Passkey storage location or security key model |
| Credential | Passwordless, discoverable, UV, and sync model if verified |
| Usage mode | Same-device, USB/NFC, or hybrid cross-device |
| Operation | Registration, autofill login, modal login, re-authentication |
| Result | Success, error, and unmet steps |

Important cases:

1. Registration and login on the same device.
2. Login on another device with a compatible sync provider.
3. Phone via cross-device when supported by environment.
4. Security key meeting policy.
5. Disabling required connectivity in cross-device cases and observing errors.
6. Cancellation, timeout, and no matching credential.
7. User without a passkey.
8. Deleting a credential and retrying.
9. Adding backup credentials and testing recovery.
10. Retesting after theme, flow, or browser/Keycloak upgrades.

## 16. End-to-end lab exercise

In a test realm:

1. Record public Keycloak URL, actual origin, and intended RP ID.
2. Verify HTTPS and related proxy settings.
3. Enable WebAuthn Register Passwordless and configure Passwordless Policy.
4. Enable passkey integration for your running Keycloak version.
5. Register a passkey for a verified user.
6. Test login via both modal and conditional UI if supported.
7. Test a different environment or connection mode within deployment scope.
8. Document which capabilities are verified and which are unsupported.
9. Test backup credentials, revocation, and existing session behavior.

Passkeys eliminate shared website secrets and bind authentication to the RP, yet deployments still require session, device/provider, and policy-compliant account recovery management. A reliable experience starts with a verified capability matrix, stable hostname/RP ID, and clear credential workflows covering registration, daily use, and device loss.