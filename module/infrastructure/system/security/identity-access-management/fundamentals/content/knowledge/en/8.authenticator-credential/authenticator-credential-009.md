# Passkey

A passkey is a FIDO credential using a cryptographic key pair for passwordless login. Credentials can be device-bound or synced. [FIDO Alliance: Passkeys](https://fidoalliance.org/passkeys/).

For IAM, the value of passkeys goes beyond login UX. It changes what data the service must retain, how credentials are bound to accounts, and how registration, revocation, backup, and recovery are managed. A "Sign in with passkey" button is only the UI surface of that entire lifecycle.

## 1. A Passkey Is Not a Longer Password

With passwords, users supply a secret for the service to verify. If the secret is captured via a fake site or reused across services, the account is at risk. OTP adds another piece of evidence, yet manually entered codes can still be relayed while valid.

With passkeys, logging in does not require the user to reveal a private key to the service. A fresh challenge is used in each transaction; the authenticator produces a response that the service verifies with the public key bound to the account. Server-side verification is described in [Google's passkey server authentication guide](https://developers.google.com/identity/passkeys/developer-guides/server-authentication).

The required shift in design mindset is: the service does not ask "did the user just type the right secret?", it asks "is this response valid for the credential, service, and transaction I am verifying?". A Credential ID only helps locate a record; having the right ID does not prove permission to use the credential.

A passkey is also not an API key or bearer token. A session created after authentication may use cookies or tokens, but that is a separate layer. Do not use the term "passkey" to refer to arbitrary secret strings used to call APIs.

## 2. Components in a Passkey Flow

In web applications, responsibilities are typically divided as follows:

| Component | Architectural Responsibility |
|---|---|
| User | Chooses account and performs required authentication interaction |
| Client application | Fetches options from server, invokes platform APIs, and sends response back to server |
| Browser or platform | Coordinates operations with the authenticator |
| Authenticator or passkey provider | Creates, stores, and uses credentials per mechanism capability |
| Relying Party, abbreviated RP | Service that registers credentials and verifies logins |
| Account and credential store | Stores bindings to subjects along with verification material and management state |

On the web, WebAuthn provides APIs for creating and using public-key credentials; the client uses `navigator.credentials.create()` for registration and `navigator.credentials.get()` for authentication. Both operations still require server-side processing of the result. [Google: Create a passkey](https://web.dev/articles/passkey-registration).

For system builders, this table assigns accountability. The frontend must not conclude login succeeded just because a dialog closed. The credential store must not treat a newly submitted public key as already belonging to the right account. Each layer must hand results to an authoritative verification step.

## 3. Keys, Credential ID, and User Handle

A service-side passkey record must link the credential to an account. Server registration guides specify saving the credential ID, public key, and related data after verification, while checking that the credential ID has not already been registered to another user. [Google: Server-side passkey registration](https://developers.google.com/identity/passkeys/developer-guides/server-registration).

Conceptual data model for an IAM application:

```text
PasskeyRecord
  internalId
  rpId
  credentialId
  accountId
  userHandle
  publicKey
  algorithm
  status
  createdAt
  lastUsedAt
  revokedAt
  userProvidedLabel
  verificationMetadata
```

This is a design model, not a complete protocol schema. Verification libraries may require extra fields, and public-key encoding must match the library in use.

`accountId` is the system's account identifier. `userHandle` is used for account association in authentication flows; it should be designed as a stable identifier independent of user email changes. `credentialId` identifies the credential. `userProvidedLabel`, such as "Backup key," is for display only and carries no proof of hardware model or trustworthiness.

In this lesson's design, enforce an appropriate uniqueness constraint on RP and credential ID at the data tier to prevent two concurrent requests from binding the same credential to different accounts. Do not rely on a frontend check instead of server-side consistency constraints.

Never store a user's private key in the RP's credential database. If a flow asks the user to send a private key to "activate a passkey," re-examine the model: that is not an RP's normal responsibility in this architecture.

## 4. Passkey Registration Is a Security Operation

Registration creates a method capable of logging into an account. Therefore, someone holding a hijacked session must not easily attach their credential and retain long-term access.

For an existing account, the design should require an appropriate authentication level before allowing passkey addition, bind the registration transaction to the right session and account, and notify of changes upon completion. These controls protect binding the credential to the subject, beyond cryptographic verification.

Conceptual registration flow:

1. Server identifies the account and creates a time-limited registration transaction.
2. Server generates a challenge and options matching policy.
3. Client prompts the platform to create a credential.
4. Client sends the result back to the exact pending transaction.
5. Server verifies the response per protocol and chosen policy.
6. Server saves the credential to the right account, consumes the transaction, and logs a management event.

Google's registration guide separates client credential creation from server verification before storage. A client promise resolving successfully does not replace verification at the RP. [Google: Passkey creation flow](https://web.dev/articles/passkey-registration).

In a multi-tenant design, distinguish application-wide accounts from tenant memberships. If one account belongs to both A and B, adding a passkey to that account does not grant roles in B. If the system uses separate accounts per tenant, the registration transaction must carry enough context so a credential is not bound to an account with the same email elsewhere.

For new users, handle initial account creation and verification separately. A passkey proves ability to use a credential after binding; it does not by itself prove legal identity or ownership of an email address.

## 5. Authenticating with a Passkey

A login flow can start from a username or let the user pick an available credential. With platform-discoverable credentials, users can choose an account without typing a username first; the server must still verify the relationship between the credential and the identified account. [Google: Server-side passkey authentication](https://developers.google.com/identity/passkeys/developer-guides/server-authentication).

General flow:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant R as RP Server
    participant A as Authenticator
    C->>R: Start authentication transaction
    R-->>C: Challenge and options
    C->>A: Request credential usage
    A->>U: Interaction or verification as required
    U-->>A: Complete action on device
    A-->>C: Authentication response
    C->>R: Submit response
    R->>R: Verify credential and transaction
    R-->>C: Create session if all checks pass
```

On the server, core checks include operation type, challenge, origin, RP ID hash, required user presence or user verification flags, account–credential relationship, and signature. These are the steps in [WebAuthn, verifying an authentication assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

Beyond protocol checks, the application must block revoked credentials, locked accounts, and expired transactions. Challenge state must prevent repeated successful use, including under concurrent requests. That is system state-management responsibility and cannot be inferred merely from a valid signature.

When an account is pre-selected, a response from a different account must not elevate authentication for the current session. For example, while reauthenticating An's session, a valid passkey from Binh must be rejected in that transaction rather than treated as "someone authenticated successfully."

## 6. Service Binding and Phishing Resistance

Passkeys are designed for phishing-resistant authentication through RP binding. A fake page cannot simply ask users to read out and submit a code reusable on the real service the way OTP phishing works. [FIDO Alliance: Passkeys](https://fidoalliance.org/passkeys/).

RP ID and origin serve distinct verification roles; WebAuthn requires matching them against expected RP values. [WebAuthn: Verifying an Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

In our design example, the login system is hosted at `https://iam.example.com`. The team stores accepted RP and origin configurations on the server. On receiving a request, the server does not take an arbitrary origin from the body and use it as the expected value. Nor does it permit any hostname merely because it contains the substring "example".

Crucially, do not confuse phishing resistance with immunity to all forms of account takeover. If an attacker compromises the device, steals a post-login session, adds a credential through weak recovery, or exploits the application, they can take another path. The design must clearly state which authentication step passkeys protect and what controls protect the remaining steps.

Do not write a custom "sign a challenge with a private key" protocol and assume it is a passkey with full WebAuthn properties. Signing is one component; context binding and verification produce the overall flow's security outcome.

## 7. User Presence, User Verification, and MFA

User presence and user verification are two distinct concepts. A presence interaction does not prove the authenticator checked a PIN or biometric. When policy requires user verification, the RP must require and verify the corresponding result; putting a "passkey" label on screen is not enough. [passkeys.dev: User Verification](https://passkeys.dev/docs/use-cases/bootstrapping/#a-note-about-user-verification).

In this lesson's administrative design, policy requires user verification for login and reauthentication before sensitive actions. That is a choice of the illustrative system. Client options should align, but the final decision stays on the server: never accept a client sending `verified: true` as proof.

Device PINs or biometrics are not website passwords. UI developers must not build a form inside the website asking users to type their device unlock PIN and send it to the backend. Users should be guided to interact with platform-provided prompts.

Similarly, do not count screens to claim MFA. A single dialog experience can combine credential usage and authenticator verification; multiple dialogs can also merely re-check the same secret type. When evaluating policy, ask which conditions are enforced and what evidence the RP actually verifies.

## 8. Synced Passkeys and Device-Bound Passkeys

FIDO distinguishes passkeys synced via a management service from device-bound passkeys. Both share how credentials are used at login, yet differ in storage models and availability when a user changes devices. [FIDO Alliance: Types of passkeys](https://fidoalliance.org/passkeys/).

To craft IAM policy, compare these operational questions:

| Question | Syncable Passkey | Device-Bound Passkey |
|---|---|---|
| When switching devices, what must be verified? | Provider's recovery and credential provisioning process | Whether the user still has the old authenticator or backup method |
| When losing a device, what must be handled? | Review the lost device, provider account, and service sessions | Review credentials on the lost authenticator and backup availability |
| Can login be assumed to come from one specific physical machine? | Should not infer that solely from the credential | Needs appropriate evidence before making device claims |
| What must RP revocation target? | The credential accepted by the RP, even if multiple copies exist | The credential corresponding to the device to be revoked |

This table is a design-question framework, not a guarantee about every product. Do not infer from an OS name or "phone" label that a key definitely cannot sync. Nor assume that a credential with no sign of backup is sufficient proof of non-exportable hardware.

If an organization requires assurances about authenticator type, attestation policy and appropriate evidence evaluation are needed. WebAuthn separates credential verification from trusting authenticator properties. [WebAuthn: Registering a New Credential](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential).

Architecturally, this leads to two separate tasks: checking whether an authentication response is valid, and evaluating whether that authenticator meets environmental requirements. Do not let a user-entered description string substitute for the second task.

## 9. Cross-Device Login Does Not Mean Copying a Passkey

Users can use an authenticator on another device to log into a machine where the service is open. In cross-device authentication, a credential on one device serves an authentication transaction on the other device. That differs from syncing the credential into the new machine's store. [FIDO Alliance: Cross-device authentication](https://fidoalliance.org/passkeys/).

For example, An opens the service on a laptop and uses a phone to complete authentication. From an account-management perspective, do not automatically create a "new passkey on laptop" record just because the laptop now holds a session. Registering an additional passkey on the laptop must be a separate registration transaction informed to the user.

Designs also need appropriate warnings for shared machines. Logging in on a borrowed machine does not mean you should save an extra credential there. Registration UIs should state clearly what action is occurring and let users skip.

Do not trust every QR code labeled "passkey." Users still must originate from the real service, and applications must use appropriate platform flows. Building a custom QR-scan flow that ships session cookies elsewhere does not inherit the security properties of standard cross-device mechanisms.

## 10. Lifecycle Management Model in IAM

An account should have a manageable list of credentials rather than a single `hasPasskey` flag. That flag cannot tell which credential was lost, which was added without authorization, or which needs revocation.

Important management operations:

- List credentials with label, creation time, last used time, and appropriate status.
- Add credentials after satisfying authentication conditions and account policy.
- Rename display labels without altering the account–credential binding.
- Revoke a specific credential at the RP.
- Log addition, revocation, and authentication failure events needing monitoring.
- Provide backup and recovery workflows with clear accountability.

Before allowing deletion of the last credential, the system must address continued access. It may require setting up an appropriate alternative method or going through a defined account-management flow. Do not accidentally turn recovery into an unstructured conversation with support staff lacking criteria.

Revoking at the RP and deleting from a passkey provider are different actions in terms of management authority. In this lesson's design, the RP sets the credential to an unaccepted state and retains evidence. It does not claim to have deleted every copy in stores outside RP control.

Protecting provider accounts, shared machines, and backup authenticators should be included in user guidance. An abandoned or externally controlled backup can still serve as an entry path into the account.

## 11. Recovery and Migrating Login Methods

Passkeys do not eliminate the need for recovery. Users can lose authenticators, lose access to their provider, or lack compatible devices. Organizations must decide how to verify requesters before letting them create new credentials.

Questions policy must answer:

1. Can users register an independent backup credential?
2. When no usable credential remains, what recovery evidence is accepted?
3. Who is permitted to approve support assistance, and how are arbitrary bypasses prevented?
4. Are waiting periods, notifications, or post-recovery action restrictions needed?
5. How are old credentials and active sessions handled?

During migration from passwords, multiple login paths may coexist. If the password or recovery path still permits account takeover under weaker conditions, merely adding passkeys leaves that path open. Evaluate all ways to obtain a valid session, not just the promoted default.

For UX, an interface can combine passkey and password choices during transition. Conditional UI is one way to surface passkeys inside browser login prompts. [Google: Sign in with a passkey via autofill](https://web.dev/articles/passkey-form-autofill).

Designers should avoid marketing "no password needed" while still requiring users to remember an old password for every fallback step without explanation. Choosing recovery paths is a dedicated usability and risk decision that must be clearly documented.

## 12. Sessions, Reauthentication, and Access Control

After a passkey is verified, the system typically creates a session. From that point on, cookie or token protections, lifetimes, logout, and revocation govern continued access.

If an attacker steals an accepted bearer token, they may not need to perform passkey authentication again on every request. Therefore, never treat every request inside a session as carrying a fresh passkey signature.

Passkeys can be used for reauthentication before sensitive actions. That flow must bind to the acting account rather than letting any account succeed. [passkeys.dev: Reauthentication](https://passkeys.dev/docs/use-cases/reauth/).

In a tenant administration example, the server may require recent authentication before changing roles, and then check current permissions on the exact tenant. A successful passkey check does not grant new roles, bypass suspension, or prove the user may affect another account.

When a credential is reported lost or revoked, policy must specify whether related sessions are terminated and enforce it via the appropriate mechanism. Changing credential status does not automatically invalidate already-issued tokens across all systems.

## 13. Implementation Mistakes to Catch

| Mistake | Consequence in Authentication Model |
|---|---|
| Trusting client-side success results | Skips authoritative verification |
| Treating credential ID as a secret | Anyone knowing the ID can impersonate if cryptographic proof is omitted |
| Binding credentials by arbitrary email in body | Risks binding to an unauthorized account |
| Using static challenges or unmanaged state | Fails to protect individual authentication transactions |
| Taking expected RP or origin from untrusted request | Weakens service-binding verification |
| Omitting server-side user verification check | Fails to enforce published policy |
| Storing only a boolean flag that account has a passkey | Hard to manage additions, loss, revocation, and per-credential investigation |
| Revoking credential while ignoring sessions | Can leave established access paths active |
| Making recovery far easier than login | Creates a bypass to swap credentials |
| Treating a passkey as proof of admin privilege | Conflates authentication with authorization |

Another technical note concerns signature counters: WebAuthn treats counter anomalies as a signal that may warrant evaluation, not sole proof of authenticator cloning. [WebAuthn: Checking Signature Counter in Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

In real implementations, use a suitable verification library configured per policy; the application remains responsible for account binding, transactions, revocation state, and sessions. Calling a verify function does not replace understanding the trusted inputs that function needs.

## 14. Practice Exercise

Design login for an admin portal whose accounts participate in multiple tenants. An account can register multiple passkeys, revoke each credential individually, and must reauthenticate before changing permissions.

Required outputs:

1. Registration flow specifying how the account is identified and how adding credentials is protected.
2. Login flows starting from username and from credential selection, specifying subject identification.
3. Credential model with management states and data constraints.
4. Policies for user verification, sessions, revocation, and recovery.
5. Test suite with data states and expected outcomes.

Minimum test cases:

| Scenario | Outcome to Prove |
|---|---|
| Valid registration for an authenticated account | Credential binds to right account and activates only after verification |
| Submitting same credential to bind to another account | Blocked by binding checks and data constraints |
| Login with valid response | Creates session for the right subject |
| Replaying a previously successful response | Does not create another session from a consumed transaction |
| Two concurrent requests using the same transaction | At most one accepted outcome per transaction state |
| Origin or RP mismatch with configuration | Rejected |
| Missing required user verification | Rejected per policy |
| Reauthenticating An using Binh's credential | Does not elevate trust for An's session |
| Revoked credential or locked account | Cannot create new logins |
| User holds role only in tenant A | Cannot act in tenant B despite strong login |
| Credential lost while old session persists | Behavior matches chosen session revocation policy |
| No usable credential remains | Recovers only through defined workflow with audit trail |

Acceptance requires explaining three bindings: credential to subject, response to exact transaction, and authentication outcome to session. Then prove authorization is still checked separately for every resource and tenant.

Passkeys transform how account access is proven using cryptographic credentials. Operational outcomes depend on both protocol verification and how the system manages registration, backups, revocation, recovery, and issued sessions.
