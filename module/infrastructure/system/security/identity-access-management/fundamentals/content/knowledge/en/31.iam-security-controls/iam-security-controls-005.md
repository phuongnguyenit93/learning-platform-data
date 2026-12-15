# Strong authentication

## 1. What must strong authentication protect against?

**Strong authentication** is the use of authentication methods and processes capable of resisting threats appropriate to the account and resources being protected. The goal is to increase assurance that the party signing in controls the authenticators legitimately bound to the account.

A long password may be hard to guess yet still be typed into a phishing site. An OTP code may still be valid yet be relayed by an attacker in real time while the victim signs in. A strong phishing-resistant method can still be operationally undermined if the recovery process allows someone else to re-enroll a method using only an easily guessed answer.

Therefore, evaluating strong authentication requires examining simultaneously:

- The method proving control of the account.
- Resistance to guessing, theft, replay, and credential phishing.
- How methods are enrolled, changed, revoked, and recovered.
- How sessions are issued and protected after successful authentication.
- The level of control matched to the operation and permission scope.

Authentication answers a question about identity or control of a registered factor. It does not by itself grant administrative permissions, prove that any business action is permitted, or replace account lifecycle management.

## 2. Authentication factors and independence

Factor categories are commonly described as follows:

| Category | Meaning | Examples |
| --- | --- | --- |
| Something you know | A secret that must be remembered or provided | Password, PIN in an appropriate context |
| Something you have | Control of a device or authenticator | Security key, OTP generator app, cryptographic key on a device |
| Something you are | A verified biometric characteristic | Fingerprint, facial recognition in a supported mechanism |

**MFA** combines multiple factor categories, not merely multiple steps on a UI. Entering a password and then answering a secret question still relies primarily on something the user knows. Entering two different passwords does not automatically create two independent factor categories either.

Conversely, a single authentication operation can combine multiple factors inside an authenticator. For example, an authenticator using a cryptographic key and requiring local user verification via PIN or biometrics can provide appropriate evidence of possession together with user verification, if the mechanism and configuration genuinely support it.

Do not count screens, devices, or clicks to judge strength. Examine which factors are verified, what evidence the verifier receives, and which factors could be lost in a single incident.

For example, storing passwords and account recovery codes in one easily accessible place can create a shared risk. Even when methods have different names, actual protection depends on attack paths and implementation details.

## 3. Distinguishing properties that are often conflated

| Property | Evaluation question | Example of limitation |
| --- | --- | --- |
| Hard to guess | Can an attacker guess the secret by trying? | A hard-to-guess password can still be phished |
| Replay resistance | Can previously used evidence be reused? | A single-use OTP can still be relayed before the victim finishes |
| Multi-factor | Are appropriate factor categories combined? | Not all MFA resists phishing equally |
| Phishing resistance | Can evidence be captured and used at an impostor party or easily relayed? | Manually entered OTPs can be captured via a fake site |
| Key protection | Can the key or secret be exported, copied, or abused? | Two cryptographic methods may have different key-storage models |
| Recovery security | Can someone else take over the account through recovery? | A weak helpdesk can become an MFA bypass path |
| Session security | Is the post-login session easy to hijack or reuse? | Strong authentication does not automatically stop all token theft |

Each property addresses part of the problem. Do not use a label like "has MFA" as a substitute for evaluating all necessary properties.

## 4. Comparing methods in an IAM context

### 4.1. Passwords

Passwords are secrets that can be guessed, reused, stolen, or typed into fake sites. These threat paths must be reduced through appropriate password policies, brute-force resistance, protection of authentication stores, and pairing with additional methods when risk requires it.

On the server side, password verification values must be stored using a password-specific hashing mechanism with a salt and appropriate cost parameters, rather than storing plaintext or treating reversible encryption as the default storage approach. Transport protection and verification controls remain necessary even when storage is done right.

Do not embed passwords in source code, logs, or shared scripts. For workload identities, use automation-oriented mechanisms instead of reusing personal account passwords.

### 4.2. OTP via app or communication channel

OTP reduces the value of replaying an old code and can add a factor beyond a password. However, a code read by the user and typed into a page can be captured and relayed while still valid.

SMS-based OTP also depends on phone number controls, telecom providers, and number-porting or recovery processes. Do not treat a phone number as an immutable proof of ownership throughout an account's lifecycle.

App-based OTP also requires protecting enrollment and the generation secret. With OTP generation based on a shared secret, the server needs to reuse that secret to verify per the algorithm; therefore, hash-only storage like that used for passwords cannot be mechanically applied. Secrets must be protected with appropriate storage, encryption, and access controls.

