# Possession Factor

When a system asks a user to confirm with a security key, a code-generating app, or a device holding a private key, it is seeking evidence for a possession factor: a factor based on something the user controls. The familiar idea is "something you have," though in digital systems the server usually cannot see the physical object. The server checks evidence generated from a secret or key associated with a registered authenticator.

Understanding this factor correctly helps distinguish a declared device from an actual authenticator, evaluate MFA, and design credential lifecycles. Having an extra phone or adding a confirmation code does not automatically make every login flow equally secure.

## 1. What Does a Possession Factor Prove?

A possession factor relies on the ability to use an authenticator over which the subject holds control. The authenticator can be a dedicated device, software on a phone, a card holding keys, or a mechanism protecting cryptographic keys inside a device.

For example, a user has registered a public key with a service. At login, the service issues a fresh challenge. The authenticator uses the corresponding private key to produce a cryptographic response that the service can verify. Knowing the username or the public key is not enough to produce that response.

This evidence shows that the acting party was able to use the accepted key or secret at the time of authentication. It does not by itself prove:

- The actor is the legitimate owner of the device.
- The device has not been stolen, remotely controlled, or infected with malware.
- The key or secret has never been copied.
- The actor has permission to read data or perform administrative actions.
- Every post-login request is directly performed by that same person.

Therefore, possession is part of authentication, not a complete conclusion about identity, device health, or access rights. After authentication, the application still needs to check session, role, scope, and the conditions of each action.

## 2. Distinguishing Physical Objects, Authenticators, and Credentials

A phone is a physical object. An app or key-storage component on the phone can act as an authenticator. The data registered to link the authenticator to an account belongs to the credential or credential profile of the respective mechanism.

These three layers do not always have a one-to-one relationship. One phone can hold credentials for many services; one account can register multiple authenticators. If the secret of a code-generating app is copied to another machine, the same credential can be used from multiple places.

| Component | Example | Sufficient as Possession Evidence? |
|---|---|---|
| Device name | "An's personal phone" | No; this is a user-assigned label |
| Device ID sent in request | App installation identifier string | No if it is just a value that can be copied or spoofed |
| Credential ID | Identifier helping the server find the registered key | No; it is not a secret key |
| Public key | Data used to verify signatures | No; intended to be public |
| Valid OTP code | Response generated from a secret or received over a bound channel | Evidence under that mechanism, with its corresponding limitations |
| Valid cryptographic response | Signature over data of an authentication attempt | Evidence of key control when fully verified |

You must not jump directly from "request has a known device ID" to "the user proved possession." A device ID can assist lookup or risk assessment, but there must be a mechanism verifying control of the corresponding authenticator.

## 3. Placing Possession in the Authentication Factor Model

The three familiar categories are knowledge, possession, and inherence:

| Category | Conceptual Question | Example |
|---|---|---|
| Knowledge | What secret does the subject know? | Password or PIN verified by the authentication mechanism |
| Possession | Which authenticator does the subject control? | Security key, app holding an OTP secret, device holding a private key |
| Inherence | What biometric characteristic is verified? | Fingerprint or face in a supported mechanism |

A password plus a secret question still belong to the same knowledge category. Two OTP codes from two apps do not automatically create two different factor categories. Conversely, an authenticator may require a PIN or biometric to permit using a key, combining authenticator control with local user verification on the device.

To conclude that a flow has multiple factors, you must check which factors are actually enforced by the mechanism and what evidence the server relies on to accept the result. You cannot just count screens, apps, or button taps.

For example, touching a key may confirm only user presence and consent to interact. That differs from an authenticator that verified the user's PIN or biometric. A UI displaying a fingerprint icon is also insufficient; the service must verify the result according to the capabilities and policy of the mechanism used.

## 4. Common Possession Mechanisms

The following mechanisms share reliance on control over something bound to an account, though their proof generation and risks differ:

