# Client and Authenticator

> **Chapter:** Authentication flow  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Roles of the client, authenticator, and server in an authentication flow; how to prove control of a credential without placing misplaced trust; the limitations of passwords, OTPs, passkeys, and certificates.

## 1. Are the client and the authenticator the same thing?

In a login flow, the **client** is the software interacting with the service on behalf of the user, such as a browser, mobile app, or desktop application. The **authenticator** is the secret, device, or cryptographic mechanism that the user controls and uses to generate **authentication evidence**. Both components may reside on the same device, yet they perform distinct responsibilities.

For example, when a user accesses a login page via a browser:

- The browser is the **client**: it renders the interface, captures user input, and exchanges messages with the server.
- A passkey stored in the operating system or a USB security key is the **authenticator**: it holds the private key and performs cryptographic operations when the user consents.
- The authentication service is the **verifier**: it validates the submitted evidence, binds it to the account, and evaluates policies.
- The application holding the protected resource is the **relying party (RP)** in many authentication models; in systems with an identity provider (IdP), the RP might not directly verify passwords or passkeys.

With password-based login, the user enters a **memorized secret** through the client; the evidence is verified on the server by a password verifier. With passkeys/WebAuthn, the client forwards a challenge to the authenticator to sign and sends the result back to the server: **the private key never needs to leave the authenticator**.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish among client, authenticator, credential, verifier, RP, IdP, and session/token.
2. Diagram the authentication message flow and identify the trust boundaries between each component.
3. Explain how passwords, OTPs, passkeys, and certificates produce different kinds of evidence.
4. Analyze resistance to phishing, replay, credential theft, and session hijacking.
5. Design secure flows for authenticator registration, authentication, step-up authentication, and revocation.

## 2. Terminology and responsibilities

| Component | Responsibility | What must NOT be inferred |
|---|---|---|
| **User / Claimant** | Requests authentication for an identity | Saying "I am A" does not prove the claimant is A |
| **Client** | Transmits requests, interacts with the user, receives and presents evidence | A UI showing success does not mean the server verified it |
| **Authenticator** | Stores or uses a secret/key to generate authentication evidence | Possessing a device does not automatically guarantee the holder is authorized |
| **Credential** | Data linking an authenticator to an account or identifier | A valid credential does not mean the account is granted all permissions |
| **Verifier** | Validates evidence, state, and authentication rules | Verifying identity alone is not sufficient for resource authorization |
| **Relying party (RP)** | Relies on authentication results to serve the user | Never trust an unverified assertion or token |
| **Identity provider (IdP)** | Provides identity/authentication services to an RP in federated models | The RP must still validate issuer, audience, status, and permissions |
| **Resource server / API** | Protects data and invoked functionality | Never trust a role or account ID self-asserted by the client |

**Credential** and **authenticator** are related but not always synonymous. In WebAuthn, a credential typically binds to a key pair and a credential ID; the authenticator may hold or manage the private key, while the RP stores the public key and necessary metadata. In a password flow, the password credential is the user's memorized secret, while the server stores a **verifier** derived from the password. With OTP, the authenticator can be an application generating codes from a shared secret and a counter/time step.

### Same device, two roles

A phone can simultaneously run a banking app (**client**) and store a passkey in the operating system's credential manager (**authenticator**). Having both roles on the same phone **does not eliminate** the logical distinction: the client requests an operation; the OS/authenticator performs user verification according to policy and then signs the data. However, if the device or OS is deeply compromised, the boundary between the two roles may weaken. Therefore, device choice and assurance levels must match the risk.

## 3. General model of an authentication flow

~~~mermaid
flowchart LR
    U["User"] -->|"Action"| C["Client: web / mobile / desktop"]
    C <-->|"Request to use credential"| A["Authenticator: secret / key / device"]
    C <-->|"Auth messages over TLS"| V["Verifier / authentication service"]
    V -->|"Satisfies policy"| S["Session / token"]
    S -->|"Resource request"| R["API / Resource server"]
    R --> P{"Valid session/token and authorized?"}
    P -->|"Yes"| OK["Allow action"]
    P -->|"No"| NO["Deny"]
