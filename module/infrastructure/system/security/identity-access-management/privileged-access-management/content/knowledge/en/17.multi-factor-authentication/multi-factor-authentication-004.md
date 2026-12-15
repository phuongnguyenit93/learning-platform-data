# Hardware Security Keys

## 1. Role of Hardware Security Keys in PAM

A hardware security key is a physical authentication device, typically connecting via USB or NFC depending on the model, used to prove that the user controls a credential. In Privileged Access Management (PAM), security keys can protect sign-ins to identity systems, the PAM portal, and sensitive privilege activation steps.

The device is only one part of the solution. Protection levels also depend on the protocol in use, key enrollment procedures, user verification requirements, authentication system policies, and post-login session handling.

After this lesson, learners can:

- Distinguish FIDO2 keys, OTP-generating devices, and other modes on a hardware device.
- Explain why touching a key does not automatically mean two authentication factors were completed.
- Identify where to apply security keys in privileged access workflows.
- Design enrollment, backup keys, revocation, and recovery with clear accountability.
- Test real access paths, including alternative methods and already-open sessions.

Exercises focus on human operator accounts. Service accounts and workloads typically require identity mechanisms, short-lived credentials, or secrets management suited to automation; a human key touch should not be attached to every service run.

## 2. Problem: Exposed Administrative Password

An uses a personally identifiable account to request production administrative access. If the system relies solely on a password, anyone possessing that password can try signing in from elsewhere. Adding an authentication factor reduces that risk, though methods differ in attack resistance.

With properly implemented FIDO, credential proof is bound to the authenticating service and uses public-key mechanisms rather than asking the user to enter a code that could be relayed elsewhere. This is why this type of authentication is emphasized for privileged accounts.

However, a security key does not decide which machines An may administer or for how long. After authentication, PAM must still verify eligibility, business justification, approvals, resource scope, JIT duration, and usage conditions.

If a key holder signs in successfully yet is granted overly broad permissions, the least-privilege problem remains. If the endpoint is compromised and the session is abused after sign-in, the physical key does not automatically protect every action within that session.

## 3. One Device Can Contain Multiple Different Mechanisms

Do not use USB form factor or brand names to infer the security properties of an authentication attempt. One device model may support multiple applications; another may support only a narrow set of functions.

| Mechanism | What to Distinguish in Design |
|---|---|
| FIDO2/WebAuthn | Public-key authentication for web services; requires checking authenticator policies and capabilities |
| FIDO U2F | Common FIDO mechanism acting as an additional factor; capabilities may differ from FIDO2 devices with user verification |
| OTP from hardware device | Still a one-time code; hardware generation does not automatically grant WebAuthn's phishing-resistant properties |
| Smart card/PIV | Certificate-based mechanism and corresponding integration; not a WebAuthn configuration |
| FIDO-enabled keys for SSH | Separate SSH authentication integration; does not automatically inherit the full PAM web portal authentication flow |

When writing requirements, specify the protocol and usage point. Saying "all administrators use security keys" omits key questions: used at the IdP or PAM, is user verification mandatory, what credential type applies, and which alternative login paths remain accepted?

Do not enable every feature of a device merely because the device supports it. Each enabled function needs proper provisioning, governance, and revocation.

## 4. FIDO2, WebAuthn, and Device-Bound Credentials

In the FIDO2 ecosystem, WebAuthn provides the interface for web applications to use public-key credentials; CTAP handles client-to-authenticator interaction in corresponding implementations. With a security key, the authenticator is the physical device the user uses to perform authentication.

Distinguish:

- **Physical key:** the device held by the user.
- **Credential:** authentication material created and registered for a service/account.
- **Public key:** server-side data used to verify cryptographic proof.
- **Private key:** the secret part used to produce proof; protection and exportability depend on the authenticator type and implementation.

One device can serve multiple services with separate credentials. Do not treat it as a shared password reused across every system.