| Mechanism | Evidence the Server Receives | Key Point to Understand |
|---|---|---|
| Hardware OTP token | Counter-based or time-based one-time code | Device holds the secret; codes can still be typed by users into a fake site |
| OTP app | Code generated from a secret inside the app | Copying the seed can create a clone that also generates valid codes |
| SMS code | Code sent to a linked phone number | Proves ability to receive codes via that channel, not directly that the user holds the exact physical phone |
| App push approval | Response to an authentication request | Needs protection against request confusion, replay, and fatigue-driven approval |
| Cryptographic card or key | Response using a private key | Requires verifying the full protocol and how keys are protected |
| Passkey-style credential | Cryptographic response from an authenticator | Can be device-bound or synced; protection properties depend on implementation |

Not every signature with a private key is automatically phishing-resistant. That property also depends on how the proof is bound to the service and authentication context, and how the server verifies that binding.

Similarly, not every private key resides in non-exportable hardware. Keys stored in files can be copied; keys protected in hardware have different properties; synced keys introduce additional trust boundaries in the sync and recovery system. When evaluating, state the exact mechanism rather than simply writing "uses a device."

## 5. How Does OTP Prove Control Over a Secret?

With shared-secret OTP, the authenticator and the verifying party share the data needed to generate or check codes. Two common approaches use a counter or time as the changing input.

Conceptual model:

```text
Authenticator: code = cryptographic_function(secret, changing_input)
Server:        verify code against the secret and corresponding state
```

With time-based OTP, the changing input is derived from a time interval. The server may allow clock skew within limits. With counter-based OTP, the server must manage counter state and synchronization as designed.

Important operational conditions include:

- The initial secret must be generated with an appropriate random source and provisioned over a protected flow.
- The secret and enrollment data such as QR codes must not appear in logs, support screenshots, or analytics tools.
- The server must limit attempts, check expiration, and enforce single-use consumption per mechanism.
- Recording used codes must withstand concurrent requests; two requests must not both pass the one-time check due to late state updates.
- Accepted time windows must not be widened arbitrarily to mask clock drift or implementation bugs.

A short code has a limited guessing space. Rate limiting, failure tracking, and binding codes to the right account or transaction are required components, not optional add-ons only for large systems.

An OTP secret may need to be reused to compute expected values, so you cannot by default store it like a password hash and expect verification to work the same way. You need protection mechanisms for the secret at rest and in use, restricted access rights, and a plan for what happens if verification data is exposed.

If the seed is copied, someone holding the copy can generate valid codes without the original phone. Thus the evidence is control of the secret under the mechanism, not unique proof that a specific physical object is in the user's hand.

## 6. Asymmetric Key Challenge–Response

In asymmetric key mechanisms, the authenticator holds the private key and the service stores verification data, typically including the public key. The service generates a fresh challenge; the authenticator produces a cryptographic response; the service verifies it using the registered key.

Conceptual flow:

```text
1. Service generates a fresh challenge and binds it to the authentication transaction.
2. Authenticator receives the request within the service's context.
3. Authenticator performs interaction or user verification if policy requires.
4. Authenticator produces a cryptographic response over the protocol data.
5. Service verifies the response and consumes the challenge strictly once.
```

Do not describe every implementation as simply "signing a random string." The signed and verified data may include information about the service, request origin, authenticator state, or other protocol fields. Skipping a required field can void the security property the designer relies on.

At the architectural level, the server needs to verify:

- The credential is active and belongs to the appropriate account or identity context.
- The challenge matches the pending authentication attempt, is unexpired, and has not been successfully used.
- The signature and response data are valid for the accepted protocol, algorithm, and key.
- Service-binding or origin information matches trusted configuration when the mechanism enforces such bindings.
- User presence or user verification conditions satisfy policy.
- No revocation or account lock state change has made the attempt no longer permitted.

Do not take the expected service address from an arbitrary value sent by the client and use that same value to verify. Expected values must come from trusted server configuration and context.

Challenge consumption must be atomic to prevent two concurrent requests from succeeding with the same response. At the same time, an arbitrary invalid response should not cancel someone else's valid challenge; state must be bound to the specific transaction and protected against abuse.

A benefit of the asymmetric model is that a database holding public keys does not directly provide signing capability like private keys. However, if an attacker can alter the account-to-key binding or hijack the registration flow, they can add their own key. Protecting credential registration remains a core requirement.

## 7. Why Can Valid Codes Still Be Phished?