~~~

This is a conceptual diagram; **not every protocol sends secrets along the same path**. Passwords may be sent by the client over TLS for server verification; WebAuthn sends a signature instead of the private key; mTLS enables the client to prove control of its private key right at the connection layer.

A secure flow typically answers six questions:

1. **Who must prove identity?** Which account or service identity?
2. **Where does the evidence come from?** Password, OTP, passkey, certificate, or another factor?
3. **What context is the evidence bound to?** Which origin, RP ID, challenge session, device, purpose, or expiration?
4. **Who verifies it?** Which backend/IdP and verification library has authority?
5. **When is the session issued?** After which mandatory conditions, including MFA and account status?
6. **What does the session permit?** The API must still check permissions on specific resources and actions.

## 4. What does the client do and how far can it be controlled?

### Legitimate role of the client

The client helps the user execute authentication steps:

- Display the correct service and action being authenticated.
- Collect an identifier, password, or request passkey usage via the appropriate API.
- Receive a challenge or MFA prompt from the server and pass it to the authenticator when needed.
- Send the result to the verifier over a protected channel.
- Receive login state, manage the session via the chosen mechanism, and navigate the UI.

A browser can provide APIs such as **Web Authentication (WebAuthn)** so a web page can request creating or using a public-key credential. Native apps can call corresponding OS APIs. The client typically **does not directly read the passkey's private key**; the authenticator or credential management layer performs the required operation.

### Client trust boundary

Users can modify JavaScript, intercept HTTP requests, call APIs directly, or alter values in local storage. Attackers can build fake apps, phishing websites, or exploit XSS within a legitimate page. Therefore:

> **The client is where interaction is initiated and presented; the server is where authentication and authorization decisions are made.**

For example, the client sends:

~~~json
{
  "username": "employee-a",
  "password": "user supplied secret",
  "isAuthenticated": true,
  "role": "admin"
}
~~~

The server must not trust the `isAuthenticated` and `role` fields supplied by the client. The server must verify the password or other evidence, query the account status, and then build the session/permissions from a trusted source. The example above illustrates structure only; **never log or store real passwords in logs or public test datasets**.

### Browsers, native apps, and automated clients

| Client type | Characteristics | Key considerations |
|---|---|---|
| **Web browser** | Manages origin, cookies, WebAuthn API | HTTPS, XSS, CSRF, cookie policies, third-party scripts |
| **Mobile/native app** | Calls OS APIs and stores tokens in appropriate protected storage | Fake deep links/callbacks, token storage, rooted/jailbroken devices |
| **Desktop application** | Can interact with hardware or keychain | Software updates, replaced libraries, session protection |
| **CLI / automated service** | No interactive user on every run | Use service identities, certificates, or narrow-scope tokens instead of personal passwords |

The level of client protection affects the ability to protect authentication outcomes. A strong authenticator can prevent private key exposure, yet **does not automatically stop** malware inside the client from reading data after the user has logged in or executing unintended transactions.

## 5. What is an authenticator and what categories exist?

An authenticator is something the user **knows, has, or controls** to generate authentication evidence. A mechanism can combine multiple factors; what matters is how easily the evidence can be copied, forwarded, or misused out of context.

| Authenticator / method | Evidence presented | Strengths | Typical risks |
|---|---|---|---|
| **Password / passphrase** | Secret remembered and entered by user | Easy adoption, no dedicated device required | Guessable, reused, phishing, malware |
| **TOTP app** | Time-based code derived from a shared secret | Adds possession factor in many deployments | Real-time phishing of codes, secret copying |
| **Hardware OTP** | Code generated by a dedicated device | Isolated from the login computer | Users can still enter the code on a fake site |
| **Push authenticator** | Challenge approval via device app | Convenient, can display context | Push fatigue, accidental approval, spoofed requests |
| **Passkey/WebAuthn** | Signature using private key bound to RP | Phishing-resistant by origin/RP ID, never sends private key | Lost/compromised device, unauthorized credential registration, weak recovery |
| **FIDO2 security key** | Cryptographic operations on external hardware | Key isolation, hardware assurance depending on key type | Lost key, replacement workflow must be secure |
| **Client certificate / mTLS** | Proof of private key control at the connection layer | Suited for machine/service identity and managed devices | Issuance, expiration, revocation, and private key management |