Passkey is a common term in FIDO deployments. Some passkeys sync across devices while others are bound to a single device. Thus, "used a passkey" is not enough to conclude the credential resides on a physical security key or cannot be synced. [FIDO Alliance explanation on passkeys](https://fidoalliance.org/passkeys/).

In PAM requirements, if credentials bound to hardware devices and non-exportable are required, define how the system proves and enforces that requirement. Do not rely solely on the user clicking a button labeled "security key" in the UI.

## 5. User Presence and User Verification

These two concepts are distinct and directly impact how MFA factors are determined.

| Concept | Purpose | Example |
|---|---|---|
| User presence, often abbreviated UP | Demonstrates user interaction | Touching the capacitive area on the key |
| User verification, often abbreviated UV | Authenticator verifies the person authorized to use it | Supported PIN or biometrics |

Touching a key does not automatically prove the identity of the person touching it. Someone who picks up the device can also touch it. UP and UV must be understood per protocol-provided signals, not by the appearance of an on-screen action.

If policy requires UV, the relying party must request and verify the UV result. Setting `preferred` is not equivalent to `required`: it can accept cases where UV was not performed. [Technical documentation on UP and UV](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/User_Presence_vs_User_Verification.html).

Regarding factor models, an account password combined with proof of key possession can form an appropriate two-factor flow. An authenticator supporting UV can also combine possession with a PIN or biometrics in a correspondingly implemented flow. Neither conclude "one device can only be one factor", nor conclude "touching twice gives two factors".

An authenticator PIN must not be confused with a service login password or requested in support tickets. Users must recognize legitimate platform prompts and never provide PINs to support staff. Setting, changing, and handling PIN lockouts must follow actual device and platform documentation; do not assume every model shares identical attempt limits.

## 6. Enrollment Flow and Authentication Flow

### 6.1. Credential Enrollment

Enrollment creates the link between a credential and an account. The system must know precisely which account is receiving an authentication method and who is authorized to perform that operation.

Conceptually, the service issues a registration challenge, the client interacts with the authenticator, and the service validates the response before storing the public key and credential metadata. Successful enrollment does not mean anyone holding the same model of key can sign in to that account.

### 6.2. Authenticating with an Enrolled Credential

```mermaid
sequenceDiagram
    participant U as Operator
    participant C as Browser/client
    participant K as Security key
    participant I as Authentication service
    participant P as PAM
    U->>C: Initiate sign-in
    C->>I: Request authentication
    I-->>C: Challenge and authentication requirements
    C->>K: Request use of matching credential
    U->>K: Presence action and verification if required
    K-->>C: Cryptographic response
    C->>I: Send response
    I->>I: Verify challenge, service scope, and evidence
    I-->>P: Protected authentication outcome
    P->>P: Evaluate privileged access policy
```

With WebAuthn, verification includes challenge, origin, RP ID, and signature, along with related conditions. Challenges must be managed so old responses cannot be replayed as fresh authentications. Server-side verification cannot be replaced by a client-submitted success message. [W3C WebAuthn Specification](https://www.w3.org/TR/webauthn-3/).

The diagram illustrates responsibilities, not instructions to write a verifier from scratch. When integrating, use appropriate components or libraries and verify full configuration rather than checking only the signature while ignoring its context.

## 7. Phishing Resistance and Limitations to Understand

WebAuthn credentials are scoped to a relying party and interact with the client's service context. When the system performs all necessary checks properly, a spoofed site cannot simply capture a manually entered code to log in to the real service as in OTP flows.

In PAM deployments, this only matters if the actual authentication path preserves that property. If users can always switch to a weaker method for the same privileged operation, the alternative branch must still be evaluated against its corresponding risk.

Security keys do not automatically solve the following scenarios:

- Valid sessions stolen or abused after authentication.
- Users tricked into enrolling someone else's credential onto their account.
- Compromised endpoints or authentication services.
- Authorized users intentionally performing out-of-scope operations.
- Recovery mechanisms or helpdesk re-provisioning privileges without proper identity verification.

Therefore, session management, new method enrollment, and account recovery must also be protected. Do not view purchasing hardware keys as a replacement for those controls.

NIST SP 800-63B-4 distinguishes authentication assurance levels; AAL3 has requirements for phishing-resistant authentication, non-exportable keys, and two factors. However, meeting AAL3 is a property of the entire process per relevant requirements, not a conclusion reachable merely from owning a USB key. [NIST guidelines on authentication assurance](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 8. Where to Place Security Keys in PAM Flows

An implementation may authenticate users at the IdP and pass federated identity results to PAM. Another may perform direct or additional authentication at PAM. Where execution and decision-making occur must be clearly documented.

| Usage Point | Possible Purpose | What to Verify |
|---|---|---|
| IdP sign-in | Authenticate the operator | Does PAM receive the right outcome and authenticated subject? |
| PAM portal sign-in | Protect access to PAM functions | Is the prior session reused and for how long? |
| JIT privilege activation | Additional authentication for elevation | Is the result fresh enough and does it satisfy the required method? |
| Retrieving sensitive credentials | Protect secret disclosure or usage actions | Is it linked to an approved request, account, and permission? |
| Modifying PAM configuration | Protect platform admin functions | Are appropriate change controls and accountability in place? |

Do not force users to touch keys on every screen out of habit. Identify which operations require fresh authentication, how long old results remain accepted, and what conditions must be re-checked.

If PAM uses federation, trust only verified claims from the configured issuer. Strings like `MFA` or `hardware-key` sent by the client are not evidence. Interpretation of method, freshness, and assurance level must rely on the integration contract rather than arbitrary claim names.

One valid authentication also does not automatically bind every future action to the right resource. Authorization decisions still need to bind to specific requests and scopes; if confirming specific transaction contents is desired, that mechanism must be designed separately.

## 9. Illustrative Deployment Policy

The example below illustrates policy intent for individual admin accounts, not product-specific syntax:

```text
Audience:
  Personnel authorized to request or approve privileged access.

Method:
  FIDO credential on an authenticator type permitted by the organization.
  Require UV for flows classified as needing UV.
  If hardware-bound credentials are required, an appropriate verification mechanism must exist.

Sensitive operations:
  Activating production administrative privileges.
  Disclosing sensitive credentials.
  Adding authentication methods or modifying PAM policies.

Other conditions:
  Endpoint complies with policy.
  Entitlements and work requests remain valid.
  Authentication outcome is sufficiently fresh per operation type.

Recovery:
  Independently enrolled backup credential available.
  Verification, revocation, and exception logging procedures in place.
```

Limits such as authentication freshness must be defined with concrete values in real systems. Do not use "recent authentication" as a condition without agreeing on calculation and enforcement points.

If the system cannot distinguish authenticator types as required, explicitly document the gap rather than claiming hardware keys are enforced. In particular, inspect mobile apps, CLIs, APIs, and secondary admin paths, not only the demonstrated browser flow.

## 10. Secure Key Enrollment

Enrollment is the moment a new credential is attached to a powerful account. A workflow can include:

1. Verifying the exact identity of the staff member and account permitted to use PAM.
2. Checking conditions to add a new method via the designed workflow.
3. Issuing or recording the device per asset management accountability.
4. User enrolling the credential on the right service and account.
5. Verifying the method satisfies policy, testing sign-in, and recording the event.
6. Notifying about the new method addition via a controlled channel.

Do not allow anyone with a weak or freshly recovered session to arbitrarily add new authentication methods without risk evaluation. If an attacker adds their key, logging in with that key may be cryptographically valid while bound to the wrong subject from the start.

For users who already have a key, adding a second key should pass through an appropriately checked flow. For users who lost all methods, use the identity recovery branch rather than assuming helpdesk can re-issue based solely on an email request or easily found user information.

Privileged accounts should preserve individual identity at the PAM access layer. If multiple people share one PAM account and share a key/PIN, authentication evidence struggles to distinguish who actually used the privileges.

## 11. Attestation and Verifying Authenticator Types

Attestation can provide evidence about an authenticator at registration time, depending on format, device, and platform. If an organization requires an approved set of device models, define how evidence, trust chains, and related metadata are verified.

Do not trust device names or user-declared attributes as cryptographic proof of hardware. Likewise, do not assume every browser and device provides the same attestation type or a unique serial number.

Requiring attestation has compatibility, operational, and privacy implications. Only collect, verify, and retain data serving defined purposes; establish update procedures when device metadata changes or a model is deemed no longer suitable. [Technical documentation on attestation](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/Attestation.html).

Attestation outcomes also do not replace personnel verification or endpoint evaluation. An accepted authenticator model can still be enrolled onto the wrong account if the enrollment process is flawed.

## 12. Backup Keys Are Not Private Key Clones

To prevent loss of work capability if a device breaks or goes missing, an independent backup security key can be enrolled for the same account if system and policy allow. The backup key generates its own credential; there is no need to copy the private key from the primary key.

Test the backup key at issuance and per an appropriate schedule. A device not yet enrolled for the required services does not become a backup method merely by sitting in a drawer.

Storage practices must avoid losing both keys in a single incident. If both primary and backup keys always stay in the same bag with a laptop, losing the bag can wipe out all methods.

Also consider device capacity and credential selection behavior. Discoverable credentials help clients locate matching credentials without requiring the user to provide an account identifier beforehand in corresponding flows; non-discoverable credentials use a different lookup approach. Do not assume all keys share the same capabilities or capacity for all credential types. [Explanation of discoverable vs. non-discoverable credentials](https://developers.yubico.com/Passkeys/Passkey_concepts/Discoverable_vs_non-discoverable_credentials.html).

Do not ask users to prove a backup key works by sending PINs or photos containing sensitive details to support staff. Evidence should be a test outcome in the system together with an appropriate management event.

## 13. Handling Lost Keys, Damaged Keys, or Suspected PIN Exposure

Upon a loss report, identify the accounts and services where related credentials were enrolled. No longer possessing the device does not mean credentials have been disabled at those services.

A response procedure can carry out:

- Verify the person reporting the loss via an appropriate support branch.
- Disable or remove affected credential bindings at each relevant system.
- Evaluate active sessions, tokens, and activated privileges needing revocation.
- Inspect anomalous usage events starting from the suspected time of loss of control.
- Restore access using a backup credential or re-issuance workflow.
- Record the new device and re-verify policy compliance post-recovery.

Do not assume a "revoke key" button in one service disables credentials across every other service. Revocation scope depends on identity architecture and each enrolled system.

If a key is later found, do not automatically reuse it merely because the device looks intact. Evaluate per asset loss-of-control policy, credential status, and related details. Nor should users be instructed to factory-reset an entire authenticator before understanding impact: resetting can wipe credentials for many services while leaving server-side sessions or bindings unhandled.

For forgotten PINs or keys locked from incorrect attempts, follow documentation for the specific device model and internal procedures. Avoid setting one blanket rule for attempt limits or unlock procedures across all products.

## 14. Compatibility and User Experience

Before broad rollout, test actual combinations: operating systems, browsers, port types, USB hubs, NFC, dedicated admin workstations, and remote desktop or VDI environments if present.

Device redirection or authentication within remote sessions should not be assumed from a key working locally. Test the exact access path and evaluate newly created trust boundaries.

User guidance must be specific enough to distinguish selecting a device, entering a PIN at the right prompt, and touching the key. For accessibility needs, select supported devices or flows that still meet the job's authentication requirements.

Do not resolve compatibility errors by leaving weaker methods permanently open for all privileged accounts. If an alternative path is needed, define the audience, scope, duration, activation conditions, and usage evidence.

## 15. Observability and Evidence to Retain

Data supporting traceability may include user, internal credential identifier, event type, outcome, timestamp, authentication source, and related session. When activating privileges, link the authentication outcome to the PAM request and granted privilege.

Key events include adding or removing credentials, changing permitted methods, account recovery, consecutive failures, and use of alternative branches. Log contents must suffice to explain decisions rather than merely logging `MFA=true`.

Do not log PINs, private keys, or biometric data. Credential identifiers and metadata should also be governed by purpose, read access, and retention limits rather than broadcast widely simply because they are not passwords.

For PAM administrative functions, log authentication policy changes as well. If someone temporarily disables a key requirement, signs in, and re-enables it, inspecting only successful logins misses the change that altered the protection boundary.

## 16. Lab Acceptance Test Suite

Execute only on authorized lab accounts and services. Prepare primary keys, backup keys, and admin-approved recovery procedures before testing the lost-key branch.

| Test | What to Prove |
|---|---|
| Enroll key for the right account | Credential binds to the right subject with an enrollment event |
| Sign in with an unregistered key | Not accepted merely because the device is the same model |
| UV-mandatory flow | Responses lacking UV cannot fulfill that requirement |
| Touch-only key | Not automatically interpreted as having UV |
| Old response or expired challenge | Cannot be used as a fresh authentication |
| Mismatched service/origin | Verifier rejects responses outside the configured context |
| Sign in via IdP then activate PAM | PAM receives right subject, method, and freshness per integration contract |
| Test alternative login branch | Behavior matches policy without creating unexpected bypasses |
| Use backup key | Able to restore work within permitted scope |
| Revoke primary key credential | Primary key cannot authenticate anew; backup key follows policy |
| Revoke while session is open | Active sessions and privileges handled per commitment |
| Test supported VDI/CLI paths | Outcomes meet requirements along the actual usage path |

Do not test phishing resistance by directing users to an external spoofed service. Use authorized test harnesses or environments to verify origin, RP ID, and flow conditions.

Test results must state client versions, device types, and authentication points. A successful browser test does not prove that direct SSH paths or administrative APIs are protected equivalently.

## 17. Controlled Deployment Exercise

Design a flow for a lab administrator who needs to sign in to PAM and activate time-limited status-reading privileges. Choose the authentication point, UP/UV requirements, permitted credential types, and how PAM receives the outcome.

Catalog primary and backup keys without recording secrets in documentation. Describe the flow for adding keys, replacement rules, and which systems must revoke credentials when reported lost. Define separately how active sessions and activated privileges are handled.

Then run the relevant tests in the table, record outcomes, and reconcile against policy. Output meets expectations when it proves: the right person and credential are enrolled, the method meets requirements, alternative paths are controlled, PAM privileges keep minimal scope, and device loss can be handled without bypassing identity verification accountability.
