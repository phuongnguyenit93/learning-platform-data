# What Is an Authenticator?

## 1. Core Concept

An **authenticator** is something a user possesses or controls and uses to prove control over an authentication mechanism bound to an account. It can be a password, a device holding a cryptographic key, or software managing a secret used to generate authentication evidence. This term is broader than the name of a code-generating app on a phone. [NIST SP 800-63B-4 — Glossary](https://pages.nist.gov/800-63-4/sp800-63b/glossary/).

For example, Lan has an account on an HR administration portal. Her email address helps the system identify which account Lan wants to access. A password or evidence from a security key helps the system check whether the person accessing it controls the corresponding authenticator.

After authentication, the system still has to decide which records Lan may read, whether she is granted a role, and which tenant she may operate in. An authenticator solves part of the IAM problem; it does not by itself determine all access permissions.

A practical question when analyzing a login mechanism is: **what must the user control to produce evidence that the server accepts?** The answer helps distinguish a true authenticator from an account name, a device label, or a UI step.

## 2. Distinguishing Concepts Commonly Lumped Together

| Concept | Role |
| --- | --- |
| Identifier | An identifier for an account or subject, such as a username. |
| Authentication factor | The category of factor being proven: something you know, something you have, or something you are. |
| Authenticator | A means or secret controlled by the user for authentication. |
| Authenticator output | An output value generated or used in an authentication protocol. |
| Credential | A structure binding an identity to an authenticator under a management model. |

NIST distinguishes an authenticator, its output, and a credential. In this model, a credential records the binding between an identity and an authenticator; it is not merely another name for every secret string. [NIST — Glossary](https://pages.nist.gov/800-63-4/sp800-63b/glossary/).

In product and programming documentation, the word `credential` is sometimes used broadly to mean login details or an API object. Therefore, when reading a library, check the library's own definition instead of forcing every field named `credential` into the same meaning.

Consider Lan's TOTP code-generator app:

- The app icon on the phone is not evidence the server can immediately trust.
- The configuration containing the secret for that specific account allows the app to generate the corresponding codes.
- The currently displayed code is a short-lived output, distinct from the long-lived secret used to generate codes.
- The server-side record links that authentication configuration to Lan's account.

If Lan copies the code-generation secret to another machine, that machine can also generate the corresponding output. Understanding "what must be protected" is more useful than merely noting that an app named Authenticator is installed.

## 3. Who Participates in Checking an Authenticator?

In the NIST model, the **claimant** is the subject requesting authentication; the **verifier** checks control over the authenticator; the **CSP** manages accounts and authenticator bindings; and the **RP** is the party relying on the result to provide a service. These roles may reside in the same system or be separated. [NIST — Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/).

For an application with direct login, the backend may manage accounts, verify evidence, and serve business functions all at once. With SSO, the business application may rely on results from an identity provider instead of directly verifying the user's password or key.

This affects how failures are investigated. If Lan logs in through an IdP, the development team must know which component verifies the authenticator and which component verifies the federation result. Do not assume an application directly verified MFA simply because its screen has an "SSO Login" button.

## 4. Authenticators and Authentication Factors

The three factor categories are commonly expressed as follows:

| Factor Type | Example |
| --- | --- |
| Something you know | A password or memorized secret. |
| Something you have | A device or software holding an authentication key. |
| Something you are | A biometric characteristic used in an appropriate authentication process. |

Multiple uses of the same factor category do not constitute MFA. For example, a password and a PIN both checked as two memorized secrets still belong to the same category. [NIST — Authenticators in the Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/#authenticators).

A single device also does not necessarily provide only one factor. When a device holds a key and requires an appropriate activation factor before using the key, a single UI interaction may contain multiple internal verification steps.

Conversely, the fact that Lan unlocked her phone a long time ago is not enough to automatically conclude that every subsequent authentication activity is multi-factor. You must examine what the actual mechanism requires on each use and what evidence the verifier receives.

According to NIST, biometrics are not a standalone authenticator; they are used together with a physical authenticator in multi-factor authentication. A PIN or biometric used locally to unlock the ability to use a key serves as an activation factor. [NIST — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

## 5. Three Examples to Identify an Authenticator

### 5.1. Password

Lan enters a username and password into the login portal. The username identifies the account to check; proving knowledge of the registered password is the authentication part.

A password illustrates that an authenticator does not have to be a physical object held in the hand. With this type, another person who learns the secret can present the same evidence as Lan. The system should not infer from "correct password" that the device being used definitely belongs to Lan or that her real-world identity has been verified.

The server side needs an appropriate mechanism to store and verify passwords, rather than storing plaintext for comparison. There is no reason to write passwords into audit logs just to prove a login occurred; a success event and the secret used for authentication are two different kinds of data.

### 5.2. TOTP Code-Generator App

TOTP generates outputs based on a shared secret key and a time factor. The code generator and the verifier must share corresponding configurations; the long-lived secret is not identical to the code valid during a single time window. [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238.html).

Illustrative scenario:

1. Lan completes the TOTP registration process for her account.
2. Lan's app holds the secret needed to generate codes.
3. At login, Lan enters the current code into the system.
4. The verifier checks the code according to the configuration, state, and protocol conditions.

Two users having the same type of app does not mean they use the same authenticator for the same account. One app can hold multiple configurations for multiple accounts. Conversely, copying a configuration can cause multiple devices to hold the same secret.

Therefore, a screenshot of the registration QR code or an export containing the secret is not harmless instructional material. If information sufficient to generate codes is exposed, simply waiting for the currently displayed code to expire will not undo the fact that the long-lived secret was copied.

### 5.3. Public-Key Cryptographic Authenticator

In WebAuthn, the authenticator manages a public-key credential for an RP. The server verifies the response using the registered public key along with protocol conditions such as challenge, origin, and RP ID. When user verification is required, the corresponding result must be checked. [W3C — Web Authentication](https://www.w3.org/TR/webauthn-3/).

A simple illustrative flow:

```text
Backend generates a challenge for the authentication attempt
                    |
                    v
User interacts with the authenticator
                    |
                    v
Authenticator creates a response using the private key
                    |
                    v
Backend verifies the response and request context
```

The diagram is not a complete description of every WebAuthn step. The key takeaway is that the server does not authenticate the user by "seeing a security key plugged in," but by receiving a valid response within the defined protocol.

If the device requires Lan to verify with a fingerprint to use the key, this must not be interpreted as the business application having received and compared Lan's fingerprint. A local verification step must be distinguished from the evidence the server receives.

## 6. Authenticator Control Must Be Bound to the Right Account

Valid cryptographic evidence is not enough if it is checked against a record that does not belong to the account being authenticated. The system must know which authenticator is bound to which subject and whether that binding is still valid.

For example, Minh has a valid key for Minh's account. If the admin portal API allows a caller to send Lan's `userId` together with evidence from Minh and only checks "is the signature valid?", the system could authenticate the wrong subject.

A conceptual verification flow should make this explicit:

1. Identify the account and authenticator record according to the supported protocol.
2. Verify the binding between the record and the account to be authenticated.
3. Verify that the account, the record, and the authentication request are still permitted for use.
4. Verify the evidence using the standard mechanism for that authenticator type.
5. Enforce freshness, single-use, and state conditions according to the protocol.
6. Create an authenticated context only after all required conditions are satisfied.

This is a mental model, not instructions for writing cryptographic algorithms yourself. The chosen authentication library or service should execute the specific steps; the integrator must still supply the right context and handle the result properly.

Not every protocol requires the user to enter a username first. Even when the way of looking up the account differs, the system still needs to determine the exact subject corresponding to the evidence.

## 7. Registering an Authenticator Is a Security-Sensitive Operation

**Authenticator binding** is establishing the association between a specific authenticator and an account. NIST specifies managing bound authenticators and related lifecycle events; adding an authenticator after an account already exists has specific requirements. [NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

If someone can attach a key to Lan's account merely by knowing Lan's email, no matter how strong the subsequent login mechanism is, it cannot fix the wrong binding that was created. Registering a new authenticator is itself an action that must be protected.

An illustrative flow for an admin portal might include:

- Confirming that the person adding the authenticator has authority to manage authenticators for the account.
- Obtaining the evidence and authentication steps required by the registration policy.
- Verifying that the new authenticator can complete the appropriate registration process.
- Creating the record under the right account and recording the event.
- Notifying the account owner through the designed mechanism.

Do not treat a `label` field such as "Lan's Phone" as proof of ownership. That label helps the user recognize the authenticator in the UI; it can be entered arbitrarily.

## 8. One Account Can Have Multiple Authenticators

Lan may use a primary authenticator at work and a separately managed backup authenticator. Losing a device should not force the system to choose between locking the account permanently and bypassing all checks to recover it.

Example of application-defined management data:

```json
{
  "binding_id": "binding-42",
  "subject_id": "user-17",
  "authenticator_type": "PUBLIC_KEY",
  "label": "Backup key",
  "status": "ACTIVE",
  "verification_material_ref": "verification-record-9"
}
```

This is illustrative data, not a NIST schema or a complete WebAuthn record. `verification_material_ref` is a reference to the verification data required for the corresponding type, not advice to store every kind of secret the same way.

In the management screen, Lan needs to distinguish between her authenticators so she can revoke the right lost one. A single physical device may serve multiple accounts or hold multiple records; deleting a label in the app does not necessarily mean every key on the device has been deleted.

The development team also needs to distinguish two states:

- The account is capable of using multi-factor methods.
- The current authentication attempt actually used the required factors.

For example, if an account has registered TOTP but the current session logged in using only a password, you cannot rely on a flag like `mfaEnabled=true` to conclude that the login completed MFA.

## 9. Lifecycle: Create, Use, Replace, and Revoke

In an illustrative application, an authenticator record might have the following states:

| Illustrative State | Meaning the Application Must Enforce |
| --- | --- |
| `PENDING` | Registration incomplete; cannot yet be used as a bound authenticator. |
| `ACTIVE` | Permitted to participate in authentication according to policy. |
| `REVOKED` | No longer accepted for authentication after revocation. |
| `EXPIRED` | No longer usable if the authenticator type and policy impose a lifetime. |

State names are a design choice, not a mandatory standard set of values. What matters is that enforcement points uphold the declared meaning, even with caches or multiple instances.

Suppose Lan loses her code-generating device. Revoking the related configuration must make evidence from that configuration no longer accepted. Simply removing the item displayed in the UI is insufficient if the verifier still uses old data.

Account recovery and registering a replacement authenticator must follow an appropriate process. Do not treat the statement "I lost my phone" as sufficient evidence to replace the authenticator of an arbitrary account.

In addition, authenticator revocation and session revocation are two issues that must be linked by policy. If a session was created earlier, the implementation team must decide whether to terminate that session and by what mechanism. Do not assume every session disappears automatically just because an authenticator was revoked.

## 10. A Strong Authenticator Does Not Replace the Entire System

A good authenticator still needs to be used within a proper process. The following scenarios illustrate the boundaries that must be maintained:

| Scenario | Question to Ask |
| --- | --- |
| User enters a code into a fake site | Can the evidence be relayed to another session? |
| Phone has its code-generation data copied | Who else can generate valid outputs? |
| Adding a new key after a session is hijacked | Is the binding flow sufficiently protected? |
| Authenticator is revoked but cache is stale | Do all verifiers enforce revocation as committed? |
| Post-login session is stolen | How does session management handle it? |
| Valid login but accesses another tenant | Does authorization check the right scope? |

In the fake-site example, a code may still be valid and unused yet still be forwarded immediately to the real service. Thus, simply seeing "one-time code" is not enough to conclude the entire process is phishing-resistant.

Similarly, the fact that an authenticator produces valid output does not prove the real-world user was identity-proofed with documents, or that the person has administrative privileges. The system must use the right kind of evidence for the right decision.

Authentication assurance also depends on the actual process: how the authenticator is bound, how it is verified, which factors are required, and how its lifecycle is managed. Do not assign an assurance level based solely on a product name or device form factor.

## 11. Common Misconceptions

- **"An authenticator is just an OTP generator app."** That app is one example; the concept also includes other devices and secrets.
- **"Knowing a username means you already have an authentication factor."** A username usually helps look up an account; it does not prove control over a registered authenticator.
- **"The OTP code itself is the underlying secret."** The short-lived output and the data that generates the output serve different roles.
- **"Two screens mean two factors."** You must examine the factor categories and how they are actually verified.
- **"Unlocking the phone means the server verified the fingerprint."** Local verification steps and evidence received by the server must be distinguished.
- **"Having a backup authenticator means every login is stronger."** An account's capabilities do not substitute for the evidence of the current attempt.
- **"Revoking one authenticator resolves the entire incident."** You still need to inspect sessions, other authenticators, and related account changes.

When reading an IAM design, make sure you can describe four things: which authenticator is controlled, which account it is bound to, what evidence the verifier checks, and when the authenticator ceases to be accepted. Clarifying these points builds the foundation for further learning about credentials, MFA, login sessions, and identity lifecycle management.