Suppose a user opens a fake login page. That page collects the password and asks for a code from the OTP app. When the user enters the code, the attacker immediately forwards the data to the real service while the code is still valid.

The server receives a valid code, yet the user interacted with the wrong site. Short-lived OTPs limit the usage window; they do not bind the code to the exact website the user is looking at. That is why replay resistance must be distinguished from resistance to real-time relaying.

Cryptographic mechanisms with fully verified service bindings can protect better against this class of attack. However, the entire chain—registration, login, recovery, and session management—must be examined. A system using a strong authenticator that allows replacing it through a weak recovery flow still leaves a bypass to take over the account.

With SMS, there is also the risk of others intercepting message delivery through SIM swapping, number porting, device access, or forwarding infrastructure. Phone numbers can also be recycled. Therefore, changing a phone number must be treated as changing an authenticator binding, not just editing a contact profile field.

## 8. Push Approval and Contextual Consent

A prompt asking "Are you logging in?" can lead users to tap approve out of habit. If bombarded with requests, they may approve just to stop the notifications. If displayed with insufficient context, users may also mistake an attacker's request for their own action.

The design needs to bind the approval to a specific, time-limited, single-use transaction. Matching information displayed on both sides can be added, along with enough detail for the user to recognize the request. These measures reduce confusion; you should not declare every push flow phishing-resistant.

The backend must verify the response from the registered authenticator or channel, check transaction state, and reject responses for the wrong account. Do not accept a request like the following as authentication proof:

```json
{
  "userId": "user-42",
  "deviceId": "known-device",
  "approved": true
}
```

If sending those three fields to an API without proper proof suffices, any client that knows the identifiers can forge an approval. The claim that a request comes from the "official app" does not replace server-side cryptographic and context verification.

## 9. User Presence and User Verification

User presence indicates an interaction per the authenticator's mechanism, such as touching the device. User verification indicates the authenticator performed a user check, such as a PIN or biometric, according to its capability.

Someone who picks up a key and touches it can produce presence; that is not the same as proving they know the PIN protecting the key. Thus the two concepts must be distinguished in policy and in verification data.

In some mechanisms, the PIN or biometric is checked on the authenticator to unlock key usage rather than sending the raw secret or biometric sample to the service. The service relies on the protocol-protected result. You must not infer from this model that every app using a screen lock provides the same level of evidence to the server.

For sensitive operations, the service must clearly specify whether user verification is required, which result must be checked, and when reauthentication is needed. Do not trust a `userVerified=true` field self-reported by an arbitrary client.

## 10. Lost Devices, Copied Secrets, and Synced Keys

Losing a device is not the only risk for possession factors. Three different scenarios call for different handling:

| Scenario | Primary Issue | IAM-Level Handling |
|---|---|---|
| Lost physical authenticator | Someone else might try to use the device; account owner loses login ability | Verify via backup path, revoke related credential, securely register replacement |
| Secret or key copied | Multiple parties can produce accepted evidence | Revoke old binding and issue new credential through an appropriate process |
| Legitimately synced credential | Multiple copies exist within the designed model | Understand sync boundaries, recovery, and the scope of revocation |

A synced credential is not synonymous with unauthorized copying by an attacker, yet it changes the meaning of "bound to a device." You should not use an authentication event to claim the user is using one specific physical machine if the mechanism allows multiple copies.

For data held in hardware, non-exportability and anti-unauthorized-use mechanisms must be evaluated separately. The presence of a chip does not automatically prove the entire registration path, application, operating system, and recovery flow are trustworthy.

When revoking, the service must invalidate the credential in its verification records. Deleting one copy on one device does not prove all other copies are gone. Conversely, revoking a credential at the service does not mean the secret was erased from every device; it blocks the service from continuing to accept that credential under its policy.

## 11. Authenticator Registration and Replacement Lifecycle

A possession factor design is complete only when there is a process to manage credentials from registration through revocation.

A basic registration flow includes:

1. Identify the right account and require an appropriate authentication level before allowing an authenticator to be added.
2. Create a time-limited registration transaction bound to the account and current session.
3. Establish or receive credential data according to the mechanism.
4. Verify registration completion proof; do not activate merely because the client sent a device label.
5. Store the binding, state, timestamps, and metadata needed for management.
6. Notify of the change through an appropriately established channel so the user can detect unauthorized additions.