A **passkey** can be a credential synced across devices via a passkey manager or a device-bound credential, depending on the provider and policy. A **security key** can hold credentials in non-exportable form. Both can be based on WebAuthn/FIDO, though device binding strength and recovery options differ.

### User presence and user verification

In WebAuthn, two concepts must be separated:

- **User presence (UP):** proves physical interaction or an action demonstrating presence, such as touching a security key.
- **User verification (UV):** the authenticator verified the user locally via PIN, biometrics, or an equivalent supported method.

A single key touch can prove **UP** without proving **UV**. The RP must decide which cases policy allows and **verify the returned UP/UV flags**; never infer them solely because the client UI displays "verified".

**Biometrics in passkeys** are typically verified locally to unlock usage of the private key. The RP receives the cryptographic verification result rather than the user's fingerprint template or facial image. Whether biometrics are used depends on the authenticator and UV policy.

## 6. Three flow examples: password, TOTP, and passkey

### 6.1. Password flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant V as Verifier
    participant DB as Verifier store
    U->>C: Enter identifier and password
    C->>V: POST /login over HTTPS
    V->>DB: Fetch verifier and account status
    DB-->>V: Salt, KDF params, password hash
    V->>V: Verify password, policy, rate limits
    alt Eligible
        V-->>C: Session or next MFA step
    else Invalid
        V-->>C: Generic error, no secret leakage
    end
~~~

The server must store password verifiers using a dedicated password hashing function such as Argon2id with a unique salt and appropriate parameters. TLS protects the password in transit to the real server, yet **cannot defend against** a spoofed website where the user voluntarily enters their password. Stolen passwords can be replayed; therefore, credential stuffing defenses, rate limiting, and MFA or passkeys should be considered.

### 6.2. Password combined with TOTP flow

Assume the user has passed the password step and the system requires a 6-digit code from an authenticator app.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as TOTP app
    participant V as Verifier
    C->>V: Send password over HTTPS
    V->>V: Verify password, determine MFA requirement
    V-->>C: MFA challenge, temporary context
    U->>A: Open authenticator app
    A-->>U: Short-lived TOTP code
    U->>C: Enter code
    C->>V: TOTP code + challenge context
    V->>V: Verify code, time, state, and replay protection
    V-->>C: Full session or deny
~~~

The TOTP app and the verifier share the same registered secret and compute codes based on time steps. The server typically must tolerate a bounded clock skew while limiting attempt counts and preventing code reuse within the appropriate context.

**Weakness:** an attacker can stand up a phishing site, capture the password and TOTP code the user just entered, and immediately relay them to the real service. Adding OTP increases the attacker's cost, but does not inherently bind to the site's **origin**.

With push MFA, the risk of users accidentally approving attacker-initiated requests must be reduced. Number matching and contextual details help, yet **do not turn every push MFA into phishing-resistant authentication**.

### 6.3. Passkey/WebAuthn flow

WebAuthn uses a **public-key challenge–response** model with mechanisms binding the evidence to the website origin and RP ID. The RP stores the public key or corresponding verification data; the authenticator uses the private key to sign. Below is an illustrative flow for an already registered credential:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser/WebAuthn client
    participant A as Authenticator/passkey
    participant V as Server/RP
    U->>C: Choose passkey login
    C->>V: Request authentication challenge
    V-->>C: Random challenge + RP ID + options
    C->>A: Request authentication for origin/RP ID
    A->>U: Prompt UP/UV per policy
    U-->>A: Touch/PIN/local biometrics
    A-->>C: Authenticator data + signature
    C->>V: Credential ID + authenticatorData + clientDataJSON + signature
    V->>V: Verify challenge, origin, RP ID hash, flags, public key, signature
    V-->>C: Session if account/policy valid
~~~

On the server, verifying an assertion is **not just** seeing a matching signature. Following the WebAuthn flow, at least the following must be checked:

1. **Challenge:** randomly generated by the server, unpredictable, bound to the current request, and single-use.
2. **Origin and operation type:** `clientDataJSON` must contain the permitted origin, the exact challenge, and the authentication operation type; handle cross-origin contexts per policy.
3. **RP ID:** the RP ID hash inside `authenticatorData` must match the expected RP ID.
4. **Credential:** the credential ID corresponds to a public key registered to a valid account/identifier.
5. **Signature:** verified over the standard-defined payload using the stored public key and a trusted WebAuthn library.
6. **UP/UV flags:** meet the user presence and user verification requirements set by the RP.
7. **Account and credential status:** not revoked, permitted in the current context; handle the sign counter if supported by the authenticator and required by policy.

The **sign counter** can provide anomaly signals on some authenticators, though not all devices provide a useful monotonic counter; it should not be treated as an absolute anti-cloning mechanism. **Attestation** during registration can support authenticator-type policies, though supportability and privacy trade-offs must be weighed instead of forcing device-identifying information from every user by default.

The browser enforces origin/RP ID binding when the WebAuthn API is used properly. Consequently, a phishing site on a spoofed domain generally cannot obtain a valid assertion for the legitimate site's RP ID. However, if the application suffers from XSS or the device is compromised after login, an attacker can still act **within the valid session**. A phishing-resistant authenticator does not replace transaction controls, client protection, and backend authorization.

## 7. Which protocols govern client–authenticator interaction?

Protocols specify **who issues the challenge, who generates the evidence, and who verifies it**. Do not treat every authenticator as an identical code-entry box.

| Protocol / mechanism | What does the client do? | What does the authenticator do? | What does the verifier check? |
|---|---|---|---|
| **Password over HTTPS** | Collects and sends the secret in a secure request | User recalls it or password manager fills it | Password hash/KDF, account status, and policy |
| **TOTP** | Collects the code, ties it to the pending MFA session | Computes code from shared secret and time | Code, time window, attempt limits, and replay prevention |
| **WebAuthn** | Calls WebAuthn API, maintains origin, passes request/result | Uses private key, enforces UP/UV, signs assertion | Challenge, origin/RP ID, signature, flags, credential |
| **FIDO CTAP2** | Browser/OS communicates with external or platform authenticator | Executes authenticator operations per CTAP spec | RP still verifies the received WebAuthn response |
| **mTLS** | Establishes TLS connection with client certificate | Holds and uses the corresponding private key | Trust chain, certificate, identity, and authorization policy |
| **OIDC/SSO** | Redirects per protocol, receives result via flow | At IdP, may use password, passkey, MFA | RP verifies token/response from IdP and session binding |

**CTAP2** is the protocol between the platform client (e.g., browser/OS) and the FIDO authenticator; **WebAuthn** is the interface/protocol on the web application and RP side. A system using WebAuthn does not mean the backend talks directly to a USB device.

With **mTLS** certificates, evidence is verified at the connection's TLS layer. It typically suits services or managed devices; connecting with a valid certificate **does not replace** deciding which end user may read which resource.

## 8. Multi-factor authentication and factor independence

**MFA (multi-factor authentication)** requires evidence from distinct factor categories, typically including:

- **Something you know:** password, memorized PIN.
- **Something you have/control:** security key, device, or OTP generator.
- **Something you are:** biometrics supported by the authentication mechanism.

Not every prompt requiring two values qualifies as MFA. Two different passwords still belong to "something you know"; a code sent to the same inbox used to reset the password may not provide the intended independence. Effective assurance also depends on **factor enrollment, replacement, and recovery workflows**.

### Is a passkey single-factor or multi-factor?

A passkey is a public-key credential. When an authenticator requires **user verification** via PIN or local biometrics to authorize private key usage, the deployment can satisfy multi-factor authentication requirements under applicable policies and standards. However, the RP must properly check the **UV** signal and required assurance level; **never infer** solely from a user claiming "logged in with passkey" that all MFA requirements are met.

Assurance is also affected by whether the authenticator syncs keys, recovery capabilities, device protection, and credential governance. These choices should be documented as explicit policies per resource tier.