Security also depends on rate-limiting attempts, controlling validity windows, preventing reuse of already-consumed evidence where supported, and handling clock skew appropriately. Do not choose an overly wide acceptance window merely to reduce login failures.

### 4.3. Push notification confirmation

A confirmation prompt on a registered device can be convenient, but users may tap approve by mistake or be fatigued by repeated consecutive prompts.

Displaying context, requiring number matching, or rate-limiting prompts helps reduce certain forms of abuse. These measures do not automatically turn every push mechanism into a cryptographically phishing-resistant method.

Users must know that an uninitiated prompt should be denied and reported. The system must control prompt origin, frequency, expiration, and responses to anomalous signals.

### 4.4. Security keys and passkeys

Public-key authentication mechanisms bound to a relying party can provide phishing resistance by tying evidence to the exact service per protocol design. The verifier uses a public key; the user does not enter a shared secret reusable across sites.

In these common mechanisms, a PIN or biometric can verify the user locally and authorize the authenticator to use the key. The application must properly check the evidence and flags provided by the mechanism, rather than assuming every device touch performed user verification at the required level.

Passkeys may have synced or device-bound models, with differences in key storage, backup, and recovery. Do not assume every passkey is a non-exportable hardware key, nor assume every implementation fits the same protection requirement.

Selection must consider account privileges, device management requirements, recovery when a device is lost, and accompanying recovery paths. Do not look only at the method name on the sign-in screen.

## 5. Choosing policies by account and action

Strong authentication must be designed by risk scope, not by adding the exact same step to every flow.

| Context | What to pay attention to |
| --- | --- |
| Regular users | Usable methods applied properly, protecting sign-in and recovery |
| IAM administrators | Phishing resistance, administrative environment, sufficiently fresh authentication, and scoped permissions |
| Partners or guests | Identity source, evidence from federated party, access relationship lifecycle |
| Changing authentication methods | Prevent a hijacked session from attaching an attacker's method |
| Sensitive business actions | Verify authentication level and freshness alongside business permissions |
| Workloads | Machine identity proof, key protection, scope, and credential lifecycle |

A session sufficient to read documents may not suffice to change recovery methods or administer permissions. The system may require **step-up authentication** or re-authentication before sensitive actions.

When doing so, define the actual conditions: accepted methods, authentication freshness, evidence the application verifies, and how the result is bound to the exact session, subject, and request.

Step-up must not be used to grant missing permissions. Someone lacking permission to edit policies must still be denied after successfully re-authenticating.

## 6. Method enrollment is a critical security operation

If an attacker can enroll their own authenticator on a victim's account, the strong method will prove the attacker's own control on subsequent logins.

An enrollment flow must address:

1. Who is the subject enrolling, and is account bootstrapping evidence trustworthy enough.
2. Is the new method bound to the right account and right scope.
3. Did the new authenticator complete the proof or confirmation step required by the mechanism.
4. Does the current session have sufficient level and freshness to change methods.
5. Is the enrollment event recorded and notified through an appropriate channel.

Initial enrollment requires particular protection. Do not simply enable an MFA requirement by letting anyone possessing a leaked password self-enroll a second factor without appropriate controls.

When changing or adding methods, prevent an old session or a weak recovery path from becoming a way around policy. Post-change notifications help detection but do not replace pre-change checks.

If a user has multiple backup methods, it must be clear which methods satisfy an operation's conditions. An account enrolled with a security key that is always permitted to switch to a weaker method can still be attacked via that fallback path.

## 7. Recovery and revocation must preserve protection levels

Account recovery is the process of restoring access when a user loses their current method. This is a sensitive path because it can change who controls the account.

Do not treat easily guessed secret questions, a manager's name, or public profile information as sufficient proof merely because the caller knows them. The helpdesk needs a verification workflow designed for the account's risk level, with proper accountability and evidence.

Recovery codes should have appropriate randomness, be protected at issuance, and be usable only per defined policy. For single-use codes, the server can store an appropriately hashed verification value and must consume codes in a way that prevents concurrent multiple acceptances. Do not let codes appear in logs or readable places.

When an authenticator is lost, suspected compromised, or no longer belongs to the user, the corresponding method must be revoked. Changing a password does not automatically guarantee revocation of all keys, OTP apps, backup codes, or active sessions.