A conceptual credential record might include:

```text
CredentialRecord
  credentialId
  subjectId
  type
  verificationMaterialReference
  status
  createdAt
  lastUsedAt
  revokedAt
  userProvidedLabel
```

`verificationMaterialReference` is merely a design notation. For asymmetric keys, verification data can be the public key and appropriate metadata; for shared-secret OTP, a different secret protection mechanism is needed. Do not use this single schema to conclude that all credential types share the same storage requirements.

For high-value accounts, backup mechanisms are needed so losing one device does not force the user through a weak recovery path. Backup authenticators must still be registered, managed, and revoked with the same accountability, not treated as forgotten secrets in the profile.

Adding an authenticator, changing a code-delivery number, or replacing a credential can all create a new login path. These operations usually require stronger controls than editing a display name, along with the ability to detect a hijacked session trying to attach an attacker's authenticator.

## 12. Recovery Must Not Become a Bypass

If login requires a strong authenticator but a call center can remove it based solely on date of birth and email address, an attacker will target the call center instead of attacking the authenticator.

Recovery policy must clarify what evidence is accepted, who is authorized to assist, any waiting periods, and which actions must be restricted during recovery. Do not let an operator arbitrarily waive all conditions simply because the caller claims an urgent emergency.

Recovery codes stored for use when an authenticator is lost are also secrets that need protection. Single-use enforcement, secure storage, invalidation of old sets, and what happens if codes leak must be defined. Do not assume recovery codes have all the security properties of the primary authenticator.

After recovery, old credentials and active sessions must be reviewed, and the account owner notified. Adding a new credential while leaving the reported-lost authenticator active can preserve access for an unauthorized party.

## 13. Using Possession Results in Sessions and Authorization

Authentication results should record the method performed, timestamp, and attributes needed for policy. The application can use this information to require reauthentication before sensitive actions, but must not elevate trust solely from a device name.

For example, an administrator logged in with a password several hours ago. When preparing to change another person's role, the system requires reauthentication with a registered authenticator and checks current administrative permissions. Both checks are required: recent possession and valid permission.

Authentication method details must come from a trusted authentication component and be transmitted via an appropriately protected mechanism. An arbitrary header like `X-MFA-Done: true` from a browser is not proof that MFA was completed.

After login, a session cookie or bearer token can become a hijacking target. If an attacker obtains an accepted session, they can send requests without regenerating possession evidence on every request. Thus session protection, revocation, timeouts, and reauthentication retain distinct roles.

Authenticator revocation also requires a policy for previously created sessions. The system may need to terminate or re-evaluate related sessions; you must not assume revoking a credential automatically invalidates every existing token.

Workload identities can also prove control of a private key or secret, but that does not turn workload authentication into human MFA. You must keep clear which subject is being authenticated and which policy applies to that subject.

## 14. Application Scenarios and Self-Check

Suppose An administers a tenant account. An has a password, an OTP app, and a registered cryptographic key. Analyze the following scenarios:

| Scenario | Takeaway |
|---|---|
| An sends the right device ID but no authentication response | Possession is not yet proven |
| Someone else has a copied OTP seed | Can generate valid codes even without An's phone |
| An enters an OTP into a fake website and the code is relayed immediately | Time-limited codes do not prevent real-time phishing |
| Someone touches a key that does not require a PIN | May provide user presence, not enough to conclude user verification |
| Key was revoked but old session still works | Must handle session lifecycle, not just the credential record |
| Credential is synced to a second device | Do not infer the credential exists only on the original machine |
| An authenticates strongly but lacks permissions in tenant B | Access to tenant B must still be denied |
| An loses the device and requests support | Use the defined recovery process, with verification and management of old credentials |

To evaluate a design, learners should be able to answer: what does the authenticator hold, what evidence does the server check, how is the credential bound to the account, does the evidence resist replay or relaying, and what happens when the device is lost or the secret is copied.

A possession factor has value when control of the authenticator is proven by an appropriate mechanism and managed throughout its lifecycle. That perspective avoids conflating "having a device," "having a code," and "having authentication evidence strong enough for the action being performed."