### Step-up authentication before sensitive actions

Suppose a user is already logged in to view information. When they want to change a recovery email or grant admin roles, the server may require **step-up authentication**:

1. Identify the action and risk level, rather than merely checking if logged in.
2. Create a new authentication request bound to the current session/context.
3. Require an authenticator with the necessary assurance level.
4. Verify the result on the backend and record the authentication timestamp/level.
5. Check permission to execute the action and, where appropriate, bind the evidence to **transaction details**.

"Just having re-authenticated" does not prevent tampering with transaction details afterward. For actions like money transfers, the system must ensure the user confirms the exact recipient and amount using an appropriate mechanism.

## 9. Trust boundaries and attack paths

| Attack vector | What is exploited? | Impact on client/authenticator | Mitigation direction |
|---|---|---|---|
| **Phishing** | Fake site prompts for password or OTP code | Spoofed client captures user-entered secrets | Use origin-bound auth like WebAuthn, domain checks, reduce weak fallbacks |
| **Replay** | Reusing an intercepted code or response | Evidence not bound to challenge/session or not consumed | Single-use random challenges, short TTL, anti-reuse controls |
| **Credential stuffing** | Reused passwords leaked elsewhere | Attacker does not need original authenticator | Passkeys/MFA, breached-password checks, rate limits, monitoring |
| **Push fatigue** | Repeatedly sending MFA prompts until user approves | Push authenticator receives unwanted prompts | Rate-limit pushes, clear context, number matching, or switch methods |
| **Session/token theft** | XSS, malware, leaked logs, or weak cookies | No re-authentication needed while session stays usable | Proper HttpOnly/Secure/SameSite, mitigate XSS/CSRF, expiration, revocation |
| **XSS on real RP** | Malicious script runs on trusted origin | Can invoke APIs within session or prompt user-present actions | Prevent XSS, strict CSP, transaction confirmation, and authorization |
| **Unauthorized authenticator enrollment** | Hijacked session used to add new passkey/MFA | Attacker attaches their own credential to the account | Re-auth/step-up, change notifications, monitoring, and revocation |
| **Weak account recovery** | Support agent or reset flow lacks verification | Bypasses strong authenticator via side channel | Commensurate recovery assurance, audit logs, status checks |
| **Private key/certificate exposure** | Service keys stored insecurely or copied | Attacker presents evidence impersonating real service | KMS/HSM or protected key stores, lifecycle management, and revocation |

### Do not confuse authentication with authorization

For example, user A succeeds with WebAuthn authentication and calls:

~~~http
GET /api/invoices/other-user-invoice
Authorization: Bearer <access_token>
~~~

The API must verify that the token has the **correct audience**, is still valid, and is authorized to read that **specific invoice**. A valid passkey does not grant A permission to read B's invoices. Likewise, the client cannot simply declare `role=admin` and have the server accept it.

### Do not confuse a trusted device with a trusted transaction

A user can authenticate successfully on a phone infected with malware; that malware could swap the payout address after the user authenticates. Proof of identity and proof of **intent to execute a specific action** are two related yet distinct requirements.

## 10. Authenticator enrollment, replacement, and revocation

An authenticator can be used for login only after it is **validly linked to an account**. Enrollment is as sensitive as granting a user an additional login method.

### Initial enrollment

A typical workflow:

1. Verify the account is eligible for enrollment, the requester is authorized, and the required authentication level is satisfied.
2. Initiate a dedicated enrollment request with a random nonce/challenge and an expiration window.
3. Use the appropriate mechanism: generate a TOTP secret and exchange it over a protected channel, or instruct the authenticator to create a new WebAuthn credential.
4. The server validates registration evidence, origin, identity, and policy; **never blindly store data self-reported by the client**.
5. Link the credential to the correct account, record an audit event, and send a change notification via an appropriate channel.

With WebAuthn, the server typically stores the **credential ID and public key** alongside metadata for policy enforcement. The server neither needs nor should receive the private key. With TOTP, the server and authenticator app must share the secret, so the TOTP secret must be stored under proper protection and never exposed again after setup.

### Adding or replacing authenticators