After recovery, inspect what else might still be abused: old methods, new methods attached during the suspected window, existing sessions, tokens, and permission changes. Handling depends on the event, but must have a clear scope rather than merely declaring the account safe once login works again.

## 8. Login flow must be protected end-to-end through session issuance

A general model:

```text
Access request
      |
      v
Identify account, policy, and authentication transaction
      |
      v
Verify required factors and evidence
      |
      v
Evaluate result alongside current conditions
      |
      v
Issue session or token with appropriate scope and lifecycle
      |
      v
Application continues checking permissions and managing session
```

Controls accompanying this flow include channel protection, transaction binding, brute-force rate limiting, handling expired evidence, and replay protection per the active mechanism.

Do not arbitrarily combine results from two different authentication transactions. For example, verifying a password in one transaction must not allow an application to accept an OTP result not properly bound to that account and transaction.

Login errors must also avoid unnecessarily disclosing account details. At the same time, brute-force protections should not be easily abused to lock out legitimate users en masse; combine appropriate limits, detection, and recoverability.

After success, sessions and tokens become sensitive assets. Manage expiration, storage, revocation, and re-evaluation. An attacker who steals a bearer token may not need to redo the user's factors to try using that token, so session protection is indispensable.

## 9. Strong authentication in SSO and identity federation

In SSO, an application can rely on authentication results from a trusted identity provider. This does not mean the application can skip all checks because the user "signed in somewhere".

The application must validate evidence per protocol and trust configuration, including relevant conditions such as issuer, intended audience, validity period, and transaction binding. Specific requirements depend on the protocol and token type in use.

If an operation requires a specific authentication level, the application must understand how the provider represents and assures that level. Do not infer strong authentication from an arbitrary attribute string or from the account having MFA enrolled while the current login did not satisfy the corresponding requirement.

An attribute describing authentication method or context is only meaningful when parties share a reliable convention on how it is issued and interpreted. Do not assume a federated party's label carries the same meaning across every organization.

In addition, SSO sessions, local sessions, and access tokens can have different lifecycles. Understand how far a re-authentication request reaches, how the application receives the new result, and how old sessions are handled.

## 10. Workload identities do not use interactive human MFA

Applications, services, and pipelines also need strong authentication using an appropriate model. An automated task should not depend on an employee tapping phone approval on every run, or keep a personal account's password and OTP codes in a script.

Mechanisms may include proof of key possession, certificates, workload identity federation, or short-lived credentials issued by trusted infrastructure. Selection must tie to how the workload is identified and the trust boundaries of the deployment environment.

Key questions include:

- Which workload is the key or evidence issued to, and under what conditions?
- Can another workload read or use that credential?
- Which service or resource is the evidence intended for?
- When a workload is deleted or compromised, how can access be revoked or restricted?
- Do granted permissions match only the required function and scope?

Proving machine identity cryptographically does not automatically grant permission to call every API. Target services still must authorize specific actions and resources, even when two workloads sit on the same network.

## 11. Common mistakes and verification

| Mistake | Consequence | What to verify |
| --- | --- | --- |
| Treating a long password as sufficient for all accounts | Still phished or stolen via other paths | Method addresses the account's actual threats |
| Calling two secret-entry steps MFA | Does not achieve expected factor combination | Which factors are actually verified and what evidence is received |
| Treating all MFA as phishing-resistant | May accept relayed codes | Phishing-resistance properties of the method and actual flow |
| Enrolling strong keys while allowing uncontrolled weak fallback | Attackers go through the alternative path | Every login and recovery path meets policy |
| Allowing any session to add a new factor | Hijacked sessions can attach attacker authenticators | Authentication level and freshness when changing methods |
| Revoking only the password when a device is lost | Other methods or sessions keep working | Full revocation scope matched to the event |
| Trusting client-asserted MFA results | Authentication state can be forged | Results come from a verified component and the right transaction |
| Assuming strong authentication equals sufficient authorization | Crosses resource or task boundaries | Independent authorization after authentication |

Verification scenarios should cover valid login, invalid or expired evidence, reusing consumed evidence, switching accounts mid-transaction, enrolling additional methods from an ineligible session, device loss, and account recovery.

Post-login paths must also be tested: revoked sessions, still-valid tokens when an account is locked, sensitive actions requiring re-authentication, and users with sufficient authentication level who lack business permissions.

A strong authentication design delivers value when the entire lifecycle maintains the required protection: enrolling the right person, verifying the right evidence, controlled recovery, properly scoped revocation, and protecting access rights after successful sign-in.