When adding a new passkey or MFA device, consider requiring **sufficiently strong re-authentication** and intent confirmation. Otherwise, a stolen web session can become persistent account ownership when an attacker attaches their own authenticator.

When a device is lost:

- Revoke the specific credential or device rather than indiscriminately disabling all active methods.
- Use a recovery workflow with an assurance level commensurate with the account's privileges.
- Review active sessions, tokens, and recently registered credentials.
- Notify of changes and preserve audit trails so the account owner can detect anomalies.

If only one authenticator remains, the design must plan recovery paths from the outset. However, **never let a weak recovery path turn a phishing-resistant authenticator into purely symbolic protection**.

### IdP and account linking

When a client supports "Sign in with an Identity Provider", it may redirect to the IdP; the authenticator (e.g., passkey) is used **at the IdP**. The application receives the federated result via a protocol such as OIDC, validates issuer/audience, nonce/state, and relevant conditions before linking to a local account.

Do not automatically merge accounts merely because both parties return the same email address. In OIDC, the **(issuer, subject) (`iss`, `sub`)** pair provides a more stable identifier within the issuer's scope once the token is properly verified. Linking must still verify control of the target account and user intent.

## 11. Server design: verifying evidence and issuing sessions

Consider an API processing a **WebAuthn assertion** submitted by the client. The following pseudocode highlights trust steps and does not replace a standard WebAuthn library:

~~~typescript
async function finishPasskeyLogin(request) {
  // Challenge and pending login session created by the server with expiration.
  const pending = await loadPendingChallenge(request.challengeSessionId);
  if (!pending || pending.expired || pending.used) {
    return authenticationFailed();
  }

  // Look up registered credential using untrusted ID from request;
  // use only public key and policy retrieved from trusted storage.
  const credential = await findRegisteredCredential(request.credentialId);
  if (!credential || credential.revoked) {
    return authenticationFailed();
  }

  const assertion = await trustedWebAuthnLibrary.verifyAuthentication({
    response: request.assertion,
    expectedChallenge: pending.challenge,
    expectedOrigin: "https://login.example.test",
    expectedRPID: "example.test",
    credentialPublicKey: credential.publicKey,
    requireUserVerification: true,
  });
  if (!assertion.verified) return authenticationFailed();

  // Challenge consumption must be race-free and single-use.
  const consumed = await consumeChallengeAtomically(pending.id);
  if (!consumed) return authenticationFailed();

  const account = await findAccount(credential.accountId);
  if (!account || account.status !== "ACTIVE") {
    return authenticationFailed();
  }

  // Also apply risk controls and require additional MFA/step-up
  // if system-specific policy demands it.
  return issueSession(account.id, { method: "webauthn", uv: true });
}
~~~

`expectedOrigin` and `expectedRPID` must come from **trusted configuration**, never raw values submitted by the client. The server must enforce challenge and credential state consistently, even when two requests arrive concurrently. In production, libraries and APIs expose additional parameters; follow protocol specifications and store necessary data to evaluate clone/sign counter signals when appropriate.

**Common mistake:** after the verifier accepts, the client stores `isLoggedIn=true` in local storage and the backend trusts that flag on every request. The backend must rely on **verifiable sessions or tokens**, not UI state.

### Post-authentication sessions

A web session may use cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags; session fixation, XSS, CSRF, lifetime, and logout must all be considered. For access tokens, the service must verify issuer, audience, expiration, and scope; when account state changes, an appropriate revocation/expiration strategy is required.

**WebAuthn protects the creation of authentication evidence**; it does not automatically protect every token issued afterward. If an attacker obtains a valid bearer token, they can use it within whatever limits the system accepts, even without possessing the passkey.

## 12. Practical scenario: admin portal login

**Context:** An enterprise operates an HR account administration portal. Administrators use a browser on a laptop, a phone with TOTP, and a passkey-capable security key. The account has privileges to create users, modify roles, and export data.

**Design requirements:**

| Operation | Client | Authenticator | What the server must verify |
|---|---|---|---|
| Portal login | Browser on official domain | Passkey with appropriate UV | Challenge, origin, RP ID, signature, account status |
| Add new authenticator | Browser within current session | Existing authenticator to re-auth, then new authenticator | Account ownership, intent to enroll, new registration result |
| View employee list | Browser calling API | Session/token from prior login | Session validity and data viewing permission |
| Grant admin role to someone | Client shows recipient and intended role | Appropriate step-up and context confirmation | Role-granting permission, auth level, anti-tampering on transaction |
| Lost security key | Client executes recovery flow | Remaining method or controlled verification flow | Recovery assurance level, revocation of lost credential |

### Analysis of two attacks

**Attack A — Phishing site capturing password and TOTP.** An attacker sends a link to `https://portal-login.example.invalid` mimicking the real site. The user enters password and TOTP; the attacker can relay them while valid. If the account uses WebAuthn with proper origin/RP ID binding for login, the phishing site generally cannot obtain a valid assertion for the real domain. Even so, weak fallback login or recovery paths must still be locked down.

**Attack B — Hijacked authenticated session.** An attacker exploits XSS on the real portal, calling the API to create a new admin using the victim's session. WebAuthn earlier still accurately verified the account owner. Additional defenses include XSS prevention, authorization checks, step-up close to the action, and content confirmation for high-risk actions.

**Scenario takeaway:** both **the evidence at login** and **how the application exercises privileges post-login** must be protected.

## 13. Implementation and testing checklist

- [ ] Map out claimant, client, authenticator, verifier, RP/IdP, and resource APIs.
- [ ] Client only submits requests; all authentication decisions and sensitive permissions reside on the trusted side.
- [ ] Never log passwords, OTPs, private keys, authentication challenges, or secret tokens.
- [ ] Transmit passwords over HTTPS and store them with a salted KDF, with brute-force and credential stuffing protections.
- [ ] TOTP/push enforces attempt limits, time windows, anti-reuse, and abuse protections.
- [ ] WebAuthn verifies challenge, origin, RP ID, credential, signature, UP/UV, and account status.
- [ ] Passkey private keys are never sent to the server; device/attestation info complies with privacy policies.
- [ ] Authenticator enrollment and revocation require sufficient evidence and authorization.
- [ ] Account recovery never silently downgrades strong authentication mechanisms.
- [ ] MFA and step-up are risk-based, distinguishing multiple factors from multiple steps of the same factor.
- [ ] Post-login tokens/sessions are protected, expired, and revoked by design.
- [ ] APIs verify authorization on specific resources, not just whether the user is logged in.
- [ ] Test phishing, replay, stale challenges, locked account states, and client-tampered payloads.
- [ ] Test enrolling extra credentials from a hijacked session, lost devices, and improper IdP linking.

### Self-check

**Question 1.** In WebAuthn, what different jobs do the browser and the authenticator perform?  
*Hint:* The browser/client bridges the RP and the authenticator API while enforcing origin context; the authenticator uses the private key to generate evidence, and the server validates it with the public key and policy.

**Question 2.** Why does entering a valid OTP not guarantee phishing resistance?  
*Hint:* An OTP code can be relayed to the real website while still valid; the code is typically not cryptographically bound to the origin.

**Question 3.** A passkey login succeeds, yet an API returns another account's data. Where is the bug?  
*Hint:* Object-level authorization at the API; succeeding at authentication does not grant permission to read all resources.

**Question 4.** Why does adding a new passkey require re-authentication?  
*Hint:* A stolen session could be abused to attach an attacker's credential to the account and maintain persistent access.

## Key takeaways

The **client** renders the experience and transports messages; the **authenticator** uses a secret or key to generate evidence; the **verifier** decides whether that evidence is valid in the proper context. Protecting identities requires clear trust boundaries among these three roles—from credentials and devices to challenges, tokens, and sessions.

Passwords and OTPs can be leaked or relayed; WebAuthn/passkeys provide phishing resistance through origin/RP ID binding and private-key proofs, yet still require client protection, credential management, secure recovery, session controls, and resource authorization. When designing an authentication flow, always ask: **Who generates the evidence? Which request is it bound to? Who verifies it? And after verification, what is the principal actually allowed to do?**
